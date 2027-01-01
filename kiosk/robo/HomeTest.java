package io.github.tmoreleng.kiosk;

import android.content.Context;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageInfo;
import android.content.pm.ResolveInfo;
import android.net.Uri;
import android.os.Build;
import android.os.Looper;
import android.provider.DocumentsContract;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.TextView;
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.Arrays;
import org.junit.After;
import org.junit.Before;
import org.junit.runner.JUnitCore;
import org.junit.runner.Result;
import org.junit.runner.RunWith;
import org.junit.Test;
import org.robolectric.android.controller.ActivityController;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.Implementation;
import org.robolectric.annotation.Implements;
import org.robolectric.fakes.RoboCursor;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = 33, shadows = HomeTest.LocalDocuments.class, qualifiers = "en-w960dp-h540dp-land-xhdpi")
public class HomeTest {
    private ActivityController<HomeActivity> controller;
    private HomeActivity home;
    private static final String PIN = "165234";

    @Before public void open() {
        controller = Robolectric.buildActivity(HomeActivity.class).setup();
        home = controller.get();
        idle();
        assertEquals(33, Build.VERSION.SDK_INT);
    }

    @After public void close() {
        controller.pause().stop().destroy();
    }

    private static void idle() {
        shadowOf(Looper.getMainLooper()).idle();
    }

    private TextView find(View v, String text) {
        if (v instanceof TextView && text.contentEquals(((TextView) v).getText())) return (TextView) v;
        if (v instanceof ViewGroup) {
            ViewGroup group = (ViewGroup) v;
            for (int i = 0; i < group.getChildCount(); i++) {
                TextView found = find(group.getChildAt(i), text);
                if (found != null) return found;
            }
        }
        return null;
    }

    private TextView find(String text) {
        return find(home.getWindow().getDecorView(), text);
    }

    private void waitFor(String text) throws InterruptedException {
        long end = System.nanoTime() + 15_000_000_000L;
        while (find(text) == null && System.nanoTime() < end) {
            Thread.sleep(25);
            idle();
        }
        assertNotNull(text, find(text));
    }

    private void tap(String text) {
        TextView view = find(text);
        assertNotNull(text, view);
        assertTrue(text, view.performClick());
        idle();
    }

    private void digits(String pin) {
        for (char digit : pin.toCharArray()) tap(String.valueOf(digit));
    }

    private void gamepad(int code) {
        for (int action : new int[]{KeyEvent.ACTION_DOWN, KeyEvent.ACTION_UP}) {
            home.dispatchKeyEvent(new KeyEvent(action, code));
        }
        idle();
    }

    @Test public void stickMovesFocusAcrossPinKeys() {
        tap("Set up PIN");
        shadowOf(Looper.getMainLooper()).idleFor(100, java.util.concurrent.TimeUnit.MILLISECONDS);
        View root = home.getWindow().getDecorView();
        assertSame(find("1"), root.findFocus());
        MotionEvent event = MotionEvent.obtain(0, 1000, MotionEvent.ACTION_MOVE, 1f, 0f, 0);
        try {
            event.setSource(InputDevice.SOURCE_JOYSTICK);
            assertTrue(home.onGenericMotionEvent(event));
            idle();
            assertSame(find("2"), root.findFocus());
        } finally {
            event.recycle();
        }
    }

    @Test public void setupAndRelock() throws Exception {
        assertNotNull(find("My games"));
        assertNotNull(find("Your shelf is empty"));
        assertSame(find("Set up PIN"), home.getWindow().getDecorView().findFocus());
        gamepad(KeyEvent.KEYCODE_BUTTON_A);
        assertNotNull(find("Choose a 6-digit PIN"));
        assertSame(find("1"), home.getWindow().getDecorView().findFocus());
        gamepad(KeyEvent.KEYCODE_BUTTON_X);
        digits(PIN.substring(1));
        assertNotNull(find("Confirm PIN"));
        digits(PIN);
        waitFor("Import catalog");
        assertSame(find("Import catalog"), home.getWindow().getDecorView().findFocus());
        tap("Age limit · 8");
        tap("7+");
        assertNotNull(find("Age limit · 7"));
        controller.pause().resume();
        idle();
        assertNull(find("Import catalog"));
        assertNotNull(find("My games"));
        tap("Parents");
        digits("123456");
        waitFor("Incorrect PIN.");
        assertNull(find("Import catalog"));
        digits(PIN);
        waitFor("Import catalog");
        assertNotNull(find("Age limit · 7"));
        gamepad(KeyEvent.KEYCODE_BUTTON_B);
        assertNotNull(find("My games"));
        assertNull(find("Import catalog"));
    }

    @Test public void languageAndConfirmation() throws Exception {
        tap("FR");
        assertNotNull(find("Mes jeux"));
        tap("Créer le code");
        digits(PIN);
        digits("123456");
        assertNotNull(find("Les deux codes diffèrent."));
        digits(PIN);
        digits(PIN);
        waitFor("Importer le catalogue");
        tap("Verrouiller");
        controller.pause().stop().destroy();
        open();
        assertNotNull(find("Mes jeux"));
        assertNull(find("Importer le catalogue"));
        tap("Parents");
        assertNotNull(find("Code parent"));
        digits(PIN);
        waitFor("Importer le catalogue");
        controller.pause().resume();
        idle();
        assertNotNull(find("Mes jeux"));
        assertNull(find("Importer le catalogue"));
        tap("EN");
        assertNotNull(find("My games"));
    }

    @Implements(DocumentsContract.class)
    public static class LocalDocuments {
        @Implementation public static boolean isDocumentUri(Context context, Uri uri) {
            return DOC.equals(uri);
        }
    }

    private static final Uri DOC = Uri.parse("content://com.android.externalstorage.documents/document/primary%3Aportable.iso");
    private static final String ARGOSY = "com.nendo.argosy";

    private void install(String pkg, String version) {
        PackageInfo p = new PackageInfo();
        p.packageName = pkg;
        p.versionName = version;
        p.applicationInfo = new ApplicationInfo();
        p.applicationInfo.packageName = pkg;
        p.applicationInfo.enabled = true;
        shadowOf(home.getPackageManager()).installPackage(p);
    }

    private void handler() {
        ResolveInfo result = new ResolveInfo();
        result.activityInfo = new ActivityInfo();
        result.activityInfo.packageName = ARGOSY;
        result.activityInfo.name = ARGOSY + ".ArgosyActivity";
        result.activityInfo.exported = true;
        result.isDefault = true;
        Intent launch = new Intent(Intent.ACTION_VIEW, Uri.parse("argosy://launch?romm_id=1234")).setPackage(ARGOSY);
        shadowOf(home.getPackageManager()).addResolveInfoForIntent(launch, result);
    }

    /** Set up synthetic local metadata and saved review, then exercise the real shelf and hash gate. */
    private byte[] readyGame() throws Exception {
        byte[] image = Files.readAllBytes(Paths.get("sample", "portable.iso"));
        String json = new String(Files.readAllBytes(Paths.get("sample", "catalog.json")), StandardCharsets.UTF_8);
        Library lib = new Library(home);
        lib.replace(json, CatalogReader.parse(json));
        Kiosk.Game game = lib.catalog.games.get(0);
        install(ARGOSY, "test-1");
        install(game.emulator, "test-2");
        assertNull(lib.intent(game));
        handler();
        assertNotNull(lib.intent(game));
        RoboCursor cursor = new RoboCursor();
        cursor.setColumnNames(Arrays.asList("_size", "last_modified"));
        cursor.setResults(new Object[][]{{(long) image.length, 1000L}});
        shadowOf(home.getContentResolver()).setCursor(DOC, cursor);
        shadowOf(home.getContentResolver()).registerInputStreamSupplier(DOC, () -> new ByteArrayInputStream(image));
        String key = lib.key(game);
        lib.prefs.edit().putString("pin", ParentPin.create(PIN))
                .putString(key + ".uri", DOC.toString())
                .putString(key + ".stamp", lib.verify(game, DOC, n -> {}))
                .putString(key + ".driver", "System").apply();
        String binding = lib.binding(game);
        assertFalse(binding.isEmpty());
        assertEquals(Kiosk.State.DENIED, lib.state(game, lib.probe(game)));
        lib.prefs.edit().putString(key + ".review", Kiosk.approve(binding, true, true, true, true))
                .putBoolean(key + ".allow", true).apply();
        assertEquals(Kiosk.State.READY, lib.state(game, lib.probe(game)));
        controller.pause().stop().destroy();
        open();
        waitFor("Essai portable");
        assertNotNull(home.getWindow().getDecorView().findFocus());
        assertEquals("Essai portable, psp", home.getWindow().getDecorView().findFocus().getContentDescription());
        return image;
    }

    @Test public void approvedLaunchUsesRommIdOnly() throws Exception {
        readyGame();
        gamepad(KeyEvent.KEYCODE_BUTTON_A);
        waitFor("Essai portable");
        long deadline = System.nanoTime() + 15_000_000_000L;
        while (shadowOf(home).peekNextStartedActivity() == null && System.nanoTime() < deadline) {
            Thread.sleep(25);
            idle();
        }
        Intent launched = shadowOf(home).getNextStartedActivity();
        assertNotNull(launched);
        assertEquals(Intent.ACTION_VIEW, launched.getAction());
        assertEquals(ARGOSY, launched.getComponent().getPackageName());
        assertEquals("argosy://launch?romm_id=1234", launched.getDataString());
        assertNull(launched.getExtras());
        assertNull(launched.getClipData());
    }

    @Test public void changedImageWithSameSizeAndStampIsBlocked() throws Exception {
        byte[] data = readyGame();
        data[data.length - 1] ^= 1;
        gamepad(KeyEvent.KEYCODE_BUTTON_A);
        waitFor("This game is unavailable. Ask a parent.");
        waitFor("Your shelf is empty");
        assertNull(shadowOf(home).peekNextStartedActivity());
    }

    @Test public void hideAllRevokesApprovalButKeepsTheFile() throws Exception {
        readyGame();
        tap("Parents");
        digits(PIN);
        waitFor("Changed server or account? Hide all");
        tap("Changed server or account? Hide all");
        tap("Confirm and hide all");
        tap("Lock");
        waitFor("Your shelf is empty");
        Library local = new Library(home);
        Kiosk.Game game = local.catalog.games.get(0);
        assertFalse(local.allowed(game));
        assertEquals("", local.field(game, "review"));
        assertEquals(DOC.toString(), local.field(game, "uri"));
        assertEquals("1000", local.verify(game, DOC, n -> {}));
    }

    public static void main(String[] args) {
        Result result = JUnitCore.runClasses(HomeTest.class);
        result.getFailures().forEach(f -> System.err.println(f.getTrace()));
        boolean pass = result.wasSuccessful() && result.getRunCount() != 0
                && result.getIgnoreCount() == 0 && result.getAssumptionFailureCount() == 0;
        if (pass) System.out.println("Android 13 simulated UI tests passed: " + result.getRunCount());
        else System.err.println("Skipped or failed UI tests");
        // Like JUnitCore.main, close the forked JVM even if a framework thread is still alive.
        System.exit(pass ? 0 : 1);
    }
}
