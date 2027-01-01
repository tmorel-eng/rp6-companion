"""Synthetic global Azahar Android exports. No games, emulator or USB device."""
import codecs
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import azahar_profile as az

_SAMPLE = codecs.BOM_UTF8 + (
    "# Préférences\r\n[Controls]\r\nbutton_a = code:1\r\n"
    "[Renderer]\r\ngraphics_api = 2\r\n; resolution_factor = 4\r\n"
    "resolution_factor\t= 12 \t\r\nuse_vsync = 1\r\n"
    "[WebService]\r\nnetwork_token = PRIVATE"
).encode()
_BASE = b"[Renderer]\ngraphics_api=2\nresolution_factor=1"


class AzaharProfile(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.source = self.root / "backup/config/config.ini"
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(_SAMPLE)
        self.output = self.root / "plans"

    def test_roundtrip_private_preview_preserves_every_other_byte(self):
        game = self.source.parent / "custom/1234.ini"
        game.parent.mkdir()
        game.write_bytes(_BASE)
        for goal, target in (("balanced", 2), ("battery", 1), ("quality", 3)):
            for lang in ("fr", "en"):
                summary = az.preview(self.source, goal, lang)
                self.assertIn(f"12× → {target}×", summary)
                self.assertIn("Vérifier" if lang == "fr" else "Confirm", summary)
                result = az.export(self.source, self.output, goal, lang, expected_preview=summary)
                before = result / "original/config.ini"
                after = result / "proposed/config.ini"
                self.assertEqual(before.read_bytes(), _SAMPLE)
                self.assertEqual(after.read_bytes(), _SAMPLE.replace(b"= 12 ", f"= {target} ".encode()))
                doc = (result / "README.txt").read_text(encoding="utf8")
                self.assertIn(summary, doc)
                self.assertIn("original/config.ini", doc)
                self.assertNotIn("PRIVATE", doc)
                self.assertNotIn(str(self.root), doc)
                self.assertEqual(self.source.read_bytes(), _SAMPLE)
                self.assertEqual(game.read_bytes(), _BASE)
                self.assertIn("Already set", az.preview(after, goal))
        self.assertEqual(len(list(self.output.iterdir())), 6)

    def test_blank_inherited_auto_and_fixed(self):
        for api, start, label in (("", "", "Default"), ("1", "0", "Auto"), ("2", "18", "18×")):
            raw = f"[Renderer]\ngraphics_api = {api}\nresolution_factor = {start}"
            self.source.write_bytes(raw.encode())
            self.assertIn(label + " → 2×", az.preview(self.source))
            result = az.export(self.source, self.output)
            self.assertEqual((result / "proposed/config.ini").read_bytes(),
                             (raw.rsplit(" ", 1)[0] + " 2").encode())

    def test_invalid_export_rejected_without_writing(self):
        for bad in (b"", b"[Renderer]\nresolution_factor=2", b"[Renderer]\ngraphics_api=2",
                    b"[Video]\ngraphics_api=2\nresolution_factor=1", _BASE.replace(b"=2", b"=0"),
                    _BASE.replace(b"=2", b"=3"), _BASE + b"9", _BASE + b" ; trailing",
                    _BASE + b"\n[Renderer]", _BASE + b"\n[Other]\nresolution_factor=2",
                    _BASE + b"\nResolution_Factor=3", _BASE + b"\nresolution_factor:2 = 1",
                    _BASE + b"\nresolution_factor\\default=1", _BASE + b"\x00",
                    _BASE + b"\xff", _BASE + b"\r", _BASE + b"\n#" + b"x" * az._LIMIT):
            self.source.write_bytes(bad)
            with self.subTest(data=bad[:65]), self.assertRaises(ValueError):
                az.export(self.source, self.output)
            self.assertEqual(self.source.read_bytes(), bad)
            self.assertFalse(self.output.exists())

    def test_invalid_paths_goals_and_stale_preview(self):
        old = az.preview(self.source)
        self.source.write_bytes(_SAMPLE + b" changed")
        hidden = self.source.parent / "custom/config.ini"
        hidden.parent.mkdir()
        hidden.write_bytes(_BASE)
        for path in (hidden, self.root / "other.ini", self.root / "config.ini", self.root):
            with self.assertRaises(ValueError):
                az.export(path, self.output)
        for kwargs in ({"goal": "fast"}, {"lang": "xx"}, {"expected_preview": old}):
            with self.assertRaises(ValueError):
                az.export(self.source, self.output, **kwargs)
        for destination in (self.source.parent, self.root / "states", self.root / "Android/data",
                            self.root / "plans/../result"):
            with self.assertRaises(ValueError):
                az.export(self.source, destination)
        self.assertFalse(self.output.exists())

    def test_hardlink_rejected(self):
        try:
            (self.root / "config.ini").hardlink_to(self.source)
        except OSError:
            self.skipTest("Cannot create hard links on this host")
        with self.assertRaises(ValueError):
            az.preview(self.source)

    def test_symlink_rejected(self):
        linked = self.root / "link"
        try:
            linked.symlink_to(self.source.parent, target_is_directory=True)
        except OSError:
            self.skipTest("Cannot create symlinks on this host")
        with self.assertRaises(ValueError):
            az.preview(linked / "config.ini")
        with self.assertRaises(ValueError):
            az.export(self.source, linked / "out")
        self.assertFalse((linked / "out").exists())

    def test_clean_partial_bundle_on_verification_error(self):
        with patch.object(Path, "read_bytes", return_value=b"damaged"), self.assertRaises(OSError):
            az.export(self.source, self.output)
        self.assertEqual(list(self.output.iterdir()), [])
        self.assertEqual(self.source.read_bytes(), _SAMPLE)
