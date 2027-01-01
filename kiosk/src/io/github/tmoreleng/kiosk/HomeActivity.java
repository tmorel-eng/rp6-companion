package io.github.tmoreleng.kiosk;

import android.app.Activity;
import android.content.*;
import android.graphics.*;
import android.graphics.drawable.*;
import android.net.Uri;
import android.os.*;
import android.provider.Settings;
import android.text.InputFilter;
import android.text.InputType;
import android.text.TextUtils;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.util.*;
import java.util.concurrent.*;

import static io.github.tmoreleng.kiosk.Kiosk.*;

/** Optional Android home. System settings and third-party apps remain outside this PIN gate. */
public final class HomeActivity extends Activity {
    private static final int CATALOG = 1, IMAGE = 2, COVER = 3;
    private static final int NIGHT = 0xff0a1626, INK = 0xff112238, WHITE = 0xfff6f9ff,
            SOFT = 0xffc7d7e9, MINT = 0xff6ce5ca, PANEL = 0xff203550, GOLD = 0xffffce72;
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private Future<?> task;
    private Library lib;
    private SharedPreferences prefs;
    private boolean fr, unlocked, resumed, picking;
    private int generation, page;
    private Game current;
    private LinearLayout body;
    private Runnable back;
    private String notice = "";
    private long lastMove;
    private Uri selected;
    private int selectionType;
    private Game selectionGame;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        lib = new Library(this);
        prefs = lib.prefs;
        fr = prefs.getBoolean("fr", Locale.getDefault().getLanguage().equals("fr"));
        getWindow().setBackgroundDrawable(new ColorDrawable(NIGHT));
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
    }

    @Override protected void onResume() {
        super.onResume();
        resumed = true;
        if (selected != null) enterPin(null);
        else home();
    }

    @Override protected void onPause() {
        resumed = unlocked = false;
        cancel();
        if (!picking) clearSelection();
        // Prevent form values and sensitive rows reappearing on task return.
        setContentView(new View(this));
        back = null;
        super.onPause();
    }

    @Override protected void onDestroy() {
        worker.shutdownNow();
        super.onDestroy();
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        clearSelection();
        unlocked = false;
        if (resumed) home();
    }

    @Override public void onBackPressed() {
        if (back != null) back.run();
        else if (!Intent.CATEGORY_HOME.equals(homeCategory())) moveTaskToBack(true);
    }

    private String homeCategory() {
        Intent home = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME);
        android.content.pm.ResolveInfo info = getPackageManager().resolveActivity(home, 0);
        return info != null && info.activityInfo != null && getPackageName().equals(info.activityInfo.packageName)
                ? Intent.CATEGORY_HOME : "";
    }

    @Override public boolean dispatchKeyEvent(KeyEvent event) {
        int key = event.getKeyCode();
        if (key == KeyEvent.KEYCODE_BUTTON_B) {
            if (event.getAction() == KeyEvent.ACTION_UP) onBackPressed();
            return true;
        }
        if (key == KeyEvent.KEYCODE_BUTTON_A || key == KeyEvent.KEYCODE_BUTTON_X) {
            View v = getWindow().getDecorView().findFocus();
            if (v != null && v.isClickable() && !(v instanceof EditText)) {
                if (event.getAction() == KeyEvent.ACTION_UP && v.isEnabled()) v.performClick();
                return true;
            }
        }
        return super.dispatchKeyEvent(event);
    }

    @Override public boolean onGenericMotionEvent(MotionEvent e) {
        if (e.isFromSource(InputDevice.SOURCE_JOYSTICK) && e.getAction() == MotionEvent.ACTION_MOVE) {
            float x = e.getAxisValue(MotionEvent.AXIS_X), y = e.getAxisValue(MotionEvent.AXIS_Y);
            if (Math.max(Math.abs(x), Math.abs(y)) < 0.45f) lastMove = 0;
            else if (e.getEventTime() - lastMove > 210) {
                lastMove = e.getEventTime();
                int direction = Math.abs(x) > Math.abs(y)
                        ? (x > 0 ? View.FOCUS_RIGHT : View.FOCUS_LEFT)
                        : (y > 0 ? View.FOCUS_DOWN : View.FOCUS_UP);
                View root = getWindow().getDecorView();
                View from = root.findFocus();
                View next = from == null ? root.focusSearch(View.FOCUS_FORWARD) : from.focusSearch(direction);
                if (next == null && from == null) {
                    ArrayList<View> choices = root.getFocusables(View.FOCUS_FORWARD);
                    if (!choices.isEmpty()) next = choices.get(0);
                }
                if (next != null) next.requestFocusFromTouch();
            }
            return true;
        }
        return super.onGenericMotionEvent(e);
    }

    private String t(String en, String french) { return fr ? french : en; }
    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    private int width() { return getResources().getConfiguration().screenWidthDp; }

    private void cancel() {
        generation++;
        if (task != null) task.cancel(true);
        task = null;
    }

    private LinearLayout box(boolean row) {
        LinearLayout l = new LinearLayout(this);
        l.setOrientation(row ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        l.setGravity(Gravity.CENTER_VERTICAL);
        return l;
    }

    private LinearLayout row(LinearLayout parent) {
        LinearLayout l = box(true);
        parent.addView(l, -1, -2);
        return l;
    }

    private void place(LinearLayout parent, View v, float weight) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(weight > 0 ? 0 :
                (parent.getOrientation() == LinearLayout.VERTICAL ? -1 : -2), -2, weight);
        lp.setMargins(dp(4), dp(3), dp(4), dp(3));
        parent.addView(v, lp);
    }

    private TextView label(LinearLayout parent, String value, int size, int color, float weight) {
        TextView v = new TextView(this);
        v.setText(value);
        v.setTextSize(size);
        v.setTextColor(color);
        v.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        if (weight > 0) {
            v.setMaxLines(2);
            v.setEllipsize(TextUtils.TruncateAt.END);
        }
        place(parent, v, weight);
        return v;
    }

    private GradientDrawable shape(int color, int border) {
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(color);
        bg.setCornerRadius(dp(14));
        bg.setStroke(dp(3), border);
        return bg;
    }

    private void focusable(View view, Runnable action) {
        StateListDrawable style = new StateListDrawable();
        style.addState(new int[]{android.R.attr.state_pressed}, shape(0xff13665f, WHITE));
        style.addState(new int[]{android.R.attr.state_focused}, shape(0xff174f58, MINT));
        style.addState(new int[]{}, shape(PANEL, PANEL));
        view.setBackground(style);
        view.setFocusable(true);
        view.setClickable(true);
        view.setMinimumHeight(dp(48));
        int token = generation;
        view.setOnClickListener(v -> {
            if (resumed && generation == token) action.run();
        });
    }

    private TextView button(LinearLayout parent, String name, float weight, Runnable action) {
        TextView v = label(parent, name, 16, WHITE, weight);
        v.setGravity(Gravity.CENTER);
        focusable(v, action);
        v.setPadding(dp(13), dp(7), dp(13), dp(7));
        return v;
    }

    private TextView option(String name, Runnable action) { return button(body, name, 0, action); }
    private void note(String value) { label(body, value, 15, SOFT, 0); }
    private void heading(String value) { label(body, value, 17, MINT, 0); }

    private LinearLayout screen(String title, Runnable previous) {
        cancel();
        back = previous;
        LinearLayout root = box(false);
        root.setGravity(Gravity.TOP);
        root.setBackgroundColor(NIGHT);
        root.setOnApplyWindowInsetsListener((v, insets) -> {
            v.setPadding(insets.getSystemWindowInsetLeft() + dp(14), insets.getSystemWindowInsetTop() + dp(5),
                    insets.getSystemWindowInsetRight() + dp(14), insets.getSystemWindowInsetBottom() + dp(5));
            return insets;
        });
        LinearLayout bar = row(root);
        if (previous != null) button(bar, "‹  " + t("Back", "Retour"), 0, previous);
        label(bar, title, width() < 580 ? 19 : 23, WHITE, 1);
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        body = box(false);
        body.setGravity(Gravity.TOP);
        scroll.addView(body, -1, -2);
        root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
        setContentView(root);
        if (!notice.isEmpty()) {
            label(body, notice, 16, GOLD, 0);
            notice = "";
        }
        return bar;
    }

    private void clearSelection() {
        selected = null;
        selectionGame = null;
        picking = false;
    }

    private void home() {
        unlocked = false;
        current = null;
        clearSelection();
        LinearLayout bar = screen(t("My games", "Mes jeux"), null);
        button(bar, fr ? "EN" : "FR", 0, () -> {
            fr = !fr;
            prefs.edit().putBoolean("fr", fr).apply();
            home();
        });
        TextView gate = button(bar, prefs.contains("pin") ? "Parents"
                : t("Set up PIN", "Créer le code"), 0, () -> enterPin(null));
        if (lib.catalog == null || !prefs.contains("pin")) {
            empty();
            gate.requestFocus();
            return;
        }
        int token = generation;
        TextView wait = label(body, t("Checking your games…", "Vérification des jeux…"), 18, SOFT, 0);
        task = worker.submit(() -> {
            List<Game> ready = new ArrayList<>();
            for (Game g : lib.catalog.games) {
                if (Thread.currentThread().isInterrupted()) return;
                if (!lib.allowed(g)) continue;
                try {
                    if (lib.state(g, lib.probe(g)) == State.READY) ready.add(g);
                } catch (RuntimeException ignored) { /* closed if packages or storage are changing */ }
            }
            runOnUiThread(() -> {
                if (!resumed || token != generation) return;
                body.removeView(wait);
                if (ready.isEmpty()) { empty(); gate.requestFocus(); }
                else shelf(ready);
            });
        });
    }

    private void empty() {
        body.setGravity(Gravity.CENTER);
        label(body, t("Your shelf is empty", "Aucun jeu pour le moment"), 24, WHITE, 0).setGravity(Gravity.CENTER);
        label(body, t("Ask a parent to add your first game.", "Demande à un parent d’ajouter ton premier jeu."),
                17, SOFT, 0).setGravity(Gravity.CENTER);
    }

    private void shelf(List<Game> games) {
        int count = Math.max(1, Math.min(5, (width() - 28) / 160));
        int pages = (games.size() + count - 1) / count;
        page = Math.max(0, Math.min(page, pages - 1));
        int start = count * page;
        LinearLayout tiles = row(body);
        for (int i = start; i < Math.min(start + count, games.size()); i++) {
            Game game = games.get(i);
            LinearLayout tile = box(false);
            focusable(tile, () -> verify(game, null, false));
            tile.setContentDescription(game.title + ", " + game.platform);
            tile.setPadding(dp(8), dp(8), dp(8), dp(10));
            place(tiles, tile, 1);
            int h = dp(Math.min(210, Math.max(78, getResources().getConfiguration().screenHeightDp - 260)));
            Bitmap bitmap = lib.cover(game);
            if (bitmap == null) {
                TextView mark = label(tile, game.title.substring(0, game.title.offsetByCodePoints(0, 1))
                        .toUpperCase(Locale.ROOT), 40, MINT, 0);
                mark.setBackground(shape(INK, INK));
                mark.setGravity(Gravity.CENTER);
                mark.setHeight(h);
            } else {
                ImageView art = new ImageView(this);
                art.setScaleType(ImageView.ScaleType.FIT_CENTER);
                art.setImageBitmap(bitmap);
                tile.addView(art, -1, h);
            }
            label(tile, game.platform.toUpperCase(Locale.ROOT), 12, MINT, 0);
            TextView title = label(tile, game.title, 17, WHITE, 0);
            title.setLines(2);
            title.setEllipsize(TextUtils.TruncateAt.END);
            if (i == start) tile.requestFocus();
        }
        for (int i = tiles.getChildCount(); i < count; i++) place(tiles, new Space(this), 1);
        LinearLayout nav = row(body);
        if (page > 0) button(nav, "‹  " + t("Previous", "Précédent"), 0, () -> { page--; home(); });
        label(nav, "A   " + t("Play", "Jouer") + "      ·      " + (page + 1) + " / " + pages, 15, SOFT, 1)
                .setGravity(Gravity.CENTER);
        if (page + 1 < pages) button(nav, t("Next", "Suite") + "  ›", 0, () -> { page++; home(); });
    }

    private void enterPin(String first) {
        unlocked = false;
        long wait = prefs.getLong("blocked", 0) - System.currentTimeMillis();
        boolean setup = !prefs.contains("pin");
        screen(!setup ? t("Parent PIN", "Code parent") : first == null
                ? t("Choose a 6-digit PIN", "Choisis un code à 6 chiffres")
                : t("Confirm PIN", "Confirme le code"), this::home);
        if (!setup && wait > 0) {
            note(t("Try again in ", "Réessaie dans ") + ((wait + 999) / 1000) + " s");
            int token = generation;
            body.postDelayed(() -> { if (resumed && token == generation) enterPin(null); }, wait + 100);
            return;
        }
        TextView dots = label(body, "–  –  –  –  –  –", 21, MINT, 0);
        dots.setGravity(Gravity.CENTER);
        StringBuilder input = new StringBuilder();
        Runnable update = () -> {
            StringBuilder d = new StringBuilder();
            for (int i = 0; i < 6; i++) d.append(i < input.length() ? "●  " : "–  ");
            dots.setText(d);
        };
        for (String line : new String[]{"12345", "67890"}) {
            LinearLayout keys = row(body);
            for (char digit : line.toCharArray()) {
                TextView b = button(keys, Character.toString(digit), 1, () -> {
                    input.append(digit);
                    update.run();
                    if (input.length() == 6) {
                        String code = input.toString();
                        if (setup && first == null) enterPin(code);
                        else if (setup && !code.equals(first)) {
                            notice = t("PINs did not match.", "Les deux codes diffèrent.");
                            enterPin(null);
                        } else unlock(code, setup);
                    }
                });
                if (digit == '1') b.requestFocus();
            }
        }
        option(t("Erase", "Effacer"), () -> {
            if (input.length() > 0) input.setLength(input.length() - 1);
            update.run();
        });
        if (selected != null) note(t("Unlock to confirm the selected document.",
                "Déverrouille pour confirmer le document choisi."));
    }

    private void unlock(String code, boolean setup) {
        screen(t("Checking PIN…", "Vérification du code…"), this::home);
        int token = generation;
        String old = prefs.getString("pin", "");
        task = worker.submit(() -> {
            try {
                String record = setup ? ParentPin.create(code) : old;
                boolean valid = setup || ParentPin.accepts(record, code);
                runOnUiThread(() -> {
                    if (token != generation || !resumed) return;
                    if (!valid) {
                        int n = Math.min(20, prefs.getInt("failures", 0) + 1);
                        prefs.edit().putInt("failures", n)
                                .putLong("blocked", System.currentTimeMillis() + 1000L * ParentPin.delay(n)).apply();
                        notice = t("Incorrect PIN.", "Code incorrect.");
                        enterPin(null);
                        return;
                    }
                    if (!prefs.edit().putString("pin", record).remove("blocked").remove("failures").commit()) {
                        home();
                        return;
                    }
                    unlocked = true;
                    if (selected != null) consumeSelection();
                    else parents();
                });
            } catch (Exception e) {
                failed(token, t("PIN unavailable", "Code indisponible"));
            }
        });
    }

    private void parents() {
        if (!unlocked) { home(); return; }
        current = null;
        LinearLayout bar = screen("Parents", this::home);
        button(bar, t("Lock", "Verrouiller"), 0, this::home);
        LinearLayout tools = row(body);
        button(tools, t("Import catalog", "Importer le catalogue"), 1, () -> pick(CATALOG)).requestFocus();
        button(tools, t("Age limit · ", "Âge limite · ") + lib.age(), 1, this::agePicker);
        button(tools, t("Home app", "Accueil Android"), 1, this::settings);
        if (lib.catalog == null) {
            heading(t("First steps", "Premiers pas"));
            note(t("Export a Kiosk catalog from the PC. Import it here, link a local file, then test each edition.",
                    "Exporte le catalogue Kiosk sur PC. Importe-le ici, associe le fichier local et teste chaque édition."));
        } else {
            heading(lib.catalog.server + "   /   " + lib.catalog.games.size() + t(" editions", " éditions"));
            option(t("Changed server or account? Hide all", "Changement de serveur ou de compte ? Tout masquer"),
                    this::hideAll);
            note(t("Select an edition to link, test, approve or hide it.", "Choisis une édition à associer, tester, autoriser ou masquer."));
            for (Game g : lib.catalog.games) {
                String badge = lib.allowed(g) ? "●  " : "○  ";
                option(badge + g.title + "    ·    " + g.platform.toUpperCase(Locale.ROOT) + "    ·    "
                        + g.editionId, () -> details(g)).setGravity(Gravity.START | Gravity.CENTER_VERTICAL);
            }
        }
        note(t("The PIN protects Companion only. Android and other apps may still be accessible.",
                "Le code protège Companion. Android et les menus des autres applications restent accessibles."));
    }

    private void hideAll() {
        if (!unlocked) { home(); return; }
        screen(t("Hide all games", "Masquer tous les jeux"), this::parents);
        note(t("All trials and child approvals will be cleared. The local files, covers and saves will stay in place.",
                "Les essais et autorisations seront annulés. Les fichiers, jaquettes et sauvegardes seront conservés."));
        option(t("Confirm and hide all", "Confirmer et tout masquer"), () -> {
            for (Game g : lib.catalog.games) lib.revoke(g);
            parents();
        });
    }

    private void settings() {
        screen(t("Android home", "Accueil Android"), this::parents);
        note(t("First test Companion as an ordinary app. The system chooser lets you select Companion or restore your previous home. Keep the original launcher installed.",
                "Teste d’abord Companion comme une application ordinaire. Le sélecteur Android permet de choisir Companion ou de rétablir l’accueil précédent. Conserve le lanceur d’origine."));
        option(t("Open home settings", "Ouvrir les réglages de l’accueil"), () -> {
            try { startActivity(new Intent(Settings.ACTION_HOME_SETTINGS)); }
            catch (RuntimeException e) {
                notice = t("Open Android settings manually.", "Ouvre les paramètres Android manuellement.");
                parents();
            }
        });
    }

    private void agePicker() {
        screen(t("Maximum age rating", "Classification d’âge maximale"), this::parents);
        note(t("Unrated games always stay hidden.", "Les jeux sans classification restent masqués."));
        for (int n = 0; n < 19; n += 5) {
            LinearLayout line = row(body);
            for (int i = n; i < Math.min(19, n + 5); i++) {
                int age = i;
                TextView b = button(line, i + "+", 1, () -> {
                    prefs.edit().putInt("age", age).apply();
                    parents();
                });
                if (age == lib.age()) b.requestFocus();
            }
        }
    }

    private void pick(int kind) {
        if (!unlocked) return;
        Intent picker = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                .setType(kind == COVER ? "image/*" : "*/*").putExtra(Intent.EXTRA_LOCAL_ONLY, true)
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        if (kind == IMAGE) picker.addFlags(Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        picking = true;
        selectionGame = current;
        selectionType = kind;
        try { startActivityForResult(picker, kind); }
        catch (RuntimeException e) {
            clearSelection();
            notice = t("No file picker found.", "Sélecteur de fichiers indisponible.");
            parents();
        }
    }

    @Override protected void onActivityResult(int requestCode, int resultCode, Intent result) {
        super.onActivityResult(requestCode, resultCode, result);
        if (picking && requestCode == selectionType && resultCode == RESULT_OK && result != null
                && result.getData() != null && "content".equals(result.getData().getScheme())) {
            selected = result.getData();
            picking = false;
        } else clearSelection();
    }

    private void consumeSelection() {
        Uri uri = selected;
        Game game = selectionGame;
        int kind = selectionType;
        clearSelection();
        if (kind == IMAGE && game != null) {
            verify(game, uri, true);
            return;
        }
        screen(t("Reading…", "Lecture…"), this::parents);
        int token = generation;
        task = worker.submit(() -> {
            try {
                if (kind == COVER && game != null) {
                    lib.importCover(game, uri);
                    runOnUiThread(() -> {
                        if (generation == token && unlocked) {
                            notice = t("Cover saved.", "Jaquette enregistrée.");
                            details(game);
                        }
                    });
                } else if (kind == CATALOG) {
                    String json;
                    try (InputStream stream = lib.open(uri)) { json = CatalogReader.read(stream); }
                    Catalog next = CatalogReader.parse(json);
                    runOnUiThread(() -> {
                        if (generation == token && unlocked) confirmCatalog(json, next);
                    });
                }
            } catch (Exception e) {
                failed(token, kind == COVER ? t("Invalid image. Maximum 6 MiB.", "Image invalide. Maximum 6 Mio.")
                        : t("Invalid Kiosk catalog. Nothing imported.", "Catalogue Kiosk invalide. Aucun changement."));
            }
        });
    }

    private void confirmCatalog(String json, Catalog next) {
        screen(t("Confirm import", "Confirmer l’import"), this::parents);
        heading(next.server + "   ·   " + next.games.size() + t(" editions", " éditions"));
        note(t("This replaces the entire shelf. Only unchanged entries retain their checks. No game or save will be removed.",
                "Le catalogue entier sera remplacé. Seules les éditions inchangées garderont leurs validations. Jeux et sauvegardes seront conservés."));
        note(t("Argosy must be using the same RomM server. Confirm its identity before every trial.",
                "Argosy doit utiliser le même serveur RomM. Vérifie son identité avant chaque essai."));
        option(t("Replace catalog", "Remplacer le catalogue"), () -> {
            try {
                lib.replace(json, next);
                page = 0;
            } catch (IOException e) {
                notice = t("Could not save catalog.", "Enregistrement impossible.");
            }
            parents();
        });
        for (Game g : next.games) note(g.title + "   /   " + g.editionId + "   ·   RomM " + g.rommId);
    }

    private void details(Game g) {
        if (!unlocked) { home(); return; }
        current = g;
        FileState file = lib.probe(g);
        String binding = lib.binding(g);
        State state = lib.state(g, file);
        screen(g.title, this::parents);
        heading(g.platform.toUpperCase(Locale.ROOT) + "   ·   " + g.editionId + "   ·   RomM "
                + lib.catalog.server + " / " + g.rommId);
        note(t("Child shelf", "Accueil enfant") + "   ·   " + reason(state)
                + "    /    " + t("File", "Fichier") + "   ·   " + (file == FileState.VERIFIED
                ? t("Checked", "Contrôlé") : file == FileState.PENDING
                ? t("Not linked", "Non associé") : t("Check again", "À revérifier")));
        if (lib.allowed(g)) option(t("Hide immediately", "Masquer immédiatement"), () -> {
            lib.revoke(g);
            details(g);
        });
        LinearLayout links = row(body);
        button(links, t("Link local game", "Associer le fichier"), 1, () -> pick(IMAGE));
        button(links, t("Choose cover", "Choisir la jaquette"), 1, () -> pick(COVER));
        String driver = lib.field(g, "driver");
        option(t("Graphics driver · ", "Pilote graphique · ") + (driver.isEmpty()
                ? t("Choose", "Choisir") : driver), () -> driver(g));
        if (Kiosk.canTest(file, binding)) {
            option(t("Test with Argosy", "Tester avec Argosy"), () -> trial(g));
            if (binding.equals(lib.field(g, "trial"))) {
                option(t("Review this trial", "Évaluer cet essai"), () -> review(g, binding));
            }
        } else {
            note(t("A verified local file, driver, emulator and Argosy handler are required for a trial.",
                    "Un fichier local contrôlé, un pilote, l’émulateur et le lien Argosy sont nécessaires à l’essai."));
        }
        heading(t("This configuration", "Cette configuration"));
        note(t("Age rating", "Classification") + "  " + (g.minAge < 0 ? "—" : g.minAge + "+")
                + "   ·   " + t("PC permission", "Autorisation PC") + "  " + (g.parentAllowed ? t("Yes", "Oui") : t("No", "Non")));
        note(Build.MODEL + "  ·  Android " + Build.VERSION.RELEASE + "  ·  " + Build.DISPLAY);
        for (String p : new String[]{"com.nendo.argosy", g.emulator}) {
            String version = lib.version(p);
            note(p + "  ·  " + (version.isEmpty() ? t("Not detected", "Non détecté") : version));
        }
        note(t("The driver and active RomM server are checked by the parent. Changing either requires a new trial.",
                "Le parent vérifie le pilote et le serveur RomM actif. Tout changement impose un nouvel essai."));
    }

    private String reason(State s) {
        switch (s) {
            case READY: return t("Ready", "Prêt");
            case UNRATED: return t("No age rating", "Âge inconnu");
            case AGE_LIMIT: return t("Over age limit", "Limite d’âge dépassée");
            case DENIED: return t("Hidden", "Masqué");
            case REVIEW: return t("New trial required", "Nouvel essai requis");
            case UNAVAILABLE: return t("Missing configuration", "Configuration incomplète");
            case MISMATCH: return t("File missing or changed", "Fichier absent ou modifié");
            default: return t("Waiting", "En attente");
        }
    }

    private void driver(Game g) {
        screen(t("Graphics driver", "Pilote graphique"), () -> details(g));
        note(t("Record the driver used by this emulator. This does not change its settings.",
                "Indique le pilote de cet émulateur. Ses réglages resteront inchangés."));
        option(t("System driver", "Pilote système"), () -> saveDriver(g, "System"));
        EditText name = new EditText(this);
        name.setHint(t("Custom driver and version", "Pilote personnalisé et version"));
        name.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        name.setFilters(new InputFilter[]{new InputFilter.LengthFilter(64)});
        name.setSingleLine(true);
        name.setSaveEnabled(false);
        place(body, name, 0);
        option(t("Save driver", "Enregistrer le pilote"), () -> {
            String value = name.getText().toString().trim();
            if (!value.isEmpty()) saveDriver(g, value);
        });
    }

    private void saveDriver(Game g, String value) {
        lib.revoke(g);
        prefs.edit().putString(lib.key(g) + ".driver", value).apply();
        details(g);
    }

    private void trial(Game g) {
        screen(t("Parent trial", "Essai parent"), () -> details(g));
        heading(g.title + "    ·    " + g.editionId);
        note(t("In Argosy, confirm the active RomM server, game ID, local file, emulator and driver. Starting a new trial hides this game until reviewed.",
                "Dans Argosy, vérifie le serveur RomM actif, l’identifiant, le fichier local, l’émulateur et le pilote. Tout nouvel essai masque le jeu jusqu’à validation."));
        note(lib.catalog.server + "  /  " + g.rommId + "   ·   " + g.emulator + "   ·   " + lib.field(g, "driver"));
        option(t("I checked the mapping · Test", "Correspondance vérifiée · Tester"), () -> {
            lib.revoke(g);
            verify(g, null, true);
        });
    }

    private void review(Game g, String binding) {
        screen(t("Review trial", "Bilan de l’essai"), () -> details(g));
        heading(g.title + "   ·   " + g.editionId);
        String[] criteria = {
                t("Correct edition, playable with the controller", "Bonne édition, jouable à la manette"),
                t("Save restored after restart", "Sauvegarde relue après redémarrage"),
                t("Returned to Companion without assistance", "Retour autonome à Companion"),
                t("No access to settings or other games", "Aucun accès aux réglages ni à d’autres jeux")};
        CheckBox[] boxes = new CheckBox[criteria.length];
        for (int i = 0; i < criteria.length; i++) {
            CheckBox box = new CheckBox(this);
            box.setText(criteria[i]);
            box.setTextSize(16);
            box.setTextColor(WHITE);
            box.setMinHeight(dp(48));
            box.setSaveEnabled(false);
            box.setBackgroundResource(android.R.drawable.list_selector_background);
            place(body, box, 0);
            boxes[i] = box;
        }
        if (g.parentAllowed && g.minAge >= 0 && g.minAge <= lib.age()) {
            option(t("Approve for the child shelf", "Autoriser sur l’accueil enfant"), () -> {
                String approval = Kiosk.approve(binding, boxes[0].isChecked(), boxes[1].isChecked(),
                        boxes[2].isChecked(), boxes[3].isChecked());
                if (approval.isEmpty()) {
                    Toast.makeText(this, t("Confirm all four checks.", "Confirme les quatre contrôles."), Toast.LENGTH_SHORT).show();
                    return;
                }
                if (!unlocked || !approval.equals(lib.binding(g)) || !approval.equals(lib.field(g, "trial"))
                        || lib.probe(g) != FileState.VERIFIED) {
                    lib.revoke(g);
                } else {
                    String k = lib.key(g);
                    prefs.edit().putString(k + ".review", approval).putBoolean(k + ".allow", true)
                            .remove(k + ".trial").apply();
                }
                details(g);
            });
        } else note(t("PC approval and a compatible age rating are required.",
                "Il faut une autorisation PC et une classification compatible avec l’âge limite."));
        option(t("Trial failed · Keep hidden", "Essai en échec · Maintenir masqué"), () -> {
            lib.revoke(g);
            details(g);
        });
    }

    private void failed(int token, String message) {
        runOnUiThread(() -> {
            if (generation != token || !resumed) return;
            notice = message;
            if (unlocked) parents();
            else home();
        });
    }

    /** A cached stamp can draw the shelf, never start a game. Re-read all bytes for each launch. */
    private void verify(Game g, Uri link, boolean parent) {
        if (parent && !unlocked) return;
        String oldUri = lib.field(g, "uri");
        Uri target = link != null ? link : Uri.parse(oldUri);
        String expected = lib.binding(g);
        screen(t("Checking game", "Vérification du jeu"), parent ? () -> details(g) : this::home);
        heading(g.title);
        ProgressBar bar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        bar.setMax(100);
        place(body, bar, 0);
        TextView value = label(body, "0 %", 20, WHITE, 0);
        option(t("Cancel", "Annuler"), back).requestFocus();
        int token = generation;
        task = worker.submit(() -> {
            try {
                String stamp = lib.verify(g, target, percent -> runOnUiThread(() -> {
                    if (generation == token) {
                        bar.setProgress(percent);
                        value.setText(percent + " %");
                    }
                }));
                runOnUiThread(() -> {
                    if (token != generation || !resumed || (parent && !unlocked)) return;
                    try {
                        if (link != null) {
                            lib.link(g, target, stamp);
                            details(g);
                        } else {
                            String binding = lib.binding(g);
                            FileState file = lib.probe(g);
                            if (!expected.equals(binding) || !oldUri.equals(lib.field(g, "uri"))
                                    || !Kiosk.canTest(file, binding)
                                    || (!parent && lib.state(g, file) != State.READY)) {
                                unavailable(g, parent);
                                return;
                            }
                            Intent launch = lib.intent(g);
                            if (launch == null) { unavailable(g, parent); return; }
                            startActivity(launch);
                            if (parent) prefs.edit().putString(lib.key(g) + ".trial", binding).apply();
                            unlocked = false;
                            home();
                        }
                    } catch (RuntimeException e) {
                        unavailable(g, parent);
                    }
                });
            } catch (Exception e) {
                runOnUiThread(() -> {
                    if (token == generation && resumed) unavailable(g, parent);
                });
            }
        });
    }

    private void unavailable(Game g, boolean parent) {
        lib.revoke(g);
        if (parent && unlocked) {
            notice = t("Check the exact local file, its permissions and Argosy.",
                    "Vérifie le fichier local exact, ses permissions et Argosy.");
            details(g);
        } else {
            notice = t("This game is unavailable. Ask a parent.", "Jeu indisponible. Demande à un parent.");
            home();
        }
    }
}
