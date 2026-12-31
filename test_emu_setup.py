"""Offline setup plans using synthetic device inventories."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import device_rp6
import dolphin_profile
import psp_profile
import emu_setup
import firmware


def inventory(*packages):
    apps = [dict(paquet=p, version="1.2", version_code=0) for p in packages]
    return device_rp6.snapshot(dict(modele_android="Retroid Pocket 6", emulators=apps,
                                    fingerprint="PRIVATE", serial="PRIVATE"))


class Setup(unittest.TestCase):
    def test_examples_are_not_detection(self):
        for lang, notice in (("en", "No device inventory"), ("fr", "Aucun inventaire")):
            text = emu_setup.overview(lang=lang)
            self.assertIn(notice, text)
            for name in ("Dolphin", "PPSSPP", "NetherSX2", "Azahar", "Citra", "Eden",
                         "Cemu Android", "aPS3e", "Vita3K", "GameINI", "compat.ini", "GameDB"):
                self.assertIn(name, text)

    def test_targets_follow_the_two_export_presets(self):
        for goal, dolphin, psp in (("balanced", "cap at 2×", "3× PSP"),
                                    ("battery", "Internal Resolution · 1×", "2× PSP"),
                                    ("quality", "Internal Resolution · 2×", "4× PSP")):
            with self.subTest(goal=goal):
                text = emu_setup.overview(goal=goal)
                self.assertIn(dolphin, text)
                self.assertIn(psp, text)
                self.assertIn("MSAA 1", text)
                self.assertIn("GFX.ini", text)
                self.assertIn("ppsspp.ini", text)
                self.assertIn(psp, emu_setup.overview(goal=goal, lang="fr"))

    def test_guidance_agrees_with_previews_from_exported_copies(self):
        with TemporaryDirectory() as folder:
            psp = Path(folder) / "ppsspp.ini"
            gc = Path(folder) / "GFX.ini"
            psp.write_text("[Graphics]\nInternalResolution = 1\n", encoding="utf-8")
            gc.write_text("[Settings]\nInternalResolution = 4\nMSAA = 2\n", encoding="utf-8")
            for goal in ("quality", "balanced", "battery"):
                proposal = psp_profile.preview(psp, goal)
                target = proposal.splitlines()[1].split("→ ")[1]
                self.assertIn(target, emu_setup.overview(goal=goal))
                proposal = dolphin_profile.preview(gc, goal)
                self.assertIn("4 → " + ("1" if goal == "battery" else "2"), proposal)
                self.assertIn("2 → 1", proposal)

    def test_real_inventory_reader_and_only_detected_apps(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "device-sample.json"
            path.write_text(json.dumps(inventory("org.ppsspp.ppssppgold", "info.cemu.cemu")), encoding="utf-8")
            original = path.read_bytes()
            info = firmware.load_snapshot(path)
            with patch("subprocess.run", side_effect=AssertionError):
                text = emu_setup.overview(info, "battery", "fr")
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(info, firmware.load_snapshot(path))
        for value in ("PPSSPP Gold", "1.2 (0)", "2× PSP", "ppsspp.ini", "Cemu Android",
                      "info.cemu.cemu", "sans câble", "ne modifie aucun réglage"):
            self.assertIn(value, text)
        for value in ("Dolphin", "GFX.ini", "Azahar", "Eden", "PRIVATE", "Battery life"):
            self.assertNotIn(value, text)

    def test_detected_forks_and_versions_are_separate(self):
        info = inventory("xyz.aethersx2.tturnip", "xyz.aethersx2.cturnip", "io.github.lime3ds.android",
                         "org.citra.citra_emu", "org.vita3k.emulator", "org.yuzu.yuzu_emu")
        info["emulators"][0].update(version=None, version_code=None)
        text = emu_setup.overview(info)
        self.assertIn("version unknown", text)
        for app in info["emulators"]:
            self.assertIn(app["paquet"], text)
        self.assertNotIn("Eden", text)
        self.assertNotIn("ppsspp.ini", text)
        self.assertIn("No preset for this package", text)
        self.assertNotIn("Azahar", emu_setup.overview(inventory("org.citra.citra_emu")))

    def test_missing_and_invalid_inventory(self):
        self.assertIn("No recognized apps", emu_setup.overview(inventory()))
        self.assertIn("Aucune application", emu_setup.overview(inventory(), lang="fr"))
        for goal in ("unsupported", 2, []):
            with self.assertRaisesRegex(ValueError, "Objectif"):
                emu_setup.overview(goal=goal, lang="fr")
        for bad in ({}, "bad", {"emulators": [None]}):
            with self.assertRaisesRegex(ValueError, "inventory"):
                emu_setup.overview(bad)

    def test_all_recognized_packages_offline(self):
        info = inventory(*device_rp6._NAMES)
        for lang in ("fr", "en"):
            text = emu_setup.overview(info, "quality", lang)
            for app in info["emulators"]:
                self.assertIn(app["paquet"], text)
            self.assertNotIn("PRIVATE", text)


if __name__ == "__main__":
    unittest.main()
