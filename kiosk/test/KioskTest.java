package io.github.tmoreleng.kiosk;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

import static io.github.tmoreleng.kiosk.Kiosk.*;

/** Synthetic, no device, no Android SDK, no test framework required. */
public final class KioskTest {
    private static final String SERVER = "home-1";
    private static final String DOCUMENT = "content://example.documents/document/card%3Aportable.iso";
    private static final String HASH = String.join("", Collections.nCopies(64, "a"));
    private static final String OTHER = HASH.replace('a', 'b');
    private static final String EMULATOR = "org.ppsspp.ppsspp";
    private static final Game GAME = game(7, true);
    private static int checks;

    private static Game game(int age, boolean allowed) {
        return new Game(1234, "psp", "TEST-01", "L'île", age, allowed, 14L, HASH, EMULATOR);
    }

    private static Game variant(int id, String edition, String title, long bytes, String sha, String pkg) {
        return new Game(id, "psp", edition, title, 7, true, bytes, sha, pkg);
    }

    private static void equal(Object expected, Object actual) {
        checks++;
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError("Expected " + expected + ", got " + actual);
        }
    }

    private static void invalid(Runnable attempt) {
        checks++;
        try {
            attempt.run();
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError("Invalid input accepted");
    }

    private static void validateGames() {
        equal("argosy://launch?romm_id=1234", launchUri(GAME));
        equal("argosy://launch?romm_id=2147483647",
                launchUri(variant(Integer.MAX_VALUE, "0", "Test", Long.MAX_VALUE, HASH, EMULATOR)));
        for (String title : new String[]{null, "", " ", " test", "test\u00a0", "a\nb", "a\u0000b",
                "\u202eabc", "\ud800", "A\u2028B", "D:\\games", "/private", "https://example.com"}) {
            invalid(() -> variant(1, "X", title, 1, HASH, EMULATOR));
        }
        String title96 = String.join("", Collections.nCopies(96, "\ud83c\udfae"));
        equal(title96, variant(1, "X", title96, 1, HASH, EMULATOR).title);
        invalid(() -> variant(1, "X", title96 + "a", 1, HASH, EMULATOR));
        for (String pkg : new String[]{null, "", "com.nendo.argosy", "org.dolphinemu.dolphinemu",
                "org.ppsspp.ppsspp;extra"}) {
            invalid(() -> variant(1, "X", "Test", 1, HASH, pkg));
        }
        for (String edition : new String[]{null, "", "invalid ID", "slug?param=1", "../x", HASH + HASH}) {
            invalid(() -> variant(1, edition, "Test", 1, HASH, EMULATOR));
        }
        for (String hash : new String[]{null, "", HASH.substring(1), HASH + "0", HASH.toUpperCase(Locale.ROOT)}) {
            invalid(() -> variant(1, "X", "Test", 1, hash, EMULATOR));
        }
        invalid(() -> variant(0, "X", "Test", 1, HASH, EMULATOR));
        invalid(() -> variant(1, "X", "Test", 0, HASH, EMULATOR));
        invalid(() -> game(-2, true));
        invalid(() -> game(19, true));
        invalid(() -> new Game(1, "other", "X", "Test", 3, true, 1, HASH, EMULATOR));
    }

    private static void validateCatalogs() {
        List<Game> one = Collections.singletonList(GAME);
        for (String server : new String[]{null, "", "home.test", "with spaces", "https://host", HASH}) {
            invalid(() -> new Catalog(server, one));
        }
        invalid(() -> new Catalog(SERVER, null));
        invalid(() -> new Catalog(SERVER, Collections.emptyList()));
        invalid(() -> new Catalog(SERVER, Arrays.asList(GAME, null)));
        for (Game duplicate : new Game[]{
                variant(1234, "Y", "Test", 1, OTHER, EMULATOR),
                variant(2, "TEST-01", "Test", 1, OTHER, EMULATOR),
                variant(2, "Y", "Test", 14, HASH, EMULATOR)}) {
            invalid(() -> new Catalog(SERVER, Arrays.asList(GAME, duplicate)));
        }
        List<Game> list = new ArrayList<>();
        for (int i = 1; i <= 500; i++) {
            list.add(variant(i, "edition_" + i, "Same title", i,
                    String.format(Locale.ROOT, "%064x", i), EMULATOR));
        }
        Catalog catalog = new Catalog(SERVER, list);
        list.add(GAME);
        invalid(() -> new Catalog(SERVER, list));
        list.clear();
        equal(500, catalog.games.size());
        try {
            catalog.games.clear();
            throw new AssertionError("Mutable catalog");
        } catch (UnsupportedOperationException expected) {
            equal(500, catalog.games.size());
        }
    }

    private static String configuration(Game game, String[] fields) {
        return binding(fields[0], game, fields[1], fields[2], fields[3], fields[4], fields[5], fields[6]);
    }

    private static void staleApprovals() {
        String[] config = {SERVER, DOCUMENT, "RP6", "13.build2", "System", "3.16.2", "1.20"};
        String original = configuration(GAME, config);
        equal(true, original.matches("[a-f0-9]{64}"));
        equal(original, configuration(game(7, true), config));
        for (Game changed : new Game[]{game(7, false), game(6, true),
                variant(1235, "TEST-01", "L'île", 14, HASH, EMULATOR),
                variant(1234, "TEST-02", "L'île", 14, HASH, EMULATOR),
                variant(1234, "TEST-01", "Other title", 14, HASH, EMULATOR),
                variant(1234, "TEST-01", "L'île", 15, HASH, EMULATOR),
                variant(1234, "TEST-01", "L'île", 14, OTHER, EMULATOR),
                variant(1234, "TEST-01", "L'île", 14, HASH, EMULATOR + "gold")}) {
            equal(false, key(SERVER, GAME).equals(key(SERVER, changed)));
            equal(false, original.equals(configuration(changed, config)));
        }
        for (int i = 0; i < config.length; i++) {
            String[] changed = config.clone();
            changed[i] += "2";
            equal(State.REVIEW, state(GAME, 8, true, FileState.VERIFIED, configuration(GAME, changed), original));
            for (String missing : new String[]{null, "", "  "}) {
                changed[i] = missing;
                equal("", configuration(GAME, changed));
            }
        }
        for (String doc : new String[]{"file:///private", "content:///x", "content://host", "content://a/%",
                "https://example.com", "argosy://launch?romm_id=1"}) {
            equal("", binding(SERVER, GAME, doc, "RP6", "13", "System", "v1", "v2"));
        }
        equal("", binding(SERVER, GAME, DOCUMENT, "RP6", "13", "unknown", "v1", "v2"));
    }

    private static void eligibility() {
        String current = binding(SERVER, GAME, DOCUMENT, "RP6", "13", "System", "v1", "v2");
        FileState verified = check(GAME, 14, HASH);
        equal(FileState.VERIFIED, verified);
        equal(FileState.MISMATCH, check(GAME, 13, HASH));
        equal(FileState.MISMATCH, check(GAME, 14, OTHER));
        equal(FileState.MISMATCH, check(GAME, 14, null));
        equal(State.UNRATED, state(game(-1, true), 18, true, verified, current, current));
        equal(State.AGE_LIMIT, state(GAME, 6, true, verified, current, current));
        equal(State.AGE_LIMIT, state(GAME, 19, true, verified, current, current));
        equal(State.DENIED, state(game(7, false), 8, true, verified, current, current));
        equal(State.DENIED, state(GAME, 8, false, verified, current, current));
        equal(State.PENDING, state(GAME, 8, true, null, current, current));
        for (FileState file : FileState.values()) {
            equal(file == verified, canTest(file, current));
            equal(file == verified ? State.READY : State.valueOf(file.name()),
                    state(GAME, 8, true, file, current, current));
        }
        for (String absent : new String[]{null, "", "stale"}) {
            equal(false, canTest(verified, absent));
            equal("", approve(absent, true, true, true, true));
            equal(State.UNAVAILABLE, state(GAME, 8, true, verified, absent, absent));
            equal(State.REVIEW, state(GAME, 8, true, verified, current, absent));
        }
        // Every partial parent review must fail closed, including save or return alone.
        for (int flags = 0; flags < 16; flags++) {
            String approval = approve(current, (flags & 1) != 0, (flags & 2) != 0,
                    (flags & 4) != 0, (flags & 8) != 0);
            equal(flags == 15 ? current : "", approval);
            equal(flags == 15 ? State.READY : State.REVIEW, state(GAME, 7, true, verified, current, approval));
        }
    }

    public static void main(String[] args) {
        validateGames();
        validateCatalogs();
        staleApprovals();
        eligibility();
        System.out.println("Kiosk policy: " + checks + " checks passed");
    }
}
