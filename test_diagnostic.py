"""Scénarios ADB simulés. Les tests ne demandent ni accès USB ni capture réelle."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import diagnostic_usb as u

PKG = "aenu.aps3e"
RENDER = PKG + ":emu"
HEAD = "ACTIVITY MANAGER PROCESS EXIT INFO (dumpsys activity exit-info)\n"
MENU = ("MainActivity", "")
GAME = ("EmulatorActivity", "731")


def event(proc=RENDER, code=5, pid=731, index=0):
    return (f"ApplicationExitInfo #{index}:\n"
            f" timestamp=2026-03-26 10:11:12.123 pid={pid} realUid=17 packageUid=17\n"
            f" process={proc} reason={code} (exemple) subreason=0\n"
            " description=private_field state=empty\n")


class Scenario(u.Device):
    def __init__(self, steps, previous, current):
        super().__init__("jamais-exécuté")
        self.steps=steps
        self.i=-1
        self.history=iter((previous,current))
        self.calls=[]

    def call(self,*args,**opt):
        self.calls.append(args)
        if args[:3]==("shell","pm","path"):
            return "package:base.apk"
        if args[:3]==("shell","dumpsys","package"):
            return "versionName=1.5\n secret=private_field"
        if args==("shell","getprop","ro.product.model"):
            return "Retroid Pocket 6"
        if args[:4]==("shell","dumpsys","activity","exit-info"):
            return next(self.history)
        if args==("shell","dumpsys","activity","activities"):
            self.i=min(len(self.steps)-1,self.i+1)
            activity=self.steps[self.i][0]
            owner=PKG if activity else "com.other.home"
            return "topResumedActivity=ActivityRecord{abc u0 "+owner+"/."+activity+"}"
        if args[:2]==("shell","pidof"):
            return self.steps[self.i][1] if args[-1]==RENDER else "123"
        if args==("shell","cat","/proc/meminfo"):
            return "MemTotal: 7340032 kB\nMemAvailable: 524288 kB"
        if args[:3]==("shell","dumpsys","meminfo"):
            return "TOTAL PSS: 2097152" if args[-1]==RENDER else "TOTAL PSS: 32768"
        raise AssertionError(args)


class USBTests(unittest.TestCase):
    def observe(self,steps,old=HEAD,new=HEAD):
        fake=Scenario(steps,old,new)
        self.calls=fake.calls
        clock=[0]
        def tick(value):
            clock[0]+=value
        with tempfile.TemporaryDirectory() as folder, patch.object(u.time,"monotonic",side_effect=lambda:clock[0]),patch.object(u.time,"sleep",side_effect=tick):
            result=fake.observe(PKG,Path(folder),16,"FIFA",False,lambda:False,lambda s:None,
                                game_key="ps3:NPEB02461")
            raw=next(Path(folder).glob("diagnostic-*.json")).read_text("utf8")
            self.assertNotIn("private_field",raw)
            self.assertEqual(json.loads(raw),result)
        self.assertFalse(result["jeu_valide"])
        self.assertEqual(result["game_key"],"ps3:NPEB02461")
        self.assertFalse(any("NPEB02461" in str(x) or "serial" in str(x) for x in fake.calls))
        return result

    def test_child_exit_before_visible(self):
        result=self.observe([MENU],new=HEAD+event())
        self.assertEqual(result["codes_sortie_android"],[5])
        self.assertEqual(result["codes_sortie_rendu"],[5])
        self.assertIn("plantage natif",result["bilan"])
        self.assertIn("avant observation",result["bilan"])
        self.assertNotIn("Aucun incident",result["bilan"])

    def test_lost_process_despite_live_menu(self):
        result=self.observe([GAME,GAME,MENU,MENU])
        self.assertTrue(result["rendu_observe"])
        self.assertTrue(result["processus_rendu_perdu"])
        self.assertTrue(result["retour_menu_possible"])
        self.assertTrue(result["mesures"][-1]["actif"])
        self.assertIn("retour possible",result["bilan"])
        self.assertNotIn("plantage",result["bilan"])

    def test_pss_render_and_model(self):
        result=self.observe([MENU,GAME])
        self.assertEqual(result["modele_android"],"Retroid Pocket 6")
        self.assertEqual(result["ram_totale_mio"],7168)
        self.assertEqual(result["pss_rendu_max_mio"],2048)
        self.assertEqual(result["mesures"][0]["PSS_Mio"],32)
        self.assertEqual(result["mesures"][-1]["PSS_Mio"],2048)
        self.assertFalse(result["retour_menu_possible"])

    def test_menu_only(self):
        result=self.observe([MENU])
        self.assertFalse(result["rendu_observe"])
        self.assertIsNone(result["pss_rendu_max_mio"])
        self.assertIn("non concluant",result["bilan"])
        self.assertNotIn("Aucun incident",result["bilan"])

    def test_early_failure_no_foreground(self):
        result=self.observe([("","854"),("","")],new=HEAD+event(code=3,pid=854))
        self.assertTrue(result["processus_rendu_observe"])
        self.assertFalse(result["rendu_observe"])
        self.assertEqual(result["codes_sortie_rendu"],[3])
        self.assertIn("manque de mémoire",result["bilan"])

    def test_unknown_reason_and_changed_pid(self):
        result=self.observe([GAME,("EmulatorActivity","841")],new=HEAD+event(code=1))
        self.assertTrue(result["processus_rendu_perdu"])
        self.assertIn("cause à vérifier",result["bilan"])
        self.assertNotIn("plantage",result["bilan"])

    def test_ignore_unrelated_events_and_reindex(self):
        current=HEAD+event(proc=PKG+":other")+event(proc=PKG+".other",index=1)+event(index=2)
        result=self.observe([GAME],old=HEAD+event(),new=current)
        self.assertTrue(result["historique_accessible"])
        self.assertEqual(result["codes_sortie_android"],[])
        self.assertEqual(result["codes_sortie_rendu"],[])
        self.assertFalse(u.exits(event(proc="other.app:emu"),"other.app"))

    def test_denied_initial_history_does_not_relabel_old_crashes(self):
        result=self.observe([GAME],old="Permission Denial: dumpsys",new=HEAD+event())
        self.assertFalse(result["historique_accessible"])
        self.assertEqual(result["codes_sortie_android"],[])

    def test_exit_of_main_process_only(self):
        result=self.observe([GAME],new=HEAD+event(proc=PKG,code=3,pid=123))
        self.assertEqual(result["codes_sortie_android"],[3])
        self.assertEqual(result["codes_sortie_rendu"],[])


if __name__=="__main__":
    unittest.main()
