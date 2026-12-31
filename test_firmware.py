"""Simulated firmware comparisons. All input is generated in temporary folders."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import device_rp6 as rp
import firmware
import ota_info


class Firmware(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.inputs = dict(modele_android="RP6", marque_android="Retroid", rp6=True,
                           version_android="13", display_id="Demo.1", incremental="123",
                           firmware="Demo.1 / 123", correctif_android="2026-03-05", device="demo",
                           fingerprint="test/os/demo:13/XYZ/123:user/dev-keys",
                           sd_roots=["/storage/ABCD-1234"], device_key="PRIVATE", serial="PRIVATE",
                           emulators=[dict(paquet="org.ppsspp.ppsspp", name="PPSSPP",
                                           version="1.18", version_code=100, extra="PRIVATE")])
        self.before = self.inventory()
        self.ota = self.root / "metadata"
        self.data = ("pre-device=other|demo\npre-build-incremental=123\n"
                     "pre-build=other|test/os/demo:13/XYZ/123:user/dev-keys\n"
                     "post-build-incremental=124\npost-security-patch-level=2026-04-05\n"
                     "post-sdk-level=33\nota-type=AB\nsecret=PRIVATE\n")
        self.ota.write_text(self.data, "utf8")

    def inventory(self, **kwargs):
        return rp.save(dict(self.inputs, **kwargs), self.root).with_suffix(".json")

    def test_exact_multi_sku_and_no_writes(self):
        path = self.root / "test.ZIP"
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(ota_info.METADATA, self.data)
            z.writestr("../never-open", "PRIVATE")
        initial = {p: p.read_bytes() for p in self.root.iterdir()}
        with patch("subprocess.run", side_effect=AssertionError):
            for source in (self.ota, path):
                text = firmware.compare_ota(self.before, source)
                self.assertEqual(text.count("  ·  match  ·  "), 3)
                self.assertIn("8 GB variant and compatibility unverified", text)
                self.assertIn("Target security patch  ·  2026-04-05", text)
                self.assertIn("Retest", text)
                self.assertNotIn("PRIVATE", text)
        self.assertEqual(initial, {p: p.read_bytes() for p in self.root.iterdir()})

    def test_no_inference_from_model_display_or_target(self):
        current = self.inventory(device="Demo", display_id="123", incremental="124", fingerprint="otherX")
        text = firmware.compare_ota(current, self.ota)
        self.assertEqual(text.count("  ·  mismatch  ·  "), 3)
        self.assertIn("At least one", text)
        current = self.inventory(device=None, incremental=None, fingerprint=None, modele_android="Other")
        text = firmware.compare_ota(current, self.ota, "fr")
        self.assertEqual(text.count("indéterminé"), 3)
        self.assertIn("non confirmé", text)
        self.assertIn("Comparaison partielle", text)
        self.assertIn("variante 8 Go", text)
        self.assertIn("Essais à refaire", text)
        self.ota.write_text("pre-device=demo\npost-build=next", "utf8")
        text = firmware.compare_ota(self.before, self.ota)
        self.assertEqual(text.count("not declared"), 2)
        self.assertIn("Partial comparison", text)
        self.assertIn("Target security patch  ·  unavailable", text)

    def test_warnings_for_wipe_and_older_patch(self):
        self.ota.write_text(self.data.replace("2026-04-05", "2025-12-01") +
                             "ota-wipe=yes\nota-downgrade=yes\nspl-downgrade=yes", "utf8")
        text = firmware.compare_ota(self.before, self.ota)
        self.assertEqual(text.count("Warning · "), 4)
        self.assertIn("Warning · User data wipe  ·  yes", text)
        self.assertIn("older", text)
        text = ota_info.describe(ota_info.inspect(self.ota), "fr")
        self.assertIn("Alerte · Effacement des données  ·  oui", text)

    def test_unsupported_metadata(self):
        for old, new in (("2026-04-05", "2026-02-31"), ("other|demo", "demo||other"),
                         ("123", "123|456"), ("AB", "OTHER"), ("AB", "AB\nota-wipe=maybe"),
                         ("AB", "AB\n pre-build=other"), ("AB", "AB\npre-device=demo")):
            with self.subTest(new=new), self.assertRaisesRegex(ValueError, "Métadonnées"):
                self.ota.write_text(self.data.replace(old, new), "utf8")
                firmware.compare_ota(self.before, self.ota, "fr")

    def test_changes_missing_packages_and_visibility(self):
        b = self.inventory(emulators=[self.inputs["emulators"][0],
                           dict(paquet="com.retroarch", name="RetroArch", version="1", version_code=42)])
        a = self.inventory(display_id="Demo.2", incremental="124", correctif_android="2026-04-05",
                           emulators=[dict(self.inputs["emulators"][0], version="1.19", version_code=101),
                                      dict(paquet="com.retroarch.ra32", name="RetroArch", version=None, version_code=None)])
        text = firmware.compare_snapshots(b, a)
        for expected in ("Firmware build  ·  changed  ·  Demo.1 / 123 → Demo.2 / 124",
                         "PPSSPP  ·  changed  ·  1.18 (100) → 1.19 (101)", "Security patch  ·  changed",
                         "only visible before", "only visible after", "Retest", "same console"):
            self.assertIn(expected, text)
        self.assertNotIn("PRIVATE", text)
        text = firmware.compare_snapshots(a, b, "fr")
        self.assertIn("Correctif de sécurité  ·  modifié", text)
        self.assertIn("antérieure", text)

    def test_partial_and_mismatched_snapshots(self):
        app = self.inputs["emulators"][0]
        after = self.inventory(incremental=None, device="different", correctif_android=None,
                               emulators=[dict(app, version_code=None)])
        text = firmware.compare_snapshots(self.before, after)
        self.assertIn("codename mismatch", text)
        self.assertIn("Firmware build  ·  unknown", text)
        self.assertIn("PPSSPP  ·  unknown", text)
        self.assertIn("Security patch  ·  unknown", text)
        self.assertIn("Build fingerprint  ·  unchanged", text)
        after = self.inventory(emulators=[dict(app, version_code=101)])
        self.assertIn("PPSSPP  ·  changed", firmware.compare_snapshots(self.before, after))

    def test_point_in_time_readings_and_old_snapshot(self):
        screen = dict(width=1920, height=1080, hz=60.0)
        first = self.inventory(display_mode=screen, low_power=True)
        last = self.inventory(display_mode=dict(screen, hz=120.0), low_power=False)
        text = firmware.compare_snapshots(first, last)
        self.assertIn("Internal display  ·  changed  ·  1920 × 1080 · 60 Hz → 1920 × 1080 · 120 Hz", text)
        self.assertIn("Android battery saver  ·  changed  ·  on → off", text)
        self.assertIn("In-game FPS may differ", text)
        text = firmware.compare_snapshots(first, last, "fr")
        self.assertIn("Écran interne  ·  modifié", text)
        self.assertIn("activé → désactivé", text)
        old = json.loads(first.read_text("utf8"))
        del old["display_mode"], old["low_power"]
        first.write_text(json.dumps(old), "utf8")
        text = firmware.compare_snapshots(first, last)
        self.assertIn("Internal display  ·  unknown", text)
        self.assertIn("Android battery saver  ·  unknown  ·  unavailable → off", text)
        for bad in (dict(old, low_power=1), dict(old, display_mode=dict(screen, serial="private")),
                    dict(old, display_mode=dict(screen, hz=True)), dict(old, display_mode=dict(screen, width=-1))):
            first.write_text(json.dumps(bad), "utf8")
            with self.assertRaises(ValueError):
                firmware.load_snapshot(first)

    def test_reject_ambiguous_non_inventory_or_corrupt_input(self):
        raw = self.before.read_text("utf8")
        self.assertNotIn("PRIVATE", raw)
        self.assertNotIn("/storage/", raw)
        item = json.loads(raw)
        for bad in ("{}", "null", "[]", " " * 65537, "[" * 2048, raw.replace("{", '{"rp6":true,', 1),
                    raw.replace("rp6-device-v1", "other"), raw.replace("demo", "PRIVATE\\nline"),
                    json.dumps(dict(item, rp6=1)), json.dumps(dict(item, emulators=[1])),
                    json.dumps(dict(item, emulators=item["emulators"] * 2)), json.dumps(dict(item, secret="PRIVATE"))):
            self.ota.write_text(bad, "utf8")
            with self.assertRaisesRegex(ValueError, "inventaire") as exc:
                firmware.compare_snapshots(self.before, self.ota, "fr")
            self.assertNotIn("PRIVATE", str(exc.exception))

    def test_failed_pair_never_overwrites_or_leaves_orphan(self):
        with patch.object(rp.time, "strftime", return_value="fixed"), patch.object(rp.uuid, "uuid4") as uid:
            uid.return_value.hex = "abcdef"
            existing = self.root / "device-fixed-abcdef.json"
            existing.write_text("keep", "ascii")
            with self.assertRaises(FileExistsError):
                self.inventory()
            self.assertEqual(existing.read_text("ascii"), "keep")
            self.assertFalse(existing.with_suffix(".txt").exists())
