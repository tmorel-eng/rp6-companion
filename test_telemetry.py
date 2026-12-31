"""Simulated read-only ADB telemetry. No Android device is required."""
import json
import unittest
from unittest.mock import Mock, call

import device_rp6
import telemetry as t


THERMAL = """IsStatusOverride: false
Thermal Status: 2
Cached temperatures:
  Temperature{mValue=84.7, mType=1, mName=private, mStatus=6}
HAL Ready: true
Current temperatures from HAL:
  Temperature{mValue=73.0, mType=0, mName=sensor0, mStatus=1}
  Temperature{mValue=78.4, mType=0, mName=sensor1, mStatus=3}
  Temperature{mValue=51.0, mType=1, mName=private, mStatus=0}
  Temperature{mValue=61.6, mType=2, mName=CPU, mStatus=5}
  Temperature{mValue=51.0, mType=1, mName=GPU, mStatus=9}
Current cooling devices from HAL:
  Temperature{mValue=88.0, mType=0, mName=CPU, mStatus=6}
"""
BATTERY = """Current Battery Service state:
  AC powered: false
  USB powered: false
  Wireless powered: false
  Dock powered: false
  Max charging current: 3200000
  status: 3
  present: true
  level: 155
  scale: 200
  temperature: 347
  technology: private
"""


class Telemetry(unittest.TestCase):
    def test_global_status_and_current_typed_severities_stay_separate(self):
        self.assertEqual(t.thermal(THERMAL.replace("\n", "\r\n")),
                         dict(thermique=2, thermique_cpu=3, thermique_gpu=0))
        for status in range(7):
            raw = THERMAL.replace("Status: 2", f"Status: {status}")
            self.assertEqual(t.thermal(raw)["thermique"], status)
        self.assertIsNone(t.thermal(THERMAL.split("Current temperatures")[0])["thermique_gpu"])

    def test_reject_overrides_inactive_hal_and_bad_status(self):
        for raw in ("", "Thermal Status: 0", THERMAL.replace("false", "true"),
                    THERMAL.replace("Ready: true", "Ready: false")):
            self.assertTrue(all(v is None for v in t.thermal(raw).values()))
        for value in ("-1", "7", "1.2", "2\nThermal Status: 2", "NaN", "5" * 10000):
            self.assertIsNone(t.thermal(THERMAL.replace("Status: 2", "Status: " + value))["thermique"])

    def test_battery_level_and_temperature_units(self):
        self.assertEqual(t.battery(BATTERY), dict(batterie_c=34.7, batterie_pct=77.5,
                                                 batterie_en_charge=False, alimentation_externe=False))
        self.assertEqual(t.battery(BATTERY.replace("level: 155", "level: 0"))["batterie_pct"], 0)
        for raw in (BATTERY.replace("155", "201"), BATTERY.replace("scale: 200", "scale: 0"),
                    BATTERY.replace("155", "1234" * 2000), BATTERY + "level: 155"):
            self.assertIsNone(t.battery(raw)["batterie_pct"])
        for value in ("34700", "34.7", "32°C", "NaN", "-999", "9" * 10000):
            self.assertIsNone(t.battery(BATTERY.replace("347", value))["batterie_c"])
        for raw in ("", BATTERY + "(UPDATES STOPPED -- use 'reset' to restart)",
                    BATTERY.replace("present: true", "present: false")):
            self.assertTrue(all(v is None for v in t.battery(raw).values()))

    def test_external_power_and_charging_are_independent(self):
        for name in ("AC", "USB", "Wireless", "Dock"):
            raw = BATTERY.replace(name + " powered: false", name + " powered: true")
            for status, expected in ((1, None), (2, True), (3, False), (4, False), (5, False), (6, None)):
                data = t.battery(raw.replace("status: 3", f"status: {status}"))
                self.assertIs(data["alimentation_externe"], True)
                self.assertIs(data["batterie_en_charge"], expected)
        for raw in (BATTERY.replace("Dock powered: false", ""), BATTERY.replace("status: 3", "status: 2")):
            self.assertIsNone(t.battery(raw)["alimentation_externe"])

    def test_bilingual_observation_summary(self):
        raw = t.metrics([dict(telemetrie={**t.thermal(THERMAL), **t.battery(BATTERY)})])
        for lang, terms in (("en", ("Android moderate", "CPU severe", "GPU none", "Charging observed · no")),
                            ("fr", ("Android modérée", "CPU sévère", "GPU aucune", "Charge observée · non"))):
            output = device_rp6.summary(raw, lang)
            self.assertIn("34.7 °C", output)
            for term in terms:
                self.assertIn(term, output)
        self.assertIn("GPU unavailable", t.summary(t.metrics([])))
        self.assertNotIn("GPU", device_rp6.summary({}))

    def test_exact_commands_and_cancellation(self):
        dev = Mock()
        dev.call.side_effect = [THERMAL, BATTERY]
        result = t.poll(dev, lambda: False)
        self.assertNotIn("private", json.dumps(result))
        self.assertEqual(dev.call.call_args_list, [
            call("shell", "dumpsys", "thermalservice", optional=True, timeout=2),
            call("shell", "dumpsys", "battery", optional=True, timeout=2)])
        dev.reset_mock()
        dev.call.side_effect = [THERMAL]
        partial = t.poll(dev, Mock(side_effect=[False, True]))
        self.assertEqual(dev.call.call_count, 1)
        self.assertIsNone(partial["batterie_c"])
        self.assertEqual(partial["thermique"], 2)

    def test_missing_endpoints_are_never_inferred(self):
        def row(raw):
            return {"telemetrie": {**t.thermal(THERMAL), **t.battery(raw)}}
        empty = t.metrics([])
        self.assertIsNone(empty["thermique_max"])
        self.assertEqual(empty["batterie_echantillons"], 0)
        one = t.metrics([row(BATTERY), {}])
        self.assertIsNone(one["batterie_fin_pct"])
        self.assertIsNone(one["batterie_fin_c"])
        data = t.metrics([row(BATTERY), {}, row(BATTERY.replace("347", "392")), row("")])
        self.assertEqual(data["batterie_max_c"], 39.2)
        self.assertEqual(data["batterie_echantillons"], 2)
        self.assertIsNone(data["alimentation_externe"])
        self.assertIsNone(data["batterie_en_charge"])
        self.assertIsNone(data["batterie_fin_c"])
        data = t.metrics([row(""), row(BATTERY.replace("USB powered: false", "USB powered: true")),
                          row(BATTERY)])
        self.assertIsNone(data["batterie_debut_pct"])
        self.assertIs(data["alimentation_externe"], True)
        self.assertEqual(data["batterie_fin_pct"], 77.5)


if __name__ == "__main__":
    unittest.main()
