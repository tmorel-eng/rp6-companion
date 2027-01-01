"""Non-destructive title exports from synthetic PC inventory cards and headers."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import collection_rp6
import conseils
import dolphin_titles as profiles
import identification as ids
import retroid_audit as r


class TitleProfiles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.out = self.root / "output"
        self.card = dict(origin="PC", system="gc", gid="GMSE01", kind="", format="ISO",
                         status="À tester", identity="Métadonnées", revision=0, emu="Dolphin",
                         title="PRIVATE", path="PRIVATE", notes=["PRIVATE"])

    def test_disc_and_explicit_confirmation_from_advice(self):
        disc = self.root / "private.iso"
        header = bytearray(128)
        header[:6] = b"RMCP01"
        header[24:28] = bytes.fromhex("5d1c9ea3")
        disc.write_bytes(header)
        rows = [ids.game("wii", disc.name, self.root), ids.game("gc", "unreadable [GMSE01].rvz")]
        raw = collection_rp6.save(r, self.root, "PC", rows)
        cards = conseils.advise(r, raw, self.root, lang="en")[0]
        self.assertIn("RMCP01.ini", profiles.plan(cards))
        self.assertNotIn("GMSE01", profiles.plan(cards))
        conseils.observation(self.root, cards[1], "À tester", "", "GMSE01")
        cards = conseils.advise(r, raw, self.root, lang="fr")[0]
        report = profiles.plan(cards, lang="fr")
        self.assertIn("ID confirmé", report)
        self.assertIn("RMCP01.ini", report)
        self.assertIn("GMSE01.ini", report)
        self.assertNotIn("private", report)
        self.assertEqual(disc.read_bytes(), header)

    def test_exact_content_in_fresh_folders_and_no_report_data(self):
        approved = dict(self.card, gid="RMCP01", status="Validé à la main", system="wii")
        cards = [self.card, approved]
        for goal, scales in (("balanced", (1, 2)), ("quality", (2, 2)), ("battery", (1, 1))):
            report = profiles.plan(cards, goal)
            self.assertNotIn("PRIVATE", report)
            self.assertEqual(report, profiles.plan(reversed(cards), goal))
            first = profiles.export(cards, self.out, goal, expected_preview=report)
            second = profiles.export(cards, self.out, goal)
            self.assertNotEqual(first, second)
            self.assertEqual(first.parent, self.out)
            self.assertEqual((first / "README.txt").read_text("utf8").strip(), report)
            self.assertEqual(len(list(first.rglob("*.ini"))), 2)
            for card, value in zip(cards, scales):
                target = first / "GameSettings" / (card["gid"] + ".ini")
                self.assertEqual(target.read_bytes(),
                                 f"[Video_Settings]\nInternalResolution = {value}\n".encode("ascii"))

    def test_untrusted_or_unresolved_cards_are_excluded(self):
        for delta in (dict(gid="..\\A99"), dict(gid="ABCDE\n"), dict(gid="gmse01"), dict(gid=[]),
                      dict(gid="GMSE"), dict(gid="GMSE01r1"), dict(gid="GMSE０1"), dict(system="wiiu"),
                      dict(emu="Other"), dict(origin="USB"), dict(origin=None), dict(source_game_key="copy"),
                      dict(kind="conflit"), dict(kind="complément"), dict(identity="Nom du fichier"),
                      dict(identity="Correspondance de conversion"), dict(status="À revoir"),
                      dict(status="Incident"), dict(revision=True), dict(revision=256), dict(format="ZIP")):
            with self.subTest(delta), self.assertRaisesRegex(ValueError, "Aucun profil"):
                profiles.export([dict(self.card, **delta)], self.out, lang="fr")
        self.assertFalse(self.out.exists())

    def test_same_id_is_ambiguous_across_revisions_and_consoles(self):
        for collision in (dict(system="wii"), dict(revision=2), dict(identity="Nom du fichier"),
                          dict(status="Incident"), dict(source_game_key="copy")):
            cards = [self.card, dict(self.card, **collision)]
            with self.subTest(collision), self.assertRaisesRegex(ValueError, "No eligible"):
                profiles.plan(cards)
            report = profiles.plan(cards + [dict(self.card, gid="GMSP01")])
            self.assertIn("GMSP01.ini", report)
            self.assertNotIn("GMSE01", report)
            self.assertIn("1 duplicate", report)

    def test_stale_preview_and_unsafe_outputs_refused(self):
        for key in (dict(goal="other"), dict(lang="xx"),
                    dict(expected_preview=profiles.plan([self.card], "battery"))):
            with self.assertRaises(ValueError):
                profiles.export([self.card], self.out, **key)
        for folder in ("Config", "gamesettings", "Android/data", "android/obb", "foo/../bar"):
            with self.assertRaises(ValueError):
                profiles.export([self.card], self.root / folder)
        self.assertFalse(self.out.exists())
        with patch("dolphin_profile._read", return_value=b"unexpected"):
            with self.assertRaises(ValueError):
                profiles.export([self.card], self.out)
        self.assertEqual(list(self.out.iterdir()), [])
        try:
            (self.root / "alias").symlink_to(self.out, target_is_directory=True)
        except OSError:
            return
        with self.assertRaises(ValueError):
            profiles.export([self.card], self.root / "alias")
        self.assertEqual(list(self.out.iterdir()), [])
