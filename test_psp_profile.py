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
        self.full = codecs.BOM_UTF8 + (
            "# Game config for ULUS01234 - Démo\r\n"
            "[General]\r\nEnableCheats = False\r\n[CPU]\nCPUCore = 1\n"
            "[Graphics]\nSoftwareRenderer = False\nFrameSkip = 0\n"
            "InternalResolution = 10 # keep\n[Sound]\nEnable = True\n"
            "[SystemParam]\nPSPModel = 1\n[ControlMapping]\nCross = 1-96\n"
            "Circle = 1-97\nStart = 1-108\nSelect = 1-109\n"
            "[PostShaderList]\nPostShader1 = CONFIDENTIEL\n"
            "[PostShaderSetting]\nParameter = 1.0"
        ).encode()

    def test_title_roundtrip_both_languages_and_all_goals(self):
        self.game.write_bytes(self.full)
        name = self.game.name
        for goal, target in profiles.TARGETS.items():
            for lang in ("fr", "en"):
                summary = profiles.preview_game(self.game, goal, lang)
                self.assertIn(name, summary)
                self.assertIn(f"10× → {target}×", summary)
                self.assertNotIn("CONFIDENTIEL", summary)
                bundle = profiles.export_game(self.game, self.out, goal, lang, expected_preview=summary)
                self.assertEqual((bundle / "original" / name).read_bytes(), self.full)
                self.assertEqual((bundle / "proposed" / name).read_bytes(),
                                 self.full.replace(b"10 # keep", f"{target} # keep".encode()))
                instructions = (bundle / "README.txt").read_text("utf8")
                for path in ("PSP/SYSTEM/", "original/", "proposed/"):
                    self.assertIn(path + name, instructions)
                self.assertNotIn("CONFIDENTIEL", instructions)
                self.assertIn("remettre" if lang == "fr" else "restore", instructions)
        self.assertEqual(self.game.read_bytes(), self.full)
        self.assertEqual(self.file.read_bytes(), self.fixture)
        with self.assertRaises(ValueError):
            profiles.preview(self.game)
        with self.assertRaises(ValueError):
            profiles.preview_game(self.file)

    def test_title_requires_exact_id_complete_file_and_hardware(self):
        for name in ("ulus01234_ppsspp.ini", "ULUS01234_PPSSPP.ini", "ULUS01234_ppssppvr.ini",
                     "ULUS01234_ppsspp.ini.txt", "ULUS0123_ppsspp.ini", "ULUS0123４_ppsspp.ini",
                     "ULUS01235_ppsspp.ini"):
            path = self.root / name
            path.write_bytes(self.full)
            with self.assertRaises(ValueError):
                profiles.export_game(path, self.out)
        for bad in (self.game.read_bytes(), self.fixture, self.full.replace(b"Cross =", b"Circle ="),
                    self.full.replace(b"Start = 1-108", b"Start = "), self.full.split(b"[ControlMapping]")[0],
                    self.full.replace(b"[Sound]", b"[Sound2]"), self.full.replace(b"FrameSkip", b"AutoFrameSkip"),
                    self.full.replace(b"SoftwareRenderer = False", b"SoftwareRenderer = True"),
                    self.full.replace(b"SoftwareRenderer = False", b"SoftwareRendering = False")):
            self.game.write_bytes(bad)
            with self.assertRaises(ValueError):
                profiles.export_game(self.game, self.out)
        self.assertFalse(self.out.exists())
        self.file.write_bytes(self.fixture.replace(b"SoftwareRendering = False", b"SoftwareRenderer = True"))
        with self.assertRaises(ValueError):
            profiles.preview(self.file)

    def test_title_allows_empty_shader_chain_omission_binds_preview_to_id(self):
        # Saving omits empty sections and can lack a title comment.
        data = self.full[self.full.index(b"[General]"):self.full.index(b"[PostShaderList]")]
        self.game.write_bytes(data)
        summary = profiles.preview_game(self.game)
        other = self.root / "ULUS01235_ppsspp.ini"
        other.write_bytes(data)
        with self.assertRaises(ValueError):
            profiles.export_game(other, self.out, expected_preview=summary)
        self.game.write_bytes(data + b"# New profile\n")
        with self.assertRaises(ValueError):
            profiles.export_game(self.game, self.out, expected_preview=summary)
        self.assertFalse(self.out.exists())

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
