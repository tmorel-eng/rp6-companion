"""Contrôle facultatif par USB. Aucune commande root, aucun réglage système modifié."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import time
import uuid
from nintendo import check_stop, filehash

FOLDER = "/sdcard/RP6_Test"
TRANSFER = {".wua",".wux",".wud",".nsz",".xcz",".xci",".nsp",".rvz",".chd",".cso"}
PATTERN = r"(?:[a-zA-Z][a-zA-Z0-9_]*\.)+[A-Za-z][A-Za-z0-9_]*"
EMUS = re.compile("aenu|aps3e|eden|cemu|dolphin|suyu|yuzu|retroarch|aether|nethersx|ppsspp|duckstation|azahar|vita3k|rpcs3|armsx3|melonds|flycast|sudachi|citra|redream|mupen|drastic|emuco",re.I)

def package(value):
    if not re.fullmatch(PATTERN,value) or len(value)>180:
        raise ValueError("Nom de paquet Android invalide. Utiliser Détecter.")
    return value

def number(pattern, text):
    hit = re.search(pattern,text,re.M)
    return int(hit.group(1)) if hit else None

def memory(system, app):
    data = {}
    for key in ("MemTotal","MemAvailable"):
        value=number(r"^"+key+r":\s*(\d+)", system)
        data[key+"_Mio"] = None if value is None else round(value/1024,1)
    pss=number(r"TOTAL PSS:\s*(\d+)",app)
    if pss is None:
        pss=number(r"^\s*TOTAL\s+(\d+)",app)
    data["PSS_Mio"] = None if pss is None else round(pss/1024,1)
    return data

def _render_process(pkg):
    # Source : aenu1/aps3e, app/src/main/AndroidManifest.xml (EmulatorActivity).
    if re.fullmatch(r"aenu\.aps3e(?:\.[A-Za-z0-9_]+)*",pkg):
        return pkg+":emu"
    return None

def _exit_entries(raw,pkg):
    # Les numéros d'ordre ne sont pas stables. Ne jamais journaliser la sortie brute.
    allowed={pkg,_render_process(pkg)}
    found=set()
    for chunk in re.split(r"ApplicationExitInfo\s+#\d+\s*:?",raw)[1:]:
        proc=re.search(r"\bprocess=([^\s,}]+)",chunk)
        timestamp=re.search(r"timestamp=([^\r\n]*?)\s+pid=",chunk)
        pid=number(r"\bpid=(\d+)",chunk)
        reason=number(r"\breason=(\d+)",chunk)
        if proc and proc.group(1) in allowed and timestamp and pid and reason is not None:
            found.add((timestamp.group(1),pid,proc.group(1),reason))
    return found

def exits(raw,pkg):
    return {(ts,pid,code) for ts,pid,_,code in _exit_entries(raw,pkg)}

def _history_available(text):
    if re.search(r"permission denial|permission denied|unknown command|not found|securityexception",text,re.I):
        return False
    return bool(re.search(r"ACTIVITY MANAGER PROCESS EXIT INFO|ApplicationExitInfo\s+#|Historical Process Exit",text,re.I))

def _process_ids(text):
    return {int(pid) for pid in text.split() if re.fullmatch("[1-9][0-9]{0,8}",pid)}

def frame(data):
    """Petit échantillon de la zone centrale. Refuse les formats de pixel inconnus."""
    if len(data)<16: return None
    w,h,fmt=struct.unpack_from("<III",data)
    offset=len(data)-4*w*h
    if not (fmt in (1,2) and 100<=w<=8192 and 100<=h<=8192 and offset in (12,16,20,24)):
        return None
    sample=bytearray()
    for y in range(2,18):
        for x in range(4,28):
            i=offset+4*((h*y//20)*w+w*x//32)
            sample.append(max(data[i:i+3]))
    return sum(v<18 for v in sample)/len(sample)>.98,hashlib.sha256(sample).digest()

def _front(raw,pkg):
    lines=[x for x in raw.splitlines() if re.search(r"(?:mResumedActivity|topResumedActivity|ResumedActivity|mCurrentFocus)\s*[:=]",x)]
    if not lines:
        return None,None
    for line in lines:
        m=re.search(r"(?<![\w.])"+re.escape(pkg)+r"/([\w.$]+)",line)
        if m:
            return True,m.group(1).split(".")[-1]
    return False,None

def foreground(raw,pkg):
    return _front(raw,pkg)[0]

def classify(samples,reasons,started,interrupted,static):
    labels={3:"fermeture pour manque de mémoire",4:"plantage de l’application",5:"plantage natif",6:"application sans réponse"}
    findings=[labels[r] for r in sorted(set(reasons)) if r in labels]
    if any(r not in labels for r in reasons):
        findings.append("fin de processus Android détectée, cause à vérifier")
    if interrupted: findings.append("observation interrompue")
    if started and samples and not samples[-1]["actif"]:
        findings.append("processus disparu")
    if not started: findings.append("jeu non observé au premier plan")
    elif samples and samples[-1]["visible"] is not True:
        findings.append("application hors premier plan ou visibilité inconnue")
    if len(samples)>=4 and all(s["noir"] is True for s in samples[-4:]):
        findings.append("image noire possible, chargement à vérifier")
    elif static>=4:
        findings.append("image fixe possible, menu ou pause à vérifier")
    if started and len([s for s in samples if s["visible"]])<3:
        findings.append("observation trop courte")
    return " · ".join(findings) if findings else "Aucun incident détecté pendant l'observation. Jeu à valider manuellement."

class Device:
    def __init__(self,adb):
        if not adb: raise ValueError("ADB introuvable. Indiquer adb.exe dans Utilitaires.")
        self.adb=str(adb)

    def call(self,*args,raw=False,optional=False,timeout=12):
        try:
            p=subprocess.run([self.adb,"-d",*args],capture_output=True,timeout=timeout,
                             creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        except subprocess.TimeoutExpired as exc:
            if optional: return b"" if raw else ""
            raise RuntimeError("ADB ne répond pas. Vérifier la connexion USB.") from exc
        if p.returncode:
            if optional: return b"" if raw else ""
            raise RuntimeError("ADB — "+p.stderr.decode("utf8","replace").strip()[:230]+" Vérifier le câble et l'autorisation USB.")
        return p.stdout if raw else p.stdout.decode("utf8","replace").strip()

    def detect(self):
        if self.call("get-state")!="device": raise RuntimeError("Connecter une seule Retroid par USB et accepter l'autorisation.")
        return sorted(x[8:] for x in self.call("shell","pm","list","packages").splitlines()
                      if x.startswith("package:") and re.fullmatch(PATTERN,x[8:]) and EMUS.search(x[8:]))

    def prepare(self):
        self.call("shell","mkdir","-p",FOLDER)
        if self.call("shell","readlink","-f",FOLDER) not in (FOLDER,"/storage/emulated/0/RP6_Test","/mnt/user/0/primary/RP6_Test"):
            raise ValueError("Emplacement du dossier de test non reconnu. Utiliser l'observation manuelle.")

    def hash(self,remote):
        value=self.call("shell","sha256sum",remote,timeout=1800).split()
        if not value or not re.fullmatch("[0-9a-f]{64}",value[0]):
            raise RuntimeError("SHA-256 indisponible sur la console.")
        return value[0]

    def transfer(self,src,stop,say):
        if not src.is_file() or src.suffix.lower() not in TRANSFER or not src.stat().st_size:
            raise ValueError("Choisir un fichier de jeu pris en charge. PS3 et Switch 2 en mode observation uniquement.")
        self.prepare()
        rows=self.call("shell","df","-k","/sdcard").splitlines()
        cols=rows[-1].split() if rows else []
        if len(cols)<5 or not cols[3].isdigit() or int(cols[3])*1024<src.stat().st_size+1024**3:
            raise ValueError("Espace interne insuffisant ou indéterminé. Marge requise de 1 Gio.")
        name="RP6auto_"+uuid.uuid4().hex+src.suffix.lower()
        remote=FOLDER+"/"+name
        if name in self.call("shell","ls","-a",FOLDER).splitlines():
            raise FileExistsError(remote)
        say("Calcul SHA-256 sur le PC…")
        digest=filehash(src,stop)
        check_stop(stop)
        say("Copie temporaire → "+remote+" . En cas d'interruption, contrôler cette copie dans Fichiers.")
        self.call("push","-Z",str(src.resolve()),remote,timeout=5400)
        if self.hash(remote)!=digest: raise ValueError("Copie USB non vérifiée. Aucune tentative de lancement.")
        return name,digest

    def cleanup(self,receipt):
        name,digest=receipt
        if not re.fullmatch(r"RP6auto_[0-9a-f]{32}\.[a-z0-9]{3}",name) or Path(name).suffix not in TRANSFER:
            raise ValueError("Nom non généré par cet outil")
        self.prepare()
        remote=FOLDER+"/"+name
        if digest!=self.hash(remote): raise ValueError("Copie modifiée, suppression refusée")
        self.call("shell","rm",remote)

    def launch(self,pkg,name):
        if not re.fullmatch(r"RP6auto_[0-9a-f]{32}\.[a-z0-9]{3}",name):
            raise ValueError("Nom USB invalide")
        uri="content://com.android.externalstorage.documents/tree/primary%3ARP6_Test/document/primary%3ARP6_Test%2F"+name
        action="android.nfc.action.TECH_DISCOVERED" if "eden" in pkg.lower() else "android.intent.action.VIEW"
        msg=self.call("shell","am","start","-W","-a",action,"-d",uri,"-p",package(pkg),optional=True,timeout=20)
        return "Status: ok" in msg and "Error" not in msg

    def observe(self,pkg,out,seconds,label,screen,stop,say,src=None,receipt=lambda obj:None,game_key=""):
        """Observation ponctuelle. game_key est une association locale déclarative.

        L'activité d'émulation d'aPS3e vit dans le processus :emu. Ni son
        apparition ni un menu actif ne suffisent à valider un jeu.
        """
        package(pkg)
        if not 15<=seconds<=1800: raise ValueError("Durée attendue de 15 à 1800 secondes.")
        out.mkdir(parents=True,exist_ok=True)
        if not self.call("shell","pm","path",pkg,optional=True).startswith("package:"):
            raise ValueError("Émulateur absent ou accès Android refusé")
        info=self.call("shell","dumpsys","package",pkg,optional=True)
        version=re.search(r"versionName=([^\s]+)",info)
        render=_render_process(pkg)
        model=self.call("shell","getprop","ro.product.model",optional=True)
        if not re.fullmatch(r"[\w .()+/-]{1,96}",model): model=None
        def history():
            return self.call("shell","dumpsys","activity","exit-info",pkg,optional=True)
        item=None
        if src and re.search("aps3e|rpcs3|sx2a|eden[._-]nx2|armsx3",pkg,re.I):
            raise ValueError("Pour PS3 et Switch 2, laisser la case de transfert décochée.")
        if src:
            item=self.transfer(src,stop,say)
            receipt(item)
        check_stop(stop)
        previous=history()
        if item:
            launched=self.launch(pkg,item[0])
            say("Demande transmise. Vérifier le jeu à l'écran." if launched else "Lancement automatique indisponible, ouvrir le jeu manuellement.")
        say("Ouvre le jeu sur la console maintenant. Attente du premier plan pendant 60 s au maximum.")
        start=None
        limit=time.monotonic()+60
        samples=[]
        entered=False
        seen_renderer=False
        lost_renderer=False
        menu_after_render=False
        was_menu=False
        was_hidden=False
        last_renderer_pids=set()
        same=missing=0
        last=None
        error=""
        try:
            while not stop() and time.monotonic()<limit:
                foreground_info=self.call("shell","dumpsys","activity","activities",optional=True)
                visible,activity=_front(foreground_info,pkg)
                if visible is None:
                    visible,activity=_front(self.call("shell","dumpsys","window","windows",optional=True),pkg)
                main_pids=_process_ids(self.call("shell","pidof",pkg,optional=True))
                render_pids=set()
                in_game=False
                in_menu=False
                if render:
                    render_pids=_process_ids(self.call("shell","pidof",render,optional=True))-main_pids
                    in_game=activity=="EmulatorActivity"
                    in_menu=activity in {"MainActivity","QuickStartActivity"}
                    if seen_renderer and not render_pids and not in_game:
                        lost_renderer=True
                    if last_renderer_pids and render_pids and not last_renderer_pids.intersection(render_pids):
                        lost_renderer=True
                    if in_menu and (entered or seen_renderer):
                        menu_after_render=True
                    was_menu |= in_menu
                    if render_pids:
                        last_renderer_pids=render_pids
                        seen_renderer=True
                    if in_game and not entered:
                        entered=True
                        limit=time.monotonic()+seconds
                        say("Écran d’émulation aPS3e observé. Vérifier le lancement du jeu.")
                running=bool(main_pids or render_pids or visible)
                if start is None and (visible or render_pids):
                    start=time.monotonic()
                    limit=start+seconds
                if start is not None:
                    # Utiliser le nom du processus de rendu, sans additionner sa
                    # mémoire et celle du menu. Les processus ne sont pas tous
                    # exposés sur chaque version d'Android.
                    target=render if render and (render_pids or in_game) else pkg
                    row=memory(self.call("shell","cat","/proc/meminfo"),
                               self.call("shell","dumpsys","meminfo",target,optional=True) if running else "")
                    row.update(s=round(time.monotonic()-start,1),actif=running,visible=visible,noir=None,
                               pss_cible=target if running else None,
                               rendu_visible=in_game if render else None,
                               processus_rendu_vu=bool(render_pids) if render else None)
                    if visible is False:
                        was_hidden=True
                    scan=screen and visible and (not render or in_game)
                    check=frame(self.call("exec-out","screencap",raw=True,optional=True)) if scan else None
                    if check:
                        row["noir"],mark=check
                        same=same+1 if mark==last else 1
                        last=mark
                    else: last,same=None,0
                    samples.append(row)
                    missing=0 if running else missing+1
                    say(f'{row["s"]} s  ·  RAM disponible {row["MemAvailable_Mio"]} Mio  ·  PSS {target} {row["PSS_Mio"]} Mio  ·  premier plan {visible}')
                    if missing>=2: break
                for _ in range(40 if start is not None else 10):
                    if stop() or time.monotonic()>=limit: break
                    time.sleep(.1)
        except (RuntimeError,OSError) as exc: error=str(exc)
        now=history()
        history_ok=_history_available(previous) and _history_available(now)
        events=_exit_entries(now,pkg)-_exit_entries(previous,pkg) if history_ok else set()
        reasons=sorted(x[-1] for x in events)
        render_reasons=sorted(x[-1] for x in events if x[2]==render)
        interrupted=stop() or bool(error)
        status=classify(samples,reasons,start is not None,interrupted,same)
        flags=[]
        if render:
            if not entered:
                if render_reasons or lost_renderer:
                    flags.append("arrêt possible du processus d’émulation avant observation de l’écran du jeu")
                elif was_menu:
                    flags.append("menu aPS3e observé sans passage confirmé à l’écran d’émulation")
                else:
                    flags.append("écran d’émulation aPS3e non observé")
            if menu_after_render:
                flags.append("retour possible au menu aPS3e pendant l’essai")
            if lost_renderer:
                flags.append("processus de rendu disparu, remplacé ou inaccessible")
        if was_hidden and samples[-1]["visible"] is True:
            flags.append("sortie temporaire du premier plan")
        if flags:
            if status.startswith("Aucun incident"):
                status="Aucun incident système confirmé." if not (lost_renderer or menu_after_render or was_menu) else ""
            status=" · ".join(filter(None,[*flags,status,"Essai non concluant."]))
        mem=[s["MemAvailable_Mio"] for s in samples if s["MemAvailable_Mio"] is not None]
        pss=[s["PSS_Mio"] for s in samples if s["PSS_Mio"] is not None]
        render_pss=[s["PSS_Mio"] for s in samples if render and s["pss_cible"]==render and s["PSS_Mio"] is not None]
        total=next((s["MemTotal_Mio"] for s in samples if s["MemTotal_Mio"] is not None),None)
        result=dict(essai=label[:180],paquet=pkg,version=version.group(1) if version else None,
                    game_key=game_key if isinstance(game_key,str) else "",
                    modele_android=model,ram_totale_mio=total,jeu_valide=False,
                    rendu_observe=entered if render else None,retour_menu_possible=menu_after_render if render else None,
                    processus_rendu_observe=seen_renderer if render else None,
                    processus_rendu_perdu=lost_renderer if render else None,
                    codes_sortie_rendu=render_reasons,pss_rendu_max_mio=max(render_pss,default=None),
                    fichier=src.name if src else None,copie=item[0] if item else None,
                    bilan=status,erreur=error,codes_sortie_android=reasons,historique_accessible=history_ok,
                    ram_disponible_min_mio=min(mem,default=None),pss_max_mio=max(pss,default=None),
                    images_analysees=sum(s["noir"] is not None for s in samples),mesures=samples,
                    a_verifier=["bon jeu chargé","menus","son","commandes","partie","sauvegarde et rechargement"])
        path=out/("diagnostic-"+time.strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:6]+".json")
        with path.open("x",encoding="utf-8") as f: json.dump(result,f,ensure_ascii=False,indent=2)
        say(status+"  ·  "+str(path))
        if error: say(error)
        if screen and not result["images_analysees"]: say("Analyse visuelle indisponible.")
        if 3 in render_reasons: say("Essai possible si fermeture à la compilation — limiter uniquement les tâches de compilation LLVM à 2.")
        return result
