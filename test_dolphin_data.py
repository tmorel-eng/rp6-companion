"""Contrôle du lecteur de profils avec des fixtures locales synthétiques."""
from pathlib import Path
import tempfile
import unittest
import warnings
import zipfile

import dolphin_data as d


class TestGameSettings(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def put(self, name, content):
        path = self.root / name
        # Preserve the mixed CRLF/LF fixture on Windows as well as Unix.
        path.write_text(content, encoding="utf-8", newline="")
        return path

    def read(self, revision=None):
        return d.lookup("ABCD01", revision, self.root)

    def test_exact_filenames(self):
        self.assertEqual(d.filenames("abcd01", 0), ("A.ini", "ABC.ini", "ABCD01.ini", "ABCD01r0.ini"))
        self.assertEqual(d.filenames("ABCD", 7), ("ABCD.ini", "ABCDr7.ini"))
        self.assertEqual(d.filenames("ABC"), ("ABC.ini",))
        self.assertEqual(d.filenames("ABCD01"), ("A.ini", "ABC.ini", "ABCD01.ini"))

    def test_inputs(self):
        for bad in (None, "", "AB", "A/B", "..\\ABC", "A.2", "ＡBCD01", "ABCDE", 123):
            self.assertEqual(d.filenames(bad, 0), ())
        for bad in (-1, 65536, 1.5, True, "0", "1/../"):
            self.assertEqual(d.filenames("ABCD01", bad), ())
        self.assertEqual(d.lookup("ABCD01", 0), [])
        self.assertEqual(d.lookup("ABCD01", 0, self.root / "absent"), [])
        self.assertEqual(self.read(), [])

    def test_layers_and_r0(self):
        self.put("A.ini", "[Core]\nCPUThread = True\nMMU = True")
        self.put("ABC.ini", "[Core]\nCPUThread = False\nMMU = False")
        self.put("ABCD.ini", "[Core]\nSyncGPU = True")
        self.put("ABCD01.ini", "[Core]\nCPUThread = True")
        self.put("ABCD01r0.ini", "[Core]\nCPUThread = False")
        self.put("ABCD01r1.ini", "[Core]\nMMU = True")
        self.assertEqual([x["value"] for x in self.read()], ["Activé", "Désactivé"])
        self.assertEqual([x["value"] for x in self.read(0)], ["Désactivé", "Désactivé"])
        self.assertEqual([x["value"] for x in self.read(1)], ["Activé", "Activé"])
        self.assertTrue(self.read(0)[0]["source"].endswith("/ABCD01r0.ini"))
        self.assertTrue(self.read(0)[1]["source"].endswith("/ABC.ini"))
        rows = d.lookup("ABCD", 0, self.root)
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]["source"].endswith("/ABCD.ini"))

    def test_android_inverted_switches(self):
        self.put("ABC.ini", "[Video_Hacks]\nEFBAccessEnable = True\nBBoxEnable = 1\n"
                 "EFBEmulateFormatChanges = False\nEFBToTextureEnable = True")
        values = {row["reason"].split()[2]: row["value"] for row in self.read()}
        self.assertEqual(values, {"EFBAccessEnable": "Désactivé", "BBoxEnable": "Désactivé",
                                  "EFBEmulateFormatChanges": "Activé", "EFBToTextureEnable": "Activé"})

    def test_integrity_of_results(self):
        self.put("ABC.ini", '\ufeff[Graphics.Settings]\r\nSafeTextureCacheColorSamples = "512"\r\n'
                 'SuggestedAspectRatio = 2\r\n[Graphics.Enhancements]\nArbitraryMipmapDetection = 1\n'
                 '[Dolphin.Core]\nCPUThread = False\nCPUThread = TRUE')
        rows = self.read()
        self.assertEqual([x["value"] for x in rows], ["Moyen", "4:3", "Activé", "Activé"])
        for row in rows:
            self.assertEqual(set(row), {"setting", "value", "reason", "source", "confidence", "action"})
            self.assertTrue(all(isinstance(v, str) and v for v in row.values()))
            self.assertTrue(row["source"].startswith("https://github.com/dolphin-emu/dolphin/"))
            self.assertEqual(row["action"], "Conserver")

    def test_never_relay_text_or_codes(self):
        self.put("ABC.ini", "[Core]\nCPUThread = true\n[Video_Hacks]\nBBoxEnable = true")
        self.put("ABCD01.ini", "[Core]\nEnableCheats = True\nCPUThread = TRUE; anything\n"
                 "MMU = <b>0</b>\n[Video_Hacks]\nBBoxEnable = =cmd\n[OnFrame]\nCPUThread = true\n"
                 "[Video_Settings]\nSafeTextureCacheColorSamples = -1\nDriverLibName = unknown\n"
                 "[Gecko]\n$Fake\nCPUThread = True\n[ActionReplay]\nCPUThread = True\n"
                 "[Controls]\nPadProfile1 = ../../../evil\n[Video]\n$PerfQueriesEnable = true")
        self.assertEqual(self.read(), [])

    def test_reject_bad_local_file(self):
        self.put("ABC.ini", "[Core]\nMMU = True")
        for raw in (b"\x00", b"\xff", b"X" * (d._MAX_INI + 1)):
            (self.root / "ABCD01.ini").write_bytes(raw)
            self.assertEqual(self.read(), [])

    def test_refuse_symlink(self):
        target = self.put("other.ini", "[Core]\nMMU = True")
        try:
            (self.root / "ABC.ini").symlink_to(target)
        except OSError:
            self.skipTest("Création de liens non autorisée")
        self.assertEqual(self.read(), [])

    def test_read_only_zip(self):
        for ext, folder in (("APK", "assets/Sys/GameSettings/"), ("apk", "assets/GameSettings/"),
                            ("zip", "Sys/GameSettings/"), ("zip", "GameSettings/"),
                            ("zip", "Data/Sys/GameSettings/"), ("zip", "")):
            path = self.root / ("Dolphin." + ext)
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr(folder + "ABC.ini", "[Core]\nCPUThread = 0\nMMU = True")
                z.writestr(folder + "ABCD01r0.ini", "[Core]\nCPUThread = True")
                z.writestr("../out.ini", "[Core]\nMMU = False")
            before = path.read_bytes()
            rows = d.lookup("ABCD01", 0, str(path))
            self.assertEqual([x["value"] for x in rows], ["Activé", "Activé"])
            self.assertEqual(path.read_bytes(), before)
            self.assertFalse((self.root / "ABC.ini").exists())

    def test_zip_source_consistency_and_duplicate(self):
        path = self.root / "app.apk"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("assets/Sys/GameSettings/ABC.ini", "[Core]\nMMU = 0")
            z.writestr("ABC.ini", "[Core]\nMMU = 1")
            z.writestr("ABCD01.ini", "[Core]\nSyncGPU = True")
        self.assertEqual([x["value"] for x in d.lookup("ABCD01", 0, path)], ["Désactivé"])
        with warnings.catch_warnings(), zipfile.ZipFile(path, "a") as z:
            warnings.simplefilter("ignore", UserWarning)
            z.writestr("assets/Sys/GameSettings/ABC.ini", "[Core]\nMMU = 1")
        self.assertEqual(d.lookup("ABCD01", 0, path), [])
        path.write_bytes(b"broken")
        self.assertEqual(d.lookup("ABCD01", 0, path), [])


if __name__ == "__main__":
    unittest.main()
