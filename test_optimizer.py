"""Offline behavior checks for per-game next-step advice."""
from copy import deepcopy
import json
import unittest

import optimizer as opt
from lanceurs_usb import packages


class OptimizerTests(unittest.TestCase):
    def setUp(self):
        self.cases = opt.demo_cases()

    def plan(self, case="quality", **changes):
        d = dict(self.cases[case], **changes)
        return opt.optimize(d, d["system"], d["goal"])

    def test_examples_are_synthetic_bilingual_and_repeatable(self):
        keys = {"thermal": "thermal", "memory": "llvm", "crash": "exit_5", "battery": "battery",
                "quality": "quality", "pacing": "pacing", "incomplete": "observe"}
        for case, key in keys.items():
            d = self.cases[case]
            before = deepcopy(d)
            for lang in ("fr", "en"):
                result = opt.optimize(d, d["system"], d["goal"], lang)
                self.assertEqual(d, before)
                self.assertTrue(result["demo"])
                self.assertFalse(result["gameplay_tested"])
                self.assertEqual(result["next_test"], result["actions"][0])
                self.assertEqual(result["next_test"]["id"], key)
                self.assertEqual(result, json.loads(json.dumps(result, allow_nan=False)))
                output = opt.format_result(result)
                self.assertIn("DÉMO" if lang == "fr" else "DEMO", output)
                self.assertIn("Réussite" if lang == "fr" else "Success", output)
                for i, action in enumerate(result["actions"], 1):
                    self.assertEqual(action["priority"], i)
                    for field in ("evidence", "title", "test", "success", "revert", "sources"):
                        self.assertTrue(action[field])
                    self.assertTrue(all(s.startswith("https://") for s in action["sources"]))

    def test_baselines_and_distinct_systems(self):
        for system in opt.SYSTEMS:
            result = opt.optimize({}, system)
            self.assertFalse(result["demo"])
            self.assertEqual(result["next_test"]["id"], "switch2" if system == "switch2" else "baseline")
        self.assertIn("PPSSPP", opt.optimize({}, "psp")["summary"])
        self.assertIn("100 %", opt.optimize({}, "ps3")["next_test"]["test"])
        self.assertNotIn("LLVM", opt.optimize({}, "switch")["next_test"]["test"])
        for system, label in (("gc", "GameCube"), ("wii", "Wii"), ("wiiu", "Cemu"), ("ps1", "DuckStation"),
                              ("ps2", "NetherSX2"), ("3ds", "Azahar"), ("nds", "melonDS"), ("psp", "PPSSPP")):
            plan = self.plan(system=system, paquet=packages(system)[0])
            self.assertIn(label, plan["summary"])
        for goal in opt.GOALS:
            self.assertEqual(self.plan(goal=goal)["next_test"]["id"], goal)

    def test_thermal_precedes_incident_and_has_no_battery_proxy(self):
        for sensor in ("thermique_max", "thermique_cpu_max", "thermique_gpu_max"):
            plan = self.plan("crash", **{sensor: 3})
            self.assertEqual([a["id"] for a in plan["actions"]], ["thermal", "exit_5"])
            self.assertIn("3/6", plan["next_test"]["evidence"][0])
        for bad in (None, True, 7, -1, "3", [], {}):
            plan = self.plan(thermique_max=bad, batterie_max_c=50)
            self.assertFalse(any(a["id"] == "thermal" for a in plan["actions"]))
            self.assertIn("Thermal status unavailable.", plan["limitations"])

    def test_only_renderer_low_memory_can_prompt_llvm(self):
        self.assertIn("PPU Threads", self.plan("memory")["next_test"]["test"])
        self.assertEqual(self.plan("memory", codes_sortie_rendu=[])["next_test"]["id"], "memory")
        for field in ({"paquet": "unknown.fork"}, {"system": "wiiu"}, {"historique_accessible": False},
                      {"codes_sortie_android": []}, {"codes_sortie_rendu": [3.0]}, {"interrompu": True}):
            self.assertNotIn("llvm", [a["id"] for a in self.plan("memory", **field)["actions"]])

    def test_exit_reasons_are_not_interchangeable(self):
        plan = self.plan("crash", codes_sortie_android=[5, 6, 4, 17, 2, 4])
        self.assertEqual([a["id"] for a in plan["actions"]], ["exit_4", "exit_5", "exit_6", "exit_17", "exit_other"])
        self.assertNotIn("killed under memory pressure", opt.format_result(plan))

    def test_memory_screens_only_repeated_foreground_lows(self):
        rows = self.cases["quality"]["mesures"]
        rows[0]["MemAvailable_Mio"] = rows[1]["MemAvailable_Mio"] = 720
        self.assertEqual(self.plan()["next_test"]["id"], "headroom")
        rows[0]["visible"] = False
        self.assertEqual(self.plan(ram_disponible_min_mio=0)["next_test"]["id"], "quality")
        rows[0].update(visible=True, rendu_visible=False)
        self.assertEqual(self.plan()["next_test"]["id"], "quality")
        rows[0].update(rendu_visible=True, MemAvailable_Mio=True)
        self.assertEqual(self.plan()["next_test"]["id"], "quality")

    def test_pacing_needs_coverage_and_no_fixed_target(self):
        self.assertEqual(self.plan(cadence_ips=30)["next_test"]["id"], "quality")
        for field in ({"cadence_duree_s": 1}, {"cadence_intervalles": 59}, {"cadence_source": "untrusted"},
                      {"cadence_p95_ms": float("nan")}, {"cadence_intervalles": 100000}):
            plan = self.plan("pacing", **field)
            self.assertNotEqual(plan["next_test"]["id"], "pacing")
            self.assertIn("sparse", " ".join(plan["limitations"]))

    def test_usb_charge_cannot_predict_battery_life(self):
        result = self.plan("battery")
        self.assertIn("External power", " ".join(result["evidence"]))
        self.assertIn("After the USB session", result["next_test"]["test"])
        self.assertIn("No runtime estimate", " ".join(result["limitations"]))
        result = self.plan("battery", alimentation_externe=False, batterie_en_charge=None)
        self.assertIn("unconfirmed", " ".join(result["evidence"]))

    def test_failure_modes_block_upscaling(self):
        for change in ({"mesures": []}, {"lancement_accepte": False}, {"interrompu": True},
                       {"duree_observee_s": 1}, {"lancement_demande": "false"},
                       {"lancement_demande": True, "deja_au_premier_plan": True}, {"paquet": []},
                       {"codes_sortie_android": [True]}, {"rendu_observe": False},
                       {"system": "ps3"}, {"historique_accessible": False}):
            self.assertEqual(self.plan(**change)["next_test"]["id"], "observe")
        self.assertEqual(self.plan(retour_menu_possible=True)["next_test"]["id"], "render")
        self.assertEqual(self.plan(bilan="image noire possible, chargement à vérifier")["next_test"]["id"], "render")
        self.assertEqual(self.plan(system="switch2")["next_test"]["id"], "switch2")

    def test_no_report_instructions_or_identity_in_output(self):
        payload = "https://example.invalid/private"
        result = self.plan(essai=payload, bilan=payload, game_key=payload, device_key=payload, sources=[payload])
        self.assertNotIn(payload, json.dumps(result))
        with self.assertRaises(ValueError):
            opt.optimize({}, "ps3", "fast")
        with self.assertRaises(ValueError):
            opt.optimize({}, "ps3", lang="de")


if __name__ == "__main__":
    unittest.main()
