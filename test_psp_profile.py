"""Small synthetic exports. No emulator, actual user settings or Android required."""
import codecs
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import psp_profile as profiles


class ProfileTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        source = self.root / "copy" / "PSP" / "SYSTEM"
        source.mkdir(parents=True)
        self.file = source / "ppsspp.ini"
        self.out = self.root / "results"
        self.game = source / "ULUS01234_ppsspp.ini"
        self.fixture = codecs.BOM_UTF8 + (
            "[General]\r\nNickname = CONFIDENTIEL\r\n"
            "CurrentDirectory = content://example.invalid/tree/games\r\n"
            "[Graphics]\r\n; InternalResolution = 1\r\n"
            "GraphicsBackend = 3 (VULKAN)\r\nSoftwareRendering = False\r\n"
            "# Écran · テスト\n\tInternalResolution  =  10   # old\r\n"
            "FrameSkip = 0\r\n[Other]\r\nInternalResolution = 9"
        ).encode("utf-8")
        self.file.write_bytes(self.fixture)
        self.game.write_bytes(b"[Graphics]\nInternalResolution = 1\n")

    def test_preview_reads_only_target_and_hides_private_values(self):
        prior = list(self.file.parent.iterdir())
        for lang in ("fr", "en"):
            info = profiles.preview(self.file, lang=lang)
            self.assertIn("10× → 3×", info)
            self.assertIn("Essai global" if lang == "fr" else "Global rendering", info)
            self.assertIn(hashlib.sha256(self.fixture).hexdigest(), info)
            for hidden in ("CONFIDENTIEL", "example.invalid", "ULUS01234", str(self.root)):
                self.assertNotIn(hidden, info)
        self.assertEqual(list(self.file.parent.iterdir()), prior)
        self.assertEqual(self.file.read_bytes(), self.fixture)
        self.assertFalse(self.out.exists())

    def test_every_goal_and_language_preserves_every_other_byte(self):
        folders = set()
        for goal, target in (("quality", 4), ("balanced", 3), ("battery", 2)):
            for lang in ("fr", "en"):
                summary = profiles.preview(self.file, goal, lang)
                folder = profiles.export(self.file, self.out, goal, lang, expected_preview=summary)
                self.assertEqual(folder.parent, self.out)
                self.assertNotIn(folder, folders)
                folders.add(folder)
                before = folder / "original" / "ppsspp.ini"
                after = folder / "proposed" / "ppsspp.ini"
                self.assertEqual(before.read_bytes(), self.fixture)
                expected = self.fixture.replace(b"  10   # old", f"  {target}   # old".encode())
                self.assertEqual(after.read_bytes(), expected)
                self.assertEqual(after.read_bytes().replace(f"  {target}   # old".encode(), b"  10   # old"),
                                 before.read_bytes())
                instructions = (folder / "README.txt").read_text("utf8")
                self.assertIn("remettre" if lang == "fr" else "restore", instructions)
                for entry in ("original/ppsspp.ini", "proposed/ppsspp.ini", "PSP/SYSTEM/ppsspp.ini"):
                    self.assertIn(entry, instructions)
                self.assertNotIn("CONFIDENTIEL", instructions)
                self.assertEqual(self.game.read_bytes(), b"[Graphics]\nInternalResolution = 1\n")
                self.assertEqual(self.file.read_bytes(), self.fixture)

    def test_increase_warning_even_for_battery_goal(self):
        self.file.write_bytes(b"[Graphics]\nInternalResolution=1\n")
        self.assertIn("may increase power", profiles.preview(self.file, "battery"))
        self.assertIn("consommation", profiles.preview(self.file, "battery", "fr"))

    def test_auto_spelling_comments_and_noop(self):
        source = b"[gRaPhiCs] ; note\ninternalResolution\t=0\t; auto\n"
        self.file.write_bytes(source)
        self.assertIn("Auto", profiles.preview(self.file))
        folder = profiles.export(self.file, self.out, "battery")
        proposal = folder / "proposed" / "ppsspp.ini"
        self.assertEqual(proposal.read_bytes(), source.replace(b"=0", b"=2"))
        self.assertIn("Already set", profiles.preview(proposal, "battery"))
        same = profiles.export(proposal, self.out, "battery")
        self.assertEqual((same / "proposed" / "ppsspp.ini").read_bytes(), proposal.read_bytes())

    def test_reject_ambiguous_malformed_or_unsupported_before_any_output(self):
        base = b"[Graphics]\nInternalResolution=1\n"
        for unsafe in (b"", b"[Display]\nInternalResolution=2", b"[Graphics]\nFrameSkip=1",
                       base + b"internalresolution=3", base + b"[GRAPHICS]\n", base + b"[ Graphics ]",
                       base + b"SoftwareRendering=TRUE", base + b"SoftwareRendering=invalid",
                       base + b"SoftwareRendering=0\nSoftwareRendering=False", base + b"\x00",
                       base + b"\x85", base + b"[General", base + b"\rHidden",
                       b"[Graphics]\nInternalResolution=11", b"[Graphics]\nInternalResolution=3x",
                       b"[Graphics]\nInternalResolution=-1", b"[Graphics]\nInternalResolution=unknown",
                       b"x" * (2 * 1024**2 + 1)):
            with self.subTest(sample=unsafe[:90]):
                self.file.write_bytes(unsafe)
                with self.assertRaises(ValueError):
                    profiles.export(self.file, self.out)
                self.assertFalse(self.out.exists())
                self.assertEqual(self.file.read_bytes(), unsafe)

    def test_wrong_name_goal_or_destination(self):
        for path in (self.game, self.file.parent, self.file.parent / "missing" / "ppsspp.ini"):
            with self.assertRaises(ValueError):
                profiles.preview(path)
        with self.assertRaises(ValueError):
            profiles.export(self.file, self.out, "turbo")
        with self.assertRaises(ValueError):
            profiles.export(self.file, self.out, lang="de")
        with self.assertRaises(ValueError):
            profiles.export(self.file, self.file.parent)
        with self.assertRaises(ValueError):
            profiles.export(self.file, self.out / ".." / "elsewhere")
        self.assertFalse(self.out.exists())

    def test_changed_input_after_preview_or_changed_goal(self):
        original = profiles.preview(self.file)
        with self.assertRaises(ValueError):
            profiles.export(self.file, self.out, "quality", expected_preview=original)
        self.file.write_bytes(self.fixture.replace(b"FrameSkip = 0", b"FrameSkip = 1"))
        with self.assertRaises(ValueError):
            profiles.export(self.file, self.out, expected_preview=original)
        self.assertFalse(self.out.exists())

    def test_linked_inputs_and_output_paths(self):
        try:
            self.out.symlink_to(self.file.parent, target_is_directory=True)
            link = self.root / "ppsspp.ini"
            link.symlink_to(self.game)
        except OSError:
            self.skipTest("Links unavailable on this machine")
        with self.assertRaises(ValueError):
            profiles.preview(link)
        with self.assertRaises(ValueError):
            profiles.preview(self.out / "ppsspp.ini")
        with self.assertRaises(ValueError):
            profiles.export(self.file, self.out / "child")
        self.assertFalse((self.file.parent / "child").exists())

    def test_copy_verification_failure_only_removes_new_bundle(self):
        kept = profiles.export(self.file, self.out)
        with patch.object(Path, "read_bytes", return_value=b"mismatch"):
            with self.assertRaises(OSError):
                profiles.export(self.file, self.out)
        self.assertEqual(list(self.out.iterdir()), [kept])
        self.assertEqual(self.file.read_bytes(), self.fixture)


if __name__ == "__main__":
    unittest.main()
