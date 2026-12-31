"""Small end-to-end installation test and opt-in USB checks.

Only synthetic files enter the conversion test. Device checks collect counts
and known platform IDs, never a serial, library listing, game or screenshot.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shlex
import stat
import tempfile
import uuid

import atelier
import bibliotheque
import collection_rp6
import conseils
import diagnostic_usb as usb
import identification
import lanceurs_usb
import nintendo


def offline(r):
    """Exercise scan, verified conversion, snapshots and both report languages."""
    def require(ok, step):
        if not ok:
            raise RuntimeError(step)

    with tempfile.TemporaryDirectory(prefix="RP6 test ") as temp:
        base=Path(temp).resolve()
        src=base/"Games"/"WiiU"/"Sample [000500001010ED00].wud"
        src.parent.mkdir(parents=True)
        data=bytearray(nintendo.SECTOR*56)
        data[:4]=b"WUP-"
        data[65536:65540]=bytes.fromhex("cc549eb9")
        data[-4:]=b"TEST"
        src.write_bytes(data)
        root,out=r.check_roots(base/"Games",base/"Reports")
        entries,_=r.scan(root,wiiu=True)
        require(len(entries)==1 and entries[0].method=="wux","WUD scan")
        raw=identification.entries(r,entries,root,out,lambda:False)
        result=r.execute(root,out,entries,{},say=lambda _:None)
        require(len(result)==1 and result[0][2]=="converti","WUX conversion")
        dest=out/"convertis"/result[0][1]
        digest=nintendo.verify_wux(dest,len(data),lambda:False)
        require(digest==hashlib.sha256(data).hexdigest() and src.read_bytes()==data,"WUX comparison")
        pair=atelier.export_after(r,out,raw,result,say=lambda _:None)
        require(len(pair)==2 and pair[1].get("source_game_key")==pair[0]["game_key"],"Copy link")
        collection_rp6.save(r,out,"PC",pair)
        mock=identification.game("ps3","/sdcard/ROMs/ps3/Sample [NPEB02461].ps3")
        collection_rp6.save(r,out,"USB",[mock])
        merged=collection_rp6.load(r,out)
        require(len(merged)==3 and {row["origin"] for row in merged}=={"PC","USB"},"Library")
        for lang in ("fr","en"):
            _,games,path=atelier.build(r,merged,out,say=lambda _:None,demo=True,lang=lang)
            html=path.read_text(encoding="utf-8")
            require(all(g["specific"] and g["status"]==conseils.STATUSES[0] for g in games),"Settings")
            require(f'<html lang="{lang}"' in html and html.count('class="version"')==2,"HTML")
            require(len(json.loads(path.with_suffix(".json").read_bytes())["games"])==3,"JSON")
            require(path.with_suffix(".csv").stat().st_size>100,"CSV")
        import gallery
        import presets
        import coach
        import benchmarks
        import sync_sd
        import device_rp6
        import ota_info
        class Sample:
            def call(self,*args,**kw):
                return {("get-state",):"device",("shell","getprop","ro.product.model"):"Retroid Pocket 6",
                        ("shell","getprop","ro.build.display.id"):"sample",
                        ("shell","dumpsys","package","org.ppsspp.ppsspp"):
                            "Package [org.ppsspp.ppsspp]\n  versionName=1\n  versionCode=2"}.get(args,"")
            def detect(self): return ["org.ppsspp.ppsspp"]
        info=device_rp6.inspect(Sample())
        require(info["rp6"] and info["firmware"]=="sample" and info["emulators"][0]["version"]=="1","Device")
        ota=base/"metadata"
        ota.write_text("pre-device=demo\npost-build-incremental=example",encoding="ascii")
        require(ota_info.inspect(ota)["pre-device"]=="demo","OTA")
        for lang in ("fr","en"):
            require("PPSSPP" in presets.demo(lang=lang,verify=True) and "Dolphin" in presets.overview(lang=lang),"Presets")
            simulation=coach.export(r,out,lang=lang,demo=True).read_text("utf8")
            require("DEMO-A" in simulation and "DEMO-B" in simulation and "FIFA 19" in simulation,"Optimizer")
            require(len(coach.prepare(r,out,lang=lang))==3,"Optimization library")
        game=next(g for g in games if g["origin"]=="USB")
        require(not gallery.entries(out,games,kids=True),"Unapproved library")
        conseils.observation(out,game,"Validé à la main","synthetic",game["gid"],"fixture")
        conseils.personalise(game,conseils.records(out)[game["game_key"]])
        gallery.configure(out,game,favorite=True,approved=True)
        require(len(gallery.entries(out,games,kids=True))==1,"Kids shelf")
        check=benchmarks.compare(benchmarks.example())
        require(check["demo"] and check["repeated"] and not check["gameplay_tested"],"A/B")
        require(sync_sd.self_test(),"microSD")
    return {"wux_roundtrip":True,"sample_library":3,"languages":["en","fr"],"usb_simulation":True,
            "ota_metadata":True,"optimizer_demo":True,"preset_copies":True,"firmware_demo":True,"kids_filter":True,"ab_comparison":True,"sd_backup":True}


def device_check(r,adb,folders,stop=lambda:False):
    """Probe the host ADB connection, not emulator storage permissions."""
    if not adb:
        return {"state":"no_adb"}
    try:
        roots=list(dict.fromkeys(bibliotheque.remote_folder(s) for s in folders.split(";") if s.strip()))
    except ValueError:
        return {"state":"invalid_folder"}
    if not roots:
        return {"state":"invalid_folder"}
    try:
        initial=usb.Device(adb)
        state=initial.call("get-state")
        if state!="device":
            return {"state":state if state in ("unauthorized","offline") else "connection"}
        serial=initial.call("get-serialno")
        if serial.lower() in ("","null","none","unknown"):
            return {"state":"connection"}
        dev=usb.Device(adb,serial=serial)
        installed=set(dev.detect())
        systems=sorted(s for s in r.NAMES if installed.intersection(lanceurs_usb.packages(s)))
        readable=0
        for root in roots:
            nintendo.check_stop(stop)
            mode=dev.call("shell","stat","-c","%f",shlex.quote(root),optional=True)
            try:
                if len(mode)<=8 and stat.S_ISDIR(int(mode,16)):
                    readable+=1
            except ValueError:
                pass
        if dev.call("get-state")!="device":
            return {"state":"connection"}
    except InterruptedError:
        raise
    except (OSError,ValueError,RuntimeError) as exc:
        # Do not log paths, serials or raw stderr in the check report.
        err=str(exc).lower()
        reason=next((k for k in ("unauthorized","offline","more than one") if k in err),"connection")
        return {"state":reason}
    state="folder" if readable!=len(roots) else "no_launcher" if not systems else "detected"
    return {"state":state,"folders":len(roots),"visible":readable,"platforms":systems}


_MESSAGES={
    "not_requested":("USB non demandé.","USB not requested."),
    "no_adb":("Choisir adb.exe dans Utilitaires, puis recommencer.","Select adb.exe in Tools and try again."),
    "unauthorized":("Déverrouiller la Retroid et autoriser ce PC de confiance.","Unlock the Retroid and authorize this trusted PC."),
    "offline":("Retroid hors ligne. Rebrancher le câble de données.","Device offline. Reconnect the data cable."),
    "more than one":("Garder une seule console connectée en USB.","Connect only one USB device for debugging."),
    "connection":("Vérifier le câble de données, le débogage USB et l’autorisation du PC.",
                  "Check the data cable, USB debugging and PC authorization."),
    "invalid_folder":("Indiquer un dossier de jeux partagé, par exemple /sdcard/ROMs.",
                      "Enter a shared games folder such as /sdcard/ROMs."),
    "folder":("Vérifier les dossiers Android et l’identifiant du volume microSD.",
              "Check Android folders and the microSD volume ID."),
    "no_launcher":("Aucun lanceur compatible détecté. Utiliser le diagnostic manuel.",
                   "No supported launcher detected. Use manual diagnostics."),
    "detected":("Lancer « Lire par USB » puis « Préparer les essais ». Vérifier les droits dans chaque émulateur.",
                "Choose Scan via USB and Preview tests. Check folder access in each emulator."),
}


def run(r,out,lang="en",*,usb_requested=False,adb=None,folders="",stop=lambda:False):
    en=lang=="en"
    lines=[]
    try:
        local=offline(r)
        lines.append("PC • Scan, conversion, library and reports passed." if en else
                     "PC • Audit, conversion, bibliothèque et rapports réussis.")
        lines.append("Simulated • Device, OTA metadata, A/B comparison, kids filter and SD backups passed." if en else
                     "Simulation • Console, métadonnées OTA, comparatif A/B, filtre enfant et sauvegardes SD réussis.")
    except (OSError,ValueError,RuntimeError,KeyError,IndexError) as exc:
        local={"error":type(exc).__name__}
        lines.append("PC • Check failed. Verify free space and extract the whole project again." if en else
                     "PC • Échec du test. Vérifier l’espace libre et extraire à nouveau le projet complet.")
    nintendo.check_stop(stop)
    probe=device_check(r,adb,folders,stop) if usb_requested else {"state":"not_requested"}
    if "platforms" in probe:
        names=", ".join(r.NAMES[s] for s in probe["platforms"]) or "—"
        label="visible folders" if en else "dossiers visibles"
        lines.append(f'USB • {probe["visible"]}/{probe["folders"]} {label} • {names}')
    lines.append(_MESSAGES[probe["state"]][int(en)])
    record={"schema":1,"version":r.VERSION,"synthetic":local,"usb":probe,"gameplay_tested":False}
    out.mkdir(parents=True,exist_ok=True)
    file=out/("check-"+uuid.uuid4().hex[:12]+".json")
    r.safe_output(out,file)
    with file.open("x",encoding="utf-8") as f:
        json.dump(record,f,indent=2)
    ok="error" not in local and probe["state"] in ("not_requested","detected")
    return ok,"\n".join(lines),file


def cli(r,argv):
    from cli_language import CLI
    c=CLI(argv,default="en")
    p=c.parser(description=c.choose("Tester le programme avec des fichiers fictifs et vérifier la connexion USB sur demande.",
                                    "Test the app on synthetic data and optionally check the USB connection."))
    p.add_argument("--out","--sortie",required=True)
    p.add_argument("--folder","--dossier",help=c.choose("Dossier Android à vérifier par USB sans lancer de jeu.",
                                                      "Check this Android folder over USB without launching a game."))
    p.add_argument("--adb",default="")
    a=p.parse_args(argv)
    do_usb=a.folder is not None
    adb=r.find_tool("adb",a.adb) if do_usb else None
    ok,summary,path=run(r,Path(a.out).expanduser().resolve(),a.lang,usb_requested=do_usb,adb=adb,folders=a.folder or "")
    print(summary)
    print(path)
    if not ok:
        raise SystemExit(2)
