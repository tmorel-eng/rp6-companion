"""Network-free packaging tests. Only synthetic bytes stand in for Python."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import atelier
import retroid_audit as audit
import windows_offline as win


class OfflineTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.base = self.root / "source & copie"
        self.base.mkdir()
        for name in win.FILES:
            path = self.base / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes((audit.BASE / name).read_bytes() if name == "Start_Windows.bat"
                             else b"project fixture")
        self.archive = self.root / win.RUNTIME
        self.archive.write_bytes(b"synthetic .tar.gz for local fixture tests only")
        self.pin = hashlib.sha256(self.archive.read_bytes()).hexdigest()

    def test_double_click_export(self):
        helper = (audit.BASE / "Create_Portable.bat").read_text("ascii")
        self.assertIn('pushd "%~dp0"', helper)
        self.assertIn(r'call ".\Start_Windows.bat" --portable', helper)
        self.assertIn('exit /b %result%', helper)
        self.assertNotIn('--self-test', helper)

    def test_pins_and_dependencies(self):
        bat = (audit.BASE / "Start_Windows.bat").read_text("ascii")
        self.assertIn(f"$pin='{win.SHA256}'", bat)
        self.assertIn(f"$filename='{win.RUNTIME}'", bat)
        self.assertIn('set "RP6_OFFLINE=0"', bat)
        self.assertIn("$download=$env:RP6_OFFLINE -ne '1'", bat)
        self.assertIn("$env:RP6_MODE -ne 'test'", bat)
        self.assertNotIn("-executionpolicy", bat.lower())
        # cmd.exe limits one logical command, including all continued lines.
        logical = bat.replace("^\n", "")
        self.assertLess(max(map(len, logical.splitlines())), 7900)
        self.assertEqual(len(set(win.FILES)), len(win.FILES))
        self.assertIn("rp6_check.py", win.FILES)

    def test_export_preserves_original_and_excludes_private_data(self):
        (self.base / "tools" / "adb.exe").write_bytes(b"local utility")
        (self.base / "private.py").write_text("private", encoding="utf-8")
        (self.base / "diagnostic.json").write_text("private", encoding="utf-8")
        with patch.object(win, "SHA256", self.pin):
            output = win.export(self.base, self.archive)
            original = output.read_bytes()
            with self.assertRaises(FileExistsError):
                win.export(self.base, self.archive)
            self.assertEqual(original, output.read_bytes())
        with zipfile.ZipFile(output) as package:
            runtime = win.ROOT + "runtime/" + win.RUNTIME
            self.assertEqual(set(package.namelist()),
                             {win.ROOT + name for name in win.FILES} | {runtime, win.ROOT + "OFFLINE.txt"})
            self.assertEqual(package.read(runtime), self.archive.read_bytes())
            launcher = package.read(win.ROOT + "Start_Windows.bat")
            self.assertIn(b'set "RP6_OFFLINE=1"\r\n', launcher)
            self.assertNotIn(b'RP6_OFFLINE=0', launcher)

    def test_bad_digest_or_incomplete_sources_cannot_publish(self):
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            win.export(self.base, self.archive)
        (self.base / "interface.py").unlink()
        with patch.object(win, "SHA256", self.pin), self.assertRaises(ValueError):
            win.export(self.base, self.archive)
        self.assertFalse(list(self.base.glob("*.zip")))
        self.assertFalse(list(self.base.glob(".rp6-*")))

    def test_verify_actual_demo_reports(self):
        out = self.root / "smoke"
        for lang in ("fr", "en"):
            atelier.build(audit, atelier.example(), out / lang, demo=True, lang=lang, say=lambda _: None)
        (out / "succes.txt").write_text(audit.VERSION, encoding="utf-8")
        win.verify_reports(out)
        next((out / "en").glob("*.csv")).write_bytes(b"")
        with self.assertRaises(ValueError):
            win.verify_reports(out)


if __name__ == "__main__":
    unittest.main()
