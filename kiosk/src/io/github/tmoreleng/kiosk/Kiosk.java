package io.github.tmoreleng.kiosk;

import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.regex.Pattern;

/** Offline policy shared by the child shelf and the final pre-launch check. */
public final class Kiosk {
    private Kiosk() {}

    private static final Pattern SHA256 = Pattern.compile("[0-9a-f]{64}");

    /** An imported edition carries no local authorization, installation or test result. */
    public static final class Game {
        public final int rommId, minAge;
        public final String platform, editionId, title, sha256, emulator;
        public final boolean parentAllowed;
        public final long sizeBytes;

        public Game(int rommId, String platform, String editionId, String title, int minAge,
                    boolean parentAllowed, long sizeBytes, String sha256, String emulator) {
            if (rommId <= 0 || !supported(platform, emulator)
                    || editionId == null || !editionId.matches("[A-Za-z0-9._-]{1,96}")
                    || !validTitle(title) || minAge < -1 || minAge > 18
                    || sizeBytes <= 0 || !digest(sha256)) {
                throw new IllegalArgumentException("Invalid kiosk game");
            }
            this.rommId = rommId;
            this.platform = platform;
            this.editionId = editionId;
            this.title = title;
            this.minAge = minAge;
            this.parentAllowed = parentAllowed;
            this.sizeBytes = sizeBytes;
            this.sha256 = sha256;
            this.emulator = emulator;
        }
    }

    /** Reject ambiguous imports as a unit. Never choose between duplicates by row order. */
    public static final class Catalog {
        public final String server;
        public final List<Game> games;

        public Catalog(String server, List<Game> games) {
            if (!validServer(server) || games == null || games.isEmpty() || games.size() > 500) {
                throw new IllegalArgumentException("Invalid kiosk catalog");
            }
            Set<Integer> ids = new HashSet<>();
            Set<String> images = new HashSet<>(), editions = new HashSet<>();
            List<Game> copy = new ArrayList<>(games);
            for (Game game : copy) {
                if (game == null || !ids.add(game.rommId) || !images.add(game.sha256)
                        || !editions.add(game.platform + ":" + game.editionId)) {
                    throw new IllegalArgumentException("Missing or duplicate kiosk game");
                }
            }
            this.server = server;
            this.games = Collections.unmodifiableList(copy);
        }
    }

    private static boolean validServer(String server) {
        return server != null && server.matches("[A-Za-z0-9_-]{1,48}");
    }

    private static boolean validTitle(String title) {
        if (title == null || title.isEmpty() || title.codePointCount(0, title.length()) > 96) {
            return false;
        }
        for (int i = 0; i < title.length();) {
            int cp = title.codePointAt(i);
            int type = Character.getType(cp);
            if (cp == '/' || cp == '\\' || type == Character.CONTROL
                    || type == Character.FORMAT || type == Character.SURROGATE
                    || type == Character.LINE_SEPARATOR || type == Character.PARAGRAPH_SEPARATOR
                    || ((i == 0 || i + Character.charCount(cp) == title.length())
                        && Character.isSpaceChar(cp))) return false;
            i += Character.charCount(cp);
        }
        return true;
    }

    // Keep in sync with the exporter and the manifest's limited package queries.
    private static boolean supported(String platform, String pkg) {
        if (platform == null || pkg == null) return false;
        switch (platform) {
            case "gamecube":
            case "wii": return pkg.equals("org.dolphinemu.dolphinemu");
            case "psp": return pkg.equals("org.ppsspp.ppsspp") || pkg.equals("org.ppsspp.ppssppgold");
            case "3ds": return pkg.equals("org.azahar_emu.azahar") || pkg.equals("io.github.lime3ds.android")
                    || pkg.equals("org.citra.citra_emu");
            case "wiiu": return pkg.equals("info.cemu.cemu");
            case "switch": return pkg.equals("dev.eden.eden_emulator");
            case "ps2": return pkg.equals("xyz.aethersx2.android") || pkg.equals("xyz.aethersx2.tturnip")
                    || pkg.equals("xyz.aethersx2.cturnip");
            case "ps3": return pkg.equals("aenu.aps3e");
            default: return false;
        }
    }

    public enum FileState { PENDING, TRANSFERRING, PRESENT, MISMATCH, VERIFIED }
    public enum State {
        DENIED, UNRATED, AGE_LIMIT, PENDING, TRANSFERRING, PRESENT, MISMATCH,
        UNAVAILABLE, REVIEW, READY
    }

    /** Only the byte count and hash measured on the entire local document can verify it. */
    public static FileState check(Game game, long size, String sha256) {
        return game != null && game.sizeBytes == size && game.sha256.equals(sha256)
                ? FileState.VERIFIED : FileState.MISMATCH;
    }

    /** A private storage key scoped to a single server, edition and parental policy. */
    public static String key(String server, Game game) {
        if (!validServer(server) || game == null) throw new IllegalArgumentException("Invalid key input");
        return hash("companion-kiosk-1", server, Integer.toString(game.rommId), game.platform,
                game.editionId, game.title, Integer.toString(game.minAge),
                Boolean.toString(game.parentAllowed), Long.toString(game.sizeBytes), game.sha256,
                game.emulator);
    }

    /**
     * Recompute from the current device before every decision. An unavailable package,
     * unresolved launch intent or unknown configuration must be passed as an empty string.
     * This is a local cache key, never proof that a session succeeded.
     */
    public static String binding(String server, Game game, String uri, String device,
                                 String firmware, String driver, String argosyVersion,
                                 String emulatorVersion) {
        if (!validServer(server) || game == null || uri == null) return "";
        try {
            URI doc = URI.create(uri);
            if (!"content".equals(doc.getScheme()) || doc.getRawAuthority() == null
                    || doc.getRawPath() == null || doc.getRawPath().length() < 2) return "";
        } catch (IllegalArgumentException malformed) {
            return "";
        }
        for (String part : new String[]{device, firmware, driver, argosyVersion, emulatorVersion}) {
            if (part == null || part.trim().isEmpty() || "unknown".equalsIgnoreCase(part.trim())) {
                return "";
            }
        }
        return hash("qualification-1", key(server, game), uri, device, firmware, driver,
                argosyVersion, emulatorVersion);
    }

    /** Only called by the authenticated parent flow. Persist an empty result to revoke. */
    public static String approve(String binding, boolean playable, boolean savedAndReloaded,
                                 boolean cleanReturn, boolean noLeaks) {
        return playable && savedAndReloaded && cleanReturn && noLeaks && digest(binding)
                ? binding : "";
    }

    /** A parent may test a hidden edition. This gate alone never authorizes child access. */
    public static boolean canTest(FileState file, String binding) {
        return file == FileState.VERIFIED && digest(binding);
    }

    /** Only READY may be shown or launched in child mode. Never load this result from JSON. */
    public static State state(Game game, int ageLimit, boolean localAllowed, FileState file,
                              String binding, String approval) {
        if (game == null) return State.DENIED;
        if (game.minAge < 0) return State.UNRATED;
        if (ageLimit < game.minAge || ageLimit > 18) return State.AGE_LIMIT;
        if (!game.parentAllowed || !localAllowed) return State.DENIED;
        if (file == null) return State.PENDING;
        switch (file) {
            case TRANSFERRING: return State.TRANSFERRING;
            case PRESENT: return State.PRESENT;
            case MISMATCH: return State.MISMATCH;
            case VERIFIED:
                if (!canTest(file, binding)) return State.UNAVAILABLE;
                return binding.equals(approval) ? State.READY : State.REVIEW;
            default: return State.PENDING;
        }
    }

    /** No game ID, path or URI provided by a catalog is ever passed to the launcher. */
    public static String launchUri(Game game) {
        return "argosy://launch?romm_id=" + game.rommId;
    }

    private static boolean digest(String value) {
        return value != null && SHA256.matcher(value).matches();
    }

    private static String hash(String... parts) {
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            // Prefix lengths so punctuation in a field cannot be mistaken for a separator.
            for (String part : parts) {
                byte[] bytes = part.getBytes(StandardCharsets.UTF_8);
                for (int shift = 24; shift >= 0; shift -= 8) md.update((byte) (bytes.length >>> shift));
                md.update(bytes);
            }
            StringBuilder result = new StringBuilder(64);
            String hex = "0123456789abcdef";
            for (byte b : md.digest()) result.append(hex.charAt((b & 255) >>> 4)).append(hex.charAt(b & 15));
            return result.toString();
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(impossible);
        }
    }
}
