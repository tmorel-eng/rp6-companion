"""Simulate the external build tools and exercise the real packaging and report checks."""
from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch, Mock
import zipfile

import atelier
import construire_windows as win
import retroid_audit as r


class WindowsBuild(unittest.TestCase):
    def setUp(self):
        # Never print a test double's checksum as the actual package digest.
        hush = redirect_stdout(io.StringIO())
        hush.__enter__()
        self.addCleanup(hush.__exit__, None, None, None)
        temp = tempfile.TemporaryDirectory(prefix="RP6 test & vérification ")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.work = self.base / "temporary"
        self.work.mkdir()
        self.exe = self.work / "python" / "python.exe"
        self.exe.parent.mkdir()
        self.exe.touch()

    def test_build_uses_private_python_and_locked_wheels_only(self):
        run = Mock()
        with patch.dict(os.environ, {"PIP_EXTRA_INDEX_URL": "unused", "PYTHONPATH": "unused"}):
            win._install_tools(self.work, self.base, self.exe, run)
        install, tests = run.call_args_list
        args = install.args[0]
        self.assertEqual(args[0], str(self.exe))
        for flag in ("--isolated", "--only-binary=:all:", "--require-hashes", "--no-user"):
            self.assertIn(flag, args)
        self.assertEqual(args[-1], str(self.base / "windows-build.txt"))
        self.assertNotIn("PIP_EXTRA_INDEX_URL", install.kwargs["env"])
        self.assertNotIn("PYTHONPATH", install.kwargs["env"])
        self.assertTrue(install.kwargs["check"])
        self.assertIn("discover", tests.args[0])
        self.assertTrue(tests.kwargs["check"])

    def test_never_install_into_another_interpreter(self):
        run = Mock()
        other = self.base / "python.exe"
        other.touch()
        with self.assertRaises(RuntimeError):
            win._install_tools(self.work, self.base, other, run)
        run.assert_not_called()

    def test_failure_stops_before_tests(self):
        run = Mock(side_effect=subprocess.CalledProcessError(1, ["pip"]))
        with self.assertRaises(subprocess.CalledProcessError):
            win._install_tools(self.work, self.base, self.exe, run)
        self.assertEqual(run.call_count, 1)

    def test_yaml_colon_in_pip_option_is_protected(self):
        workflow = (win.BASE / ".github/workflows/windows.yml").read_text("utf-8").splitlines()
        index, = [i for i,line in enumerate(workflow) if "--only-binary=:all:" in line]
        self.assertEqual(workflow[index-1].strip(), "run: |")
        self.assertIn("--require-hashes", workflow[index])
        self.assertIn("windows-build.txt", workflow[index])

    def test_pins_and_entry_points(self):
        lock = (win.BASE / "windows-build.txt").read_text("ascii").splitlines()
        names = set()
        for row in lock:
            if row.startswith("#"):
                continue
            self.assertRegex(row, r"^[a-z0-9-]+==[0-9.]+ --hash=sha256:[0-9a-f]{64}$")
            names.add(row.split("==")[0])
        self.assertEqual(names, {"altgraph", "packaging", "pefile", "pyinstaller",
                                 "pyinstaller-hooks-contrib", "pywin32-ctypes", "setuptools"})
        batch = (win.BASE / "Construire_Windows.bat").read_text("ascii")
        self.assertIn(r'call ".\Start_Windows.bat" --build', batch)
        self.assertNotIn("py -3", batch)
        start = (win.BASE / "Start_Windows.bat").read_text("ascii")
        self.assertIn("construire_windows.local_build", start)
        self.assertIn("Download and build locally?", start)
        self.assertIn('if "%RP6_MODE%"=="build" if "%RP6_OFFLINE%"=="1"', start)

    def _fixture(self, valid=True, race=False):
        for name in ("README.md", "GUIDE.md", "WINDOWS.md", "LISEZ-MOI.md", "CONTRIBUTING.md",
                     "tools/UTILITAIRES.txt", "SOURCES.md", "SOURCES-USB.md", "SOURCES-TITRES.md",
                     "SOURCES-FIRMWARE.md", "SOURCES-LINEAGE.md", "SOURCES-RESTORE.md", "SOURCES-OPTIMIZER.md",
                "SOURCES-AZAHAR.md", "SOURCES-PROFILES.md", "SOURCES-SWITCH-WIIU.md",
                "SOURCES-SETUP.md", "SOURCES-DOLPHIN.md", "SOURCES-PPSSPP.md", "SOURCES-LANCEURS.md", "SOURCES-private.md", "test.rom"):
            path = self.base / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b"fixture")

        def run(args, cwd, env, check, timeout):
            self.assertTrue(check and timeout)
            if "PyInstaller" in args:
                app = Path(args[args.index("--distpath")+1]) / win.APP
                app.mkdir(parents=True)
                (app / (win.APP + ".exe")).write_bytes(b"test double")
                return
            self.assertNotIn("TK_LIBRARY", env)
            self.assertNotIn("TCL_LIBRARY", env)
            self.assertNotIn("dist", Path(args[0]).relative_to(self.work).parts)
            self.assertEqual(Path(args[0]).read_bytes(), b"test double")
            self.assertEqual(Path(args[0]).parent.parent, cwd)
            self.assertEqual(args[1], "--autotest")
            self.assertFalse((self.base / win.ZIP).exists())
            result = Path(args[2])
            result.mkdir()
            for lang in ("fr", "en") if valid else ("en",):
                atelier.build(r, atelier.example(), result / lang,
                              demo=True, lang=lang, say=lambda _: None)
            (result / "succes.txt").write_text(r.VERSION, encoding="utf-8")
            if race:
                (self.base / win.ZIP).write_bytes(b"keep")
        return run

    def test_extract_and_check_before_delivery(self):
        with patch.dict(os.environ, {"TK_LIBRARY": "source Tk", "TCL_LIBRARY": "source Tcl"}):
            win._package(self.base, self.work, True, self._fixture())
        with zipfile.ZipFile(self.base / win.ZIP) as z:
            self.assertNotIn(win.APP + "/SOURCES-private.md", z.namelist())
            self.assertNotIn(win.APP + "/test.rom", z.namelist())
            self.assertEqual(z.read(win.APP + "/" + win.APP + ".exe"),
                             (self.base / win.APP / (win.APP + ".exe")).read_bytes())

    def test_missing_language_prevents_publication(self):
        with self.assertRaises(ValueError):
            win._package(self.base, self.work, True, self._fixture(valid=False))
        self.assertFalse((self.base / win.ZIP).exists())
        self.assertFalse((self.base / win.APP).exists())

    def test_locked_smoke_folder_does_not_prevent_local_build(self):
        rename = Path.rename
        def lock_folders(path, target):
            if path.is_dir():
                raise PermissionError("WinError 5")
            return rename(path, target)
        with patch.object(Path, "rename", lock_folders):
            win._package(self.base, self.work, True, self._fixture())
        self.assertEqual((self.base / win.APP / (win.APP + ".exe")).read_bytes(), b"test double")
        self.assertTrue((self.base / win.APP / "GUIDE.md").is_file())

    def test_unpack_failure_preserves_zip_without_launching_an_incomplete_copy(self):
        with patch.object(zipfile.ZipFile, "extract", side_effect=PermissionError("locked")):
            with self.assertRaisesRegex(RuntimeError, "Verified ZIP saved"):
                win._package(self.base, self.work, True, self._fixture())
        self.assertFalse((self.base / win.APP / (win.APP + ".exe")).exists())
        with zipfile.ZipFile(self.base / win.ZIP) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(z.read(f"{win.APP}/{win.APP}.exe"), b"test double")

    def test_folder_created_during_publication_is_never_merged(self):
        rename = Path.rename
        def racing_publisher(path, target):
            result = rename(path, target)
            (self.base / win.APP).mkdir()
            (self.base / win.APP / "GUIDE.md").write_bytes(b"keep")
            return result
        with patch.object(Path, "rename", racing_publisher):
            with self.assertRaisesRegex(RuntimeError, "Verified ZIP saved"):
                win._package(self.base, self.work, True, self._fixture())
        self.assertEqual((self.base / win.APP / "GUIDE.md").read_bytes(), b"keep")
        self.assertTrue((self.base / win.ZIP).is_file())

    def test_never_overwrite_another_build(self):
        with self.assertRaises(FileExistsError):
            win._package(self.base, self.work, True, self._fixture(race=True))
        self.assertEqual((self.base / win.ZIP).read_bytes(), b"keep")
        (self.base / win.ZIP).unlink()
        (self.base / win.APP).mkdir()
        with self.assertRaises(FileExistsError):
            win._check_destination(self.base, True)
        win._check_destination(self.base, False)
