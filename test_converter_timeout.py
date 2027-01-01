"""Bound the actual child process, including the no-receipt CHD recheck."""
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import identification
import retroid_audit as r
import sync_sd as sd
from test_conversion_proof import RecordingDevice
from test_v2 import wud


ENV = "RP6_CONVERTER_TIMEOUT_SECONDS"


class ConverterTimeoutTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "ROMs"
        self.out = self.root.parent / "output"
        self.cue = self.root / "PS1" / "Test.cue"
        self.cue.parent.mkdir(parents=True)
        self.cue.write_bytes(b'FILE "Test.bin" BINARY\n TRACK 01 AUDIO\n INDEX 01 00:00:00\n')
        self.track = self.cue.with_suffix(".bin")
        self.track.write_bytes(random.Random(53).randbytes(2352 * 8) * 64)
        self.original = r.sha([self.cue, self.track])
        self.entry, = (e for e in r.scan(self.root)[0] if e.method)
        self.dest = self.out / "convertis" / self.entry.target

    def assertNoTransfer(self, path):
        card = self.root.parent / "card"
        card.mkdir(exist_ok=True)
        with self.assertRaises(sd.SyncError):
            sd.plan(path.parent, card)
        self.assertEqual(list(card.iterdir()), [])
        device = RecordingDevice()
        with self.assertRaises(ValueError):
            device.transfer(path, lambda: False, lambda _: None)
        self.assertEqual(device.pushes, [])

    def test_deadline_policy(self):
        cmd = ["tool", "verify", "-i", self.track]
        with patch.dict(os.environ):
            os.environ.pop(ENV, None)
            self.assertAlmostEqual(r._converter_timeout(cmd), 120 + self.track.stat().st_size / 1024**2)
            self.assertGreater(r._converter_timeout(["tool", "extractcd", *cmd[2:]]),
                               r._converter_timeout(cmd))
            for invalid in ("0", "-1", "nan", "inf", "none", ""):
                os.environ[ENV] = invalid
                with self.assertRaisesRegex(ValueError, ENV):
                    r._converter_timeout(cmd)

    def test_operator_cancellation_is_distinct(self):
        requests = iter((False, True))
        with (self.root / "cancel.log").open("w") as log, patch.dict(os.environ, {ENV: "5"}):
            with self.assertRaises(InterruptedError):
                r.run([sys.executable, "-c", "import time; time.sleep(30)"], log, lambda: next(requests))

    def test_stalled_verification_reaps_child_and_continues(self):
        tool = self.root.parent / "stub.py"
        tool.write_text(
            "import sys, time, pathlib\n"
            "if sys.argv[1] == 'help': print('chdman - MAME tool manager 0.285')\n"
            "elif sys.argv[1] == 'createcd': pathlib.Path(sys.argv[sys.argv.index('-o')+1]).write_bytes(b'test')\n"
            "elif sys.argv[1] == 'verify': time.sleep(45)\n"
            "else: sys.exit(2)\n", encoding="utf-8")
        # Use the same portable stub on Windows and POSIX, retaining real
        # subprocesses, version probe, timeout, cancellation and cleanup.
        popen = subprocess.Popen
        started = {}

        def launch(args, *a, **kw):
            if str(args[0]) != str(tool):
                return popen(args, *a, **kw)
            child = popen([sys.executable, "-I", *args], *a, **kw)
            started[args[1]] = child
            return child

        (self.root / "Next.wud").write_bytes(wud())
        second, = (e for e in r.scan(self.root, wiiu=True)[0] if e.method == "wux")
        # The deliberately stalled step is verify. On a busy Windows host the
        # Python interpreter for createcd alone can take over two seconds to
        # start. Give that setup step its normal production budget so this test
        # actually reaches the hung child, retaining the real two-second check.
        original_timeout = r._converter_timeout

        def timeout_for_step(cmd):
            if cmd[1] == "verify":
                with patch.dict(os.environ, {ENV: "2"}):
                    return original_timeout(cmd)
            return original_timeout(cmd)

        with patch.object(r, "_converter_timeout", timeout_for_step), patch.object(subprocess, "Popen", launch):
            start = time.monotonic()
            failed, ok = r.execute(self.root, self.out, [self.entry, second], {"chdman": str(tool)}, say=lambda _: None)
        elapsed = time.monotonic() - start
        print(f"Stalled stub + next job {elapsed:.3f}s", failed, ok)
        print(next(self.out.glob("conversion-*.log")).read_text(encoding="utf-8", errors="replace"))
        self.assertLess(elapsed, 25)
        self.assertEqual(failed[2], "interrompu", failed)
        self.assertEqual(list(started), ["help", "createcd", "verify"])
        self.assertIsNotNone(started["verify"].returncode)
        self.assertIn("Vérification interrompue", failed[4])
        self.assertEqual(ok[2], "converti", ok)
        self.assertFalse(self.dest.exists())
        self.assertFalse(identification.receipt(self.out, self.dest))
        self.assertEqual(r.transfer_digest(self.out / "convertis" / second.target), r.sha([self.out / "convertis" / second.target]))
        self.assertEqual(self.original, r.sha([self.cue, self.track]))
        self.assertFalse(list(self.out.rglob(".rp6-work-*")))

    @unittest.skipUnless(os.environ.get("CHDMAN_TEST"), "Real chdman path not provided")
    def test_real_cd_flac(self):
        tool = os.environ["CHDMAN_TEST"]
        self.dest.parent.mkdir(parents=True)
        # Force CD FLAC on synthetic audio. The first hunk is noise and the
        # remaining hunks repeat it. No proprietary media is required.
        subprocess.run([tool, "createcd", "-c", "cdfl", "-i", self.cue, "-o", self.dest],
                       check=True, timeout=30)
        data = bytearray(self.dest.read_bytes())
        # MAME v5 map +4 holds the first payload offset, before the CD subcode.
        # https://github.com/mamedev/mame/blob/mame0285/src/lib/util/chd.h#L151-L179
        self.assertEqual(data[12:20], b"\x00\x00\x00\x05cdfl")
        index = int.from_bytes(data[40:48], "big")
        start = int.from_bytes(data[index+4:index+10], "big")
        self.assertTrue(124 <= start < start + 1024 < index)
        self.assertIn(data[start:start+2], (b"\xff\xf8", b"\xff\xf9"))

        def check(out):
            start_time = time.monotonic()
            with patch.dict(os.environ, {ENV: "5"}):
                result, = r.execute(self.root, out, [self.entry], {"chdman": tool})
            duration = time.monotonic() - start_time
            log, = out.glob("conversion-*.log")
            trace = log.read_text(encoding="utf-8", errors="replace")
            print(f"CHD recheck {duration:.3f}s", result, trace)
            self.assertIn(" verify ", trace)
            self.assertIn("elapsed=", trace)
            self.assertLess(duration, 35)
            self.assertFalse(list(out.rglob(".rp6-work-*")))
            return result

        self.assertEqual(check(self.out)[2], "existe")
        self.assertEqual(self.dest.read_bytes(), data)
        self.assertEqual(r.transfer_digest(self.dest), r.sha([self.dest]))
        broken_out = self.root.parent / "no-receipt"
        broken = broken_out / "convertis" / self.entry.target
        broken.parent.mkdir(parents=True)
        data[start + 1024] ^= 1
        broken.write_bytes(data)
        result = check(broken_out)
        self.assertIn(result[2], ("interrompu", "erreur"), result)
        self.assertEqual(broken.read_bytes(), data)
        self.assertEqual(self.original, r.sha([self.cue, self.track]))
        self.assertFalse(identification.receipt(broken_out, broken))
        self.assertNoTransfer(broken)

        # With a recorded digest the very same change must be rejected before
        # even starting the version probe. Keep the original mtime and size.
        stamp = self.dest.stat()
        self.dest.write_bytes(data)
        os.utime(self.dest, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        with patch.object(subprocess, "Popen", side_effect=AssertionError) as launch:
            row, = r.execute(self.root, self.out, [self.entry], {"chdman": tool})
        launch.assert_not_called()
        self.assertEqual(row[2], "erreur")
        self.assertIn("SHA-256", row[4])
        self.assertFalse(identification.receipt(self.out, self.dest))
        self.assertNoTransfer(self.dest)
