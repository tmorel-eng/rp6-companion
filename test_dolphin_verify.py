"""Offline checks for DolphinTool's report and process handling."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import dolphin_verify as dv

CLEAR = (b"CRC32: 933260dd\r\nMD5 not computed\r\n"
         b"SHA1: d1536ad22dc640372cfe0413fe6e3ec1595a4db8\r\nProblems Found: No\r\n")


def synthetic_disc(path, *, full=False, nkit=False, filesystem=True):
    """Write an artificial GameCube image with no game content for converter tests."""
    data = bytearray(0x6000)
    data[:6] = b"GHGE01"
    data[28:32] = bytes.fromhex("c2339f3d")
    data[32:36] = b"Test"
    if filesystem:
        struct.pack_into(">IIII", data, 0x420, 0x3000, 0x4000, 32, 32)
        struct.pack_into(">III", data, 0x4000, 0x01000000, 0, 2)
        struct.pack_into(">III", data, 0x400c, 0, 0x5000, 8)
        data[0x4018:0x401d] = b"test\0"
        data[0x45b] = 1
    if nkit:
        data[0x200:0x204] = b"NKIT"
    with Path(path).open("wb") as stream:
        stream.write(data)
        if full:
            stream.truncate(1459978240)
    return data


class DolphinVerifyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.image = self.root / "Test & édition (USA).iso"
        self.image.write_bytes(bytes(16384))

    def test_strict_report(self):
        self.assertEqual(dv._parse(0, CLEAR)["status"], "ok")
        self.assertEqual(dv._parse(0, CLEAR)["crc32"], "933260dd")
        self.assertEqual(dv._parse(1, CLEAR)["status"], "error")
        self.assertEqual(dv._parse(0, CLEAR, nkit=True)["status"], "review")
        for data in (b"", b"Problems Found: No", CLEAR + b"Warning", CLEAR * 2,
                     CLEAR.replace(b"No", b"Yes"), CLEAR.replace(b"SHA1:", b"SHA1x:"),
                     CLEAR.replace(b"Problems Found: No", b"Problemes: Non")):
            with self.subTest(data=data):
                self.assertEqual(dv._parse(0, data)["status"], "review")

    def test_warnings_at_exit_zero(self):
        report = CLEAR.replace(b"No", b"Yes")
        for level, expected in (("High", "error"), ("Medium", "review"), ("Low", "review")):
            data = report + f"Severity: {level}\nSummary: Test".encode()
            self.assertEqual(dv._parse(0, data)["status"], expected)
        self.assertTrue(dv._parse(0, report + b"Summary: NKit")["nkit"])

    def run_stub(self, program, **kwargs):
        # A real child process, without depending on executable script
        # associations on Windows or on a globally installed Dolphin.
        launch = subprocess.Popen

        def start(args, **kw):
            self.args = args
            self.assertEqual(args[1:5], ["verify", "-i", str(self.image), "-u"])
            self.assertEqual(Path(args[5]).parent, Path(kw["cwd"]))
            self.assertFalse(kw.get("shell"))
            self.proc = launch([sys.executable, "-I", "-c", program, *args[1:]], **kw)
            return self.proc

        with patch.object(subprocess, "Popen", start):
            return dv.verify(Path(sys.executable), self.image, **kwargs)

    def test_private_profile_no_shell_or_hash_only_flag(self):
        program = f"import sys; sys.stdout.buffer.write({CLEAR!r})"
        self.assertEqual(self.run_stub(program)["status"], "ok")
        self.assertFalse(Path(self.args[5]).parent.exists())
        self.image.write_bytes(bytes(512) + b"NKIT" + bytes(512))
        result = self.run_stub(program)
        self.assertTrue(result["nkit"])
        self.assertEqual(result["status"], "review")
        result = self.run_stub(program + "; print('warning', file=sys.stderr)")
        self.assertEqual(result["status"], "review")

    def test_mutation_disqualifies_success(self):
        result = self.run_stub("import sys, pathlib; pathlib.Path(sys.argv[3]).write_bytes(b'changed'); "
                               f"sys.stdout.buffer.write({CLEAR!r})")
        self.assertEqual(result["status"], "review")
        self.assertFalse(result["sha1"])

    def test_timeout_cancel_and_log_limits(self):
        sleeper = "import time; time.sleep(60)"
        result = self.run_stub(sleeper, timeout=0.05)
        self.assertEqual(result["status"], "review")
        self.assertIn("timeout", result["detail"])
        self.assertIsNotNone(self.proc.returncode)
        self.assertFalse(Path(self.args[5]).parent.exists())
        with self.assertRaises(InterruptedError):
            self.run_stub(sleeper, stop=iter([False, True]).__next__)
        self.assertIsNotNone(self.proc.returncode)
        self.assertFalse(Path(self.args[5]).parent.exists())
        result = self.run_stub("import sys; sys.stdout.buffer.write(b'x' * 1000000)", timeout=10)
        self.assertEqual(result["status"], "review")
        self.assertIn("64 KiB", result["detail"])
        self.assertIsNotNone(self.proc.returncode)
        self.assertFalse(Path(self.args[5]).parent.exists())

    def test_missing_and_empty_files(self):
        self.assertEqual(dv.verify(self.root / "absent", self.image)["status"], "error")
        self.image.write_bytes(b"")
        self.assertEqual(dv.verify(Path(sys.executable), self.image)["status"], "error")

    @unittest.skipUnless(os.environ.get("DOLPHIN_TEST"), "Real DolphinTool path not provided")
    def test_real_reports(self):
        tool = Path(os.environ["DOLPHIN_TEST"])
        # Tiny image with GameCube magic and no FST. Successful execution
        # does not mean the filesystem can be read.
        synthetic_disc(self.image, filesystem=False)
        result = dv.verify(tool, self.image)
        self.assertEqual(result["status"], "error", result)
        self.assertEqual(result["severity"], "High", result)
        # One file in the FST, correct region, NKit marker, short image.
        data = synthetic_disc(self.image, nkit=True)
        result = dv.verify(tool, self.image)
        self.assertTrue(result["nkit"])
        self.assertIn("NKit", result["detail"])
        self.assertEqual(result["status"], "review", result)
        self.assertEqual(self.image.read_bytes(), data)
        # Reproduce an old NKit conversion under a neutral filename. Its
        # logical marker is only visible after reading the RVZ container.
        dest = self.image.with_suffix(".rvz")
        subprocess.run(
            [str(tool), "convert", "-i", str(self.image), "-o", str(dest),
             "-f", "rvz", "-c", "zstd", "-l", "3", "-b", "131072", "-u", str(self.root / "User")],
            env=dict(os.environ, HOME=str(self.root), XDG_DATA_HOME=str(self.root)),
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=True, timeout=30)
        compressed = dv.verify(tool, dest)
        self.assertEqual(compressed["status"], "review", compressed)
        self.assertTrue(compressed["nkit"])
        self.assertEqual(compressed["sha1"], result["sha1"])
        # Optional sparse full-size synthetic image, without executable
        # game content. A clean report does not imply the game would run.
        if os.environ.get("DOLPHIN_FULL_TEST") == "1":
            synthetic_disc(self.image, full=True)
            result = dv.verify(tool, self.image)
            self.assertEqual(result["status"], "ok", result)
            self.assertEqual(result["sha1"], "d1536ad22dc640372cfe0413fe6e3ec1595a4db8")
