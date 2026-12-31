"""Simulate the ADB boundary only. Exercise the CLI, inventory, launcher,
Device.observe, game-specific advice, and report writers together.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import csv
from datetime import datetime, timedelta
import io
import json
from pathlib import Path
import shlex
import struct
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from diagnostic_usb import Device
import retroid_audit

ROOT = "/storage/BABA-1234/Jeux d'été"
PSP = "org.ppsspp.ppsspp"
PS3 = "aenu.aps3e"
SERIAL = "SIMULATED-DEVICE-1234"
GAME = ROOT + "/psp/L'été (EU).cso"
SHORTCUT = ROOT + "/ps3/FIFA 19.ps3"
PSP_INTENT = (
    "shell", "am", "start", "-W", "-n", PSP + "/org.ppsspp.ppsspp.PpssppActivity",
    "-a", "android.intent.action.VIEW", "-d",
    "content://com.android.externalstorage.documents/tree/BABA-1234%3AJeux%20d%27%C3%A9t%C3%A9/"
    "document/BABA-1234%3AJeux%20d%27%C3%A9t%C3%A9%2Fpsp%2FL%27%C3%A9t%C3%A9%20%28EU%29.cso",
    "-t", "application/octet-stream",
)
PS3_INTENT = (
    "shell", "am", "start", "-W", "-n", "aenu.aps3e/.EmulatorActivity",
    "-a", "aenu.intent.action.APS3E", "--es", "game_dir",
    "/storage/emulated/0/Android/data/aenu.aps3e/files/aps3e/config/dev_hdd0/game/NPEB02461",
)


class USBCliWorkflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "reports"
        self.adb = Path(tmp.name) / "adb.exe"
        self.adb.touch()
        self.calls = []
        self.now = 0.0
        self.ps3 = False
        self.firmware = 'RP6.1'
        self.reject = False
        self.busy = False
        self.memory_latency = 0.0
        self.sent = False

    def sleep(self, seconds):
        self.now = round(self.now + seconds, 3)
        self.assertLess(self.now, 180, "Unexpected test loop")

    def clock(self):
        return datetime(2026, 12, 30, 12) + timedelta(seconds=self.now)

    def simulate(self, device, *args, **options):
        self.calls.append(args)
        pkg = PS3 if self.ps3 else PSP
        path = SHORTCUT if self.ps3 else GAME
        if args == ("get-serialno",):
            self.assertEqual(device._selector, ("-d",))
            return SERIAL
        self.assertEqual(device._selector, ("-s", SERIAL))
        if args == ("get-state",):
            return "device"
        if args == ("shell", "find", shlex.quote(ROOT), "-type", "f", "-print0"):
            self.assertEqual(shlex.split(" ".join(args[1:])), ["find", ROOT, "-type", "f", "-print0"])
            return path + "\0"
        if args == ("shell", "stat", "-c", "%s:%Y", shlex.quote(path)):
            self.assertEqual(shlex.split(" ".join(args[1:])), ["stat", "-c", "%s:%Y", path])
            return "9:123" if self.ps3 else "1024:456"
        if self.ps3 and args == ("exec-out", "head", "-c", "64", path):
            self.assertTrue(options.get("raw"))
            return b"NPEB02461"
        if args == ("shell", "pm", "list", "packages"):
            return "package:" + pkg + "\npackage:com.android.launcher"
        if args == ("shell", "pm", "path", pkg):
            return "package:/data/app/base.apk"
        if args == ("shell", "dumpsys", "package", pkg):
            return f"Package [{pkg}]\n  versionName=1.2.3\n  versionCode=456"
        if args == ("shell", "getprop", "ro.product.model"):
            return "Retroid Pocket 6"
        if args[:2]==("shell","getprop"):
            return {"ro.product.brand":"Retroid","ro.build.display.id":self.firmware,
                    "ro.build.version.release":"14","ro.build.version.security_patch":"2026-01-05"}.get(args[2],"")
        if args[:3] in (("shell","dumpsys","SurfaceFlinger"),("shell","dumpsys","gfxinfo")):
            return ""
        if args == ("shell", "date", "+%Y-%m-%dT%H:%M:%S.%3N"):
            return self.clock().isoformat(timespec="milliseconds")
        if args == ("shell", "dumpsys", "activity", "activities"):
            owner = "com.android.launcher/.Home"
            if self.busy or self.sent:
                owner = pkg + ("/.EmulatorActivity" if self.ps3 else "/.PpssppActivity")
            return "topResumedActivity=ActivityRecord{ab123 u0 " + owner + " t123}"
        if args == ("shell", "dumpsys", "activity", "exit-info", pkg):
            output = "ACTIVITY MANAGER PROCESS EXIT INFO"
            if self.sent and self.ps3:
                output += ("\nApplicationExitInfo #0: timestamp=2026-12-30 12:00:08.000 "
                           "pid=122 process=aenu.aps3e:emu reason=3")
            return output
        if args[:3] == ("shell", "am", "start"):
            self.assertEqual(args, PS3_INTENT if self.ps3 else PSP_INTENT)
            self.assertFalse(self.sent, "There must be only one request per test")
            self.sent = True
            if self.reject:
                return "Warning: Activity not started, existing task brought to front\nStatus: ok"
            return "Status: ok\nLaunchState: COLD\nActivity: " + args[5] + "\nComplete"
        self.assertTrue(self.sent and not self.reject, "No sampling before a confirmed launch request")
        if args == ("shell","dumpsys","display"):
            from test_device_rp6 import DISPLAY
            return DISPLAY
        if args == ("shell","settings","get","global","low_power"): return "1"
        if args == ("shell", "dumpsys", "thermalservice"):
            return "IsStatusOverride: false\nThermal Status: 0\nHAL Ready: true"
        if args == ("shell", "dumpsys", "battery"):
            return ("Current Battery Service state:\n present: true\n USB powered: true\n"
                    " temperature: 358\n status: 4\n level: 72\n scale: 100")
        if args == ("shell", "dumpsys", "window", "displays"):
            return "mCurrentFocus=Window{ab123 u0 " + pkg + "/.PpssppActivity}"
        if args == ("exec-out", "screencap"):
            self.assertTrue(options.get("raw"))
            return struct.pack("<III", 128, 128, 1) + b"USB_PRIVATE_FRAME".ljust(128 * 128 * 4, b"\0")
        if args == ("shell", "pidof", pkg):
            return "121"
        if self.ps3 and args == ("shell", "pidof", pkg + ":emu"):
            return "122"
        if args == ("shell", "cat", "/proc/meminfo"):
            return "MemTotal: 7340032 kB\nMemAvailable: 524288 kB"
        target = pkg + ":emu" if self.ps3 else pkg
        if args == ("shell", "dumpsys", "meminfo", target):
            self.sleep(self.memory_latency)
            return "TOTAL PSS: 2097152"
        self.fail(f"Unexpected ADB call {args!r}")

    def execute(self, *extra):
        def call(device, *args, **kwargs):
            return self.simulate(device, *args, **kwargs)

        argv = ["retroid_audit.py", "usb", "--folder", ROOT, "--out", str(self.out),
                "--adb", str(self.adb), "--seconds", "15", *extra]
        stdout = io.StringIO()
        with (patch.object(sys, "argv", argv), redirect_stdout(stdout),
              patch.object(Device, "call", call), patch.object(time, "sleep", self.sleep),
              patch.object(time, "monotonic", lambda: self.now)):
            try:
                retroid_audit.main()
                code = 0
            except SystemExit as exc:
                code = exc.code
        self.assertNotIn(SERIAL, stdout.getvalue())
        for file in self.out.rglob("*"):
            if file.is_file():
                data = file.read_bytes()
                self.assertNotIn(SERIAL.encode(), data)
                self.assertNotIn(b"USB_PRIVATE_FRAME", data)
        return code

    def report(self, pattern):
        paths = list(self.out.glob(pattern))
        self.assertEqual(len(paths), 1, pattern)
        return paths[0].read_text("utf-8-sig")

    def read_reports(self):
        diag = json.loads(self.report("diagnostic-*.json"))
        game, = json.loads(self.report("conseils-*.json"))["games"]
        row, = csv.DictReader(io.StringIO(self.report("serie-*.csv")), delimiter=";")
        self.assertEqual(game["game_key"], diag["game_key"])
        self.assertEqual(game["origin"], "USB")
        self.assertEqual(row["Observation"], diag["etat_observation"])
        self.assertEqual(row["Package"], diag["paquet"])
        self.assertFalse(diag["jeu_valide"])
        self.assertIn("USB", self.report("conseils-*.html"))
        self.assertIn("1.2.3", game["history"][0])
        return diag, game, row

    def test_preview_reads_inventory_without_start_or_sampling(self):
        self.assertEqual(self.execute(), 0)
        self.assertFalse(self.sent)
        self.assertFalse(list(self.out.glob("diagnostic-*")))
        self.assertFalse(list(self.out.glob("serie-*")))
        game, = json.loads(self.report("conseils-*.json"))["games"]
        self.assertEqual(game["path"], GAME)
        self.assertEqual(game["history"], [])

    def test_verified_request_never_marks_a_game_as_playable(self):
        self.assertEqual(self.execute("--run"), 0)
        diag, game, row = self.read_reports()
        self.assertIn("Verify the game manually", row["Review"])
        self.assertIn(PSP_INTENT, self.calls)
        self.assertTrue(diag["lancement_accepte"])
        self.assertTrue(diag["historique_accessible"])
        self.assertEqual(diag["etat_observation"], "observe")
        self.assertGreaterEqual(diag["duree_observee_s"], 15)
        self.assertEqual(row["File"], GAME)
        self.assertEqual(float(row["Foreground PSS peak (MiB)"]), 2048)
        self.assertEqual(float(row["RAM min (MiB)"]), 512)
        self.assertEqual(diag["thermique_max"], 0)
        self.assertEqual(row["Android thermal peak (0-6)"], "0")
        self.assertEqual(row["CPU thermal peak (0-6)"], "")
        self.assertEqual(row["Battery peak (°C)"], "35.8")
        self.assertEqual(row["External power observed"], "True")
        self.assertEqual(row["Initial panel Hz"],"119.88")
        self.assertEqual(row["Battery saver"],"True")
        self.assertEqual(row["Charging observed"], "False")
        self.assertNotEqual(game["status"], "Manually verified")
        self.assertEqual(diag["images_analysees"], 0)
        self.assertNotIn(("exec-out", "screencap"), self.calls)

    def test_opt_in_dark_screen_sampling_needs_review(self):
        self.assertEqual(self.execute("--run", "--screen"), 0)
        diag, game, row = self.read_reports()
        self.assertGreaterEqual(diag["images_analysees"], 4)
        self.assertEqual(diag["images_analysees"], self.calls.count(("exec-out", "screencap")))
        self.assertTrue(all(sample["noir"] for sample in diag["mesures"]))
        self.assertEqual(row["Observation"], "non_concluant")
        self.assertEqual(game["status"], "Review needed")

    def test_resume_rechecks_live_version_without_launching_twice(self):
        self.assertEqual(self.execute("--run"), 0)
        self.sent = False
        self.calls.clear()
        self.assertEqual(self.execute("--run", "--resume"), 0)
        self.assertFalse(self.sent)
        self.assertIn(("shell", "dumpsys", "package", PSP), self.calls)
        self.assertEqual(len(list(self.out.glob("diagnostic-*"))), 1)
        self.assertEqual(len(list(self.out.glob("serie-*"))), 1)

    def test_resume_rechecks_live_firmware(self):
        self.assertEqual(self.execute("--run"), 0)
        self.sent = False
        self.firmware = "RP6.2"
        self.assertEqual(self.execute("--run", "--resume"), 0)
        self.assertTrue(self.sent)
        observations = [json.loads(p.read_bytes()) for p in self.out.glob("diagnostic-*.json")]
        self.assertEqual(sorted(row["firmware"] for row in observations), ["RP6.1", "RP6.2"])

    def test_memory_polling_latency_does_not_repeat_a_full_observation(self):
        self.memory_latency = 0.3
        self.assertEqual(self.execute("--run"), 0)
        diag, _, _ = self.read_reports()
        self.assertEqual(diag["mesures"][0]["s"], 0)
        self.sent = False
        self.assertEqual(self.execute("--run", "--resume"), 0)
        self.assertFalse(self.sent)

    def test_ps3_renderer_exit_updates_game_advice(self):
        self.ps3 = True
        self.assertEqual(self.execute("--run", "--lang", "fr"), 0)
        diag, game, row = self.read_reports()
        self.assertIn(PS3_INTENT, self.calls)
        self.assertEqual(self.calls.count(("exec-out", "head", "-c", "64", SHORTCUT)), 2)
        self.assertEqual(diag["etat_observation"], "incident")
        self.assertEqual(diag["codes_sortie_rendu"], [3])
        self.assertEqual(game["gid"], "NPEB02461")
        self.assertEqual(game["status"], "Incident")
        self.assertIn("LLVM", game["recommendations"][0]["reason"])
        self.assertIn("mémoire", row["Review"])

    def test_rejected_request_cannot_attach_metrics(self):
        self.reject = True
        self.assertEqual(self.execute("--run"), 2)
        diag, game, row = self.read_reports()
        self.assertIn(PSP_INTENT, self.calls)
        self.assertIn("rejected", row["Review"])
        self.assertFalse(diag["lancement_accepte"])
        self.assertEqual(diag["mesures"], [])
        self.assertEqual(row["Observation"], "non_concluant")
        self.assertEqual(game["status"], "Review needed")
        self.assertEqual(game["recommendations"][0]["setting"], "USB launch")

    def test_busy_emulator_blocks_the_request(self):
        self.busy = True
        self.assertEqual(self.execute("--run"), 2)
        self.assertFalse(self.sent)
        self.assertFalse(list(self.out.glob("diagnostic-*")))
        row, = csv.DictReader(io.StringIO(self.report("serie-*.csv")), delimiter=";")
        self.assertEqual(row["Observation"], "skipped")


if __name__ == "__main__":
    unittest.main()
