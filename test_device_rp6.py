"""Synthetic ADB inventory and Android frame timing. No ADB executable required."""
import json
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import device_rp6 as rp
import diagnostic_usb as usb
import firmware
from test_diagnostic import GAME, HEAD, PKG, RENDER, Scenario

DISPLAY = (
    'Display Devices: size=1\n  DisplayDeviceInfo{"Built-in Screen": uniqueId="local:PRIVATE", '
    '1920 x 1080, modeId 2, renderFrameRate 30.0, defaultModeId 1, supportedModes '
    '[{id=1, width=1920, height=1080, fps=60.0, alternativeRefreshRates=[119.88]}, '
    '{id=2, width=1920, height=1080, fps=119.88, alternativeRefreshRates=[60.0]}], '
    'colorMode 0, touch INTERNAL, type INTERNAL, state ON, committedState ON, FLAG_DEFAULT_DISPLAY}'
)


class Inventory(unittest.TestCase):
    def test_inventory_privacy_and_versions(self):
        serial = "SIMULATED_SERIAL"
        props = {"ro.product.model": "Retroid Pocket 6", "ro.product.brand": "Retroid",
                 "ro.build.version.release": "14", "ro.build.display.id": "RP6.1",
                 "ro.build.version.incremental": "123", "ro.build.version.security_patch": "2026-03-05",
                 "ro.product.device": "demo", "ro.build.fingerprint": "demo/os/demo:14/XYZ/123:user/test"}
        props.update({"ro.lineage.version": "24.0-20261226-NIGHTLY-RP6",
                      "ro.vendor.build.security_patch": "2026-01-05"})
        variants = ["org.ppsspp.ppssppgold", "xyz.aethersx2.tturnip", "com.retroarch.aarch64"]
        calls = []

        def run(cmd, **kwargs):
            calls.append(cmd)
            if len(calls) == 1:
                self.assertEqual(cmd, ["dummy", "-d", "get-serialno"])
                data = serial
            else:
                self.assertEqual(cmd[:3], ["dummy", "-s", serial])
                args = cmd[3:]
                if args[:2] == ["shell", "getprop"]:
                    data = props[args[2]]
                elif args == ["shell", "dumpsys", "display"]:
                    data = DISPLAY
                elif args == ["shell", "settings", "get", "global", "low_power"]:
                    data = "0"
                elif args == ["shell", "cat", "/proc/meminfo"]:
                    data = "MemTotal: 7340032 kB"
                elif args == ["shell", "ls", "-1", "/storage"]:
                    data = "BABA-1234\nemulated\nself\nBAD0-1234;cat\nprivate"
                elif args == ["shell", "pm", "list", "packages"]:
                    data = "\n".join("package:" + x for x in variants + ["com.private.eden.client"])
                elif args[:3] == ["shell", "dumpsys", "package"]:
                    self.assertIn(args[3], variants)
                    abi = ("arm64-v8a", "armeabi-v7a", "null")[variants.index(args[3])]
                    data = (f"Packages:\n  Package [{args[3]}] (ab349f):\n    primaryCpuAbi={abi}\n"
                            f"    versionName=1.3.2\n    versionCode=104\n    secret={serial}")
                else:
                    self.assertEqual(args, ["get-state"])
                    data = "device"
            return subprocess.CompletedProcess(cmd, 0, data.encode(), b"")

        with patch.object(usb.subprocess, "run", run):
            info = rp.inspect(usb.Device("dummy"))
        self.assertTrue(info["rp6"])
        self.assertEqual(info["ram_totale_mio"], 7168)
        self.assertEqual(info["lineage_version"], props["ro.lineage.version"])
        self.assertEqual(info["vendor_patch"], "2026-01-05")
        self.assertEqual(info["display_mode"], dict(width=1920, height=1080, hz=119.88))
        self.assertIs(info["low_power"], False)
        self.assertEqual(info["sd_roots"], ["/storage/BABA-1234"])
        self.assertEqual(info["firmware"], "RP6.1 / 123")
        self.assertEqual(info["incremental"], "123")
        self.assertEqual(info["device"], "demo")
        self.assertEqual(info["fingerprint"], props["ro.build.fingerprint"])
        self.assertCountEqual([c[-1] for c in calls if "getprop" in c], list(props))
        self.assertEqual(info["correctif_android"], "2026-03-05")
        self.assertEqual([x["paquet"] for x in info["emulators"]], sorted(variants))
        self.assertTrue(all(x["version_code"] == 104 for x in info["emulators"]))
        self.assertCountEqual([c[-1] for c in calls if c[3:6] == ["shell", "dumpsys", "package"]], variants)
        self.assertEqual({a["paquet"]: a["abi"] for a in info["emulators"]},
                         {variants[0]: "arm64-v8a", variants[1]: "armeabi-v7a", variants[2]: None})
        self.assertNotIn(serial, json.dumps(info))
        with tempfile.TemporaryDirectory() as folder:
            for lang, word in (("en", "Security patch"), ("fr", "Correctif de sécurité")):
                path = rp.save(info, folder, lang)
                data = path.read_text("utf8")
                saved = path.with_suffix(".json").read_text("utf8")
                self.assertEqual(json.loads(saved), rp.snapshot(info))
                for private in (serial, "device_key", "BABA-1234", "/storage", "private"):
                    self.assertNotIn(private, saved)
                self.assertIn(word, data)
                self.assertIn("PPSSPP Gold", data)
                self.assertIn("ABI principale inconnue" if lang == "fr" else "Primary ABI unknown", data)
                self.assertIn("32 bits" if lang == "fr" else "32-bit", data)
                self.assertIn("APK", data)
                self.assertIn("armeabi-v7a", data)
                self.assertEqual(firmware.load_snapshot(path.with_suffix(".json")), rp.snapshot(info))
                self.assertIn("1920 × 1080 · 119.88 Hz", data)
                self.assertIn("désactivé" if lang == "fr" else "off", data)
                self.assertIn("FPS", data)
                self.assertNotIn("PRIVATE", data + saved)
                self.assertNotIn(serial, data)
                self.assertNotIn("private", data)

    def test_primary_abi_requires_one_active_exact_package_and_field(self):
        block = f"  Package [{PKG}] (bcde):\n    versionName=1\n    primaryCpuAbi=arm64-v8a\n"
        other = block.replace(PKG, PKG + ".alt").replace("arm64-v8a", "armeabi-v7a")
        dump = "Packages:\n" + block
        hidden = "Hidden system packages:\n" + block.replace("arm64-v8a", "armeabi")
        for value in ("arm64-v8a", "armeabi-v7a", "armeabi"):
            sample = "Known Packages:\n" + other + "Packages:\n" + other + block.replace("arm64-v8a", value)
            self.assertEqual(rp._primary_abi((sample + other + hidden).replace("\n", "\r\n"), PKG), value)
        for raw in ("", "Permission Denial", block, hidden, "Packages:\n" + other + hidden,
                    dump + block, dump + dump, dump + "    primaryCpuAbi=arm64-v8a",
                    dump + "    primaryCpuAbi=armeabi", dump.replace("primaryCpuAbi", "secondaryCpuAbi"),
                    dump.replace("arm64-v8a", "null"), dump.replace("arm64-v8a", "ARM64-V8A"),
                    dump.replace("arm64-v8a", "arm64-v8a other"),
                    dump.replace("    primaryCpuAbi", "    User 0:\n      primaryCpuAbi"),
                    dump.replace("arm64-v8a", "x86_64")):
            with self.subTest(raw=raw):
                self.assertIsNone(rp._primary_abi(raw, PKG))

    def test_legacy_inventory_keeps_abi_absent_and_rejects_bad_values(self):
        app = dict(paquet=PKG, version="1", version_code=2)
        info = rp.snapshot(dict(emulators=[app]))
        self.assertNotIn("abi", info["emulators"][0])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "device-old.json"
            path.write_text(json.dumps(info), encoding="utf-8")
            self.assertEqual(firmware.load_snapshot(path), info)
            for value in (None, "arm64-v8a", "armeabi-v7a", "armeabi"):
                info["emulators"][0]["abi"] = value
                self.assertEqual(rp.snapshot(info), info)
            for value in (False, 13, [], {}, "unknown", "x86", "armeabi-v7a\nPRIVATE"):
                info["emulators"][0]["abi"] = value
                self.assertIsNone(rp.snapshot(info)["emulators"][0]["abi"])
                path.write_text(json.dumps(info), encoding="utf-8")
                with self.assertRaises(ValueError):
                    firmware.load_snapshot(path)

    def test_only_active_internal_mode(self):
        external = DISPLAY.replace("type INTERNAL", "type EXTERNAL")
        for raw in ("", "Permission denied", external, DISPLAY + "\n" + external,
                    DISPLAY.replace("size=1", "size=2"), DISPLAY.replace("modeId 2", "modeId 3"),
                    DISPLAY.replace("state ON", "state OFF"), DISPLAY.replace("committedState ON", "committedState OFF"),
                    DISPLAY.replace("id=1", "id=2"), DISPLAY.replace("fps=119.88", "fps=nan"),
                    DISPLAY.replace("fps=119.88", "fps=1201"), DISPLAY[:-1], DISPLAY + "\n" + "X" * 1024**2,
                    DISPLAY.replace("modeId 2", "modeId 2, modeId 1")):
            with self.subTest(sample=raw[:90]):
                self.assertIsNone(rp.display_mode(raw))
        newer = DISPLAY.replace("fps=119.88", "fps=119.88, vsync=120.0, synthetic=false")
        self.assertEqual(rp.display_mode(newer)["hz"], 119.88)
        self.assertEqual(rp.display_mode(DISPLAY.replace("modeId 2", "modeId 1"))["hz"], 60.0)

    def test_power_flag_unknowns(self):
        for flag, expected in (("", None), ("null", None), ("true", None), ("1\n0", None), ("1", True)):
            dev = usb.Device("dummy")
            def read(*args, **kwargs):
                if args == ("get-state",):
                    return "device"
                return flag if args[-1] == "low_power" else ""
            with patch.object(dev, "call", read):
                info = rp.inspect(dev)
            self.assertIs(info["low_power"], expected)
            self.assertIsNone(info["display_mode"])

    def test_no_guessing_from_brand_or_substring(self):
        dev = usb.Device("dummy")
        for model, brand, expected in (("RP6", "Retroid", True), ("RP6", "RETROIDPOCKET", True), ("RP6", "other", False),
                                      ("Retroid Pocket 6 Pro", "Retroid", False),
                                      ("Retroid Pocket 5", "Retroid", False), ("", "", False)):
            with patch.object(dev, "call", side_effect=[model, brand, "", "", "bad", ""]):
                info = rp.identity(dev)
            self.assertEqual(info["rp6"], expected)
            self.assertIsNone(info["firmware"])
            self.assertIsNone(info["correctif_android"])
        with patch.object(dev, "call") as call, self.assertRaises(InterruptedError):
            rp.inspect(dev, lambda: True)
        call.assert_not_called()

    def test_no_transport_fallback_on_ambiguous_or_missing_usb(self):
        with patch.object(usb.subprocess, "run", return_value=subprocess.CompletedProcess(
                [], 1, b"", b"more than one device: PRIVATE")) as run:
            with self.assertRaises(RuntimeError) as err:
                rp.inspect(usb.Device("dummy"))
            self.assertNotIn("PRIVATE", str(err.exception))
            run.assert_called_once()


LAYER = f"SurfaceView[{PKG}/.EmulatorActivity](BLAST)#84"


def surface_dump(start):
    rows = [f"1\t{start + i*20_000_000}\t1" for i in range(101)]
    return "\n".join(["16666667", "0 0 0", *rows, "1 9223372036854775807 1"])


def gfx_dump(start):
    rows = [f"0,1,{start + i*20_000_000}," for i in range(101)]
    return "\n".join([f"** Graphics info for pid 731 [{RENDER}] **", "---PROFILEDATA---",
                      "Flags,Vsync,FrameCompleted,", *rows, "1,1,1,", "---PROFILEDATA---"])


class Frames(unittest.TestCase):
    def test_observer_excludes_baseline_and_reports_only_intervals(self):
        for source in ("gfxinfo", "SurfaceFlinger"):
            dev = Scenario([GAME], HEAD, HEAD)
            dev._bind("SIMULATED_SERIAL")
            call = dev.call
            clock = [0]

            def read(*args, **kwargs):
                start = 10_000_000_000 + int(clock[0] * 1e9)
                if args[:3] == ("shell", "dumpsys", "SurfaceFlinger"):
                    if args[3] == "--list":
                        return LAYER if source == "SurfaceFlinger" else "Permission Denial"
                    self.assertEqual(args[3:], ("--latency", shlex.quote(LAYER)))
                    return surface_dump(start)
                if args[:3] == ("shell", "dumpsys", "gfxinfo"):
                    self.assertEqual(source, "gfxinfo")
                    self.assertEqual(args[3:], ("731", "framestats"))
                    return gfx_dump(start)
                return call(*args, **kwargs)

            def tick(delay):
                clock[0] = round(clock[0] + delay, 3)

            dev.call = read
            with (tempfile.TemporaryDirectory() as folder, patch.object(usb.time, "sleep", tick),
                  patch.object(usb.time, "monotonic", lambda: clock[0])):
                data = dev.observe(PKG, Path(folder), 16, "test", False, lambda: False, lambda s: None)
                raw = next(Path(folder).glob("diagnostic-*.json")).read_text("utf8")
            self.assertNotIn("SIMULATED_SERIAL", raw)
            self.assertNotIn(LAYER, raw)
            self.assertRegex(data["device_key"], r"^[0-9a-f]{32}$")
            self.assertRegex(data["run_id"], r"^[0-9a-f]{32}$")
            self.assertEqual(data["cadence_source"], source)
            self.assertEqual(data["cadence_intervalles"], 300)
            self.assertEqual(data["cadence_duree_s"], 6)
            self.assertEqual(data["cadence_ips"], 50)
            self.assertEqual(data["cadence_p95_ms"], 20)
            self.assertIn("In-game FPS", rp.summary(data))
            self.assertIn("FPS internes", rp.summary(data, "fr"))

    def test_unrelated_or_ambiguous_profiles(self):
        self.assertIsNone(usb._surface(LAYER + ";echo x", PKG, GAME[0]))
        self.assertIsNone(usb._surface(LAYER + "\n" + LAYER + "9", PKG, GAME[0]))
        self.assertIsNone(usb._surface(LAYER, PKG + ".extra", GAME[0]))
        self.assertIsNone(usb._surface(LAYER, PKG, "MainActivity"))
        self.assertFalse(usb._present_times("16666667\n0 0 0\n1 9223372036854775807 1"))
        self.assertFalse(usb._present_times("16666667\n2 1 4\nerror"))
        raw = gfx_dump(1)
        self.assertFalse(usb._gfx_times(raw, PKG, 731))
        self.assertFalse(usb._gfx_times(raw, RENDER, 732))
        self.assertFalse(usb._gfx_times(raw + raw, RENDER, 731))
        self.assertFalse(usb._gfx_times(raw.replace("FrameCompleted", "Foo"), RENDER, 731))

    def test_stale_frames_and_changed_pid(self):
        dev = usb.Device("dummy")
        tracker = usb._Cadence()
        with patch.object(dev, "call", side_effect=[LAYER, surface_dump(1), LAYER, surface_dump(1),
                                                   LAYER, surface_dump(4_000_000_000)]):
            for pid in (731, 731, 732):
                tracker.poll(dev, PKG, GAME[0], RENDER, {pid})
        self.assertIsNone(tracker.metrics()["cadence_ips"])
        self.assertEqual(tracker.metrics()["cadence_intervalles"], 0)
