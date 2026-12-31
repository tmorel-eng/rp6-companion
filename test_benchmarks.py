"""Simulated Android and Tk boundaries. No console, display or external files."""
from contextlib import ExitStack
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

import benchmarks as bench
from test_diagnostic import GAME, HEAD, PKG, Scenario
try:
    import benchmark_ui as ui
except ImportError as exc:
    if exc.name not in {"tkinter", "_tkinter"}:
        raise
    ui = None


class Comparisons(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)
        dev = Scenario([GAME], HEAD, HEAD)
        dev._bind("PRIVATE-SERIAL")
        clock = [0]

        def advance(s):
            clock[0] += s

        with patch("time.monotonic", lambda: clock[0]), patch("time.sleep", advance):
            dev.observe(PKG, self.out, 16, "Sample", False, lambda: False, lambda _: None, game_key="c"*32)
        self.path, = self.out.glob("diagnostic-*.json")
        self.raw = bench.read(self.path)
        self.a = bench.trial(self.raw, "2×", "Bridge", "1.2")
        self.b = self.other()

    def other(self, **kw):
        report = dict(self.raw, run_id="d"*32)
        report.update(kw)
        return bench.trial(report, "1×", "Bridge", "1.2")

    def test_device_observe_roundtrip_tie(self):
        result = bench.compare([self.a, self.b])
        self.assertFalse(result["gameplay_tested"] or result["demo"] or result["repeated"])
        self.assertTrue(result["overlap"])
        self.assertEqual([r["rank"] for r in result["ranking"]], [1, 1])
        self.assertEqual(result["ranking"][0]["value"], 2048)
        self.assertNotIn("PRIVATE-SERIAL", json.dumps(result))
        self.assertIn("Tentative", bench.format_result(result))
        self.assertIn("provisoire", bench.format_result(result, "fr"))

    def test_compare_three_variants_and_repeated_measurements(self):
        runs = bench.example()
        result = bench.compare(runs)
        self.assertTrue(result["demo"] and result["repeated"])
        self.assertFalse(result["overlap"])
        self.assertEqual(result["ranking"][0]["delta"], -100)
        self.assertEqual(result["ranking"][0]["settings"], "1×")
        self.assertIn("DEMO", bench.format_result(result))
        third = replace(runs[0], settings="3×", run_id="e"*32, peak=1000)
        self.assertEqual([r["value"] for r in bench.compare([*runs, third])["ranking"]], [720, 820, 1000])

    def test_matched_timing_wins_over_memory(self):
        timing = dict(cadence_source="SurfaceFlinger", cadence_intervalles=150,
                      cadence_duree_s=5, cadence_p95_ms=41)
        a = bench.trial(dict(self.raw, **timing), "A", "Bridge", "1.2")
        b = self.other(**dict(timing, cadence_p95_ms=35))
        result = bench.compare([a, replace(b, peak=4000)])
        self.assertEqual(result["metric"], "p95_ms")
        self.assertEqual(result["ranking"][0]["delta"], -6)
        self.assertIn("SurfaceFlinger", bench.format_result(result, "fr"))
        for changes in (dict(cadence_source="gfxinfo"), dict(cadence_intervalles=59),
                        dict(cadence_duree_s=3), dict(cadence_p95_ms=float("nan"))):
            other = self.other(**dict(timing, **changes))
            self.assertEqual(bench.compare([a, other])["metric"], "peak_pss_mib")

    def test_only_suggest_retesting_when_timing_ranges_are_distinct(self):
        samples = []
        for i, p95 in enumerate((28, 20, 25, 19, 28, 18)):
            report = dict(self.raw, run_id=f"{i:032x}", cadence_source="gfxinfo",
                          cadence_intervalles=250, cadence_duree_s=5, cadence_p95_ms=p95)
            samples.append(bench.trial(report, ("A", "B")[i % 2], "Bridge", "1.2"))
        result = bench.compare(samples)
        self.assertIn("Try in play first · B", bench.format_result(result))
        samples[-1] = replace(samples[-1], p95=26)
        result = bench.compare(samples)
        self.assertTrue(result["overlap"])
        self.assertNotIn("Try in play first", bench.format_result(result))
        self.assertIn("Aucun avantage net", bench.format_result(result, "fr"))

    def test_mismatch_and_duplicate_rejected(self):
        for key, value in dict(device_key="a"*32, game_key="a"*32, firmware="new", demo=True,
                               version="2", version_code=100, analyse_images=True,
                               version_android="15", correctif_android="2026-03-01").items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                bench.compare([self.a, self.other(**{key: value})])
        for key, value in dict(scene="other", revision="1.3", seconds=90, guided=True, package="other.app").items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                bench.compare([self.a, replace(self.b, protocol=replace(self.b.protocol, **{key: value}))])
        with self.assertRaisesRegex(ValueError, "more than once"):
            bench.compare([self.a, replace(self.a, settings="different")])
        with self.assertRaisesRegex(ValueError, "réglages"):
            bench.compare([self.a, replace(self.b, settings=self.a.settings)], "fr")

    def test_unknown_context_incomplete_or_failed_runs_block_ranking(self):
        for key, value in dict(etat_observation="incident", codes_sortie_android=[5], historique_accessible=False,
                               premier_plan_observe=False, lancement_demande=True, interrompu=True, mesures=[],
                               rendu_observe=False, duree_observee_s=4, retour_menu_possible=True,
                               pss_premier_plan_max_mio=55, firmware="unknown", version_code=True,
                               game_key="", device_key="", run_id=None, demo=1).items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.other(**{key: value})
        with self.assertRaises(ValueError):
            self.other(mesures=[dict(s, pss_cible=PKG) for s in self.raw["mesures"]])
        with self.assertRaises(ValueError):
            bench.trial(self.raw, "Vulkan", "", "1.2")

    def test_read_only_regular_json(self):
        for payload in (b"[]", b"{bad", b"{}" + b" "*2**21):
            self.path.write_bytes(payload)
            with self.assertRaisesRegex(ValueError, "diagnostic"):
                bench.read(self.path, "fr")

    @unittest.skipIf(ui is None, "Tk unavailable")
    def test_dialog_add_compare_export_remove(self):
        second = self.out / "diagnostic-2.json"
        second.write_text(json.dumps(dict(self.raw, run_id="d"*32)), encoding="utf-8")
        with ExitStack() as stack:
            def mock(obj, name):
                return stack.enter_context(patch.object(obj, name))
            parent = MagicMock()
            parent.winfo_screenwidth.return_value = 1024
            parent.winfo_screenheight.return_value = 720
            for name in ("Frame", "Label", "Checkbutton", "Scrollbar"):
                mock(ui.ttk, name)
            mock(ui.tk, "Toplevel")
            mock(ui.tk, "BooleanVar").return_value.get.return_value = True
            fields = [MagicMock() for _ in range(3)]
            mock(ui.ttk, "Entry").side_effect = fields
            button = mock(ui.ttk, "Button")
            output = mock(ui, "ScrolledText").return_value
            tree = mock(ui.ttk, "Treeview").return_value
            ask = mock(ui.filedialog, "askopenfilenames")
            ask.side_effect = [(str(self.path),), (str(self.path),), (str(second),)]
            mock(ui.filedialog, "askdirectory").return_value = str(self.out)
            errors = mock(ui.messagebox, "showerror")
            mock(ui.messagebox, "showinfo")
            ui.show(parent, "en", self.out)
            click = {c.kwargs["text"]: c.kwargs["command"] for c in button.call_args_list}
            fields[0].get.return_value, fields[1].get.return_value = "Bridge", "1.2"
            fields[2].get.return_value = "A"
            click["Add diagnostics"]()
            fields[2].get.return_value = "B"
            click["Add diagnostics"]()
            errors.assert_called_once()
            self.assertEqual(tree.insert.call_count, 1)
            click["Add diagnostics"]()
            self.assertIn("Memory only", output.insert.call_args.args[1])
            click["Save JSON"]()
            result, = self.out.glob("benchmark-*.json")
            self.assertEqual(len(json.loads(result.read_bytes())["ranking"]), 2)
            tree.selection.return_value = ["d"*32]
            click["Remove selected"]()
            self.assertIn("second setting", output.insert.call_args.args[1])
            click["Demo"]()


if __name__ == "__main__":
    unittest.main()
