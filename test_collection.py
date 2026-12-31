"""Saved snapshots, guarded launches and activity attribution on simulated devices."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, MagicMock

import atelier
import collection_rp6 as library
import conseils
import identification as ids
import retroid_audit as r
import usb_series as series
from test_diagnostic import Scenario, HEAD
import diagnostic_usb as usb

PSP="org.ppsspp.ppsspp"
DOLPHIN="org.dolphinemu.dolphinemu"

class CollectionTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out=Path(temp.name)
        self.path="/sdcard/Games/psp/A [ULES12345].cso"
        self.device=MagicMock()
        self.device.detect.return_value=[PSP]
        self.game=ids.game("psp",self.path)
        self.live=series.Live(self.device,("/sdcard/Games",),[self.game],[],{self.path:"11:20"})

    def test_inventory_preserves_independent_approvals(self):
        src=ids.game("psp","A [ULES12345].cso")
        library.save(r,self.out,"PC",[src])
        library.save(r,self.out,"USB",[self.game])
        conseils.observation(self.out,src,"Validé à la main","ok","ULES12345","1.4")
        with patch("identification.read_meta",side_effect=AssertionError),patch.object(usb.Device,"call",side_effect=AssertionError):
            records=library.load(r,self.out)
            _,cards,html=atelier.build(r,records,self.out,lambda _:None)
        self.assertEqual({g["origin"]:g["status"] for g in cards},{"PC":"Validé à la main","USB":"À tester"})
        page=html.read_text("utf-8")
        self.assertIn('data-origin="USB"',page)
        self.assertIn('data-origin="PC"',page)
        self.assertIn('id="origin"',page)
        self.assertIn('id="status"',page)
        self.assertFalse(any(g.get("source_game_key") for g in cards))
        library.save(r,self.out,"USB",[])
        self.assertEqual(records,library.load(r,self.out))

    def test_replace_inventory_only_after_success(self):
        library.save(r,self.out,"PC",[self.game])
        with self.assertRaises(ValueError):
            library.save(r,self.out,"PC",[dict(self.game,revision=True)])
        with patch("collection_rp6.os.replace",side_effect=OSError):
            with self.assertRaises(OSError):
                library.save(r,self.out,"PC",[dict(self.game,title="replacement")])
        self.assertEqual(library.load(r,self.out)[0]["title"],"A")
        self.assertEqual(list((self.out/"collection").glob("*.tmp")),[])

    def test_invalid_cached_data(self):
        with self.assertRaises(ValueError): library.save(r,self.out,"../other",[self.game])
        with self.assertRaises(ValueError): library.load(r,self.out)
        library.save(r,self.out,"PC",[self.game])
        path=self.out/"collection"/"PC.json"
        doc=json.loads(path.read_bytes())
        doc["games"][0]["game_key"]="fake"
        path.write_text(json.dumps(doc),encoding="utf-8")
        with self.assertRaises(ValueError): library.load(r,self.out)
        with self.assertRaises(ValueError): series.plan(doc,[0],self.out,20)

    def test_read_header_and_conflict(self):
        rvz=bytearray(216)
        rvz[:4]=b"RVZ\1"
        rvz[88:96]=b"RMCP01\x00\x02"
        rvz[112:116]=bytes.fromhex("5d1c9ea3")
        self.device.call.return_value=bytes(rvz)
        path="/sdcard/Games/wii/L'été de Mario.rvz"
        g=ids.game("?",path)
        series._header(self.device,g)
        self.assertEqual((g["system"],g["gid"],g["revision"]),("wii","RMCP01",2))
        self.assertEqual(self.device.call.call_args.args[-1],path)
        for g in (ids.game("gc",path),ids.game("wii",path.replace(".rvz"," [RMCE01].rvz"))):
            series._header(self.device,g)
            self.assertEqual(g["kind"],"conflit")

    def test_unknown_gametype_or_conflicting_id(self):
        for kind in ("conflit","complément"):
            self.game["kind"]=kind
            plan=series.plan(self.live,[0,0],self.out,30)
            self.assertEqual(len(plan),1)
            self.assertTrue(plan[0].reason)
        self.device.call.assert_not_called()

    def test_exec_out_diagnostic_is_not_a_game_header(self):
        # A failed head may report a path with plausible ID bytes at offset 12.
        raw=b"head: /mnt/ ABCD.nds: Permission denied\n"
        self.assertEqual(raw[12:16],b"ABCD")
        for data in (raw, bytes(12)+b"ABCD"):
            self.device.call.return_value=data
            g=ids.game("nds","/sdcard/Games/nds/Kid's Game.nds")
            series._header(self.device,g,"65536:1")
            self.assertFalse(g["gid"])
            self.assertEqual(self.device.call.call_args.args[-1],g["path"])
        self.device.call.return_value=b"NPEB02461"+b" "*55
        g=ids.game("ps3","/sdcard/Games/ps3/A.ps3")
        series._header(self.device,g,"65:1")
        self.assertFalse(g["gid"])

    def test_choose_package_and_reject_overlap(self):
        gold=PSP+"gold"
        self.device.detect.return_value=[PSP,gold]
        self.assertTrue(series.plan(self.live,[0],self.out,30)[0].reason)
        self.assertEqual(series.plan(self.live,[0],self.out,30,prefer=gold)[0].package,gold)
        self.assertTrue(series.plan(self.live,[0],self.out,30,prefer="com.other.app")[0].reason)
        overlap=series.Live(self.device,(*self.live.roots,"/sdcard/Games/psp"),[self.game],[],self.live.stamps)
        self.assertTrue(series.plan(overlap,[0],self.out,30,prefer=PSP)[0].reason)

    def test_changed_files_and_stop(self):
        requests=series.plan(self.live,[0],self.out,30)
        with patch("usb_series._idle",return_value=True),patch("usb_series._stamp",return_value="12:22"):
            path,n=series.run(r,self.live,requests,self.out,30,False,lambda:False,lambda s:None)
            self.assertEqual(n,0)
            self.assertIn("changed",path.read_text("utf-8-sig"))
        self.device.observe.assert_not_called()
        self.device.call.assert_not_called()
        with self.assertRaises(InterruptedError): series.plan(self.live,[0],self.out,30,stop=lambda:True)

    def test_background_task_blocks(self):
        self.device.call.return_value=("topResumedActivity=ActivityRecord{adb u0 home.app/.Main}\n"
            f"Hist #1: ActivityRecord{{ef01 u0 {PSP}/.PpssppActivity}}")
        self.assertFalse(series._idle(self.device,{PSP},0,lambda:False,lambda s:None))

    def test_never_resume_after_upgrade_or_incomplete_test(self):
        samples=[dict(visible=True,rendu_visible=True,s=offset) for offset in (0,4,8)]
        record=dict(etat_observation="observe",paquet=PSP,lancement_accepte=True,deja_au_premier_plan=False,
                    interrompu=False,codes_sortie_android=[],rendu_observe=True,retour_menu_possible=False,
                    mesures=samples,firmware="RP6.1",
                    premier_plan_observe=True,historique_accessible=True,duree_observee_s=60,version="1",version_code=1)
        def skip(**replace):
            return series._already([(1,"usb",dict(record,**replace))],self.device,PSP,{PSP:("1",1),"firmware":"RP6.1"},60,False)
        self.assertTrue(skip())
        for changed in [dict(firmware=None),dict(firmware="RP6.2"),dict(version_code=4),dict(version="2"),dict(rendu_observe=False),
                dict(duree_observee_s=59),dict(retour_menu_possible=True),dict(historique_accessible=False),
                dict(mesures=[]),dict(mesures=samples[:2]),dict(mesures=[dict(row,s=row["s"]+4) for row in samples])]:
            self.assertFalse(skip(**changed))

    def test_dolphin_menu_and_game_are_distinct(self):
        for screens,expected in [(["MainActivity"],"non_concluant"),(["EmulationActivity"],"observe"),
                                 (["EmulationActivity","MainActivity"],"non_concluant")]:
            fake=Scenario([("","")]+[(x,"") for x in screens],HEAD,HEAD)
            clock=[0]
            def tick(delay): clock[0]+=delay
            with patch("test_diagnostic.PKG",DOLPHIN),patch.object(usb.time,"sleep",tick),patch.object(usb.time,"monotonic",lambda:clock[0]):
                result=fake.observe(DOLPHIN,self.out,16,"demo",False,lambda:False,lambda s:None,launch_action=lambda:True)
            self.assertEqual(result["etat_observation"],expected)
            self.assertFalse(result["jeu_valide"])

    def test_control_advice_switch_sports(self):
        game=ids.game("switch","Test [0100D2F00D5C0000].nsp")
        cards,_=conseils.advise(r,[game],self.out)
        self.assertTrue(cards[0]["specific"])
        self.assertNotIn("Eden · mode de jeu",[v["setting"] for v in cards[0]["recommendations"]])
