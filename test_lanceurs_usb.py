"""Offline examples of supported Intent contracts, no connected device."""
import re
import unittest
from urllib.parse import unquote

from lanceurs_usb import accepted, command, packages


class Launchers(unittest.TestCase):
    def make(self, system, name, gid="", root="/sdcard/Games", volume="/storage/emulated/0", pkg=None):
        return command(system, pkg or packages(system)[0], volume + "/Games/" + name, root, gid)

    def test_explicit_intents_only(self):
        for system, name, activity, arg in (
            ("psp", "PSP/Jeu.cso", "PpssppActivity", "-d"),
            ("gc", "GC/Jeu.gcm", ".ui.main.MainActivity", "AutoStartFile"),
            ("wii", "Wii/Jeu.rvz", ".ui.main.MainActivity", "AutoStartFile"),
            ("ps1", "PS1/Jeu.chd", ".EmulationActivity", "bootPath"),
            ("ps2", "PS2/Jeu.iso", "xyz.aethersx2.android.EmulationActivity", "bootPath"),
            ("wiiu", "Cemu/Jeu.wua", ".emulation.EmulationActivity", "-d"),
            ("switch", "Jeu [0100152000022000].xcz", "org.yuzu.yuzu_emu.activities.EmulationActivity", "-d"),
            ("nds", "Jeu.nds", ".ui.emulator.EmulatorActivity", "uri"),
            ("3ds", "Jeu.cci", "org.citra.citra_emu.activities.EmulationActivity", "-d"),
            ("n64", "Jeu.z64", "paulscode.android.mupen64plusae.SplashActivity", "-d"),
        ):
            for pkg in packages(system):
                with self.subTest(pkg=pkg):
                    args = self.make(system, name, pkg=pkg)
                    self.assertIsInstance(args, tuple)
                    self.assertEqual(args[:5], ("shell", "am", "start", "-W", "-n"))
                    self.assertEqual(args[5].split("/")[0], pkg)
                    self.assertTrue(args[5].endswith(activity))
                    self.assertEqual(unquote(args[args.index(arg) + 1]),
                                     "content://com.android.externalstorage.documents/tree/primary:Games/"
                                     "document/primary:Games/" + name)
                    self.assertFalse({"-S", "--activity-clear-task", "--activity-clear-top",
                                      "--grant-read-uri-permission", "--grant-write-uri-permission"} & set(args))

    def test_special_actions(self):
        self.assertIn("me.magnum.melonds.LAUNCH_ROM", self.make("nds", "Jeu.nds"))
        self.assertIn("android.nfc.action.TECH_DISCOVERED", self.make("switch", "T.xci", "0100152000022000"))
        self.assertIn("android.intent.action.VIEW", self.make("3ds", "T.cci"))
        self.assertIn("android.intent.action.MAIN", self.make("gc", "T.iso"))

    def test_ps3_installed_title(self):
        args = self.make("ps3", "FIFA 19.ps3", "NPEB02461")
        self.assertEqual(args[5:], ("aenu.aps3e/.EmulatorActivity", "-a", "aenu.intent.action.APS3E",
                                    "--es", "game_dir", "/storage/emulated/0/Android/data/aenu.aps3e/"
                                    "files/aps3e/config/dev_hdd0/game/NPEB02461"))
        for gid in ("", "npEB02461", "NPEB02461/..", "NPEB02461\n", "NPEB02461;ls", "NPEB0246١", 1):
            with self.assertRaises(ValueError):
                self.make("ps3", "FIFA 19.ps3", gid)

    def test_sd_tree_needs_granted_ancestor(self):
        args = self.make("wii", "Wii/My Game/jeu.RVZ", root="/storage/ABCD-0123/Games/Wii/",
                         volume="/storage/ABCD-0123")
        self.assertEqual(args[-1], "content://com.android.externalstorage.documents/tree/ABCD-0123%3AGames%2FWii/"
                         "document/ABCD-0123%3AGames%2FWii%2FMy%20Game%2Fjeu.RVZ")
        for root in ("/sdcard/Games", "/storage/ABCD-0123/Games/W", "/storage/ABCD-0123/Games/wii",
                     "/storage/ABCD-0123/", "/storage/ABCD-0123/Games/Wii/jeu.iso"):
            with self.assertRaises(ValueError):
                self.make("wii", "Wii/jeu.iso", root=root, volume="/storage/ABCD-0123")

    def test_utf8_and_shell_metacharacters(self):
        name = "L'été (80%!) \u2605 & [A] $() `test` ;x<>|#?.iso"
        args = self.make("psp", name)
        self.assertTrue(all(re.fullmatch(r"[A-Za-z0-9_./:%~-]+", item) for item in args))
        self.assertTrue(unquote(args[args.index("-d") + 1]).endswith(name))

    def test_reject_unsafe_paths(self):
        for path in ("../p.iso", "./T.iso", "a//T.iso", "a\\p.iso", "AnDrOiD/media/T.iso", "DATA/T.iso",
                     "p\nq.iso", "\0.iso", "%2E%2e/test.iso", "p%2Ftest.iso", "\u202EX.iso", "x\ud800.iso"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.make("gc", path)
        for root in (None, "/sdcard", "/private/Games", "/storage/emulated/10/Games",
                     "C:/Games", "content://Games", "/sdcard//Games", "/sdcard/Games//"):
            with self.assertRaises(ValueError):
                self.make("gc", "T.iso", root=root)

    def test_reject_wrong_input(self):
        self.assertEqual(packages("switch2"), ())
        for pkg in ("org.ppsspp.ppsspp;test", "org.ppsspp.ppsspp.debug", "aenu.aps3e"):
            with self.assertRaises(ValueError):
                self.make("psp", "T.iso", pkg=pkg)
        for system, name in (("3ds", "T.cia"), ("ps3", "T.pkg"), ("psp", "T.elf"), ("wii", "T.gcm"),
                             ("ps2", "T.iso.txt"), ("switch", "T.nup"), ("wiiu", "T.rpx")):
            with self.assertRaises(ValueError):
                self.make(system, name)
        for gid in ("0100152000022800", "0100152000023001", "abc"):
            with self.assertRaises(ValueError):
                self.make("switch", "T.nsp", gid)

    def test_refuse_recycled_or_unclear_result(self):
        example = "Starting: Intent {}\r\nStatus: ok\r\nLaunchState: COLD\r\nActivity: abc.def/.Main\r\nComplete"
        self.assertTrue(accepted(example, "abc.def"))
        self.assertFalse(accepted(example, "abc"))
        for output in (None, "", "Status: timeout", "Status: okay", "not Status: ok", "Status: ok\nStatus: timeout",
                       "Warning: Activity not started\nStatus: ok", "Status: ok\nLaunchState: HOT",
                       "Status: ok\nError type 3", "SecurityException\nStatus: ok"):
            self.assertFalse(accepted(output))


if __name__ == "__main__":
    unittest.main()
