"""Offline, synthetic fixtures only. No game, device or actual user config needed."""
from collections import Counter
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import switch_wiiu as sw
import titres

WORLD = "0005000010145D00"
ZELDA = "00050000101C9400"
MK8 = "0100152000022000"
SAMPLE = (b"\xef\xbb\xbf# D\xc3\xa9mo true\r\n[CPU]\nthreadQuantum = 45000\n"
          b"[Graphics] # true\r\n\taccurateShaderMul \t= true ; keep true\r\n"
          b"[AndroidDriver]\nmode = Custom\ncustomPath = /private/user/driver.so")


class Suggestions(unittest.TestCase):
    def test_exact_coverage(self):
        counts = Counter()
        auto = set()
        for (system, gid), title in titres.TITLES.items():
            if system not in ("switch", "wiiu"):
                continue
            counts[system] += 1
            for lang in ("fr", "en"):
                plan = sw.suggest(system, gid.lower(), lang=lang)
                self.assertEqual(plan["title"], title)
                self.assertTrue(plan["steps"])
                self.assertEqual(plan["source"], plan["sources"][0])
                for row in titres.lookup(system, gid):
                    self.assertIn(row["source"], plan["sources"])
                if plan["auto"]:
                    self.assertEqual(system, "wiiu")
                    self.assertTrue(plan["source"].endswith("/" + gid.lower() + ".ini"))
                    auto.add(gid)
        self.assertGreaterEqual(counts["wiiu"], 99)
        self.assertGreaterEqual(counts["switch"], 39)
        self.assertEqual(auto, {"00050000" + s for s in (
            "10106100", "10145C00", "10145D00", "10180500", "10180600", "10180700", "101C9400", "101C9500")})

    def test_switch_guide_only_and_goal_variants(self):
        plans = [sw.suggest("switch", MK8, goal) for goal in ("balanced", "battery", "quality")]
        self.assertEqual(len({tuple(p["steps"]) for p in plans}), 3)
        for plan in plans:
            self.assertFalse(plan["auto"])
            self.assertIn("flickering", " ".join(plan["steps"]))
            self.assertIn("3953", plan["source"])
        self.assertIn("clignotements", " ".join(sw.suggest("switch", MK8, lang="fr")["steps"]))

    def test_fails_closed(self):
        for system, gid in [("switch2", MK8), ("switch", WORLD), ("wiiu", MK8),
                            ("wiiu", WORLD + "\n"), ("wiiu", "0005000E10145D00"),
                            ("wiiu", None), ("wiiu", "０" + WORLD[1:]), ("wiiu", "Mario")]:
            self.assertFalse(sw.suggest(system, gid)["steps"])
        self.assertFalse(sw.suggest("wiiu", "00050000101C9300")["auto"])
        for goal, lang in (("fast", "en"), ("quality", "es")):
            with self.assertRaises(ValueError):
                sw.suggest("switch", MK8, goal, lang)


class Profile(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.src = self.root / (WORLD.lower() + ".ini")
        self.src.write_bytes(SAMPLE)
        self.out = self.root / "output"

    def test_preserve_bytes_rollback_and_unique_export(self):
        summary = sw.preview(self.src, WORLD, lang="fr")
        self.assertNotIn("/private", summary)
        self.assertIn("true → false", summary)
        self.assertFalse(self.out.exists())
        folder = sw.export(self.src, self.out, WORLD, lang="fr", expected_preview=summary)
        self.assertEqual(self.src.read_bytes(), SAMPLE)
        self.assertEqual((folder / "original" / self.src.name).read_bytes(), SAMPLE)
        self.assertEqual((folder / "proposed" / self.src.name).read_bytes(),
                         SAMPLE.replace(b"= true ;", b"= false ;"))
        guide = (folder / "README.txt").read_text(encoding="utf-8")
        self.assertIn("Pour annuler", guide)
        self.assertIn(sw.suggest("wiiu", WORLD)["source"], guide)
        self.assertNotIn("/private", guide)
        self.assertNotEqual(folder, sw.export(self.src, self.out, WORLD))

    def test_inverse_and_no_change(self):
        path = self.root / (ZELDA.lower() + ".ini")
        path.write_bytes(b"[Graphics]\naccurateShaderMul=false")
        for goal in ("balanced", "quality", "battery"):
            self.assertIn("false → true", sw.preview(path, ZELDA, goal))
        path.write_bytes(SAMPLE)
        self.assertIn("identical", sw.preview(path, ZELDA))

    def test_stale_preview(self):
        initial = sw.preview(self.src, WORLD)
        self.src.write_bytes(SAMPLE + b"\n# change")
        with self.assertRaises(ValueError):
            sw.export(self.src, self.out, WORLD, expected_preview=initial)
        self.assertFalse(self.out.exists())

    def test_id_path_and_default_guard(self):
        for gid in (MK8, ZELDA, WORLD + "0", "000500001010EC00", "00050000101C9300"):
            with self.assertRaises(ValueError):
                sw.export(self.src, self.out, gid)
        default = self.root / "gameProfiles" / "default"
        default.mkdir(parents=True)
        copy = default / self.src.name
        copy.write_bytes(SAMPLE)
        with self.assertRaises(ValueError):
            sw.export(copy, self.out, WORLD)
        for bad in (default, default.parent, self.out / "..", self.src):
            with self.assertRaises(ValueError):
                sw.export(self.src, bad, WORLD)
        self.assertFalse(self.out.exists())

    def test_malformed_or_ambiguous(self):
        for data in (b"", b"[Graphics]\nfoo=1", SAMPLE + b"\n[graphics]",
                     SAMPLE + b"\naccurateShaderMul=true", SAMPLE + b"\x00",
                     SAMPLE + b"\xff", SAMPLE + b"\r#bad", SAMPLE + b" " * 131072,
                     SAMPLE.replace(b"= true", b"= 1"), SAMPLE.replace(b"= true", b"= falseish"),
                     SAMPLE.replace(b"= true", b"= false\nACCURATESHADERMUL=true"),
                     SAMPLE.replace(b"[Graphics]", b"[ Graphics ]")):
            self.src.write_bytes(data)
            with self.assertRaises(ValueError):
                sw.export(self.src, self.out, WORLD)
        self.assertFalse(self.out.exists())

    def test_symlink_and_hard_link(self):
        link = self.root / "alias"
        try:
            link.symlink_to(self.root, target_is_directory=True)
            os.link(self.src, self.root / "hardlink")
        except OSError:
            self.skipTest("Links unavailable")
        with self.assertRaises(ValueError):
            sw.preview(self.src, WORLD)
        (self.root / "hardlink").unlink()
        with self.assertRaises(ValueError):
            sw.preview(link / self.src.name, WORLD)
        with self.assertRaises(ValueError):
            sw.export(self.src, link, WORLD)

    def test_cleanup_failed_export(self):
        with patch.object(Path, "read_bytes", return_value=b"damaged"):
            with self.assertRaises(OSError):
                sw.export(self.src, self.out, WORLD)
        self.assertEqual(list(self.out.iterdir()), [])
        self.assertEqual(self.src.read_bytes(), SAMPLE)


if __name__ == "__main__":
    unittest.main()
