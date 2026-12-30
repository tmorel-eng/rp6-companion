"""Contrôles de la base locale, sans dépendance réseau, profil réel ou jeu."""
from collections import Counter
import re
import unittest
from urllib.parse import urlparse

import titres as t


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
        patterns = {"switch": r"01[A-F0-9]{11}000", "wiiu": r"00050000[A-F0-9]{8}", "ps3": r"[A-Z]{4}[0-9]{5}"}
        expected = {"setting", "value", "reason", "source", "confidence", "action"}
        counts = Counter(k[0] for k in t.TITLES)
        self.assertGreaterEqual(counts["wiiu"], 70)
        self.assertGreaterEqual(counts["switch"], 20)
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
                    self.assertIn(u.netloc, {"github.com", "git.eden-emu.dev", "www.nintendo.com"})
                    self.assertNotIn(" ", row["source"])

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
