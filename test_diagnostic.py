"""Scénarios ADB simulés. Les tests ne demandent ni accès USB ni capture réelle."""
from datetime import datetime, timedelta
import hashlib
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
        self.offline=False

    def call(self,*args,**opt):
        self.calls.append(args)
        if self.offline:
            if opt.get("optional"): return ""
            raise RuntimeError("private_field")
        if args==("get-state",): return "device"
        if args[:2]==("shell","date"):
            return (datetime(2026,3,26,10,11,10)+timedelta(seconds=u.time.monotonic())).isoformat(timespec="milliseconds")
        if args[:3]==("shell","pm","path"):
            return "package:base.apk"
        if args[:3]==("shell","dumpsys","package"):
            return "versionName=1.5\n versionCode=51 minSdk=30\n secret=private_field"
        if args==("shell","getprop","ro.product.model"):
            return "Retroid Pocket 6"
        if args[:2]==("shell","getprop"):
            return {"ro.product.brand":"Retroid","ro.build.display.id":"RP6.1",
                    "ro.build.version.release":"14","ro.build.version.security_patch":"2026-01-05"}.get(args[2],"")
        if args[:3] in (("shell","dumpsys","SurfaceFlinger"),("shell","dumpsys","gfxinfo")):
            return ""
        if args==("shell","dumpsys","display"):
            from test_device_rp6 import DISPLAY
            return DISPLAY
        if args==("shell","settings","get","global","low_power"): return "0"
        if args==("shell","dumpsys","thermalservice"):
            return ("IsStatusOverride: false\nThermal Status: 1\nHAL Ready: true\n"
                    "Current temperatures from HAL:\n"
                    "Temperature{mValue=56.0, mType=0, mName=private_field, mStatus=2}\n"
                    "Current cooling devices from HAL:")
        if args==("shell","dumpsys","battery"):
            return ("Current Battery Service state:\n present: true\n temperature: 347\n"
                    " USB powered: true\n status: 2\n level: 76\n scale: 100\n technology: private_field")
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
    def test_unverified_or_partial_source_has_no_usb_side_effects(self):
        dev = u.Device("unused")
        with tempfile.TemporaryDirectory() as tmp, patch.object(dev,"call") as call:
            for name in ("convertis/GameCube/game.rvz", "download.!qB/nested/game.chd",
                         "file.wux.crdownload", ".rp6-work-test/game.wua"):
                path = Path(tmp).resolve() / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"data")
                with self.subTest(name=name), self.assertRaises(ValueError):
                    dev.transfer(path, lambda:False, lambda msg:None)
            call.assert_not_called()

    def test_usb_rechecks_proof_before_push_and_compares_remote_hash(self):
        dev = u.Device("unused")
        data = b"game"
        digest = hashlib.sha256(data).hexdigest()
        other = hashlib.sha256(b"edit").hexdigest()
        pushed = []
        def fake(*args, **kwargs):
            if args[:2] == ("shell", "readlink"): return u.FOLDER
            if args[:2] == ("shell", "df"): return "fs 3000000 0 3000000 0% pt"
            if args[:2] == ("shell", "sha256sum"): return other + "  remote"
            if args[0] == "push": pushed.append(args)
            return ""
        with tempfile.TemporaryDirectory() as tmp, patch.object(dev,"call",side_effect=fake):
            path = Path(tmp).resolve() / "convertis" / "PSP" / "game.cso"
            path.parent.mkdir(parents=True)
            path.write_bytes(data)
            with patch("retroid_audit.transfer_digest",side_effect=[digest,other]):
                with self.assertRaisesRegex(ValueError, "Preuve de conversion"):
                    dev.transfer(path,lambda:False,lambda msg:None)
            self.assertEqual(pushed, [])
            with patch("retroid_audit.transfer_digest",return_value=digest):
                with self.assertRaisesRegex(ValueError, "Copie USB non vérifiée"):
                    dev.transfer(path,lambda:False,lambda msg:None)
            self.assertEqual(len(pushed), 1)

    def observe(self,steps,old=HEAD,new=HEAD,fake=None,screen=False,**options):
        fake=fake or Scenario(steps,old,new)
        self.calls=fake.calls
        clock=[0]
        def tick(value):
            clock[0]+=value
        with tempfile.TemporaryDirectory() as folder, patch.object(u.time,"monotonic",side_effect=lambda:clock[0]),patch.object(u.time,"sleep",side_effect=tick):
            result=fake.observe(PKG,Path(folder),16,"FIFA",screen,lambda:False,lambda s:None,
                                game_key="ps3:NPEB02461",**options)
            raw=next(Path(folder).glob("diagnostic-*.json")).read_text("utf8")
            self.assertNotIn("private_field",raw)
            self.assertEqual(json.loads(raw),result)
        self.assertFalse(result["jeu_valide"])
        self.assertEqual(result["game_key"],"ps3:NPEB02461")
        self.assertFalse(any("NPEB02461" in str(x) or "serial" in str(x) for x in fake.calls))
        return result

    def test_optional_telemetry_only_in_foreground_emulation(self):
        data=self.observe([MENU,GAME])
        self.assertNotIn("telemetrie",data["mesures"][0])
        self.assertEqual(data["mesures"][1]["telemetrie"]["thermique"],1)
        self.assertEqual(data["thermique_max"],1)
        self.assertEqual(data["display_mode"]["hz"],119.88)
        self.assertIs(data["low_power"],False)
        self.assertEqual(self.calls.count(("shell","dumpsys","display")),1)
        self.assertEqual(data["thermique_cpu_max"],2)
        self.assertIsNone(data["thermique_gpu_max"])
        self.assertEqual(data["thermique_echantillons"],2)
        self.assertEqual(data["batterie_max_c"],34.7)
        self.assertEqual(data["batterie_fin_pct"],76)
        self.assertTrue(data["alimentation_externe"])
        for service in ("thermalservice","battery"):
            self.assertEqual(self.calls.count(("shell","dumpsys",service)),2)
        for steps,opts in (([MENU],{}),([GAME],dict(launch_action=lambda:True)),
                           ([GAME],dict(launch_action=lambda:False))):
            data=self.observe(steps,**opts)
            self.assertIsNone(data["thermique_max"])
            self.assertIsNone(data["batterie_max_c"])
            self.assertFalse(any("thermalservice" in args or "battery" in args for args in self.calls))

    def test_denied_telemetry_does_not_invalidate_observation(self):
        fake=Scenario([GAME],HEAD,HEAD)
        fallback=fake.call
        def call(*args,**opt):
            if "thermalservice" in args or "battery" in args:
                return "Permission Denial: private_field"
            return fallback(*args,**opt)
        fake.call=call
        data=self.observe([],fake=fake)
        self.assertEqual(data["etat_observation"],"observe")
        self.assertEqual(data["thermique_echantillons"],0)
        self.assertIsNone(data["thermique_max"])
        self.assertIsNone(data["batterie_max_c"])
        self.assertIsNone(data["alimentation_externe"])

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

    def test_device_selection_without_logging_serial(self):
        serial="RP6.test_01-9"
        for invalid in ("", "one two", "bad:5555", "bad;cmd", "a"*129, 123):
            with self.assertRaises(ValueError):
                u.Device("unused",serial=invalid)
        with patch.object(u.subprocess,"run") as run:
            run.return_value.returncode=1
            run.return_value.stderr=serial.encode()
            with self.assertRaises(RuntimeError) as err:
                u.Device("unused",serial=serial).call("get-state")
            self.assertNotIn(serial,str(err.exception))
            self.assertEqual(run.call_args.args[0],["unused","-s",serial,"get-state"])
            u.Device("unused").call("get-state",optional=True)
            self.assertEqual(run.call_args.args[0],["unused","-d","get-state"])

    def test_detect_android_packages(self):
        names=["io.github.lime3ds.android","me.magnum.melonds","org.mupen64plusae.v3.alpha"]
        rows="\n".join("package:"+v for v in names+["com.example.other"])
        dev=u.Device("unused")
        with patch.object(dev,"call",side_effect=["device",rows]):
            self.assertEqual(dev.detect(),sorted(names))

    def test_manual_session_pins_the_first_usb_device_and_preserves_binary(self):
        executable=r"C:\Tools and apps\platform-tools\adb.exe"
        dev=u.Device(executable)
        path="/sdcard/Jeux d'été/PSP/L'été (USA).iso"
        data=b"\0\x01\n\xff\r\n\x1a"
        def result(code,out=b"",err=b""):
            return u.subprocess.CompletedProcess([],code,out,err)
        with patch.object(u.subprocess,"run",side_effect=[
                result(0,b"SERIAL_TEST\r\n"),result(0,data),result(1,err=b"SERIAL_TEST offline")]) as run:
            self.assertEqual(dev.call("exec-out","head","-c","216",path,raw=True),data)
            with self.assertRaises(RuntimeError) as err:
                dev.prepare()
            self.assertNotIn("SERIAL_TEST",str(err.exception))
            commands=[c.args[0] for c in run.call_args_list]
            self.assertEqual(commands[0],[executable,"-d","get-serialno"])
            self.assertEqual(commands[1],[executable,"-s","SERIAL_TEST","exec-out","head","-c","216",path])
            self.assertEqual(commands[2][:3],[executable,"-s","SERIAL_TEST"])
            self.assertEqual(len(commands),3)
            for call in run.call_args_list:
                self.assertFalse(call.kwargs.get("shell"))
                self.assertEqual(call.kwargs["stdin"],u.subprocess.DEVNULL)
        for value in (b"unknown",b"NULL",b"",b"192.0.2.1:5555"):
            with patch.object(u.subprocess,"run",return_value=result(0,value)) as run:
                with self.assertRaises(ValueError):
                    u.Device(executable).prepare()
                run.assert_called_once()

    def test_automatic_launch_is_after_baseline_and_never_a_verdict(self):
        fake=Scenario([("",""),GAME],HEAD,HEAD)
        def action():
            self.assertEqual(fake.calls[-1][:2],("shell","date"))
            self.assertIn(("shell","dumpsys","activity","exit-info",PKG),fake.calls)
            return True
        data=self.observe([],fake=fake,launch_action=action)
        self.assertTrue(data["lancement_demande"] and data["lancement_accepte"])
        self.assertFalse(data["interrompu"])
        self.assertTrue(data["premier_plan_observe"])
        self.assertEqual(data["etat_observation"],"observe")
        self.assertEqual((data["version"],data["version_code"]),("1.5",51))
        self.assertEqual(data["pss_premier_plan_max_mio"],2048)
        self.assertEqual(data["pss_premier_plan_mediane_mio"],2048)
        self.assertEqual(data["ram_disponible_premier_plan_min_mio"],512)
        self.assertGreaterEqual(data["pss_premier_plan_echantillons"],3)
        self.assertGreaterEqual(data["duree_observee_s"],15)
        self.assertFalse(any("force-stop" in args for args in fake.calls))

    def test_automatic_refusal_skips_observation(self):
        data=self.observe([GAME],new=HEAD+event(),launch_action=lambda:False)
        self.assertFalse(data["lancement_accepte"])
        self.assertFalse(data["mesures"])
        self.assertEqual(data["codes_sortie_android"],[])
        self.assertEqual(data["etat_observation"],"non_concluant")
        self.assertFalse(any("pidof" in args or "meminfo" in args for args in self.calls))

    def test_automatic_same_activity_or_wrong_focus(self):
        for steps in ([GAME],[("","854")]):
            data=self.observe(steps,new=HEAD+event(),launch_action=lambda:True,wait_seconds=2)
            self.assertEqual(data["etat_observation"],"non_concluant")
            self.assertFalse(data["codes_sortie_android"])
            self.assertIsNone(data["pss_premier_plan_max_mio"])

    def test_auto_renderer_killed_before_first_foreground(self):
        steps=[("",""),("","854"),("","")]
        data=self.observe(steps,new=HEAD+event(code=3,pid=854),launch_action=lambda:True)
        self.assertFalse(data["premier_plan_observe"])
        self.assertTrue(data["historique_accessible"])
        self.assertEqual(data["etat_observation"],"incident")
        self.assertEqual(data["codes_sortie_rendu"],[3])
        self.assertEqual(data["codes_sortie_android"],[3])

    def test_disconnected_during_launch(self):
        fake=Scenario([MENU,GAME],HEAD,HEAD+event())
        def launch():
            fake.offline=True
            return True
        data=self.observe([],fake=fake,launch_action=launch)
        self.assertTrue(data["interrompu"])
        self.assertEqual(data["etat_observation"],"interrompu")
        self.assertFalse(data["codes_sortie_android"])
        self.assertFalse(data["mesures"])

    def test_old_delayed_event_revised_reason_and_wrong_pid(self):
        for old,new in ((HEAD,HEAD+event().replace("2026-03","2026-02")),
                        (HEAD,HEAD+event().replace("2026-03","2026-04")),
                        (HEAD+event(code=1),HEAD+event(code=3)),
                        (HEAD,HEAD+event(pid=852))):
            data=self.observe([GAME],old,new)
            self.assertFalse(data["codes_sortie_android"])
            self.assertNotIn("plantage",data["bilan"])
        data=self.observe([GAME],new=HEAD+event(code=3))
        self.assertEqual(data["etat_observation"],"incident")

    def test_no_history_conclusions_on_clock_change(self):
        fake=Scenario([GAME],HEAD,HEAD+event())
        fallback=fake.call
        def call(*args,**opt):
            if args[:2]==("shell","date") and fake.i>=0:
                return "2026-03-26T14:11:12.123"
            return fallback(*args,**opt)
        fake.call=call
        data=self.observe([],fake=fake)
        self.assertFalse(data["historique_accessible"])
        self.assertFalse(data["codes_sortie_android"])
        self.assertEqual(data["etat_observation"],"non_concluant")

    def test_top_activity_and_window_privacy(self):
        resumed="mResumedActivity: ActivityRecord{u0 aenu.aps3e/.EmulatorActivity}"
        top="topResumedActivity=ActivityRecord{u0 another.app/.Home}"
        self.assertFalse(u.foreground(resumed+"\n"+top,PKG))
        self.assertIsNone(u.foreground(top+"\n"+top.replace("another.app",PKG),PKG))
        fake=Scenario([GAME],HEAD,HEAD)
        fallback=fake.call
        def call(*args,**opt):
            if args==("shell","dumpsys","window","displays"):
                return "mFocusedApp=ActivityRecord{abc u0 aenu.aps3e/.EmulatorActivity}"
            if args==("shell","dumpsys","window","windows"):
                return "mCurrentFocus=Window{u0 another.app/.Home}"
            return fallback(*args,**opt)
        fake.call=call
        data=self.observe([],fake=fake,screen=True)
        self.assertEqual(data["images_analysees"],0)
        self.assertFalse(any("screencap" in args for args in fake.calls))

    def test_screencap_requires_confirmed_game_window(self):
        for owner in ("null", "Window{abc u0 aenu.aps3e/.MainActivity}", "Window{abc u0 other.app/.Main}"):
            fake=Scenario([GAME],HEAD,HEAD)
            fallback=fake.call
            def call(*args,**opt):
                if args==("shell","dumpsys","window","displays"):
                    return "mCurrentFocus="+owner+"\ntopResumedActivity=ActivityRecord{abc u0 aenu.aps3e/.EmulatorActivity}"
                return fallback(*args,**opt)
            fake.call=call
            data=self.observe([],fake=fake,screen=True)
            self.assertEqual(data["images_analysees"],0)

    def test_filter_other_pid_or_package_and_versions(self):
        text=f"** MEMINFO in pid 731 [{RENDER}] **\nTOTAL PSS: 1024"
        self.assertEqual(u._process_memory(text,RENDER,{731}),text)
        self.assertFalse(u._process_memory(text,RENDER,{732}))
        self.assertFalse(u._process_memory(text,PKG,{731}))
        self.assertFalse(u._process_memory(text+"\n"+text,RENDER,{731}))
        packages="Package [other]:\n versionName=4\nPackage [aenu.aps3e]:\n versionName=1.2 beta\n versionCode=45"
        self.assertEqual(u._app_version(packages,PKG),("1.2 beta",45))
        self.assertEqual(u._app_version(packages.replace("1.2 beta","null"),PKG),(None,45))
        self.assertEqual(u._app_version(packages.replace("\n","\r\n"),PKG),("1.2 beta",45))

    def test_launch_warning_is_not_confirmed(self):
        d=u.Device("unused")
        name="RP6auto_"+"0"*32+".rvz"
        for response,expected in (("Status: ok\nActivity: demo.test/.Ready",True),
            ("Status: ok\nActivity: wrong.app/.Ready",False),
            ("Warning: Activity not started, task brought to front\nStatus: ok",False),
            ("Status: timeout",False)):
            with patch.object(d,"call",return_value=response):
                self.assertEqual(d.launch("demo.test",name),expected)

    def test_am_start_stderr_even_when_adb_returns_zero(self):
        dev=u.Device("unused",serial="SIMULATED")
        filename="RP6auto_"+"0"*32+".rvz"
        with patch.object(u.subprocess,"run") as run:
            response=run.return_value
            response.returncode=0
            response.stdout=b"Status: ok\nActivity: demo.test/.Ready"
            response.stderr=b"Warning: Activity not started, task brought to front\n"
            self.assertFalse(dev.launch("demo.test",filename))
            self.assertIn("Warning:",dev.call("shell","am","start","-W"))
            self.assertEqual(dev.call("shell","dumpsys","package","demo.test"),response.stdout.decode())
            self.assertEqual(dev.call("exec-out","screencap",raw=True),response.stdout)
            response.stderr=b""
            self.assertTrue(dev.launch("demo.test",filename))
            response.stdout+=b"\nLaunchState: HOT"
            self.assertFalse(dev.launch("demo.test",filename))


if __name__=="__main__":
    unittest.main()
