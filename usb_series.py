"""Guided, read-only inventory and bounded Android launch requests.

Each launch needs a live inventory. No path is taken from a saved report.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
import io
from pathlib import PurePosixPath
import re
import shlex
import time
import uuid

import atelier
import bibliotheque as lib
import collection_rp6
import conseils
import diagnostic_usb as usb
import device_rp6
import identification as ids
import i18n
import lanceurs_usb as launch
from nintendo import check_stop

@dataclass(frozen=True)
class Live:
    dev: usb.Device = field(repr=False)
    roots: tuple[str,...]
    games: list[dict]
    rows: list
    stamps: dict[str,str]

@dataclass(frozen=True)
class Request:
    index: int
    package: str=""
    root: str=""
    reason: str=""

def _stamp(dev,path):
    raw=dev.call("shell","stat","-c","%s:%Y",shlex.quote(path),optional=True)
    return raw if re.fullmatch(r"[1-9][0-9]{0,18}:[0-9]{1,14}",raw) else ""

def _header(dev,g,stamp=""):
    ext=PurePosixPath(g["path"]).suffix.lower()
    if ext not in {".ps3",".iso",".wbfs",".gcm",".rvz",".wia",".nds",".gba"}: return
    size={".ps3":64,".wbfs":65664}.get(ext,216)
    length=int(stamp.partition(":")[0]) if stamp else None
    if ext==".ps3" and length is not None and length>size: return
    # Unlike adb shell, exec-out quotes each argument after the command.
    # Its stream may also contain a remote diagnostic on read failure.
    data=dev.call("exec-out","head","-c",str(size),g["path"],raw=True,optional=True)
    if not data or len(data)>size or data.startswith(b"head: "): return
    if length is not None and len(data)!=min(size,length): return
    if ext==".ps3":
        try: gid=ids.normalize("ps3",data.decode("ascii"))
        except UnicodeError: return
        hit=("ps3",gid,None)
    elif ext in {".nds",".gba"}:
        pos=12 if ext==".nds" else 172
        hit=(ext[1:],ids.normalize(ext[1:],data[pos:pos+4].decode("ascii","replace")),None)
    else:
        hit=ids.nintendo_disc(io.BytesIO(data),ext)
    if not hit or not hit[1] or g["kind"]: return
    system,code,rev=hit
    if g["system"] not in {"?",system} or (g["gid"] and g["gid"]!=code):
        g.update(gid="",kind="conflit",identity="Conflit à vérifier")
        g["notes"].append("Identifiants ou consoles contradictoires. Profil par titre suspendu.")
    else:
        g.update(system=system,gid=code,identity="Métadonnées",revision=rev,notes=[])

def inventory(r,device,folders,out,stop,say):
    serial=device.call("get-serialno")
    if serial.lower() in {"unknown","null","none",""}: raise ValueError("Identifiant USB invalide.")
    dev=usb.Device(device.adb,serial=serial)
    roots=tuple(dict.fromkeys(lib.remote_folder(x) for x in folders.split(";") if x.strip()))
    rows=lib.catalog(r,dev,folders,out,stop,say)
    stamps={}
    games=atelier.from_usb(r,rows)
    for i,g in enumerate(games):
        check_stop(stop)
        path=g["path"]
        if path!=rows[i][-1] or any(ord(c)<32 for c in path) or "\ufffd" in path:
            g["kind"]="conflit"
            stamp=""
        else:
            stamp=_stamp(dev,path)
            if stamp: _header(dev,g,stamp)
        if stamp: stamps[path]=stamp
        g["game_key"]=ids.hashkey("live-usb",serial,path,stamp or uuid.uuid4().hex,g["system"],g["gid"],g["revision"])
        rows[i]=(rows[i][0],r.NAMES[g["system"]],*rows[i][2:])
        if (i+1)%10==0: say(f"USB · {i+1}/{len(games)}")
    check_stop(stop)
    if dev.call("get-state")!="device": raise RuntimeError("Connexion USB interrompue.")
    decorated=collection_rp6.save(r,out,"USB",games)
    return Live(dev,roots,decorated,rows,stamps)

def _args(game,pkg,root):
    if game["kind"]: raise ValueError("Contenu additionnel ou identification ambiguë.")
    if game["system"]=="ps3" and game["identity"]!="Métadonnées":
        raise ValueError("Raccourci PS3 non vérifié.")
    return launch.command(game["system"],pkg,game["path"],root,game["gid"])

def _already(history,dev,pkg,versions,seconds,screen):
    if not history or history[0][1]!="usb": return False
    data=history[0][2]
    if (data.get("etat_observation")!="observe" or data.get("paquet")!=pkg
        or data.get("lancement_accepte") is not True or data.get("deja_au_premier_plan") is not False
        or data.get("interrompu") is not False or data.get("codes_sortie_android")!=[]
        or data.get("rendu_observe") is not True or data.get("retour_menu_possible") is not False
        or data.get("premier_plan_observe") is not True or data.get("historique_accessible") is not True):
        return False
    duration=data.get("duree_observee_s")
    if type(duration) not in (int,float) or not duration>=seconds: return False
    # The initial emulator menu may occupy part of the total elapsed time.
    # Resume only when the emulation activity itself got a full observation.
    samples=data.get("mesures")
    if not isinstance(samples,list) or not all(isinstance(s,dict) for s in samples): return False
    focused=[s for s in samples if s.get("rendu_visible") is True and s.get("visible") is True]
    if len(focused)<3: return False
    delay=focused[0].get("s")
    if type(delay) not in (int,float) or not 0<=delay<=duration or round(duration-delay,1)<seconds: return False
    if screen and (not data.get("images_analysees") or not any(type(s.get("noir")) is bool for s in focused)):
        return False
    if not data.get("firmware"): return False
    if "firmware" not in versions:
        versions["firmware"]=device_rp6.identity(dev)["firmware"]
    if data["firmware"]!=versions["firmware"]: return False
    if pkg not in versions:
        versions[pkg]=usb._app_version(dev.call("shell","dumpsys","package",pkg,optional=True),pkg)
    name,code=versions[pkg]
    return bool(name and code is not None and (name,code)==(data.get("version"),data.get("version_code")))

def plan(live,indices,out,seconds,screen=False,resume=False,prefer="",stop=lambda:False):
    if not isinstance(live,Live): raise ValueError("Relire la bibliothèque USB.")
    if not 15<=seconds<=1800: raise ValueError("Durée attendue de 15 à 1800 secondes.")
    available=set(live.dev.detect())
    prefs=usb.package(prefer) if prefer else ""
    history=conseils.records(out) if resume else {}
    versions={}
    result=[]
    for i in dict.fromkeys(indices):
        check_stop(stop)
        if type(i)!=int or not 0<=i<len(live.games): raise ValueError("Sélection incorrecte.")
        g=live.games[i]
        try:
            path=g["path"]
            if path not in live.stamps: raise ValueError("Fichier inaccessible ou vide.")
            roots=[d for d in live.roots if path.startswith(d+"/")]
            if len(roots)!=1: raise ValueError("Utiliser un seul dossier autorisé par jeu.")
            choices=[p for p in launch.packages(g["system"]) if p in available]
            if not choices: raise ValueError("Lanceur absent ou non pris en charge.")
            if len(choices)>1 and prefs not in choices: raise ValueError("Plusieurs émulateurs possibles. Choisir le paquet.")
            pkg=prefs if prefs in choices else choices[0]
            _args(g,pkg,roots[0])
            if _already(history.get(g["game_key"]),live.dev,pkg,versions,seconds,screen):
                raise ValueError("Déjà observé avec cette version.")
            result.append(Request(i,pkg,roots[0]))
        except ValueError as exc:
            result.append(Request(i,reason=str(exc)))
    return result

def _idle(dev,packages,wait,stop,say):
    deadline=time.monotonic()+wait
    shown=False
    while True:
        check_stop(stop)
        raw=dev.call("shell","dumpsys","activity","activities")
        # Never replace an active game, even if it is in a different emulator.
        front=[usb.foreground(raw,p) for p in packages]
        active=[p for p in packages if re.search(r"ActivityRecord\{[^}\n]*?\s"+re.escape(p)+r"/",raw)]
        if packages and not active and all(v is False for v in front): return True
        if not shown:
            say("Fermer le jeu et revenir à l’accueil Android pour continuer.")
            if active:
                say("Après sauvegarde et fermeture du jeu, retirer la tâche des applications récentes.")
                say(", ".join(sorted(active)))
        shown=True
        if time.monotonic()>=deadline: return False
        time.sleep(.5)

def run(r,live,requests,out,seconds,screen,stop,say,wait=120,lang="en"):
    """No root, forced stop, key event, permission change, file transfer or deletion."""
    if not isinstance(live,Live) or not 15<=seconds<=1800 or not 0<=wait<=600:
        raise ValueError("Paramètres de série invalides.")
    out.mkdir(parents=True,exist_ok=True)
    dev=live.dev
    packages=set(dev.detect())
    report=out/("serie-"+lib.tag()+".csv")
    completed=0
    with report.open("x",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f,delimiter=";")
        writer.writerow(["Game","Platform","File","Package","Version","Observation","Seconds","Foreground PSS peak (MiB)","RAM min (MiB)","Review",
                         "Model","Android","Firmware","Security patch","Version code","Android exit codes",
                         "Exit history available","Foreground PSS median (MiB)","Frame source",
                         "Estimated Android frames/s (game FPS may differ)","Sampled intervals",
                         "Sampled time (s)","P95 interval (ms)","Run ID",
                         "Android thermal peak (0-6)","Android thermal samples",
                         "CPU thermal peak (0-6)","GPU thermal peak (0-6)",
                         "Battery peak (°C)","Battery temperature samples",
                         "Battery first (°C)","Battery last (°C)","Battery first (%)","Battery last (%)",
                         "External power observed","Charging observed","Initial panel Hz","Battery saver"])
        def log(g,item,result):
            vals=[g["title"],g["system"],g["path"],item.package,result.get("version"),
                  result.get("etat_observation","skipped"),result.get("duree_observee_s"),
                  result.get("pss_premier_plan_max_mio"),result.get("ram_disponible_premier_plan_min_mio"),
                  i18n.text(result.get("bilan",item.reason),lang),
                  result.get("modele_android"),result.get("version_android"),result.get("firmware"),
                  result.get("correctif_android"),result.get("version_code"),
                  ", ".join(map(str,result.get("codes_sortie_android",[]))),result.get("historique_accessible"),
                  result.get("pss_premier_plan_mediane_mio"),result.get("cadence_source"),result.get("cadence_ips"),
                  result.get("cadence_intervalles"),result.get("cadence_duree_s"),result.get("cadence_p95_ms"),
                  result.get("run_id"),result.get("thermique_max"),result.get("thermique_echantillons"),
                  result.get("thermique_cpu_max"),result.get("thermique_gpu_max"),
                  result.get("batterie_max_c"),result.get("batterie_echantillons"),
                  result.get("batterie_debut_c"),result.get("batterie_fin_c"),
                  result.get("batterie_debut_pct"),result.get("batterie_fin_pct"),
                  result.get("alimentation_externe"),result.get("batterie_en_charge"),
                  (result.get("display_mode") or {}).get("hz"),result.get("low_power")]
            writer.writerow([r.csvsafe(x) for x in vals])
            f.flush()
        for item in requests:
            g=live.games[item.index]
            if item.reason: log(g,item,{})
        for item in requests:
            if stop(): break
            if item.reason: continue
            g=live.games[item.index]
            pkg=item.package
            try:
                if item.root not in live.roots or pkg not in packages:
                    raise ValueError("Relire la bibliothèque USB.")
                args=_args(g,pkg,item.root)
                if not _idle(dev,packages,wait,stop,say):
                    log(g,item,dict(bilan="Émulateur actif ou premier plan inconnu"))
                    break
                stamp=_stamp(dev,g["path"])
                if not stamp or live.stamps.get(g["path"])!=stamp:
                    log(g,item,dict(bilan="Fichier absent ou modifié"))
                    continue
                if g["system"]=="ps3":
                    probe=ids.game("ps3",g["path"])
                    _header(dev,probe,stamp)
                    if probe["identity"]!="Métadonnées" or probe["gid"]!=g["gid"]:
                        log(g,item,dict(bilan="Raccourci PS3 modifié"))
                        continue
                def open_game():
                    if stop() or not _idle(dev,packages,0,stop,say): return False
                    return launch.accepted(dev.call(*args,timeout=35,optional=True),pkg)
                say("▶ "+g["title"]+" · "+pkg)
                result=dev.observe(pkg,out,seconds,g["title"],screen,stop,say,
                                   game_key=g["game_key"],launch_action=open_game,wait_seconds=40)
                log(g,item,result)
                say(device_rp6.summary(result,lang))
                if result.get("lancement_accepte") is True and not result.get("interrompu"): completed+=1
                if result.get("interrompu") or stop(): break
            except InterruptedError: break
            except (ValueError,RuntimeError,OSError) as exc:
                log(g,item,dict(bilan=str(exc)))
                say(str(exc))
                break
    say(str(report))
    return report,completed

def cli(r,argv):
    from cli_language import CLI
    cli=CLI(argv,default="en")
    pick=cli.choose
    p=cli.parser(description=pick("Préparer ou lancer des essais USB sur les jeux déjà présents sur Android.",
                                  "Preview or run guided USB tests on an existing Android games folder."))
    p.add_argument(*cli.aliases("--dossier","--folder"),dest="folder",required=True,
                   help=pick("Dossier autorisé dans l’émulateur, par exemple /sdcard/ROMs",
                             "Exact folder granted to the emulator, e.g. /sdcard/ROMs"))
    p.add_argument(*cli.aliases("--sortie","--out"),dest="out",required=True)
    p.add_argument("--adb",default="")
    p.add_argument(*cli.aliases("--filtre","--filter"),dest="filter",default="",
                   help=pick("Texte à retrouver dans le chemin","Substring in the file path"))
    p.add_argument("--package",default="",help=pick("Paquet préféré si plusieurs émulateurs sont installés",
                                                 "Preferred installed package if several are available"))
    p.add_argument("--seconds",type=int,default=60,help=pick("Secondes par jeu (15 à 1800)","Seconds per game (15 to 1800)"))
    p.add_argument("--limit",type=int,default=1,help=pick("Nombre maximal de lancements, 1 par défaut","Maximum launches, default 1"))
    p.add_argument("--resume",action="store_true",help=pick("Ignorer les essais terminés avec les mêmes versions de l’émulateur et du micrologiciel",
                                                         "Skip completed tests with matching firmware and emulator versions"))
    p.add_argument("--screen",action="store_true",help=pick("Analyser la luminosité en mémoire pendant les essais",
                                                        "Sample screen brightness in memory during tests"))
    p.add_argument("--run",action="store_true",help=pick("Demander les lancements. Sans cette option, seul l’inventaire est lu.",
                                                     "Send launch requests. Without this option, only read the library."))
    a=p.parse_args(argv)
    if a.limit<1 or not 15<=a.seconds<=1800:
        p.error(pick("Indiquer au moins 1 lancement et entre 15 et 1800 secondes.","Expected --limit >= 1 and --seconds 15..1800"))
    from pathlib import Path
    out=Path(a.out).expanduser().resolve()
    say=lambda s:print(i18n.text(s,a.lang))
    dev=usb.Device(r.find_tool("adb",a.adb))
    live=inventory(r,dev,a.folder,out,lambda:False,say)
    indexes=[i for i,g in enumerate(live.games) if a.filter.casefold() in g["path"].casefold()]
    items=plan(live,indexes,out,a.seconds,a.screen,a.resume,a.package)
    selected=[]
    for req in items:
        if not req.reason and len(selected)>=a.limit: continue
        if not req.reason: selected.append(req)
        print(live.games[req.index]["path"],"→",i18n.text(req.reason,a.lang) or req.package)
    if a.run and selected:
        _,count=run(r,live,selected,out,a.seconds,a.screen,lambda:False,say,lang=a.lang)
    if live.games or (out/"collection"/"PC.json").is_file():
        atelier.build(r,collection_rp6.load(r,out),out,say,lang=a.lang)
    skipped=any(x.reason and x.reason!="Déjà observé avec cette version." for x in items)
    if a.run and (not items or skipped or (selected and count<len(selected))): raise SystemExit(2)
