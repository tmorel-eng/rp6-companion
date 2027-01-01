"""Optional USB observation without root, system changes or forced app stops.

The on-disk report keeps stable French keys and labels. The presentation layer
can render the labels in English without rewriting the user's observations.
See SOURCES-USB.md for semantics, sources and limitations.
"""
from __future__ import annotations
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import shlex
from statistics import median
import struct
import subprocess
import time
import uuid

import device_rp6
import telemetry
from identification import hashkey
from lanceurs_usb import accepted
from nintendo import check_stop, filehash

FOLDER = "/sdcard/RP6_Test"
TRANSFER = {".wua",".wux",".wud",".nsz",".xcz",".xci",".nsp",".rvz",".chd",".cso"}
PATTERN = r"(?:[a-zA-Z][a-zA-Z0-9_]*\.)+[A-Za-z][A-Za-z0-9_]*"
EMUS = re.compile("aenu|aps3e|eden|cemu|dolphin|suyu|yuzu|retroarch|aether|nethersx|ppsspp|duckstation|azahar|lime3ds|vita3k|rpcs3|armsx3|melonds|flycast|sudachi|citra|redream|mupen|drastic|emuco",re.I)

def package(value):
    if not re.fullmatch(PATTERN,value) or len(value)>180:
        raise ValueError("Nom de paquet Android invalide. Utiliser Détecter.")
    return value

def number(pattern, text):
    hit = re.search(pattern,text,re.M)
    return int(hit.group(1)) if hit and len(hit.group(1))<=19 else None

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

def _process_memory(text,target,pids):
    """Only keep a single process whose reported name and PID match."""
    headers=re.findall(r"MEMINFO in pid (\d+) \[([^\]\r\n]+)\]",text)
    if headers:
        if len(headers)!=1 or headers[0][1]!=target: return ""
        if pids and headers[0][0] not in {str(pid) for pid in pids}: return ""
    if len(re.findall(r"TOTAL PSS:",text))>1: return ""
    return text

def _app_version(text,pkg):
    # Some builds of dumpsys include sections for other packages.
    blocks=re.split(r"(?m)^\s*Package \[([^\]]+)\]",text)
    if len(blocks)>1:
        text=next((body for name,body in zip(blocks[1::2],blocks[2::2]) if name==pkg),"")
    ver=re.search(r"(?m)^\s*versionName=([^\r\n]{1,100})\r*$",text)
    code=number(r"^\s*versionCode=(\d{1,19})\b",text)
    name=ver.group(1).strip() if ver else ""
    if not name.isprintable() or name.casefold() in {"","null","none","unknown"}:
        name=None
    return name,code

def _render_process(pkg):
    # Source : aenu1/aps3e, app/src/main/AndroidManifest.xml (EmulatorActivity).
    if re.fullmatch(r"aenu\.aps3e(?:\.[A-Za-z0-9_]+)*",pkg):
        return pkg+":emu"
    return None

def _exit_entries(raw,pkg):
    # Indices change between snapshots. Never log the full dump.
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

def _timestamp(value):
    try:
        return datetime.strptime(value.replace("T"," "),"%Y-%m-%d %H:%M:%S.%f")
    except ValueError:
        return None

def _fresh_exits(previous,current,pkg,begin,end,elapsed,seen,visible):
    """Use the Android clock for both endpoints and for exit timestamps."""
    if not (_history_available(previous) and _history_available(current) and begin and end):
        return set(),False
    if end<begin or abs((end-begin).total_seconds()-elapsed)>5:
        return set(),False
    # Android may update a reason after the fact or renumber the entries.
    before={entry[:3] for entry in _exit_entries(previous,pkg)}
    events=set()
    reliable=True
    for event in _exit_entries(current,pkg):
        stamp,pid,proc,_=event
        if event[:3] in before: continue
        ts=_timestamp(stamp)
        if ts is None:
            reliable=False
            continue
        if not begin<=ts<=end: continue
        # aPS3e's emulator process can die before the first frame.
        pids=seen.get(proc,set())
        if proc==pkg and not visible: continue
        if pid not in pids and not (proc==_render_process(pkg) and visible and not pids):
            continue
        events.add(event)
    return events,reliable

def _process_ids(text):
    return {int(pid) for pid in text.split() if re.fullmatch("[1-9][0-9]{0,8}",pid)}

def frame(data):
    """Sample the central area of the frame. Reject unknown pixel formats."""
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
    # A resumed secondary window need not be the focused one.
    for tag in ("mCurrentFocus","topResumedActivity","mResumedActivity","ResumedActivity"):
        lines=re.findall(r"(?m)^\s*"+tag+r"\s*[:=]([^\r\n]*)",raw)
        if not lines: continue
        owners=[re.search(r"(?<![\w.])([\w.]+)/([\w.$]+)",s) for s in lines]
        if any(m is None for m in owners): return None,None
        components={m.groups() for m in owners}
        if len(components)!=1: return None,None
        owner,activity=components.pop()
        return (True,activity.split(".")[-1]) if owner==pkg else (False,None)
    return None,None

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

def _surface(raw, pkg, activity):
    """Select a single package/activity SurfaceView. Never forward a shell expression."""
    matches = []
    for line in raw.splitlines():
        # E.g. SurfaceView[org.example/.GameActivity](BLAST)#84
        if not re.fullmatch(r"SurfaceView[ A-Za-z0-9._/#():\[\]$@+-]{1,400}", line):
            continue
        component = re.search(r"[ \[(]([\w.]+)/([\w.$]+)", line)
        if component and component[1] == pkg and component[2].split(".")[-1] == activity:
            matches.append(line)
    blast = [line for line in matches if "(BLAST)" in line]
    candidates = blast or matches
    return candidates[0] if len(candidates) == 1 else None


def _present_times(raw):
    """SurfaceFlinger outputs a refresh period then triples in nanoseconds."""
    lines = raw.splitlines()
    if not lines or not re.fullmatch(r"[1-9][0-9]{0,9}", lines[0]):
        return []
    stamps = []
    for line in lines[1:]:
        cols = line.split()
        if len(cols) != 3 or not all(re.fullmatch(r"-?\d{1,19}", x) for x in cols):
            return []
        value = int(cols[1])
        if 0 < value < 2**63 - 1:
            stamps.append(value)
    return stamps


def _gfx_times(raw, target, pid):
    """Reject multi-window and unrelated profiles instead of combining them."""
    headers = re.findall(r"Graphics info for pid (\d+) \[([^\]]+)\]", raw)
    blocks = raw.split("---PROFILEDATA---")
    if headers != [(str(pid), target)] or len(blocks) != 3:
        return []
    rows = blocks[1].strip().splitlines()
    if not rows:
        return []
    keys = rows[0].strip(",").split(",")
    if keys.count("Flags") != 1 or keys.count("FrameCompleted") != 1:
        return []
    flag, end = keys.index("Flags"), keys.index("FrameCompleted")
    stamps = []
    for row in rows[1:]:
        fields = row.rstrip(",").split(",")
        if len(fields) != len(keys) or not re.fullmatch(r"-?\d{1,19}", fields[end]):
            return []
        value = int(fields[end])
        if fields[flag] == "0" and 0 < value < 2**63 - 1:
            stamps.append(value)
    return stamps


class _Cadence:
    """Compare consecutive foreground snapshots. Keep only sampled time differences."""
    def __init__(self):
        self.previous = None
        self.intervals = {"SurfaceFlinger": [], "gfxinfo": []}

    def poll(self, dev, pkg, activity, target, pids):
        previous, self.previous = self.previous, None
        if not activity or len(pids) != 1:
            return
        pid = next(iter(pids))

        def dump(*args):
            return dev.call("shell", "dumpsys", *args, optional=True, timeout=3)

        layer = _surface(dump("SurfaceFlinger", "--list"), pkg, activity)
        times = _present_times(dump("SurfaceFlinger", "--latency", shlex.quote(layer))) if layer else []
        if times:
            source = "SurfaceFlinger"
        else:
            layer = None
            source = "gfxinfo"
            times = _gfx_times(dump("gfxinfo", str(pid), "framestats"), target, pid)
        if not times or len(times) > 1024 or times != sorted(times):
            return
        key = source, target, pid, activity, layer
        self.previous = (key, times[-1])
        if not previous or previous[0] != key:
            return
        if times[-1] <= previous[1]:
            self.previous = previous
            return
        # The ring may have wrapped. Never bridge the gap to the old snapshot.
        fresh = sorted({t for t in times if t > previous[1]})
        if len(fresh) < 11:
            return
        span = fresh[-1] - fresh[0]
        if span < 250_000_000 or span > 20_000_000_000 or (len(fresh) - 1) * 1e9 / span > 500:
            return
        self.intervals[source].extend(b - a for a, b in zip(fresh, fresh[1:]))

    def metrics(self):
        for source, values in self.intervals.items():
            if values:
                count = len(values)
                seconds = sum(values) / 1e9
                p95 = sorted(values)[(95 * count - 1) // 100] / 1e6
                return dict(cadence_source=source, cadence_intervalles=count,
                            cadence_duree_s=round(seconds, 3), cadence_ips=round(count / seconds, 2),
                            cadence_p95_ms=round(p95, 2))
        return dict(cadence_source=None, cadence_ips=None, cadence_p95_ms=None,
                    cadence_intervalles=0, cadence_duree_s=0)


class Device:
    def __init__(self,adb,*,serial=None):
        if not adb: raise ValueError("ADB introuvable. Indiquer adb.exe dans Utilitaires.")
        self.adb=str(adb)
        self._selector=("-d",)
        if serial is not None: self._bind(serial)

    def _bind(self,serial):
        if (not isinstance(serial,str) or not re.fullmatch(r"[a-zA-Z0-9._-]{1,128}",serial)
                or serial.lower() in {"unknown","null","none"}):
            raise ValueError("Identifiant USB invalide.")
        self._selector=("-s",serial)

    def call(self,*args,raw=False,optional=False,timeout=12):
        # Manual observation, transfer and subsequent cleanup share this Device.
        # A new USB device replacing the original must never inherit its session.
        if self._selector==("-d",) and args[:1] in (("shell",),("push",),("exec-out",)):
            self._bind(self.call("get-serialno"))
        try:
            p=subprocess.run([self.adb,*self._selector,*args],capture_output=True,timeout=timeout,
                             stdin=subprocess.DEVNULL,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        except subprocess.TimeoutExpired:
            if optional: return b"" if raw else ""
            raise RuntimeError("ADB ne répond pas. Vérifier la connexion USB.") from None
        if p.returncode:
            if optional: return b"" if raw else ""
            msg="" if self._selector[0]=="-s" or args==("get-serialno",) else p.stderr.decode("utf8","replace").strip()[:230]
            raise RuntimeError("ADB — "+msg+" Vérifier le câble et l'autorisation USB.")
        if raw: return p.stdout
        # am start can return Status: ok on stdout and a rejection on stderr.
        data=p.stdout
        if args[:3]==("shell","am","start") and p.stderr:
            data+=b"\n"+p.stderr
        return data.decode("utf8","replace").strip()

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
        from retroid_audit import transfer_digest
        if not src.is_file() or src.suffix.lower() not in TRANSFER or not src.stat().st_size:
            raise ValueError("Choisir un fichier de jeu pris en charge. PS3 et Switch 2 en mode observation uniquement.")
        check_stop(stop)
        say("Calcul SHA-256 sur le PC…")
        proof=transfer_digest(src,stop)
        digest=filehash(src,stop) if proof is None else proof
        check_stop(stop)
        self.prepare()
        rows=self.call("shell","df","-k","/sdcard").splitlines()
        cols=rows[-1].split() if rows else []
        if len(cols)<5 or not cols[3].isdigit() or int(cols[3])*1024<src.stat().st_size+1024**3:
            raise ValueError("Espace interne insuffisant ou indéterminé. Marge requise de 1 Gio.")
        name="RP6auto_"+uuid.uuid4().hex+src.suffix.lower()
        remote=FOLDER+"/"+name
        if name in self.call("shell","ls","-a",FOLDER).splitlines():
            raise FileExistsError(remote)
        say("Copie temporaire → "+remote+" . En cas d'interruption, contrôler cette copie dans Fichiers.")
        # Reject changes during device preparation, even if a new receipt now exists.
        if transfer_digest(src,stop)!=proof:
            raise ValueError("Preuve de conversion absente ou non concordante.")
        check_stop(stop)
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
        if not re.fullmatch(r"RP6auto_[0-9a-f]{32}\.[a-z0-9]{3}",name) or Path(name).suffix not in TRANSFER:
            raise ValueError("Nom USB invalide")
        uri="content://com.android.externalstorage.documents/tree/primary%3ARP6_Test/document/primary%3ARP6_Test%2F"+name
        action="android.nfc.action.TECH_DISCOVERED" if "eden" in pkg.lower() else "android.intent.action.VIEW"
        msg=self.call("shell","am","start","-W","-a",action,"-d",uri,"-p",package(pkg),optional=True,timeout=20)
        return accepted(msg,pkg)

    def observe(self,pkg,out,seconds,label,screen,stop,say,src=None,receipt=lambda obj:None,game_key="",
                *,launch_action=None,wait_seconds=60):
        """Observe one session. game_key is a user-declared, local association.

        aPS3e runs its emulation activity in :emu. Neither a foreground menu
        nor the presence of that activity verifies the game. launch_action()
        must return True to accept the request. A refusal skips all sampling.
        """
        package(pkg)
        if launch_action is not None and (not callable(launch_action) or src is not None):
            raise ValueError("Choisir un lancement externe ou un fichier à transférer.")
        if not 1<=wait_seconds<=180: raise ValueError("Attente du premier plan de 1 à 180 secondes.")
        if not 15<=seconds<=1800: raise ValueError("Durée attendue de 15 à 1800 secondes.")
        check_stop(stop)
        out.mkdir(parents=True,exist_ok=True)
        if not self.call("shell","pm","path",pkg,optional=True).startswith("package:"):
            raise ValueError("Émulateur absent ou accès Android refusé")
        info=self.call("shell","dumpsys","package",pkg,optional=True)
        version,version_code=_app_version(info,pkg)
        render=_render_process(pkg)
        metadata=device_rp6.identity(self,stop)
        device_key=hashkey("bench",self._selector[1]) if self._selector[0]=="-s" else ""
        cadence=_Cadence()
        next_telemetry=0
        metadata.update(display_mode=None,low_power=None)
        def history():
            return self.call("shell","dumpsys","activity","exit-info",pkg,optional=True)
        def clock():
            return _timestamp(self.call("shell","date","+%Y-%m-%dT%H:%M:%S.%3N",optional=True))
        def window_focus():
            # Current Android versions dump mCurrentFocus per display. Older
            # versions may put it in the windows dump. Never accept a resumed
            # activity alone as proof that a window is focused for screencap.
            for block in ("displays","windows"):
                raw=self.call("shell","dumpsys","window",block,optional=True)
                if re.search(r"(?m)^\s*mCurrentFocus\s*[:=]",raw):
                    return _front(raw,pkg)
            return None,None
        def front():
            state=_front(self.call("shell","dumpsys","activity","activities",optional=True),pkg)
            if state[0] is None:
                state=window_focus()
            return state
        def connected():
            state=self.call("get-state",optional=True,timeout=5)
            if state in ("","offline","unauthorized","disconnected"): return False
            return state=="device" or self.call("shell","pm","path",pkg,optional=True).startswith("package:")
        item=None
        if src and re.search("aps3e|rpcs3|sx2a|eden[._-]nx2|armsx3",pkg,re.I):
            raise ValueError("Pour PS3 et Switch 2, laisser la case de transfert décochée.")
        if src:
            item=self.transfer(src,stop,say)
            receipt(item)
        check_stop(stop)
        requested=item is not None or launch_action is not None
        launched=None
        # Some launchers first open a library. A menu alone cannot complete a batch test.
        from lanceurs_usb import packages
        activity_goal=None
        if requested and not render:
            if pkg in packages("psp"): activity_goal="PpssppActivity"
            elif pkg in packages("nds"): activity_goal="EmulatorActivity"
            elif pkg in packages("n64"): activity_goal="GameActivity"
            elif any(pkg in packages(s) for s in ("ps1","ps2","gc","wiiu","switch","3ds")):
                activity_goal="EmulationActivity"
        before=front() if requested else (None,None)
        previous=history()
        check_stop(stop)
        begin=clock()
        baseline=time.monotonic()
        start=None
        samples=[]
        seen={pkg:set(),render:set()}
        changed=False
        saw_foreground=False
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
            if requested:
                check_stop(stop)
                launched=(self.launch(pkg,item[0]) if item else launch_action()) is True
                say("Demande transmise. Vérifier le jeu à l'écran." if launched else "Lancement non confirmé. Aucune mesure associée.")
            else:
                say(f"Ouvre le jeu sur la console maintenant. Attente du premier plan pendant {wait_seconds} s au maximum.")
            limit=time.monotonic()+wait_seconds
            while launched is not False and not stop() and time.monotonic()<limit:
                visible,activity=front()
                saw_foreground |= visible is True
                if visible is not None and (visible,activity)!=before: changed=True
                main_pids=_process_ids(self.call("shell","pidof",pkg,optional=True))
                if visible is None and not main_pids and not connected():
                    raise RuntimeError("Connexion USB perdue")
                if visible: seen[pkg].update(main_pids)
                render_pids=set()
                in_game=False
                in_menu=False
                if render:
                    render_pids=_process_ids(self.call("shell","pidof",render,optional=True))-main_pids
                    seen[render].update(render_pids)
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
                elif activity_goal:
                    in_game=visible is True and activity==activity_goal
                    if in_game and not entered:
                        entered=True
                        limit=time.monotonic()+seconds
                    if entered and visible and not in_game: menu_after_render=True
                running=bool(main_pids or render_pids or visible)
                if start is None and (visible or render_pids):
                    start=time.monotonic()
                    limit=start+seconds
                if start is not None:
                    # Measure the renderer separately from the launcher.
                    # Process visibility can vary across Android releases.
                    target=render if render and (render_pids or in_game) else pkg
                    sample_at=time.monotonic()
                    meminfo=self.call("shell","cat","/proc/meminfo")
                    pids=render_pids if target==render else main_pids
                    app=self.call("shell","dumpsys","meminfo",target,optional=True) if running else ""
                    row=memory(meminfo,_process_memory(app,target,pids))
                    row.update(s=round(sample_at-start,1),actif=running,visible=visible,noir=None,
                               pss_cible=target if running else None,
                               rendu_visible=in_game if render or activity_goal else None,
                               processus_rendu_vu=bool(render_pids) if render else None)
                    if visible is False:
                        was_hidden=True
                    if visible and (not (render or activity_goal) or in_game) and not stop():
                        cadence.poll(self,pkg,activity,target,pids)
                        now=time.monotonic()
                        if (not requested or changed) and next_telemetry<=now<limit and not stop():
                            # Read display context once, at the first focused poll.
                            if not next_telemetry:
                                display=self.call("shell","dumpsys","display",optional=True,timeout=2)
                                metadata["display_mode"]=device_rp6.display_mode(display)
                                if not stop():
                                    flag=self.call("shell","settings","get","global","low_power",optional=True,timeout=2)
                                    metadata["low_power"]={"1":True,"0":False}.get(flag.strip())
                            next_telemetry=now+telemetry.POLL_SECONDS
                            row["telemetrie"]=telemetry.poll(self,stop)
                    else:
                        cadence.previous=None
                    scan=screen and visible and (not (render or activity_goal) or in_game) and not stop()
                    if scan:
                        scan=window_focus()==(True,activity) and not stop()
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
        except (RuntimeError,OSError,ValueError):
            error="Observation interrompue. Vérifier la connexion USB et la demande de lancement."
        end_time=time.monotonic()
        events=set()
        history_ok=False
        unchanged=before[0] is True and not changed and launched is True
        if not error:
            try:
                end=clock()
                if not end and not connected():
                    error="Connexion USB indisponible en fin d'essai."
                elif (launched is not False and not unchanged and not stop()
                      and (not requested or saw_foreground or (render and seen[render]))):
                    now=history()
                    if not now and not connected(): error="Connexion USB perdue."
                    events,history_ok=_fresh_exits(previous,now,pkg,begin,end,end_time-baseline,seen,saw_foreground)
            except (RuntimeError,OSError):
                error="Connexion USB indisponible en fin d'essai."
        reasons=sorted(x[-1] for x in events)
        render_reasons=sorted(x[-1] for x in events if x[2]==render)
        interrupted=stop() or bool(error)
        status=classify(samples,reasons,saw_foreground,interrupted,same)
        flags=[]
        if launched is False: flags.append("demande de lancement refusée ou non confirmée")
        if unchanged: flags.append("même activité déjà au premier plan avant le lancement")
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
        if activity_goal and launched:
            if not entered: flags.append("écran d’émulation non observé")
            if menu_after_render: flags.append("retour possible au menu pendant l’essai")
        if was_hidden and samples and samples[-1]["visible"] is True:
            flags.append("sortie temporaire du premier plan")
        if not history_ok and not error and launched is not False and not unchanged:
            flags.append("historique des sorties non vérifiable sur cet intervalle")
        if (render or activity_goal) and entered and sum(s["rendu_visible"] for s in samples)<3:
            flags.append("trop peu de mesures de l’écran d’émulation")
        state="non_concluant"
        if interrupted: state="interrompu"
        elif any(code in (3,4,5,6) for code in reasons): state="incident"
        elif not flags and not reasons and status.startswith("Aucun incident"): state="observe"
        if flags:
            if status.startswith("Aucun incident"):
                status="Aucun incident système confirmé." if not (lost_renderer or menu_after_render or was_menu) else ""
            status=" · ".join(filter(None,[*flags,status,"Essai non concluant."]))
        mem=[s["MemAvailable_Mio"] for s in samples if s["MemAvailable_Mio"] is not None]
        pss=[s["PSS_Mio"] for s in samples if s["PSS_Mio"] is not None]
        render_pss=[s["PSS_Mio"] for s in samples if render and s["pss_cible"]==render and s["PSS_Mio"] is not None]
        focused=[s for s in samples if not unchanged and s["visible"] and (not (render or activity_goal) or s["rendu_visible"])]
        active_pss=[s["PSS_Mio"] for s in focused if s["PSS_Mio"] is not None]
        active_ram=[s["MemAvailable_Mio"] for s in focused if s["MemAvailable_Mio"] is not None]
        total=next((s["MemTotal_Mio"] for s in samples if s["MemTotal_Mio"] is not None),None)
        result=dict(essai=label[:180],paquet=pkg,version=version,version_code=version_code,
                    game_key=game_key if isinstance(game_key,str) else "",
                    etat_observation=state,interrompu=interrupted,lancement_demande=requested,
                    lancement_accepte=launched,premier_plan_observe=saw_foreground,
                    deja_au_premier_plan=before[0],mesures_premier_plan=len(focused),
                    duree_observee_s=round(end_time-start,1) if start is not None else 0,
                    pss_premier_plan_max_mio=max(active_pss,default=None),
                    pss_premier_plan_mediane_mio=round(median(active_pss),1) if active_pss else None,
                    pss_premier_plan_echantillons=len(active_pss),
                    ram_disponible_premier_plan_min_mio=min(active_ram,default=None),
                    **metadata,ram_totale_mio=total,jeu_valide=False,
                    run_id=uuid.uuid4().hex,device_key=device_key,analyse_images=bool(screen),
                    duree_demandee_s=seconds,demo=False,
                    **(_Cadence() if unchanged else cadence).metrics(),
                    **telemetry.metrics(focused),
                    rendu_observe=entered if render or activity_goal else None,
                    retour_menu_possible=menu_after_render if render or activity_goal else None,
                    processus_rendu_observe=seen_renderer if render else None,
                    processus_rendu_perdu=lost_renderer if render else None,
                    codes_sortie_rendu=render_reasons,pss_rendu_max_mio=max(render_pss,default=None),
                    fichier=src.name if src else None,copie=item[0] if item else None,
                    bilan=status,erreur=error,codes_sortie_android=reasons,historique_accessible=history_ok,
                    ram_disponible_min_mio=min(mem,default=None),pss_max_mio=max(pss,default=None),
                    images_analysees=sum(s["noir"] is not None for s in samples),mesures=samples,
                    a_verifier=["bon jeu chargé","menus","son","commandes","partie","sauvegarde et rechargement"])
        path=out/("diagnostic-"+time.strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:6]+".json")
        if game_key:
            import gallery
            gallery.invalidate(out)
        with path.open("x",encoding="utf-8") as f: json.dump(result,f,ensure_ascii=False,indent=2)
        say(status+"  ·  "+str(path))
        if error: say(error)
        if screen and not result["images_analysees"]: say("Analyse visuelle indisponible.")
        if 3 in render_reasons: say("Essai possible si fermeture à la compilation — limiter uniquement les tâches de compilation LLVM à 2.")
        return result
