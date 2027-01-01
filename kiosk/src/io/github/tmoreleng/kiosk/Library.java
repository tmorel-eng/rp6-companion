package io.github.tmoreleng.kiosk;

import android.content.*;
import android.content.pm.*;
import android.database.Cursor;
import android.graphics.*;
import android.net.Uri;
import android.os.Build;
import android.provider.DocumentsContract;
import android.provider.OpenableColumns;
import android.util.AtomicFile;
import java.io.*;
import java.security.*;
import java.util.*;

import static io.github.tmoreleng.kiosk.Kiosk.*;

/** All external documents are read only. The shelf stores its own reduced artwork. */
final class Library {
    private static final String ARGOSY = "com.nendo.argosy";
    private static final int READ = Intent.FLAG_GRANT_READ_URI_PERMISSION;
    private final Context app;
    final SharedPreferences prefs;
    Catalog catalog;

    Library(Context context) {
        app = context.getApplicationContext();
        prefs = app.getSharedPreferences("private-shelf-1", Context.MODE_PRIVATE);
        try {
            catalog = CatalogReader.parse(prefs.getString("catalog", ""));
        } catch (IOException ignored) {
            // Empty or unreadable local catalog is a closed shelf.
        }
    }

    String key(Game game) { return Kiosk.key(catalog.server, game); }
    String field(Game g, String name) { return prefs.getString(key(g) + "." + name, ""); }
    int age() { return prefs.getInt("age", 8); }
    boolean allowed(Game g) { return prefs.getBoolean(key(g) + ".allow", false); }

    void replace(String json, Catalog next) throws IOException {
        Set<String> keep = new HashSet<>();
        for (Game g : next.games) keep.add(Kiosk.key(next.server, g));
        SharedPreferences.Editor edit = prefs.edit().putString("catalog", json);
        Set<String> oldUris = new HashSet<>();
        if (catalog != null) {
            for (Game g : catalog.games) {
                String k = key(g);
                if (keep.contains(k)) continue;
                oldUris.add(field(g, "uri"));
                for (String name : prefs.getAll().keySet()) {
                    if (name.startsWith(k + ".")) edit.remove(name);
                }
            }
        }
        if (!edit.commit()) throw new IOException();
        catalog = next;
        for (String uri : oldUris) releaseUnused(uri);
    }

    void releaseUnused(String uri) {
        if (uri.isEmpty()) return;
        if (catalog != null) for (Game g : catalog.games) if (uri.equals(field(g, "uri"))) return;
        try {
            app.getContentResolver().releasePersistableUriPermission(Uri.parse(uri), READ);
        } catch (RuntimeException ignored) { /* revoked by Android */ }
    }

    void revoke(Game g) {
        String k = key(g);
        prefs.edit().remove(k + ".review").remove(k + ".trial").remove(k + ".allow").apply();
    }

    String version(String pkg) {
        try {
            PackageInfo p = app.getPackageManager().getPackageInfo(pkg, 0);
            if (p.applicationInfo == null || !p.applicationInfo.enabled) return "";
            long code = Build.VERSION.SDK_INT >= 28 ? p.getLongVersionCode() : p.versionCode;
            return p.versionName + " (" + code + ") / " + p.lastUpdateTime;
        } catch (PackageManager.NameNotFoundException | RuntimeException e) {
            return "";
        }
    }

    Intent intent(Game game) {
        Intent launch = new Intent(Intent.ACTION_VIEW, Uri.parse(Kiosk.launchUri(game)))
                .setPackage(ARGOSY).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        ResolveInfo result = app.getPackageManager().resolveActivity(launch, PackageManager.MATCH_DEFAULT_ONLY);
        if (result == null || result.activityInfo == null || !result.activityInfo.exported
                || !ARGOSY.equals(result.activityInfo.packageName)) return null;
        return launch.setClassName(ARGOSY, result.activityInfo.name);
    }

    String binding(Game g) {
        return Kiosk.binding(catalog.server, g, field(g, "uri"), Build.MODEL, Build.FINGERPRINT,
                field(g, "driver"), intent(g) == null ? "" : version(ARGOSY), version(g.emulator));
    }

    State state(Game g, FileState file) {
        return Kiosk.state(g, age(), allowed(g), file, binding(g), field(g, "review"));
    }

    // Only the OS local storage provider is eligible for a persistent game link.
    // Cloud providers may silently fetch bytes, or retain stale metadata offline.
    private String stamp(Game g, Uri uri) throws IOException {
        if (!"content".equals(uri.getScheme())
                || !"com.android.externalstorage.documents".equals(uri.getAuthority())
                || !DocumentsContract.isDocumentUri(app, uri)) throw new IOException();
        String modified = DocumentsContract.Document.COLUMN_LAST_MODIFIED;
        try (Cursor c = app.getContentResolver().query(uri,
                new String[]{OpenableColumns.SIZE, modified}, null, null, null)) {
            if (c == null || !c.moveToFirst() || c.isNull(0) || c.getLong(0) != g.sizeBytes
                    || c.isNull(1) || c.getLong(1) <= 0) throw new IOException();
            return Long.toString(c.getLong(1));
        }
    }

    FileState probe(Game g) {
        String uri = field(g, "uri");
        if (uri.isEmpty()) return FileState.PENDING;
        try {
            return stamp(g, Uri.parse(uri)).equals(field(g, "stamp"))
                    ? FileState.VERIFIED : FileState.MISMATCH;
        } catch (IOException | RuntimeException e) {
            return FileState.MISMATCH;
        }
    }

    interface Progress { void percent(int value); }

    static boolean matches(Game g, InputStream stream, Progress progress) throws IOException {
        if (stream == null) return false;
        MessageDigest sha;
        try {
            sha = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
        byte[] buffer = new byte[512 * 1024];
        int previous = 0;
        long total = 0;
        for (int n; (n = stream.read(buffer)) != -1;) {
            if (Thread.currentThread().isInterrupted()) throw new InterruptedIOException();
            if (n == 0 || n > g.sizeBytes - total) return false;
            sha.update(buffer, 0, n);
            total += n;
            int pct = (int) (100.0 * total / g.sizeBytes);
            if (pct != previous) progress.percent(pct);
            previous = pct;
        }
        StringBuilder hex = new StringBuilder(64);
        for (byte b : sha.digest()) hex.append(String.format(Locale.ROOT, "%02x", b & 255));
        return Kiosk.check(g, total, hex.toString()) == FileState.VERIFIED;
    }

    String verify(Game g, Uri uri, Progress progress) throws IOException {
        String before = stamp(g, uri);
        try (InputStream stream = open(uri)) {
            if (!matches(g, stream, progress) || !before.equals(stamp(g, uri))) throw new IOException();
        }
        return before;
    }

    void link(Game g, Uri uri, String stamp) {
        String old = field(g, "uri"), k = key(g);
        app.getContentResolver().takePersistableUriPermission(uri, READ);
        revoke(g);
        prefs.edit().putString(k + ".uri", uri.toString()).putString(k + ".stamp", stamp).apply();
        releaseUnused(old);
    }

    InputStream open(Uri uri) throws IOException {
        if (!"content".equals(uri.getScheme())) throw new IOException();
        InputStream stream = app.getContentResolver().openInputStream(uri);
        if (stream == null) throw new IOException();
        return stream;
    }

    private AtomicFile art(Game g) {
        return new AtomicFile(new File(app.getFilesDir(), key(g) + ".jpg"));
    }

    Bitmap cover(Game g) {
        try (FileInputStream file = art(g).openRead()) {
            return BitmapFactory.decodeStream(file);
        } catch (IOException e) {
            return null;
        }
    }

    void importCover(Game g, Uri uri) throws IOException {
        byte[] raw;
        try (InputStream in = open(uri)) {
            ByteArrayOutputStream data = new ByteArrayOutputStream();
            byte[] buf = new byte[16384];
            for (int n; (n = in.read(buf)) != -1;) {
                if (n == 0 || data.size() + n > 6 * 1024 * 1024) throw new IOException();
                data.write(buf, 0, n);
            }
            raw = data.toByteArray();
        }
        BitmapFactory.Options opts = new BitmapFactory.Options();
        opts.inJustDecodeBounds = true;
        BitmapFactory.decodeByteArray(raw, 0, raw.length, opts);
        int edge = Math.max(opts.outHeight, opts.outWidth);
        if (edge < 1 || edge > 8192) throw new IOException();
        opts.inJustDecodeBounds = false;
        opts.inSampleSize = 1;
        while (edge / opts.inSampleSize > 384) opts.inSampleSize *= 2;
        Bitmap image = BitmapFactory.decodeByteArray(raw, 0, raw.length, opts);
        if (image == null) throw new IOException();
        AtomicFile target = art(g);
        FileOutputStream out = target.startWrite();
        try {
            if (!image.compress(Bitmap.CompressFormat.JPEG, 90, out)) throw new IOException();
            target.finishWrite(out);
        } catch (IOException | RuntimeException e) {
            target.failWrite(out);
            throw e;
        } finally {
            image.recycle();
        }
    }
}
