"""Generated Dolphin exports only. No app, USB connection or online service."""
from __future__ import annotations

import codecs
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import dolphin_profile as dp


_SAMPLE = (
    '# Graphics · écran\r\n'
    '[Hardware]\r\nVSync = True\r\n'
    '[Settings]\r\n'
    'InternalResolution = 4\r\n'
    'MSAA=8\r\n'
    'SSAA = True\r\n'
    '# MSAA = 4\r\n'
    'DumpPath = C:\\Users\\PRIVATE\\data\r\n'
    '[Hacks]\r\nEFBAccessEnable = False\r\n'
    '[Other]\r\nMSAA=4'
)
_RAW = codecs.BOM_UTF8 + _SAMPLE.encode('utf8')


class DolphinProfile(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "backup" / "Config" / "GFX.ini"
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(_RAW)
        self.games = self.root / "backup" / "GameSettings" / "ABC123.ini"
        self.games.parent.mkdir()
        self.games.write_bytes(b"[Video_Settings]\nInternalResolution = 3")
        self.output = self.root / "plans"

    def test_roundtrip_exactly_preserves_original_and_untouched_lines(self):
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        for lang in ("fr", "en"):
            with patch("subprocess.run", side_effect=AssertionError):
                summary = dp.preview(str(self.source), lang=lang)
                self.assertIn("InternalResolution  ·  4 → 2", summary)
                self.assertIn("MSAA  ·  8 → 1", summary)
                self.assertIn("SSAA  ·  True → False", summary)
                self.assertNotIn("PRIVATE", summary)
                self.assertNotIn(str(self.root), summary)
                self.assertIn("Réglages globaux" if lang == "fr" else "Global graphics settings", summary)
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})
        first = dp.export(self.source, self.output)
        self.assertEqual(first.parent, self.output)
        self.assertEqual((first / "README.txt").read_text("utf8").strip(), summary)
        self.assertEqual((first / "original/Config/GFX.ini").read_bytes(), _RAW)
        proposed = first / "proposed/Config/GFX.ini"
        expected = (_RAW.replace(b"Resolution = 4", b"Resolution = 2").replace(b"MSAA=8", b"MSAA=1")
                    .replace(b"SSAA = True", b"SSAA = False"))
        self.assertEqual(proposed.read_bytes(), expected)
        self.assertIn("No changes needed", dp.preview(proposed))
        second = dp.export(proposed, self.output)
        self.assertNotEqual(first, second)
        self.assertEqual((second / "original/Config/GFX.ini").read_bytes(), expected)
        self.assertEqual((second / "proposed/Config/GFX.ini").read_bytes(), expected)
        self.assertEqual({p: p.read_bytes() for p in before}, before)

    def test_goals_key_spelling_numeric_flags_missing_aa_and_quotes(self):
        for old, goal, target in ((0, "balanced", 1), (1, "balanced", 1), (2, "balanced", 2),
                                  (6, "balanced", 2), (4, "battery", 1), (1, "quality", 2)):
            sample = f'[settings]\n\tinternalResolution\t= "{old}"  \nsSaA=1\n'
            self.source.write_bytes(sample.encode())
            root = dp.export(self.source, self.output, goal, "fr")
            result = (root / "proposed/Config/GFX.ini").read_bytes()
            self.assertEqual(result, sample.replace(f'"{old}"', f'"{target}"').replace("sSaA=1", "sSaA=0").encode())
            self.assertIn("absent, non ajouté", (root / "README.txt").read_text("utf8"))
        self.source.write_bytes(b"[Settings]\nMSAA=4\n")
        root = dp.export(self.source, self.output)
        self.assertEqual((root / "proposed/Config/GFX.ini").read_bytes(), b"[Settings]\nMSAA=1\n")

    def test_ambiguous_malformed_or_wrong_files_rejected_before_writing(self):
        for invalid in (
            b"", b"[Settings]\nMSAA=1\nmsaa=4", b"[Settings]\nMSAA=4\n[SETTINGS]\nSSAA=True",
            b"[Settings]\nMSAA=4\nSSAA=YES", b"[Settings]\nMSAA=3", b"[Settings]\nMSAA=4;2",
            b"[Settings]\nInternalResolution=-1", b"[Settings]\nInternalResolution=13",
            b"[Settings]\nMSAA=4\n[Hacks", b"[Settings]\nSSAA=1\x00",
            b"[Settings]\nSSAA=1\n\xff", b"[Settings]\nOther=3", b"[Video_Settings]\nMSAA=4",
            b" [Settings]\nMSAA=4", b"[Settings]\nMSAA=2\n" + b"#" * dp._LIMIT,
        ):
            self.source.write_bytes(invalid)
            with self.subTest(data=invalid[:50]), self.assertRaisesRegex(ValueError, "copie exportée"):
                dp.export(self.source, self.output, lang="fr")
            self.assertEqual(self.source.read_bytes(), invalid)
        self.source.write_bytes(_RAW)
        for other in (self.games, self.root / "missing", self.source.parent, self.root / "GameSettings" / "GFX.ini"):
            with self.assertRaises(ValueError):
                dp.export(other, self.output)
        with self.assertRaisesRegex(ValueError, "goal"):
            dp.export(self.source, self.output, "unknown")
        self.assertFalse(self.output.exists())

    def test_unsafe_targets_rejected(self):
        for target in ("", self.source.parent, self.games.parent, self.output / ".." / "unsafe",
                       self.output / "Android" / "data" / "org.dolphinemu.dolphinemu"):
            with self.assertRaisesRegex(ValueError, "Dolphin export failed"):
                dp.export(self.source, target)
        self.assertFalse(self.output.exists())

    def test_preview_includes_only_digest_for_unrelated_changes(self):
        for lang, error in (("fr", "Refaire l’aperçu"), ("en", "Preview again")):
            self.source.write_bytes(_RAW)
            summary = dp.preview(self.source, lang=lang)
            with self.assertRaisesRegex(ValueError, error):
                dp.export(self.source, self.output, "quality", lang, expected_preview=summary)
            self.source.write_bytes(_RAW.replace(b"PRIVATE", b"OTHER"))
            with self.assertRaisesRegex(ValueError, error):
                dp.export(self.source, self.output, lang=lang, expected_preview=summary)
            self.assertFalse(self.output.exists())
        current = dp.preview(self.source)
        self.assertNotIn("OTHER", current)
        bundle = dp.export(self.source, self.output, expected_preview=current)
        self.assertEqual((bundle / "original/Config/GFX.ini").read_bytes(), self.source.read_bytes())

    def test_links_rejected_at_source_and_destination(self):
        link = self.root / "GFX.ini"
        linked_folder = self.root / "linked"
        try:
            link.symlink_to(self.source)
            linked_folder.symlink_to(self.source.parent, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable")
        with self.assertRaises(ValueError):
            dp.preview(link)
        with self.assertRaises(ValueError):
            dp.preview(linked_folder / "GFX.ini")
        with self.assertRaises(ValueError):
            dp.export(self.source, linked_folder / "reports")
        self.assertFalse((self.source.parent / "reports").exists())

    def test_failed_verification_discards_only_incomplete_new_folder(self):
        keep = dp.export(self.source, self.output)
        original_read = dp._read

        def failed_read(path):
            if "proposed" in path.parts:
                return b"changed"
            return original_read(path)

        with patch.object(dp, "_read", failed_read), self.assertRaises(ValueError):
            dp.export(self.source, self.output)
        self.assertEqual(list(self.output.iterdir()), [keep])
        self.assertEqual((keep / "original/Config/GFX.ini").read_bytes(), _RAW)
        self.assertEqual(self.source.read_bytes(), _RAW)
