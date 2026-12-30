"""Tests hors ligne sur des fichiers fabriqués, sans données de jeux."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import ppsspp_data as pp


class Profiles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.ini = self.root / "compat.ini"

    def profile(self, text):
        self.ini.write_text(text, encoding="utf-8-sig")
        return pp.lookup("ules-00001", self.ini)

    def test_requirements(self):
        rows = self.profile("""# compat
[RequireBufferedRendering]
ULES00001 = true # commentaire
[RequireDefaultCPUClock]
ules00001 = True
[RequireBlockTransfer]
ULES00001=1
[SaveStatesNotRecommended]
ULES00001 = true
""")
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[1]["value"], "Non")
        self.assertIn("0", rows[2]["value"])
        self.assertIn("sauvegardes", rows[3]["value"])
        for row in rows:
            self.assertEqual(set(row), {"setting", "value", "reason", "confidence", "action", "source"})
            self.assertEqual(row["action"], "vérifier")
            self.assertIn("non vérifiée", row["confidence"])
            self.assertEqual(row, pp.lookup("ULES00001", self.root)[rows.index(row)])

    def test_apk(self):
        path = self.root / "PPSSPP.apk"
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("assets/compatvr.ini", "[RequireDefaultCPUClock]\nULES00001 = true")
            z.writestr("assets/compat.ini", "[ForceSoftwareRenderer]\nULES00001 = true")
            z.writestr("../do_not_extract.txt", "unused")
        rows = pp.lookup("ULES00001", str(path))
        self.assertEqual(len(rows), 1)
        self.assertIn("logiciel", rows[0]["value"])
        self.assertEqual(list(self.root.iterdir()), [path])

    def test_absence_or_uncertain(self):
        self.assertFalse(pp.lookup("ULES00001"))
        self.assertFalse(pp.lookup("ULES00001", self.root))
        self.assertFalse(self.profile("[RequireDefaultCPUClock]\nALL=true\nULES00001=false\nULES00001=true\n[Unexpected]\nULES00001=true"))
        self.profile("[ForceUMDDelay]\nULES00001=true")
        for code in ("ULES", "ULUS00001", "ULES000010", "ULES00001.sfo", "ULES0000１", "", None):
            self.assertFalse(pp.lookup(code, self.ini))
        vr = self.ini.rename(self.root / "compatvr.ini")
        self.assertFalse(pp.lookup("ULES00001", vr))

    def test_limit_and_malformed(self):
        self.ini.write_bytes(b"[ForceUMDDelay]\nULES00001=true\n"+b" "*pp._MAX_INI)
        self.assertFalse(pp.lookup("ULES00001", self.ini))
        self.ini.write_bytes(b"\xff")
        self.assertFalse(pp.lookup("ULES00001", self.ini))
        self.ini.write_bytes(b"bad")
        self.assertFalse(pp.lookup("ULES00001", self.ini.rename(self.root/"bad.apk")))

    def test_no_injection_or_transcription(self):
        rows = self.profile("[ForceEnableGPUReadback]\nULES00001=true # <b>bogus</b>\n[RequireBlockTransfer]\nULES00001=true\n[ForceMax60FPS]\nULES00001=true <b>bogus</b>\n[SpriteBorderFix]\nULES00001=0.25")
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(x["action"] == "conserver" for x in rows))
        self.assertIn("SpriteBorderFix", str(rows))
        self.assertNotIn("bogus", str(rows))

    def test_file_changed(self):
        self.assertEqual(self.profile("[ForceMax60FPS]\nULES00001=1")[0]["setting"], "Cadence")
        self.assertIn("horloge", self.profile("[RequireDefaultCPUClock]\nULES00001=true")[0]["setting"])

    def test_verified_line(self):
        with patch.object(pp, "_profiles", return_value=("v2.0.2", {"ULES00001":{"LimitFrameRateTo30InAdhoc":77}})):
            row,=pp.lookup("ULES00001","mock")
        self.assertIn("ad hoc", row["value"])
        self.assertTrue(row["source"].endswith("v2.0.2/assets/compat.ini#L77"))
        self.assertIn("officiel", row["confidence"])


if __name__ == "__main__":
    unittest.main()
