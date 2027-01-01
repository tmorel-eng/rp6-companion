"""Integration tests with synthetic images, real subprocesses and optional 7-Zip."""
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import nintendo_batch as batch
import nintendo_launch as launch
import retroid_audit as audit
from test_azahar_check import make_cart, make_cxi
import test_cemu_check as wua
import test_eden_check as nx
from test_dolphin_batch import old, clean
from test_dolphin_verify import synthetic_disc

SEVEN = os.environ.get("SEVENZIP_TEST")


class MixedBatch(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.base = Path(area.name).resolve()
        self.src, self.out = self.base/"Jeux PC", self.base/"Tests"
        self.src.mkdir()

    def add(self, name, data):
        file = self.src/name
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_bytes(data)
        return old(file)

    def verify(self, paths=None, seven="", **kw):
        if paths is None:
            entries, _ = audit.scan(self.src)
            paths = batch.candidates(e for e in entries if e.status not in {"interne", "piste", "annexe"})
        page, results = batch.run(self.src, self.out, paths, seven, **kw)
        self.assertFalse(list(page.parent.glob(".rp6-work-*")))
        self.assertEqual(results, json.loads(page.with_suffix(".json").read_bytes())["rows"])
        with page.with_suffix(".csv").open(encoding="utf-8-sig") as file:
            csv_rows = list(csv.DictReader(file, delimiter=";"))
            self.assertEqual(len(csv_rows), len(results))
        return page, results

    def test_loose_audit_without_emulators(self):
        self.add("Été.nsp", nx.table(nx.files()))
        self.add("A.cxi", make_cxi())
        self.add("B.wua", wua.wua_fixture())
        self.add("Switch 2/P.nsp", nx.table(nx.files()))
        self.add("DLC/Update.nsp", nx.table(nx.files()))
        self.add("Other.nes", b"unrelated")
        with patch("subprocess.Popen", side_effect=AssertionError):
            page, rows = self.verify(keep=True, lang="en")
        self.assertEqual(len(rows), 4, rows)
        self.assertEqual({r["emulator"] for r in rows if r["status"] == "ok"}, set(batch.ENGINES))
        self.assertTrue(all(not r["kept"] and r["launch"] == "off" for r in rows))
        self.assertIn('id="emulator"', page.read_text("utf-8"))
        self.assertIn("PC trial", page.read_text("utf-8"))

    def test_dolphin_compatible_and_optional(self):
        old_path = self.src/"Sample.iso"
        synthetic_disc(old_path)
        old(old_path)
        tool = self.base/"DolphinTool.exe"
        tool.touch()
        with patch("dolphin_verify.verify", side_effect=clean) as check:
            self.assertEqual(self.verify()[1][0]["status"], "skip")
            row = self.verify(tools={"Dolphin": tool})[1][0]
            self.assertEqual(row["emulator"], "Dolphin")
            self.assertEqual(row["status"], "ok")
            check.assert_called_once()

    def test_cemu_folder_anchor_and_busy_sibling(self):
        fixture = wua.CemuTests()
        fixture.root = self.src
        image = fixture.rpx()
        for p in self.src.rglob("*"):
            old(p)
        _, rows = self.verify()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "ok", rows)
        self.assertEqual(rows[0]["source"], str(image.relative_to(self.src)))
        (image.parent.parent/"content/a.bin").touch()
        with patch.object(launch, "observe", side_effect=AssertionError):
            self.assertEqual(self.verify(launch_games=True)[1][0]["status"], "skip")

    def test_unknown_busy_traversal_and_pending(self):
        self.add("EN COURS/ab.nsp", nx.table(nx.files()))
        self.add("Torrent-Migration-Test/ab.3ds", make_cart())
        self.add("recent.wua", b"recent").touch()
        self.add("n.cxi", b"truncated")
        paths = ["EN COURS/ab.nsp", "Torrent-Migration-Test/ab.3ds", "recent.wua",
                 "../outside.xci", r"C:\outside.3ds", "n.cxi"]
        with patch.object(launch, "observe", side_effect=AssertionError):
            rows = self.verify(paths, launch_games=True)[1]
        self.assertEqual([x["status"] for x in rows], ["skip"]*3+["review"]*2+["error"])
        self.assertTrue(all(not x["kept"] for x in rows))

    def test_trials_require_positive_evidence(self):
        self.add("a.3ds", make_cart())
        for code, forced, expected in [("timeout", False, "review"), ("failed", False, "review"),
                                       ("unknown", False, "review"), ("loaded", True, "review"),
                                       ("loaded", False, "ok")]:
            with patch.object(launch, "observe", return_value=(code, forced)) as probe:
                row = self.verify(launch_games=True, tools={"Azahar": "test"})[1][0]
                probe.assert_called_once()
                self.assertEqual((row["status"], row["structure"], row["launch"]), (expected, "ok", code))

    def test_eden_setup_does_not_block_next_system(self):
        self.add("a.nsp", nx.table(nx.files()))
        self.add("b.nsp", nx.table(nx.files()))
        self.add("c.3ds", make_cart())
        with patch.object(launch, "observe", side_effect=[("missing", False), ("loaded", False)]) as observe:
            rows = self.verify(["a.nsp","b.nsp","c.3ds"], launch_games=True,
                               tools={"Eden": "test", "Azahar": "test"})[1]
        self.assertEqual(observe.call_count, 2)
        self.assertEqual([r["launch"] for r in rows], ["missing", "missing", "loaded"])

    def test_replacement_during_trial_invalidates_evidence(self):
        file = self.add("Cart.3ds", make_cart())
        def modify(*args):
            data = make_cart()
            data[-1] ^= 1
            file.write_bytes(data)
            old(file)
            return "loaded", False
        with patch.object(launch, "observe", side_effect=modify):
            row = self.verify(launch_games=True, tools={"Azahar":"test"})[1][0]
        self.assertEqual((row["status"], row["structure"], row["launch"]), ("review", "", ""))
        self.assertIn("modifié", row["note"])

    def test_cancellation_keeps_report_only(self):
        self.add("a.wua", wua.wua_fixture())
        with patch.object(batch.cemu_check, "examine", side_effect=InterruptedError):
            page, rows = self.verify()
        self.assertTrue(json.loads(page.with_suffix(".json").read_bytes())["cancelled"])
        self.assertFalse(rows[0]["kept"])

    @unittest.skipUnless(SEVEN, "Set SEVENZIP_TEST for 7z and ZIP extraction")
    def test_real_archives_and_copy_policy(self):
        files = {"A.3ds":make_cart(), "B.wua":wua.wua_fixture(), "C.nsp":nx.table(nx.files())}
        for name, data in files.items():
            dest = self.src/(name+".7z")
            (self.base/name).write_bytes(data)
            subprocess.run([SEVEN, "a", dest, name], cwd=self.base, check=True, timeout=30, stdout=subprocess.PIPE)
            old(dest)
        for name, items in {"tail":[("A.3ds",files["A.3ds"])], "multi":list(files.items()),
                            "bad":[("../X.cxi",make_cxi())], "other":[("README.txt",b"txt")],
                            "more":[("DLC/u.nsp",files["C.nsp"])], "valid":[("sub/f.cxi",make_cxi())]}.items():
            f = self.src/(name+".zip")
            with zipfile.ZipFile(f,"w") as archive:
                for leaf, data in items:
                    archive.writestr(leaf,data)
            if name == "tail":
                with f.open("ab") as stream:
                    stream.write(b"TAIL")
            old(f)
        originals = {p:p.read_bytes() for p in self.src.iterdir()}
        page, rows = self.verify(seven=SEVEN, keep=True)
        self.assertEqual(len(rows), 9, rows)
        retained = {r["member"]:(page.parent/r["kept"]).read_bytes() for r in rows if r["kept"]}
        self.assertEqual(set(retained), set(files) | {str(Path("sub/f.cxi"))})
        for name, data in files.items():
            self.assertTrue(retained[name]==data)
        self.assertTrue(all(r["status"] != "ok" for r in rows if not r["kept"]))
        self.assertTrue(all(p.read_bytes()==v for p,v in originals.items()))
        self.assertFalse((self.out/"X.cxi").exists())
        self.assertTrue(all(r["extraction"] == "ok" for r in rows if r["kept"]))
        with patch.object(launch, "observe", return_value=("timeout",False)):
            row = self.verify(["A.3ds.7z"], seven=SEVEN, keep=True, launch_games=True,tools={"Azahar":"test"})[1][0]
        self.assertFalse(row["kept"])

    def test_windows_distribution_copy_without_config_or_other_programs(self):
        for exe in ("azahar.exe","cemu.exe"):
            work = self.base/exe
            work.mkdir()
            tool = self.add(exe, b"exe")
            self.add("plugins/platforms/qwindows.dll",b"qt")
            self.add("user/config/private.ini",b"private")
            self.add("resources/fr/locale.mo",b"translation")
            self.add("gameProfiles/default/abc.ini",b"default")
            self.add("gameProfiles/abc.ini",b"personal")
            self.add("settings.xml",b"personal")
            self.add("Eden.exe",b"other")
            launch._windows_copy(tool,work,lambda:False)
            self.assertTrue((work/"plugins/platforms/qwindows.dll").exists())
            self.assertFalse(any((work/f).exists() for f in ("settings.xml","user","Eden.exe","gameProfiles/abc.ini")))
            self.assertEqual((work/"resources/fr/locale.mo").exists(), exe=="cemu.exe")
            self.assertEqual((work/"gameProfiles/default/abc.ini").exists(), exe=="cemu.exe")

    def test_real_child_stale_log_timeout_and_cancel(self):
        file = self.add("A.3ds", make_cart())
        log = self.add("log.txt",b"old success")
        where = (Path(sys.executable), self.src, os.environ.copy(), log)
        engine = batch.azahar_check
        def trial(script, stop=lambda:False, timeout=2):
            cmd = [sys.executable, "-c", script]
            with patch.object(engine,"command",return_value=cmd), patch.object(engine,"evidence",
                    side_effect=lambda text,path:"loaded" if "success" in text else ""):
                return launch._trial(engine,file,self.base,where,stop,timeout)
        self.assertEqual(trial("pass")[0],"unknown")
        self.assertEqual(trial("import time;time.sleep(8)",timeout=.2)[0],"timeout")
        self.assertEqual(trial("open('log.txt','a').write('success')")[0],"loaded")
        with self.assertRaises(InterruptedError):
            trial("import time;time.sleep(8)",stop=iter([False,True]).__next__)

    def test_missing_portable_does_not_create_eden_data(self):
        tool = self.add("eden.exe", b"")
        with patch.object(launch, "_running", return_value=False), patch("subprocess.Popen", side_effect=AssertionError):
            code,_ = launch.observe("Eden", batch.eden_check, tool, self.src/"a.nsp",self.base,lambda:False)
        self.assertEqual(code,"portable")
        self.assertFalse((self.src/"user").exists())
