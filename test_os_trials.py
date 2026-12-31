"""Simulated Android 13 / 17 comparisons. No hardware, network or installation."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import device_rp6
import firmware
import os_trials as osb
from test_diagnostic import GAME, HEAD, PKG, Scenario


class AndroidTrials(unittest.TestCase):
    def setUp(self):
        self.data = osb.demo_inputs()
        self.old, self.new, self.before, self.after = self.data
        self.labels = ("Vulkan 1×", "Bridge", "1.0")

    def compare(self, lang="en"):
        return osb.compare(*self.data, *self.labels, lang)

    def test_roundtrip_inventories_demo_and_no_mutation(self):
        initial = deepcopy(self.data)
        with TemporaryDirectory() as folder, patch("subprocess.run", side_effect=AssertionError):
            for i, info in enumerate((self.old, self.new)):
                path = Path(folder) / f"device-{i}.json"
                path.write_text(json.dumps(info), encoding="utf-8")
                self.assertEqual(firmware.load_snapshot(path), info)
            for lang, words in (("en", ("DEMO", "cannot establish", "game FPS", "ranges overlap")),
                                ("fr", ("DÉMO", "ne prouvent", "FPS du jeu", "plages superposées"))):
                output = self.compare(lang)
                for word in (*words, "Android 13", "Android 17", "SurfaceFlinger", "P95", "PSS",
                             "820 [790 – 850]", "830 [800 – 870]", "n=3"):
                    self.assertIn(word, output)
                for secret in (self.old["fingerprint"], "b"*32, "c"*32, self.before[0]["run_id"]):
                    self.assertNotIn(secret, output)
        self.assertEqual(self.data, initial)

    def test_observer_shape_for_actual_reports_without_timing(self):
        # Exercise the production observer including renderer tracking.
        info, batches = [], []
        with TemporaryDirectory() as folder:
            for release in ("13", "17"):
                clock = [0]
                def tick(seconds):
                    clock[0] += seconds

                reports = []
                for i in range(3):
                    dev = Scenario([GAME], HEAD, HEAD)
                    dev._bind("PRIVATE")
                    original = dev.call
                    def call(*args, **kwargs):
                        if args == ("shell", "getprop", "ro.build.version.release"):
                            return release
                        if args == ("shell", "getprop", "ro.build.display.id"):
                            return "Example-" + release
                        return original(*args, **kwargs)
                    dev.call = call
                    with patch("time.sleep", tick), patch("time.monotonic", lambda: clock[0]):
                        reports.append(dev.observe(PKG, Path(folder), 16, "PRIVATE", False,
                                                   lambda: False, lambda _: None, game_key="d"*32))
                inventory = dict(reports[0], device="rp6", fingerprint="PRIVATE-" + release,
                                 display_id="Example-" + release, emulators=[dict(
                                     paquet=PKG, version="1.5", version_code=51)])
                info.append(device_rp6.snapshot(inventory))
                batches.append(reports)
            text = osb.compare(*info, *batches, *self.labels)
            self.assertIn("Memory only", text)
            self.assertIn("2048", text)
            self.assertNotIn("PRIVATE", text)
            self.assertNotIn("DEMO", text)
            batches[1][0]["mesures"][0]["processus_rendu_vu"] = False
            with self.assertRaises(ValueError):
                osb.compare(*info, *batches, *self.labels)

    def test_unknown_or_mixed_sources_keep_pss_only(self):
        for changes in (dict(cadence_source="gfxinfo"), dict(cadence_intervalles=20),
                        dict(cadence_p95_ms=float("nan")), dict(cadence_duree_s=1), dict(cadence_p95_ms=5000)):
            self.before[0] = dict(osb.demo_inputs()[2][0], **changes)
            self.assertIn("Memory only", self.compare())
            self.assertNotIn("P95", self.compare())

    def test_invalid_snapshots_and_order(self):
        for key in ("modele_android", "marque_android", "rp6", "device", "fingerprint", "firmware",
                    "correctif_android", "display_mode", "low_power", "emulators", "version_android"):
            with self.subTest(key=key), patch.dict(self.old, {key: None}), self.assertRaises(ValueError):
                self.compare()
        for changes in (dict(version_android="14"), dict(device="other"), dict(rp6=1),
                        dict(emulators=self.new["emulators"] * 2), dict(fingerprint=self.old["fingerprint"]),
                        dict(display_mode=dict(width=1920, height=1080, hz=120))):
            with self.subTest(changes=changes), patch.dict(self.new, changes), self.assertRaises(ValueError):
                self.compare()
        with self.assertRaisesRegex(ValueError, "inventaire"):
            osb.compare(self.new, self.old, self.after, self.before, *self.labels, "fr")

    def test_reject_different_device_game_app_or_inconsistent_build(self):
        for key, value in dict(device_key="a"*32, game_key="a"*32, demo=False,
                               version="other", version_code=999, paquet="other.app", marque_android="Other",
                               modele_android="RP6", rp6=False, version_android="13", firmware="X",
                               correctif_android="2021-01-05", run_id=self.before[1]["run_id"]).items():
            with self.subTest(key=key), patch.dict(self.after[0], {key: value}), self.assertRaises(ValueError):
                self.compare()
        for key in ("device_key", "game_key"):
            altered = [dict(r, **{key: "9"*32}) for r in self.after]
            with self.assertRaises(ValueError):
                osb.compare(self.old, self.new, self.before, altered, *self.labels)
        with patch.dict(self.new["emulators"][0], version_code=200), self.assertRaises(ValueError):
            osb.compare(self.old, self.new, self.before, [dict(r, version_code=200) for r in self.after], *self.labels)

    def test_recognized_aliases_only_and_consistent_diagnostic_identity(self):
        self.new.update(modele_android="RP6", marque_android="RETROIDPOCKET",
                        device=self.old["device"].upper())
        with self.assertRaises(ValueError):
            self.compare()
        for row in self.after:
            row.update(modele_android="RP6", marque_android="RETROIDPOCKET")
        self.assertIn("recognized RP6 alias", self.compare())
        self.assertIn("Attention", self.compare("fr"))
        for changes in (dict(modele_android="Pocket 6"), dict(marque_android="Unknown Brand"),
                        dict(device="RP6-other"), dict(modele_android="RP6-plus")):
            with patch.dict(self.new, changes), self.assertRaises(ValueError):
                self.compare()
        for key in ("device_key", "game_key"):
            altered = [dict(r, **{key: "9"*32}) for r in self.after]
            with self.assertRaises(ValueError):
                osb.compare(self.old, self.new, self.before, altered, *self.labels)

    def test_primary_system_markers_and_missing_lineage_evidence(self):
        for changes in (dict(lineage_version="24.0"), dict(fingerprint="lineage_rp6")):
            with patch.dict(self.old, changes), self.assertRaisesRegex(ValueError, "Conflicting"):
                self.compare()
        for invalid in ("23.2", "25.0", "24", "24X1", "24.X", "24.1bogus"):
            with patch.dict(self.new, lineage_version=invalid), self.assertRaisesRegex(ValueError, "Origine"):
                self.compare("fr")
        with patch.dict(self.new, lineage_version="24.1-20261001-UNOFFICIAL-rp6"):
            self.assertIn("24.1-20261001", self.compare())
        with patch.dict(self.new, lineage_version=None):
            self.assertIn("ro.lineage.version · unavailable", self.compare())

    def test_counts_demo_markers_and_labels(self):
        for group in (None, {}, self.before[:2], [None] * 3, self.before[:1] * 3):
            with self.assertRaises(ValueError):
                osb.compare(self.old, self.new, group, self.after, *self.labels)
        for key in ("settings", "revision", "scene"):
            labels = dict(settings="A", scene="Bridge", revision="R1")
            labels[key] = "unknown"
            with self.assertRaises(ValueError):
                osb.compare(*self.data, **labels)
        for report in self.before + self.after:
            report["demo"] = False
        with self.assertRaisesRegex(ValueError, "fictifs"):
            self.compare("fr")

    def test_focus_incidents_and_memory_coverage(self):
        for changes in (dict(erreur="PRIVATE"), dict(etat_observation="incident"), dict(interrompu=True),
                        dict(codes_sortie_android=[5]), dict(historique_accessible=False),
                        dict(retour_menu_possible=True), dict(jeu_valide=True), dict(mesures_premier_plan=5),
                        dict(analyse_images=True), dict(images_analysees=1),
                        dict(duree_observee_s=40), dict(ram_totale_mio=11264), dict(ram_totale_mio=0),
                        dict(pss_premier_plan_mediane_mio=999), dict(ram_disponible_premier_plan_min_mio=3)):
            with self.subTest(changes=changes), patch.dict(self.before[0], changes), self.assertRaises(ValueError):
                self.compare()
        row = self.before[0]["mesures"][2]
        for changes in (dict(visible=False), dict(visible=None), dict(rendu_visible=False), dict(actif=False),
                        dict(pss_cible="wrong.app"), dict(PSS_Mio=None), dict(MemAvailable_Mio=9000),
                        dict(MemTotal_Mio=None)):
            with self.subTest(changes=changes), patch.dict(row, changes), self.assertRaises(ValueError):
                self.compare()

    def test_extra_runs_and_legacy_memory_inventory(self):
        self.old["ram_totale_mio"] = None
        self.new["ram_totale_mio"] = None
        self.after.append(dict(deepcopy(self.after[0]), run_id="e"*32))
        self.assertIn("n=4", self.compare())
        for report in self.after:
            report["ram_totale_mio"] = None
            for sample in report["mesures"]:
                sample["MemTotal_Mio"] = None
        with self.assertRaisesRegex(ValueError, "RAM"):
            self.compare()
        for report in self.before:
            report["ram_totale_mio"] = None
            for sample in report["mesures"]:
                sample["MemTotal_Mio"] = None
        self.assertIn("PSS", self.compare())

    def test_power_and_thermal_match_required_even_across_coherent_batches(self):
        for changes in (dict(low_power=None), dict(low_power=True), dict(display_mode=None),
                        dict(alimentation_externe=None), dict(thermique_echantillons=0), dict(thermique_max=3)):
            with self.subTest(changes=changes), patch.dict(self.before[1], changes), self.assertRaises(ValueError):
                self.compare()
        for changes in (dict(thermique=1), dict(thermique=None), dict(thermique_cpu=1),
                        dict(batterie_en_charge=False), dict(alimentation_externe=None)):
            reports = deepcopy(self.after)
            for r in reports:
                for s in r["mesures"]:
                    if "telemetrie" in s:
                        s["telemetrie"].update(changes)
                r.update(osb.telemetry.metrics(r["mesures"]))
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                osb.compare(self.old, self.new, self.before, reports, *self.labels)


if __name__ == "__main__":
    unittest.main()
