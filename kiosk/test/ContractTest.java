package io.github.tmoreleng.kiosk;

import java.io.*;
import java.nio.file.*;
import java.util.Arrays;

/** Exercise the Android framework reader on the actual Python export, not a second schema. */
public final class ContractTest {
    private static int checks;
    private static void require(boolean valid) {
        checks++;
        if (!valid) throw new AssertionError("Contract check " + checks);
    }

    private static void reject(String text) {
        try {
            CatalogReader.parse(text);
            throw new AssertionError("Unexpected import");
        } catch (IOException expected) {
            checks++;
        }
    }

    private static void change(String text, String before, String after) {
        require(text.contains(before));
        reject(text.replace(before, after));
    }

    public static void main(String[] args) throws Exception {
        Path fixture = Paths.get(args[0]);
        String text;
        try (InputStream input = Files.newInputStream(fixture.resolve("catalog.json"))) {
            text = CatalogReader.read(input);
        }
        Kiosk.Catalog catalog = CatalogReader.parse(text);
        require(catalog.server.equals("maison"));
        require(catalog.games.size() == 1);
        Kiosk.Game game = catalog.games.get(0);
        require(game.rommId == 1234 && game.platform.equals("psp") && game.minAge == 3 && game.parentAllowed);
        require("argosy://launch?romm_id=1234".equals(Kiosk.launchUri(game)));
        byte[] image = Files.readAllBytes(fixture.resolve("portable.iso"));
        require(Library.matches(game, new ByteArrayInputStream(image), pct -> {}));
        require(!Library.matches(game, new ByteArrayInputStream(image, 0, image.length - 1), pct -> {}));
        require(!Library.matches(game, new ByteArrayInputStream(Arrays.copyOf(image, image.length + 1)), pct -> {}));
        image[0] ^= 1;
        require(!Library.matches(game, new ByteArrayInputStream(image), pct -> {}));
        reject(text + "{}");
        reject(text.substring(0, text.lastIndexOf('}')));
        change(text, "companion-kiosk-1", "rp6-catalog-1");
        change(text, "\"games\":", "\"child_visible\":true,\"games\":");
        change(text, "\"title\":", "\"validated_on\":[],\"title\":");
        change(text, "\"title\":", "\"local_state\":\"verified\",\"title\":");
        change(text, "\"server\":", "\"server\":\"second\",\"server\":");
        change(text, "\"romm_id\":", "\"romm_id\":1234,\"romm_id\":");
        change(text, "\"romm_id\": 1234", "\"romm_id\": \"1234\"");
        change(text, "\"romm_id\": 1234", "\"romm_id\": 1234.0");
        change(text, "\"romm_id\": 1234", "\"romm_id\": 2147483648");
        change(text, "\"parent_allowed\": true", "\"parent_allowed\": 1");
        change(text, "\"min_age\": 3", "\"min_age\": -1");
        String unknown = text.replace("\"min_age\": 3", "\"min_age\": null");
        require(CatalogReader.parse(unknown).games.get(0).minAge == -1);
        for (byte[] bad : new byte[][]{new byte[1024 * 1024 + 1], {(byte) 0xf0, (byte) 0x80}}) {
            try {
                CatalogReader.read(new ByteArrayInputStream(bad));
                throw new AssertionError("Invalid input accepted");
            } catch (IOException expected) { checks++; }
        }
        String record = ParentPin.create("035810");
        require(ParentPin.accepts(record, "035810"));
        require(!ParentPin.accepts(record, "035811"));
        require(!ParentPin.accepts("invalid", "035810"));
        require(!ParentPin.create("035810").equals(record));
        require(ParentPin.delay(4) == 0 && ParentPin.delay(5) == 30 && ParentPin.delay(15) == 300);
        System.out.println("Kiosk export, file and PIN checks: " + checks);
    }
}
