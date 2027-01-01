"""Contrôles de la base locale, sans dépendance réseau, profil réel ou jeu."""
from collections import Counter
import re
import unittest
from urllib.parse import urlparse

import titres as t
import titres_en


class Fiches(unittest.TestCase):
    def test_candidates_all_full_titles(self):
        for system, title in {(s, name) for (s, _), name in t.TITLES.items()}:
            with self.subTest(system=system, title=title):
                expected = sorted(i for (s, i), name in t.TITLES.items() if s == system and name == title)
                self.assertEqual(t.candidates(system, title), expected)

    def test_candidates_never_pick_a_region(self):
        expected = ["000500001010EB00", "000500001010EC00", "000500001010ED00"]
        for title in ("Mario Kart 8 (Europe)", " Mario_Kart.8 [USA] (En,Fr,De) ", "MARIO kart 8 (Japan)"):
            result = t.candidates(" WiiU ", title)
            self.assertEqual(result, expected)
            result.clear()
        self.assertEqual(t.candidates("wiiu", "Mario Kart 8"), expected)
        self.assertEqual(t.candidates("switch", "Splatoon 2 [EU]"), ["01003BC0000A0000", "0100F8F0000A2000"])

    def test_candidates_preserve_words_and_system(self):
        for system, title in [
                ("wiiu", "Mario Kart 8 Deluxe"), ("switch", "Mario Kart 8"),
                ("switch2", "Mario Kart 8 Deluxe"), ("switch", "Mario Kart"),
                ("switch", "Splatoon"), ("wiiu", "Splatoon 2"),
                ("switch", "Splatoon 2 (Demo)"), ("switch", "Splatoon 2 (USA, DLC)"),
                ("wiiu", "Mario Kart 8 (Europe) [Update]"), ("wiiu", "Mario Kart 8 +"),
                ("wiiu", "Mario Kart 8 [000500001010ED00]"), ("wiiu", "Mario Kart 8.iso"),
                ("ps3", "FIFA 19 Legacy Edition"), ("ps3", "FIFA 19 (Rev 1)"),
                ("switch", "Kirby and the Forgotten Land + Star-Crossed World"),
                ("switch", "Super Mario 3D World"), ("wiiu", "Super Mario 3D World + Bowser’s Fury"),
                ("ps3", None), (None, "FIFA 19"), ("switch", ""), ("switch", "a" * 1000)]:
            with self.subTest(system=system, title=title):
                self.assertEqual(t.candidates(system, title), [])

    def test_candidates_normalization_and_alias(self):
        for title in ("Kirby et le monde oublie", "Kirby™ and the Forgotten Land [World]"):
            self.assertEqual(t.candidates("switch", title), ["01004D300C5AE000"])
        self.assertEqual(t.candidates("switch", "Super Mario 3D World+Bowser's Fury"), ["010028600EBDA000"])
        self.assertEqual(t.candidates("switch", "The Legend of Zelda - Breath of the Wild"), ["01007EF00011E000"])
        self.assertEqual(len(t.candidates("wiiu", "The Legend of Zelda - Breath of the Wild")), 3)

    def test_exact_formats_and_records(self):
        patterns = {
            "switch": r"01[A-F0-9]{11}000", "wiiu": r"00050000[A-F0-9]{8}", "ps3": r"[A-Z]{4}[0-9]{5}",
            "wii": r"[RS][A-Z0-9]{3}01", "gc": r"G[A-Z0-9]{3}01",
        }
        expected = {"setting", "value", "reason", "source", "confidence", "action"}
        counts = Counter(k[0] for k in t.TITLES)
        self.assertGreaterEqual(counts["wiiu"], 99)
        self.assertGreaterEqual(counts["switch"], 39)
        self.assertGreaterEqual(counts["wii"], 48)
        self.assertGreaterEqual(counts["gc"], 27)
        self.assertGreaterEqual(counts["ps3"], 1)
        for (system, game_id), name in t.TITLES.items():
            with self.subTest(system=system, game=game_id):
                self.assertTrue(name.strip())
                self.assertTrue(re.fullmatch(patterns[system], game_id), game_id)
                results = t.lookup(system, game_id)
                self.assertTrue(results)
                for row in results:
                    self.assertEqual(set(row), expected)
                    self.assertTrue(all(isinstance(x, str) and x.strip() for x in row.values()))
                    self.assertNotIn("validé", row["confidence"].casefold())
                    u = urlparse(row["source"])
                    self.assertEqual(u.scheme, "https")
                    self.assertIn(u.netloc, {"github.com", "git.eden-emu.dev", "www.nintendo.com",
                                              "fr-americas-support.nintendo.com"})
                    self.assertNotIn(" ", row["source"])

    def test_all_recommendations_have_english_text(self):
        labels = {row[field] for key in t.TITLES for row in t.lookup(*key)
                  for field in ("setting", "value", "reason", "confidence", "action")}
        self.assertEqual(labels, set(titres_en.TEXT))
        for label in labels:
            translated = titres_en.TEXT[label]
            self.assertTrue(translated.strip())
            tokens = r"#[0-9]+|\b[0-9]+(?:\.[0-9]+)*\b|[A-Z]{4}[0-9]{5}\.yml"
            self.assertEqual(Counter(re.findall(tokens, label)),
                             Counter(re.findall(tokens, translated)), label)
        self.assertTrue(set(t.TITLES.values()).isdisjoint(titres_en.TEXT))

    def test_exact_disc_ids_only(self):
        self.assertEqual(t.candidates("wii", "Super Smash Bros. Brawl"),
                         ["RSBE01", "RSBJ01", "RSBK01", "RSBP01"])
        self.assertEqual(t.candidates("gc", "Mario Power Tennis"), ["GOME01", "GOMJ01", "GOMP01"])
        self.assertEqual(t.candidates("gc", "Paper Mario: The Thousand-Year Door"),
                         ["G8ME01", "G8MJ01", "G8MP01"])
        for wrong in ("RSB", "RSBP", "RSBP00", "RSBZ01", "RSBP01r0"):
            self.assertEqual(t.lookup("wii", wrong), [])
        self.assertEqual(t.lookup("gc", "RSBP01"), [])
        self.assertEqual(t.lookup("wii", "GOMP01"), [])
        self.assertEqual(t.candidates("gc", "Mario Tennis Aces"), [])

    def test_dolphin_reference_and_gameplay_checks(self):
        for system, serial, profile, term in (
            ("wii", "SF8P01", "SF8", "liseré"),
            ("wii", "SMNP01", "SMN", "animation"),
            ("wii", "RZDP01", "RZD", "VISkip"),
            ("gc", "GZ2P01", "GZ2", "VISkip"),
            ("gc", "GZLP01", "GZL", "photo"),
            ("gc", "GP5P01", "GP5", "Pushy Penguins"),
        ):
            row = t.lookup(system, serial)[0]
            self.assertTrue(row["source"].endswith("/GameSettings/" + profile + ".ini"))
            self.assertIn(term, row["reason"])
            self.assertIn("version installée", row["reason"])
        self.assertIn("MotionPlus", t.lookup("wii", "SOUP01")[0]["value"])
        self.assertIn("stick droit", t.lookup("switch", "01002DA013484000")[1]["value"])

    def test_family_modes_and_release_constraints(self):
        for serial, keyword in (
            ("01009D901BC56000", "moderne"), ("01006B601380E000", "Magolor"),
            ("0100A8E016236000", "Deux joueurs"), ("01009BF0072D4000", "1.1.0"),
            ("0100D2F00D5C0000", "Mode TV"), ("0100B7C00933A000", "cailloux"),
        ):
            row = t.lookup("switch", serial)[0]
            self.assertIn(keyword, row["value"])
            self.assertEqual(row["action"], "Tester")
            self.assertEqual(t.lookup("switch", serial[:-3] + "800"), [])
        self.assertEqual(t.candidates("switch", "Pokémon: Let's Go, Eevee!"), ["0100187003A36000"])
        self.assertEqual(t.lookup("wiiu", "00050002101DB400"), [])
        self.assertEqual(t.lookup("wiiu", "0005000210143000"), [])
        self.assertIn("1280 × 720", t.lookup("wiiu", "000500001018DB00")[0]["value"])
        self.assertIn("1920 × 1080", t.lookup("wiiu", "0005000010129000")[0]["value"])

    def test_exclude_demo_dlc_update_and_partial_id(self):
        for system, serial in [
                ("switch2", "010015100B514000"),
                ("switch", "040015100B514001"),
                ("switch", "010015100B514800"),
                ("switch", "010015100B51400"),
                ("switch", "Mario Wonder [010015100B514000]"),
                ("wiiu", "0005000E101C9400"),
                ("wiiu", "0005000C101C9400"),
                ("wiiu", "000500021017BD00"),
                ("wiiu", "101C9400"),
                ("ps3", "NPEB02460"),
                ("ps3", "NPEB02461.ps3"),
                ("ps3", "NPＥB02461"),
                ("ps2", "NPEB02461"),
                ("switch", ""),
                ("ps3", None),
                (None, "NPEB02461")]:
            with self.subTest(system=system, serial=serial):
                self.assertEqual(t.lookup(system, serial), [])

    def test_immutable_response_and_case(self):
        result = t.lookup("PS3", "npeb02461")
        self.assertIn("4 à 2", result[0]["value"])
        self.assertIn("mémoire", result[0]["value"])
        result[0]["value"] = "toujours"
        self.assertNotEqual(t.lookup("ps3", "NPEB02461"), result)

    def test_conflicting_titles_are_independent(self):
        wiiu = t.lookup("wiiu", "00050000101c9400")
        switch = t.lookup("switch", "01007ef00011e000")
        self.assertTrue(any("FPS++" in row["setting"] for row in wiiu))
        self.assertTrue(any("XCZ" in row["setting"] for row in switch))
        self.assertFalse(any("XCZ" in row["setting"] for row in wiiu))
        self.assertFalse(any("FPS++" in row["setting"] for row in switch))

    def test_older_settings_not_recommended(self):
        for ident in ("010015100B514000", "0100000000010000"):
            row = t.lookup("switch", ident)[0]
            self.assertIn("4477", row["source"])
            self.assertEqual(row["action"], "Conserver")

    def test_local_player_constraints(self):
        splatoon = t.lookup("switch", "0100F8F0000A2000")
        self.assertIn("1 joueur", splatoon[0]["value"])
        self.assertEqual(splatoon, t.lookup("switch", "01003BC0000A0000"))
        self.assertIn("4 manettes", t.lookup("switch", "0100BDE00862A000")[0]["value"])

    def test_wiiu_regions_and_native_only(self):
        ident = "000500001019E600"
        self.assertIn("1920", t.lookup("wiiu", ident)[0]["value"])
        self.assertNotIn("× 720", t.lookup("wiiu", ident)[0]["reason"])
        for serial in ("000500001010EC00", "000500001010ED00", "000500001010EB00"):
            rows = t.lookup("wiiu", serial)
            self.assertIn("60FPS Splitscreen", rows[1]["setting"])
            self.assertIn("trois", rows[1]["reason"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
