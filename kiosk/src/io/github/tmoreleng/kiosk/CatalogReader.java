package io.github.tmoreleng.kiosk;

import android.util.JsonReader;
import android.util.JsonToken;
import java.io.*;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.*;

/** One atomic, bounded import. No imported field can represent local trust. */
final class CatalogReader {
    private static final int LIMIT = 1024 * 1024;

    static String read(InputStream stream) throws IOException {
        if (stream == null) throw new IOException();
        ByteArrayOutputStream data = new ByteArrayOutputStream();
        byte[] buffer = new byte[8192];
        for (int n; (n = stream.read(buffer)) != -1;) {
            if (n == 0 || data.size() + n > LIMIT) throw new IOException();
            data.write(buffer, 0, n);
        }
        return StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(data.toByteArray())).toString();
    }

    private static void require(boolean condition) throws IOException {
        if (!condition) throw new IOException("Invalid Kiosk catalog");
    }

    private static String string(JsonReader reader) throws IOException {
        require(reader.peek() == JsonToken.STRING);
        return reader.nextString();
    }

    private static long number(JsonReader reader, long max) throws IOException {
        require(reader.peek() == JsonToken.NUMBER);
        String digits = reader.nextString();
        require(digits.matches("0|[1-9][0-9]{0,18}"));
        long value = Long.parseLong(digits);
        require(value <= max);
        return value;
    }

    private static String name(JsonReader reader, Set<String> used) throws IOException {
        String field = reader.nextName();
        require(used.add(field));
        return field;
    }

    static Kiosk.Catalog parse(String text) throws IOException {
        require(text != null && text.length() <= LIMIT);
        try (JsonReader r = new JsonReader(new StringReader(text))) {
            r.setLenient(false);
            String server = null;
            Set<String> fields = new HashSet<>();
            List<Kiosk.Game> games = new ArrayList<>();
            r.beginObject();
            while (r.hasNext()) {
                switch (name(r, fields)) {
                    case "schema": require("companion-kiosk-1".equals(string(r))); break;
                    case "server": server = string(r); break;
                    case "games":
                        r.beginArray();
                        while (r.hasNext()) {
                            require(games.size() < 500);
                            games.add(game(r));
                        }
                        r.endArray();
                        break;
                    default: throw new IOException();
                }
            }
            r.endObject();
            require(fields.size() == 3 && r.peek() == JsonToken.END_DOCUMENT);
            return new Kiosk.Catalog(server, games);
        } catch (IllegalStateException | IllegalArgumentException e) {
            throw new IOException("Invalid Kiosk catalog", e);
        }
    }

    private static Kiosk.Game game(JsonReader r) throws IOException {
        int id = 0, age = -1;
        String platform = null, edition = null, title = null, sha = null, emulator = null;
        long size = 0;
        boolean allowed = false;
        Set<String> fields = new HashSet<>();
        r.beginObject();
        while (r.hasNext()) {
            switch (name(r, fields)) {
                case "romm_id": id = (int) number(r, Integer.MAX_VALUE); break;
                case "platform": platform = string(r); break;
                case "edition_id": edition = string(r); break;
                case "title": title = string(r); break;
                case "min_age":
                    if (r.peek() == JsonToken.NULL) r.nextNull();
                    else age = (int) number(r, 18);
                    break;
                case "parent_allowed":
                    require(r.peek() == JsonToken.BOOLEAN);
                    allowed = r.nextBoolean();
                    break;
                case "size_bytes": size = number(r, Long.MAX_VALUE); break;
                case "sha256": sha = string(r); break;
                case "emulator": emulator = string(r); break;
                default: throw new IOException();
            }
        }
        r.endObject();
        require(fields.size() == 9);
        return new Kiosk.Game(id, platform, edition, title, age, allowed, size, sha, emulator);
    }
}
