"""Cross-platform integration coverage for the seven-emulator dialog backend."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import emulator_paths as paths
import nintendo_batch as games
import retroid_audit as audit
from test_azahar_check import make_cart
from test_cemu_check import wua_fixture
from test_dolphin_batch import clean, old
from test_dolphin_verify import synthetic_disc
import test_eden_check as nx
import test_pcsx2_check as ps2
import test_ppsspp_check as psp
import test_rpcs3_check as ps3


class Scratch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.src, self.out = self.root/"Titles", self.root/"Results"
        self.src.mkdir()

    def add(self, name, data=b"test"):
        p = self.src / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return old(p)


class LocalPaths(Scratch):
    def test_detect_all_without_running_binaries(self):
        expected = {}
        for key, names in paths.NAMES.items():
            parent = "cemu-2.6-windows-x64/Cemu_2.6" if key == "Cemu" else key
            expected[key] = str(self.add(parent+"/"+names[0]))
        self.add("PPSSPP/PPSSPPWindows.exe")
        self.add("Unrelated/Cemu.exe")
        self.add("7-zip/7zG.exe")
        with patch("subprocess.Popen", side_effect=AssertionError):
            self.assertEqual(paths.discover([self.src, self.src]), expected)
        self.assertEqual(len(expected), 8)
        self.add("Emulators/Azahar-older/azahar.exe")
        del expected["Azahar"]
        self.assertEqual(paths.discover([self.src]), expected)

    def test_memory_is_local_atomic_and_drops_moved_files(self):
        p = self.add("Émulateurs/PCSX2/pcsx2-qt.exe")
        file = self.root/"User"/"emulators.json"
        values = {"PCSX2":str(p), "Eden":""}
        paths.save(dict(values, launch=True, reports=str(self.out)), file)
        self.assertEqual(paths.load(file), values)
        self.assertEqual(set(json.loads(file.read_bytes())), {"schema","paths"})
        with patch("os.replace", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                paths.save({"Eden":""}, file)
        self.assertEqual(paths.load(file), values)
        self.assertEqual(list(file.parent.iterdir()), [file])
        p.unlink()
        self.assertEqual(paths.load(file), {"Eden":""})
        with self.assertRaises(ValueError):
            paths.save(values, file)

    def test_names_and_invalid_config(self):
        tool = self.add("DolphinTool.exe")
        self.assertEqual(paths.normalize("Dolphin", f'"{self.src/"Dolphin.exe"}"'), str(tool))
        self.assertEqual(paths.normalize("7-Zip", self.src/"7zFM.exe"), str(self.src/"7z.exe"))
        self.assertFalse(paths.valid("Azahar", tool, windows=True))
        self.assertFalse(paths.valid("RPCS3", "rpcs3.exe", windows=True))
        self.assertFalse(paths.valid("RPCS3", paths.normalize("RPCS3","~invalid-rp6-user")))
        for raw in (b"[]", b"broken", b"x"*(paths.LIMIT+1), b'{"schema":1,"paths":{"RPCS3":[]}}'):
            self.assertEqual(paths.load(self.add("test.json", raw)), {})

    def test_no_traversal_through_links(self):
        tool = self.add("Unrelated/eden.exe")
        redirect = self.src/"Eden"
        try:
            redirect.symlink_to(tool.parent, target_is_directory=True)
        except OSError:
            self.skipTest("Directory symlinks unavailable")
        self.assertFalse(paths.valid("Eden", redirect/tool.name, windows=True))
        self.assertEqual(paths.discover([self.src]), {})
        with self.assertRaises(ValueError):
            paths.save({"Eden":""}, redirect/"config.json")


class AllGames(Scratch):
    def batch(self, **kw):
        entries, _ = audit.scan(self.src)
        items = games.candidates(entries)
        page, rows = games.run(self.src, self.out, items, **kw)
        self.assertEqual(json.loads(page.with_suffix(".json").read_bytes())["rows"], rows)
        self.assertFalse(list(page.parent.glob(".rp6-work-*")))
        return page, rows

    def test_seven_in_one_report(self):
        disc = self.src/"Disc.iso"
        synthetic_disc(disc)
        old(disc)
        self.add("Portable.iso", psp.make_iso())
        self.add("First.iso", ps2.make_iso())
        self.add("Next.iso", ps3.disc_iso())
        self.add("Test.3ds", make_cart())
        self.add("Test.wua", wua_fixture())
        self.add("Test.nsp", nx.table(nx.files()))
        tool = self.root/"DolphinTool.exe"
        tool.touch()
        with patch("dolphin_verify.verify", side_effect=clean) as check, patch.object(
                games.launch, "observe", side_effect=AssertionError):
            page, rows = self.batch(tools={"Dolphin": tool})
        check.assert_called_once()
        self.assertEqual(len(rows), 7)
        self.assertEqual({r["emulator"] for r in rows if r["status"]=="ok"}, set(paths.NAMES)-{"7-Zip"})
        for row in rows:
            self.assertIn(row["emulator"], page.read_text("utf-8"))

    def test_unavailable_profile_suspends_only_that_emulator(self):
        self.add("A.iso", ps2.make_iso())
        self.add("B.iso", ps2.make_iso())
        self.add("C.iso", psp.make_iso())
        def probe(name, *args):
            return ("portable" if name=="PCSX2" else "started", False)
        with patch.object(games.launch,"observe",side_effect=probe) as obs:
            _, rows = self.batch(launch_games=True)
        self.assertEqual(obs.call_count, 2)
        self.assertCountEqual([(r["status"],r["launch"]) for r in rows],
                              [("review","portable")]*2 + [("ok","started")])

    def test_disc_folder_once_and_no_installed_files_or_packages_launched(self):
        for parent in ("Game", "dev_hdd0/Installed"):
            self.add(parent+"/PS3_DISC.SFB",ps3.SFB)
            self.add(parent+"/PS3_GAME/PARAM.SFO",ps3.SFO)
            self.add(parent+"/PS3_GAME/USRDIR/EBOOT.BIN",ps3.EXE)
            self.add(parent+"/PS3_GAME/USRDIR/data.bin")
        self.add("Demo.pkg",ps3.package())
        with patch.object(games.launch,"observe",return_value=("loaded",False)) as obs:
            _, rows = self.batch(launch_games=True)
        self.assertEqual(len(rows),2)
        obs.assert_called_once()
        self.assertEqual(obs.call_args.args[3].name, "EBOOT.BIN")
        self.assertCountEqual([r["status"] for r in rows], ["ok","review"])

    def test_conflicting_hint_does_not_invoke_emulator(self):
        self.add("PS2/Wrong.iso",psp.make_iso())
        with patch.object(games.launch,"observe",side_effect=AssertionError):
            _, rows = self.batch(launch_games=True)
        self.assertEqual(rows[0]["status"],"review")
        self.assertFalse(rows[0]["launch"])

    @unittest.skipUnless(os.environ.get("SEVENZIP_TEST"),"7-Zip not supplied")
    def test_archived_iso_dispatched_only_after_one_extraction(self):
        cases = {"PPSSPP":psp.make_iso(), "PCSX2":ps2.make_iso(), "RPCS3":ps3.disc_iso()}
        for i, data in enumerate(cases.values()):
            path = self.src/f"{i}.zip"
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("Game.iso", data)
            old(path)
        with patch.object(games.arc,"extract",wraps=games.arc.extract) as extract:
            page, rows = self.batch(seven=os.environ["SEVENZIP_TEST"],keep=True)
        self.assertEqual(extract.call_count,3)
        self.assertEqual({r["emulator"]:(page.parent/r["kept"]).read_bytes() for r in rows},cases)


class LocalReferences(Scratch):
    def make_tool(self, name):
        tool = self.root/name/paths.NAMES[name][0]
        tool.parent.mkdir()
        tool.touch()
        return tool

    def compare(self, name, tool):
        source = games.candidates(audit.scan(self.src)[0])
        with patch.object(games.launch, "observe", side_effect=AssertionError):
            page, rows = games.run(self.src, self.out, source, tools={name:tool},
                                   launch_games=True, trial_names=set())
        self.assertIn("Référence locale", page.read_text("utf-8"))
        self.assertTrue(all(r["launch"]=="off" for r in rows))
        return rows

    def test_ps2_single_track_only(self):
        import hashlib
        tool = self.make_tool("PCSX2")
        db = tool.parent/"resources/RedumpDatabase.yaml"
        db.parent.mkdir()
        raw = ps2.make_iso()
        self.add("game.iso",raw)
        entry = f"  - md5: {hashlib.md5(raw,usedforsecurity=False).hexdigest()}\n    size: {len(raw)}\n"
        db.write_text("- hashes:\n"+entry*2+"  name: Two tracks\n")
        self.assertEqual(self.compare("PCSX2",tool)[0]["reference"],"unavailable")
        db.write_text("- hashes:\n"+entry+"  name: One track\n")
        self.assertEqual(self.compare("PCSX2",tool)[0]["reference"],"matched")
        raw[-1] ^= 1
        self.add("game.iso",raw)
        row = self.compare("PCSX2",tool)[0]
        self.assertEqual((row["reference"],row["status"]),("unknown","ok"))

    def test_psp_iso_cso_and_serial(self):
        import hashlib
        import zlib
        tool = self.make_tool("PPSSPP")
        db = tool.parent/"assets/redump.csv"
        db.parent.mkdir()
        raw = psp.make_iso()
        self.add("game.iso",raw)
        self.add("game.cso",psp.cso(raw,block=8192,shift=4,plain=True))
        line = ("System,Serial,Size,CRC32,SHA1\nSony PlayStation Portable,\"ULES-00001, UCES 99001\","
                f"{len(raw)},{zlib.crc32(raw):08x},{hashlib.sha1(raw,usedforsecurity=False).hexdigest()}\n")
        db.write_text(line,encoding="utf-8-sig")
        self.assertEqual([r["reference"] for r in self.compare("PPSSPP",tool)],["matched"]*2)
        db.write_text(line.replace("99001","99002"))
        self.assertEqual([r["reference"] for r in self.compare("PPSSPP",tool)],["unknown"]*2)

    def test_ps3_catalogs_cannot_approve_an_install(self):
        import hashlib
        tool = self.make_tool("RPCS3")
        cfg = tool.parent/"portable/config"
        cfg.mkdir(parents=True)
        for file, catalog, data in [("disc.iso","redump.dat",ps3.disc_iso()),
                                    ("package.pkg","psn_content.dat",ps3.package())]:
            self.add(file,data)
            md5 = hashlib.md5(data,usedforsecurity=False).hexdigest()
            (cfg/catalog).write_text(f'<datafile><game><rom size="{len(data)}" md5="{md5}"/></game></datafile>')
        rows = self.compare("RPCS3",tool)
        self.assertEqual([r["reference"] for r in rows],["matched"]*2)
        self.assertEqual(next(r for r in rows if r["kind"]=="PKG")["status"],"review")
        with (cfg/"redump.dat").open("a") as f:
            f.write("not valid XML")
        rows = self.compare("RPCS3",tool)
        self.assertEqual(next(r for r in rows if r["kind"]=="ISO")["reference"],"unavailable")
