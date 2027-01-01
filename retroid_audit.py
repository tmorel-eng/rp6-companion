#!/usr/bin/env python3
"""Retroid Pocket 6 - audit local et conversion prudente. Python 3.10+."""
from __future__ import annotations
import csv, hashlib, json, os, re, shutil, stat, struct, subprocess, sys
import tempfile, threading, queue, time, uuid
from collections import Counter, defaultdict
from dataclasses import dataclass, asdict, field
from pathlib import Path

import nintendo as nt
VERSION = "3.5-dev"
BASE = Path(sys.executable if getattr(sys,"frozen",False) else __file__).resolve().parent
GIB = 1024**3
TOOLS = {"chdman": ("chdman.exe","chdman"), "dolphin": ("DolphinTool.exe","dolphin-tool","DolphinTool"), "maxcso": ("maxcso.exe","maxcso")}
TOOLS.update({"zarchive":("zarchive.exe","zarchive"),"adb":("adb.exe","adb")})
ALIASES = {
    "switch2":["switch2","ns2","nintendoswitch2","nx2"],
    "ps1": ["ps1","psx","psone","playstation","sonyplaystation","playstation1"],
    "ps2": ["ps2","playstation2","sonyplaystation2"], "ps3": ["ps3","playstation3","sonyplaystation3"],
    "psp": ["psp","playstationportable","sonypsp"], "vita": ["psvita","vita","playstationvita"],
    "gc": ["gc","gcn","ngc","gamecube","nintendogamecube"], "wii": ["wii","nintendowii"],
    "wiiu": ["wiiu","nintendowiiu"], "switch": ["switch","nintendoswitch","nsw"],
    "dc": ["dreamcast","segadreamcast","dc"], "saturn": ["saturn","segasaturn"],
    "segacd": ["segacd","megacd","segamegacd"], "pcecd": ["pcecd","pcenginecd","turbografxcd"],
    "xbox": ["xbox","microsoftxbox"], "xbox360": ["xbox360","microsoftxbox360"],
    "nds": ["nds","ds","nintendods"], "3ds": ["3ds","nintendo3ds"], "n64": ["n64","nintendo64"],
    "gba": ["gba","gameboyadvance"], "gb": ["gb","gameboy"], "gbc": ["gbc","gameboycolor"],
    "nes": ["nes","famicom"], "snes": ["snes","supernintendo","sfc"], "md": ["megadrive","genesis","md"],
    "arcade": ["arcade","mame","fbneo","fba"],
}
NAMES = {"switch2":"Switch 2","ps1":"PS1","ps2":"PS2","ps3":"PS3","psp":"PSP","vita":"PS Vita","gc":"GameCube",
         "wii":"Wii","wiiu":"Wii U","switch":"Switch","dc":"Dreamcast","saturn":"Saturn","segacd":"Mega CD",
         "pcecd":"PC Engine CD","xbox":"Xbox","xbox360":"Xbox 360","nds":"DS","3ds":"3DS",
         "n64":"N64","gba":"GBA","gb":"GB","gbc":"GBC","nes":"NES","snes":"SNES","md":"Mega Drive","arcade":"Arcade","?":"Inconnue"}
EXT_HINT = {".nup":"switch2",".gcm":"gc",".wbfs":"wii",".wud":"wiiu",".wux":"wiiu",".wua":"wiiu",".rpx":"wiiu",
            ".nsp":"switch",".xci":"switch",".nsz":"switch",".xcz":"switch",".gdi":"dc",".cdi":"dc",
            ".vpk":"vita",".nds":"nds",".3ds":"3ds",".cia":"3ds",".cci":"3ds",".z64":"n64",".n64":"n64",
            ".v64":"n64",".gba":"gba",".gb":"gb",".gbc":"gbc",".nes":"nes",".sfc":"snes",".smc":"snes",".sms":"md",".md":"md"}
CD_SYSTEMS = {"ps1","ps2","dc","saturn","segacd","pcecd"}
EXT_HINT.update(dict.fromkeys((".cxi", ".3dsx", ".bcci", ".bcia", ".bcxi", ".zcci", ".zcia", ".zcxi", ".z3dsx"), "3ds"))
OPT = {".chd",".rvz",".cso",".wua",".wux"}
GAME_EXT = set(EXT_HINT) | OPT | {".iso",".nkit",".bin",".cue",".img",".ccd",".sub",".mdf",".mds",".pkg",".rap",".rif",
          ".zip",".7z",".rar",".m3u",".m3u8",".gcz",".wia",".ciso",".pbp",".elf",".exe",".xex",".xbe",".wad",".zso",".dax"}
RATES = {"rvz":(.20,.65),"cd":(.25,.55),"gdi":(.25,.55),"ps2dvd":(.20,.55),"cso":(.15,.55)}
CUE_FILE = re.compile(r'^\s*FILE\s+(?:"([^"]+)"|(.+?))\s+(\S+)\s*$', re.I)
def norm(s): return re.sub(r"[^a-z0-9]", "", s.casefold())
def gib(n): return f"{n/GIB:.2f} Gio"
def linked(p):
    try:
        s=p.lstat()
        return p.is_symlink() or bool(getattr(s,"st_file_attributes",0) & 0x400)
    except OSError: return True
def inside(p, parent):
    try: p.relative_to(parent); return True
    except ValueError: return False
def check_roots(src,out):
    src=Path(src).expanduser().resolve(); out=Path(out).expanduser().resolve()
    if not src.is_dir(): raise ValueError("Le dossier source n'existe pas.")
    if inside(out,src) or inside(src,out): raise ValueError("Choisir deux dossiers séparés, sans inclusion de l'un dans l'autre.")
    return src,out
def safe_output(root, target):
    if not inside(target.resolve(), root.resolve()): raise ValueError("Destination hors dossier de sortie.")
    for p in (target,*target.parents):
        if p==root.parent: break
        if p.exists() and linked(p): raise ValueError("Lien symbolique / jonction dans la destination.")
def path_hint(path,root):
    folders=(root.name,*path.relative_to(root).parts[:-1])
    if any(norm(x) in ALIASES["switch2"] for x in folders): return "switch2"
    for x in reversed(folders):
        for k,vals in ALIASES.items():
            if norm(x) in vals: return k
    return "?"


NKIT_NOTE = "NKit détecté. Garder l’image et la tester dans Dolphin. Une conversion RVZ ne restaure pas le disque d’origine."
_DISC_CONTAINERS = {".gcz", ".rvz", ".wia", ".wbfs", ".ciso"}


def nkit_name(filename):
    """Conservative hint, also usable on archive member names before extraction."""
    name = Path(filename).name.casefold()
    return name.endswith(".nkit") or (
        Path(name).suffix in _DISC_CONTAINERS | {".iso", ".gcm"}
        and Path(name).stem.endswith(".nkit")
    )


def is_nkit(path):
    """Check a name or raw disc marker. Container contents require Dolphin.

    Dolphin VolumeDisc::IsNKit checks the *logical* disc at 0x200. The RVZ/WIA
    header only duplicates the first 0x80 disc bytes. Never interpret random
    compressed data at file offset 0x200 as a raw marker.
    https://github.com/dolphin-emu/dolphin/blob/c0e9ed325a686c258f027355a357ca069d0a6229/Source/Core/DiscIO/VolumeDisc.cpp#L190-L193
    """
    path = Path(path)
    if nkit_name(path):
        return True
    if path.suffix.casefold() in _DISC_CONTAINERS:
        return False
    with path.open("rb") as stream:
        stream.seek(0x200)
        return stream.read(4) == b"NKIT"


def _check_disc_source(path, method):
    # Also called when rechecking a pre-existing receipt or a stale UI job.
    if method in {"rvz", "ps2dvd", "cso"} and is_nkit(path):
        raise ValueError(NKIT_NOTE)
    if method == "rvz" and path.suffix.casefold() not in {".iso", ".gcm"}:
        raise ValueError("ISO non identifié de manière sûre ou conversion non prise en charge.")


def iso_hint(path):
    """Identifie les en-têtes Nintendo et le répertoire racine ISO9660 (2048 octets)."""
    try:
        with path.open("rb") as f:
            h=f.read(32)
            if h[24:28]==bytes.fromhex("5d1c9ea3"): return "wii"
            if h[28:32]==bytes.fromhex("c2339f3d"): return "gc"
            f.seek(16*2048); pvd=f.read(2048)
            if pvd[:6]!=b'\x01CD001': return "?"
            rec=pvd[156:190]; extent=int.from_bytes(rec[2:6],"little"); length=int.from_bytes(rec[10:14],"little")
            if not (0<length<=8*1024*1024): return "?"
            f.seek(extent*2048); buf=f.read(length); i=0; entries={}
            while i<len(buf):
                n=buf[i]
                if not n: i=(i//2048+1)*2048; continue
                r=buf[i:i+n]; i+=n
                if len(r)<34: continue
                name=r[33:33+r[32]].decode("ascii","ignore").upper().split(";")[0]
                entries[name]=(int.from_bytes(r[2:6],"little"),int.from_bytes(r[10:14],"little"))
            if "PSP_GAME" in entries or "UMD_DATA.BIN" in entries: return "psp"
            if "SYSTEM.CNF" in entries:
                a,n=entries["SYSTEM.CNF"]; f.seek(a*2048); data=f.read(min(n,65536)).upper()
                if re.search(rb"\bBOOT2\s*=",data): return "ps2"
                if re.search(rb"\bBOOT\s*=",data): return "ps1"
            if "PS3_GAME" in entries: return "ps3"
    except (OSError,ValueError,IndexError): pass
    return "?"
def textfile(p):
    if p.stat().st_size>2*1024*1024: raise ValueError("Descripteur trop volumineux")
    b=p.read_bytes()
    try: return b.decode("utf-8-sig")
    except UnicodeDecodeError: return b.decode("cp1252")
def ps3_boot(path):
    return tuple(s.casefold() for s in path.parts[-3:]) == ("ps3_game","usrdir","eboot.bin")


def temporary_name(name):
    name=name.casefold()
    return name.startswith((".retroid-", ".rp6-work-")) or name.endswith((".part", ".crdownload", ".!qb"))


def transfer_digest(path,stop=lambda:False):
    """Use the verified copy as reference, even if a nested folder was selected."""
    import identification as ids
    path = Path(path).absolute()
    if (".." in path.parts or any(temporary_name(part) for part in path.parts)
            or any(linked(p) for p in (path,*path.parents))):
        raise ValueError("Fichier temporaire ou chemin non sûr.")
    path = path.resolve(strict=True)
    if any(temporary_name(part) for part in path.parts):
        raise ValueError("Fichier temporaire ou chemin non sûr.")
    for folder in path.parents:
        if folder.name.casefold() == "convertis":
            proof = ids.receipt(folder.parent,path,stop)
            if not proof or proof.get("schema") != 2:
                raise ValueError("Preuve de conversion absente ou non concordante.")
            return proof["output_sha256"]
    return None


def reference(base,name,root):
    # Les descripteurs provenant de Windows utilisent souvent des antislashs.
    name=name.replace("\\","/")
    if Path(name).is_absolute() or re.match(r"^[A-Za-z]:",name): raise ValueError("Référence absolue non autorisée")
    p=base / name
    if not inside(p.resolve(),root) or not p.is_file(): raise ValueError("Piste absente ou hors source : "+name)
    if any(temporary_name(q) for q in p.resolve().relative_to(root).parts): raise ValueError("Piste absente ou hors source : "+name)
    if any(linked(q) for q in (p,*p.parents) if inside(q,root)): raise ValueError("Lien interdit : "+name)
    return p.resolve()
def descriptor(p,root):
    lines=textfile(p).splitlines(); refs=[]
    if p.suffix.lower()==".cue":
        for line in lines:
            if re.match(r"^\s*FILE\b",line,re.I):
                m=CUE_FILE.match(line)
                if not m: raise ValueError("Ligne FILE non reconnue")
                if m[3].upper()!="BINARY": raise ValueError("Piste non BINARY : conversion manuelle")
                q=reference(p.parent,m[1] or m[2],root)
                if q.suffix.lower() not in {".bin",".img",".iso"}: raise ValueError("Format piste non reconnu")
                refs.append(q)
        if not refs or not any(re.match(r"^\s*TRACK\b",l,re.I) for l in lines): raise ValueError("CUE sans piste")
    else:
        import shlex
        lines=[l.strip() for l in lines if l.strip()]
        if not lines or int(lines[0])!=len(lines)-1: raise ValueError("Nombre de pistes GDI incohérent")
        for l in lines[1:]:
            a=shlex.split(l,posix=True)
            if len(a)!=6: raise ValueError("Ligne GDI non reconnue")
            refs.append(reference(p.parent,a[4],root))
    if len(set(refs))!=len(refs): raise ValueError("Piste déclarée plusieurs fois")
    return refs


def descriptor_signature(p):
    """Compare la géométrie des pistes indépendamment des noms de fichiers."""
    lines=[x.strip() for x in textfile(p).splitlines() if x.strip()]
    if p.suffix.lower()==".gdi":
        import shlex
        rows=[shlex.split(x,posix=True) for x in lines[1:]]
        return (int(lines[0]), tuple(tuple(int(row[i]) for i in (0,1,2,3,5)) for row in rows))
    result=[]
    for line in lines:
        match=CUE_FILE.match(line)
        if match: result.append(("FILE",match[3].upper()))
        else: result.append(tuple(line.split()))
    return tuple(tuple(x.upper() for x in row) for row in result)

@dataclass
class Entry:
    path: str
    system: str
    size: int
    status: str
    method: str=""
    note: str=""
    refs: list[str]=field(default_factory=list)
    bundle_bytes: int=0
    target: str=""
    digest: str=""
    titles: dict[str,str]=field(default_factory=dict)
    def effective(self): return self.bundle_bytes or self.size

def scan(root, stop=lambda:False, say=lambda s:None, ps2=False, duplicates=False, wiiu=False, switch=False):
    root=Path(root).resolve(); files=[]; warnings=[]
    if any(temporary_name(part) for part in root.parts):
        raise ValueError("Fichier temporaire ou chemin non sûr.")
    for dp,dirs,names in os.walk(root,followlinks=False,onerror=lambda e:warnings.append(str(e))):
        if stop(): raise InterruptedError("Audit annulé")
        folder=Path(dp)
        for name in (*dirs,*names):
            if temporary_name(name): warnings.append("Résidu temporaire ignoré — "+str((folder/name).relative_to(root)))
        dirs[:]=sorted(d for d in dirs if not temporary_name(d) and not linked(folder/d))
        for n in sorted(names):
            if temporary_name(n): continue
            p=folder/n
            try:
                if linked(p) or not stat.S_ISREG(p.stat().st_mode): continue
                files.append((p,p.stat().st_size))
            except OSError as e: warnings.append(str(e))
    say(f"{len(files)} fichiers trouvés. Analyse des descripteurs…")
    members, plans, reasons = nt.collect_wii(root,files,stop,warnings)
    sizes=dict(files); refs_map={}; invalid={}; owners=defaultdict(list); playlists=set()
    for p,_ in files:
        if stop(): raise InterruptedError("Audit annulé")
        ext=p.suffix.lower()
        if p in members: continue
        if ext in {".cue",".gdi"}:
            try:
                refs_map[p]=descriptor(p,root)
                for q in refs_map[p]: owners[q].append(p)
            except (OSError,ValueError) as e: invalid[p]=str(e)
        if ext in {".m3u",".m3u8"}:
            try:
                for l in textfile(p).splitlines():
                    l=l.strip()
                    if l and not l.startswith("#"): playlists.add(reference(p.parent,l,root))
            except (OSError,ValueError) as e:
                warnings.append(f"{p.relative_to(root)} : {e}. Playlist non modifiée.")
    entries=[]
    for p,size in files:
        if stop(): raise InterruptedError("Audit annulé")
        rel=p.relative_to(root); ext=p.suffix.lower(); hint=path_hint(p,root); sysid=hint
        if p in members:
            e=Entry(str(rel),"wiiu",size,"interne",note="Composant Wii U")
            if p in plans:
                mapping, total, target=plans[p]
                e.titles=mapping
                e.bundle_bytes=total
                e.note="WUA proposé — " + " + ".join(mapping.values())
                if wiiu:
                    e.method="wua"
                    e.status="auto"
                    e.target=target
                else:
                    e.status="pilote"
            elif p in reasons:
                e.note=reasons[p]
                if not e.note.startswith("Associé"): e.status="manuel"
            entries.append(e)
            continue
        if hint=="switch2" or ext==".nup" or (ext in {".xci",".nsp",".nsz",".xcz"} and re.search(r"(?i)\bswitch[ _-]*2\b",p.stem)):
            entries.append(Entry(str(rel),"switch2",size,"conserver",note="Switch 2 hors conversion, diagnostic USB possible"))
            continue
        ext_hint=EXT_HINT.get(ext,"?")
        if ext_hint!="?" and hint!="?" and ext_hint!=hint:
            # Un fichier image interne ne doit pas être interprété comme une ROM.
            entries.append(Entry(str(rel),hint,size,"manuel",note="Extension et dossier contradictoires")); continue
        if sysid=="?": sysid=ext_hint
        e=Entry(str(rel),sysid,size,"conserver")
        # Fichiers internes de jeux installés, y compris les .bin et .iso.
        parts={x.casefold() for x in (root.name,*rel.parts[:-1])}
        if ps3_boot(rel) and not parts & {"dev_hdd0","dev_flash","ps3_update"}:
            e.system="ps3"; e.status="manuel"; e.note="Dossier PS3 à vérifier avec RPCS3."
        elif parts & {"ps3_game","usrdir","ps3_update","psp_game","sce_sys","sce_module","romfs","exefs","dev_hdd0","dev_flash","shadercache","mlc01"} or (sysid=="wiiu" and parts & {"code","content","meta"}):
            e.status="interne"; e.note="Fichier interne d'un jeu ou de l'émulateur ; ne pas convertir isolément."
        elif p in owners:
            e.status="piste"; e.note="Piste référencée par "+", ".join(str(x.relative_to(root)) for x in owners[p])
        elif ext in {".m3u",".m3u8"}:
            e.status="manuel"; e.note="Playlist multi-disques : conserver et traiter les références ensemble."
        elif p in invalid:
            e.status="manuel"; e.note=invalid[p]
        elif p in playlists:
            e.status="manuel"; e.note="Référencé dans une playlist : conversion manuelle pour conserver l'organisation."
        elif nkit_name(p) and ext not in {".iso", ".gcm"}:
            e.status="manuel"; e.note=NKIT_NOTE
        elif ext in OPT:
            e.status="optimise"; e.note="Déjà compressé ; compatibilité de la variante à confirmer avec l'émulateur."
        elif ext in {".nsp",".xci",".nsz",".xcz",".wud"}:
            try:
                if ext in {".nsz",".xcz"}:
                    n=nt.inspect_switch(p)
                    e.status="optimise"
                    e.note=f"{n} entrée(s) NCZ par blocs, fonctionnement à tester sous Eden"
                else:
                    if ext==".wud":
                        if not nt.is_wud(p): raise ValueError("En-tête WUD absent ou taille invalide")
                        method, enabled="wux",wiiu
                    else:
                        method, enabled=nt.switch_method(p,root),False
                    e.note=nt.PROFILES[method]+" — essai sur la console conseillé"
                    if ext!=".wud": e.note=nt.SWITCH_PAUSED
                    if enabled: e.method=method
                    else: e.status="pilote" if ext==".wud" else "manuel"
            except (OSError,ValueError) as exc:
                e.status="manuel"
                e.note=str(exc)
        elif ext==".iso" or ext==".gcm":
            magic=iso_hint(p)
            try:
                nkit=is_nkit(p)
            except OSError as exc:
                warnings.append(f"{rel} — {exc}")
                e.status="manuel"; e.note="ISO non identifié de manière sûre ou conversion non prise en charge."
                entries.append(e)
                continue
            if nkit:
                if magic in {"gc", "wii"}: e.system=magic
                e.status="manuel"; e.note=NKIT_NOTE
            elif magic!="?" and sysid!="?" and sysid!=magic:
                e.status="manuel"; e.note=f"En-tête {NAMES[magic]} différent du dossier {NAMES[sysid]}"
            else:
                if magic!="?": e.system=magic
                if magic in {"gc","wii"}: e.method="rvz"
                elif magic=="psp": e.method="cso"
                elif magic=="ps2" and ps2 and size>900*1024**2: e.method="ps2dvd"; e.note="Pilote PS2 : CHD DVD zlib, test NetherSX2 obligatoire."
                elif magic=="ps2": e.status="manuel"; e.note="PS2 : mode pilote DVD uniquement (>900 Mio) ; vérifier NetherSX2."
                else: e.status="manuel"; e.note="ISO non identifié de manière sûre ou conversion non prise en charge."
        elif ext in {".cue",".gdi"}:
            refs=refs_map.get(p,[])
            e.refs=[str(q.relative_to(root)) for q in refs]
            e.bundle_bytes=size+sum(sizes.get(q,0) for q in refs)
            if any(len(owners[q])!=1 or q in playlists for q in refs):
                e.status="manuel"; e.note="Pistes partagées ou référencées dans une playlist."
            elif sysid in CD_SYSTEMS:
                if ext==".gdi" and sysid=="dc": e.method="gdi"
                elif ext==".cue" and sysid not in {"ps2","dc"}: e.method="cd"
                else: e.status="manuel"; e.note="CD PS2 ou Dreamcast CUE : traiter manuellement selon la compatibilité."
            else: e.status="manuel"; e.note="Console CD non identifiée ; placer le jeu dans un dossier explicite."
        elif ext in {".wbfs",".gcz",".wia",".ciso",".cdi",".ccd",".img",".mds",".mdf",".bin"}:
            e.status="manuel"; e.note="Format potentiellement complexe ou déjà réduit ; conservation prudente sans conversion."
        elif sysid=="wiiu":
            e.status="manuel"; e.note="WUA via Cemu Title Manager, vérifier Cemu Android et DLC/mises à jour."
        elif sysid=="switch":
            e.status="manuel"; e.note="Conserver NSP/XCI ; NSZ/XCZ dépend de la version Eden et de la compression bloc."
        elif sysid in {"ps3","vita","xbox","xbox360"}:
            e.status="conserver"; e.note="Conserver le format pour la compatibilité."
        elif ext in {".zip",".7z"}:
            e.status="manuel"; e.note="Archive à une seule image possible. Utiliser « Vérifier tous mes jeux »."
        elif ext==".rar":
            e.status="manuel"; e.note="Archive : ne pas recomprimer ni extraire automatiquement (arcade/ROMs multiples)."
        elif ext not in GAME_EXT:
            e.status="annexe"; e.note="Autre fichier (sauvegarde, BIOS, image, documentation, etc.)."
        if e.method:
            e.status="auto"; extout={"rvz":".rvz","cso":".cso","cd":".chd","gdi":".chd","ps2dvd":".chd","wux":".wux","nsz":".nsz","xcz":".xcz"}[e.method]
            e.target=str(rel.with_suffix(extout))
        entries.append(e)
    collisions=defaultdict(list)
    for e in entries:
        if e.method: collisions[e.target.casefold()].append(e)
    existing={e.path.casefold() for e in entries}
    for path,group in collisions.items():
        if len(group)>1 or path in existing:
            for e in group: e.status="manuel"; e.note="Collision de nom de sortie"; e.method=""; e.target=""
    if duplicates:
        same=defaultdict(list)
        for e in entries:
            if not e.refs and not e.titles and Path(e.path).suffix.lower() in GAME_EXT- {".cue",".gdi",".m3u",".m3u8",".rap",".rif"} and e.size and e.status not in {"interne","piste","annexe"}:
                same[e.size].append(e)
        for group in same.values():
            if len(group)>1:
                for e in group:
                    try: e.digest=sha([root/e.path],stop)
                    except OSError as exc: warnings.append(f"{e.path} : {exc}")
                    if stop(): raise InterruptedError("Audit annulé")
        by_hash=defaultdict(list)
        for e in entries:
            if e.digest: by_hash[e.digest].append(e)
        for group in by_hash.values():
            if len(group)>1:
                for e in group: e.note += " | Doublon exact : "+", ".join(x.path for x in group if x is not e)
    return entries,warnings

def sha(paths,stop=lambda:False):
    h=hashlib.sha256()
    for p in paths:
        with p.open("rb") as f:
            while b:=f.read(4*1024*1024):
                if stop(): raise InterruptedError("Annulé")
                h.update(b)
    return h.hexdigest()
def summarize(entries):
    counts=Counter(e.status for e in entries); systems=defaultdict(int)
    for e in entries: systems[NAMES.get(e.system,e.system)]+=e.size
    auto=[e for e in entries if e.method]
    legacy=[e for e in auto if e.method in RATES]
    low=sum(int(e.effective()*RATES[e.method][0]) for e in legacy); high=sum(int(e.effective()*RATES[e.method][1]) for e in legacy)
    return dict(profiles=dict(Counter(e.method for e in auto)),total_bytes=sum(e.size for e in entries),files=len(entries),counts=dict(counts),console_bytes=dict(sorted(systems.items())),auto_jobs=len(auto),auto_input_bytes=sum(e.effective() for e in auto),estimated_saving_low=low,estimated_saving_high=high)
def csvsafe(v):
    if isinstance(v,str) and (v.lstrip()[:1] in {"=","+","-","@"} or v[:1] in {"\t","\r","\n"}): return "'"+v
    return v
def save_reports(out,root,entries,warnings):
    out.mkdir(parents=True,exist_ok=True)
    tag=time.strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:6]
    j=out/f"audit-{tag}.json"; c=out/f"audit-{tag}.csv"
    j.write_text(json.dumps({"version":VERSION,"source":str(root),"summary":summarize(entries),"warnings":warnings,"entries":[asdict(e) for e in entries]},ensure_ascii=False,indent=2),encoding="utf-8")
    fields=["path","system","size","status","method","note","refs","bundle_bytes","target","digest","titles"]
    with c.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields,delimiter=";"); w.writeheader()
        for e in entries:
            row=asdict(e); row["refs"]=" | ".join(e.refs); w.writerow({k:csvsafe(v) for k,v in row.items()})
    return j,c
def find_tool(k,override=""):
    if override:
        p=Path(override).expanduser()
        if p.is_file(): return str(p.resolve())
        return None
    for name in TOOLS[k]:
        for parent in (BASE/"tools",BASE/"tools"/k,BASE):
            p=parent/name
            if p.is_file(): return str(p.resolve())
        p=shutil.which(name)
        if p: return p
    if (BASE/"tools").is_dir():
        for name in TOOLS[k]:
            for p in (BASE/"tools").rglob(name):
                if p.is_file(): return str(p.resolve())
    return None

# Check the selected converter before starting work, including direct API calls.
BANNERS = {
    "chdman": ("0.265", "help", r"^chdman - MAME .*?manager (\d+\.\d+)(?:\s|$)"),
    "maxcso": ("1.13.0", "--version", r"^maxcso v(\d+\.\d+\.\d+)\s*$"),
}

# These binaries lack a reliable version command. ZArchive even treats
# --version as a filename. Only builds verified by the integration tests qualify.
PINNED_TOOLS = {
    "dolphin": ("DolphinTool 2612", {
        "1a451c8ee3be6d010e3fdf42caf341277624d00a0650be382b89e27af69f7a68",
        "8c51a6d3c53519ef8137bc181bb6a67977d5c3a81e5aca55102a68a72ea55440",  # 2612 x64 AppImage, usr/bin/dolphin-tool
    }),
    "zarchive": ("ZArchive 0.1.2", {
        "f9bba11df7ee120186e013214c14c210690f72ab2940ecc158fc40bf36e78b6c",
        "71547a0b01447cf857ec1701fa511a720d2139d9a8b7d7e9e2d75d2739df1813",  # tested Linux build
    }),
}

def check_converter(key, tool, log):
    if key in PINNED_TOOLS:
        name, digests = PINNED_TOOLS[key]
        digest = sha([Path(tool)])
        if digest not in digests:
            raise ValueError(f"{name} — empreinte inconnue. Utiliser la version vérifiée du guide.")
        print(name, digest, file=log, flush=True)
        return name
    minimum, flag, pattern = BANNERS[key]
    message = f"{key} — version non reconnue. Minimum requis {minimum}."
    try:
        proc = subprocess.run([tool, flag], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=10,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired as exc:
        raise ConverterTimeout("Vérification interrompue — délai dépassé (10 s).") from exc
    except OSError as exc:
        raise ValueError(message) from exc
    # Both help/version probes may return 1. Conversion commands still require 0.
    match = re.search(pattern, proc.stdout.decode("utf-8", "replace"), re.MULTILINE | re.I)
    if not match or proc.returncode not in (0, 1):
        raise ValueError(message)
    version = match[1]
    print(key, version, file=log, flush=True)
    if tuple(map(int,version.split("."))) < tuple(map(int,minimum.split("."))):
        raise ValueError(f"{key} {version} — version trop ancienne. Minimum requis {minimum}.")
    return version

class ConverterTimeout(TimeoutError):
    """The converter took too long. No conclusion about file integrity."""


def _converter_timeout(cmd):
    override = os.getenv("RP6_CONVERTER_TIMEOUT_SECONDS")
    if override is not None:
        try:
            seconds = float(override)
        except ValueError:
            seconds = 0
        if not 0 < seconds < float("inf"):
            raise ValueError("RP6_CONVERTER_TIMEOUT_SECONDS doit être un nombre positif et fini.")
        return seconds
    # Budgets per process, separate from the version probe. Allow extra
    # time for large CHDs, but never trust a damaged header's logical size.
    if len(cmd) >= 4 and cmd[1] in ("verify", "extractcd", "extractdvd") and cmd[2] == "-i":
        allowance = 120 if cmd[1] == "verify" else 900
        return min(7200, allowance + Path(cmd[3]).stat().st_size / 1024**2)
    # Creation can process entire discs given just a tiny descriptor.
    return 4 * 3600


def run(cmd,log,stop,cwd=None,private=False):
    if stop(): raise InterruptedError("Annulé")
    timeout = _converter_timeout(cmd)
    log.write("\n$ "+subprocess.list2cmdline([str(x) for x in cmd])+"\n"); log.flush()
    proc=subprocess.Popen([str(x) for x in cmd],cwd=cwd,stdout=subprocess.DEVNULL if private else log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,
                          start_new_session=os.name=="posix",
                          creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    start = time.monotonic()
    try:
        deadline = start + timeout
        while proc.poll() is None:
            if stop(): raise InterruptedError("Conversion annulée")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ConverterTimeout(f"Vérification interrompue — délai dépassé ({timeout:g} s).")
            try: proc.wait(timeout=min(.25, remaining))
            except subprocess.TimeoutExpired: pass
        if proc.returncode:
            if private: raise RuntimeError(f"NSZ (code {proc.returncode}). Vérifier la configuration locale, le format et la version de NSZ. Sortie détaillée non enregistrée.")
            raise RuntimeError(f"Outil externe : code {proc.returncode}")
    finally:
        if proc.poll() is None:
            if os.name=="nt":
                try:
                    taskkill=Path(os.environ["SystemRoot"])/"System32"/"taskkill.exe"
                    subprocess.run([str(taskkill),"/PID",str(proc.pid),"/T","/F"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=8)
                except (KeyError, OSError, subprocess.SubprocessError): pass
            elif os.name=="posix":
                import signal
                try: os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError: pass
            if proc.poll() is None: proc.kill()
            proc.wait(timeout=5)
        print(f"\n[elapsed={time.monotonic()-start:.3f}s timeout={timeout:g}s exit={proc.returncode}]", file=log, flush=True)

def existing_digest(dest, out, stop):
    # Only an ordinary file under the selected output root can be reused.
    checked = nt.checked(dest, out)
    if not checked.stat().st_size:
        raise ValueError("Sortie manquante ou vide.")
    return sha([checked], stop)

def check_cso_header(path, source_size):
    # Only accept the CSO v1 profile produced here with 2048-byte blocks.
    # https://github.com/unknownbrackets/maxcso/blob/80e6e8349814dd5c96e6504140d09afd4ecde1fe/src/output.cpp#L391-L410
    with path.open("rb") as stream:
        header=stream.read(24)
    if len(header)!=24 or struct.unpack("<4sIQIB",header[:21])!=(
            b"CISO",24,source_size,2048,1) or header[21]>31:
        raise ValueError("En-tête CSO v1 incompatible avec cet ISO.")
    if path.stat().st_size < 24+4*((source_size+2047)//2048+1):
        raise ValueError("Table CSO tronquée.")

CONVERTERS = {"cd":"chdman","gdi":"chdman","ps2dvd":"chdman","rvz":"dolphin",
              "cso":"maxcso","wua":"zarchive","wux":"WUX"}
FORMATS = {"cd":".chd","gdi":".chd","ps2dvd":".chd","rvz":".rvz",
           "cso":".cso","wua":".wua","wux":".wux"}


def _track_manifest(src, root, stop, restored=None):
    tracks = descriptor(src,root)
    payloads = tracks if restored is None else restored
    if len(tracks)!=len(payloads):
        raise ValueError("Pistes restaurées différentes ; traitement manuel requis.")
    return [(path.relative_to(root).as_posix(),data.stat().st_size,nt.filehash(data,stop))
            for path,data in zip([src,*tracks],[src,*payloads])]


def source_digest(root, path, method, titles, stop):
    """Bind the primary file and the exact set of source components."""
    if not root.is_absolute() or root.resolve()!=root or linked(root):
        raise ValueError("Fichier temporaire ou chemin non sûr.")
    src = nt.checked(root/path, root)
    if any(temporary_name(part) for part in src.parts):
        raise ValueError("Fichier temporaire ou chemin non sûr.")
    _check_disc_source(src,method)
    if method=="wua":
        if not titles or not isinstance(titles,dict):
            raise ValueError("Aucun composant Wii U")
        parts = nt.manifest(root,titles,stop)
    elif method in ("cd","gdi"):
        parts = _track_manifest(src, root, stop)
    else:
        return nt.filehash(src,stop)
    # Store a bounded digest of the manifest, not an unbounded list of Wii U files.
    return nt.manifest_digest(parts)


def convert_one(e,root,out,tools,stop,log):
    root=Path(root).resolve(); out=Path(out).resolve()
    src=root/e.path; dest=out/"convertis"/e.target
    safe_output(out,dest)
    if not inside(dest.resolve(), out/"convertis") or any(temporary_name(q) for q in Path(e.target).parts):
        raise ValueError("Destination hors dossier de sortie.")
    import identification as ids
    # Invalidate first. The last known output digest remains a preflight guard
    # even after a timeout, a refused retry or an interrupted conversion.
    expected = ids.begin_recheck(out,dest)
    nt.check_stop(stop)
    if e.method in {"nsz","xcz"}: raise ValueError(nt.SWITCH_PAUSED)
    if dest.suffix.lower()!=FORMATS[e.method]:
        raise ValueError("Destination hors dossier de sortie.")
    previous = existing_digest(dest,out,stop) if dest.exists() else None
    if previous and expected and previous!=expected:
        raise ValueError("Sortie différente du SHA-256 enregistré.")
    if not inside(src.resolve(),root) or any(linked(q) for q in (src,*src.parents) if inside(q,root)) or not src.is_file() or src.stat().st_size!=e.size: raise ValueError("Source modifiée depuis l'audit.")
    _check_disc_source(src,e.method)
    if e.method in ("cd","gdi"):
        current=descriptor(src,root)
        if [str(q.relative_to(root)) for q in current]!=e.refs or src.stat().st_size+sum(q.stat().st_size for q in current)!=e.bundle_bytes: raise ValueError("Descripteur ou pistes modifiés depuis l'audit.")
    k=CONVERTERS[e.method]
    tool=tools.get(k)
    if k!="WUX" and not tool: return "outil absent",0,k
    version = VERSION if k=="WUX" else check_converter(k,tool,log)
    dest.parent.mkdir(parents=True,exist_ok=True)
    before=source_digest(root,e.path,e.method,e.titles,stop)
    if e.method in nt.NINTENDO:
        row,digest = convert_nintendo(e,root,src,dest,tool,stop,log,out,previous,before)
    else:
        row,digest = _disc(e,root,src,dest,tool,stop,log,out,previous,before)
    if row[0] in ("converti","existe"):
        ids.record_verified(out,dest,root,e,version,before,digest,stop)
    return row


def _finish(e,result,dest,verification,digest,previous,stop):
    if previous:
        return ("existe",0,"Sortie existante vérifiée avec les sources."),previous
    return publish(e,result,dest,verification,stop),digest


def _disc(e,root,src,dest,tool,stop,log,out,previous,before):
    # Keep temporary material outside the tree that can be copied to the console.
    if shutil.disk_usage(out).free < (1 if previous else 2)*e.effective()+256*1024**2: return ("espace insuffisant",0,"Prévoir jusqu'à deux fois la taille du jeu + 256 Mio."),None
    with tempfile.TemporaryDirectory(prefix=".rp6-work-",dir=out) as temp:
        t=Path(temp)
        result=dest if previous else t/("result"+dest.suffix)
        restored=t/"restore.iso"
        # Freeze the digest before the reader checks the actual bytes.
        def candidate():
            return previous or existing_digest(result,t,stop)
        if e.method=="rvz":
            if not previous:
                run([tool,"convert","-u",t/"dolphin-user","-i",src,"-o",result,"-f","rvz","-b","131072","-c","zstd","-l","5"],log,stop)
            digest=candidate()
            run([tool,"convert","-u",t/"dolphin-user","-i",result,"-o",restored,"-f","iso"],log,stop)
            if sha([restored],stop)!=before: raise ValueError("ISO restaurée différente (SHA-256)")
            verification="SHA-256 ISO identique"
        elif e.method=="cso":
            if not previous:
                run([tool,"--format=cso1","--block=2048",src,"-o",result],log,stop)
            digest=candidate()
            check_cso_header(result,e.size)
            run([tool,"--decompress",result,"-o",restored],log,stop)
            if sha([restored],stop)!=before: raise ValueError("ISO restaurée différente (SHA-256)")
            verification="SHA-256 ISO identique"
        elif e.method=="ps2dvd":
            if not previous:
                run([tool,"createdvd","-c","zlib","-i",src,"-o",result],log,stop)
            digest=candidate()
            run([tool,"verify","-i",result],log,stop)
            run([tool,"extractdvd","-i",result,"-o",restored],log,stop)
            if sha([restored],stop)!=before: raise ValueError("ISO restaurée différente (SHA-256)")
            verification="CHD verify + SHA-256 ISO identique ; essai NetherSX2 requis"
        else:
            if not previous:
                run([tool,"createcd","-c","cdlz,cdzl,cdfl","-i",src,"-o",result],log,stop)
            digest=candidate()
            run([tool,"verify","-i",result],log,stop)
            desc=t/("restore.gdi" if e.method=="gdi" else "restore.cue")
            args=[tool,"extractcd","-i",result,"-o",desc]
            if e.method=="cd":
                if len(e.refs)>1:
                    args+=["-ob",t/"restore (Track %t).bin","-sb"]
                else:
                    args+=["-ob",t/"restore.bin"]
            else: args+=["-sb"]
            run(args,log,stop)
            restored_refs=descriptor(desc,t)
            if descriptor_signature(src)!=descriptor_signature(desc):
                raise ValueError("Structure des pistes restaurées différente ; conversion manuelle.")
            if nt.manifest_digest(_track_manifest(src,root,stop,restored_refs))!=before:
                raise ValueError("Pistes restaurées différentes ; traitement manuel requis.")
            verification="CHD verify + SHA-256 de chaque piste + géométrie CUE/GDI identiques (noms de fichiers exclus)"
        if previous: print(verification,file=log)
        return _finish(e,result,dest,verification,digest,previous,stop)


def convert_nintendo(e,root,src,dest,tool,stop,log,out,previous,before):
    kind=e.method
    if tool: tool=str(Path(tool).resolve())
    if previous and kind=="wux":
        if nt.verify_wux(dest,e.size,stop)!=before:
            raise ValueError("La relecture du disque WUX diffère de la source WUD")
        return ("existe",0,"Sortie existante vérifiée avec les sources."),previous
    capacity=nt.SIZES[kind]*e.effective()+512*1024**2
    if shutil.disk_usage(out).free<capacity:
        return ("espace insuffisant",0,"Espace libre requis "+gib(capacity)),None
    def call(args,where):
        run(args,log,stop,cwd=where)
    with tempfile.TemporaryDirectory(prefix=".rp6-work-",dir=out) as temp:
        t=Path(temp).resolve()
        result=t/("result"+dest.suffix)
        if kind=="wua":
            if not e.titles: raise ValueError("Aucun composant Wii U")
            verification,digest,restored=nt.make_wua(root,e.titles,e.effective(),t,result,tool,call,stop)
        else:
            verification,digest,restored=nt.make_wux(src,result,stop)
        if restored!=before:
            raise ValueError("Sources modifiées pendant conversion.")
        nt.checked(result,t)
        if not result.stat().st_size: raise ValueError("Résultat vide")
        if previous:
            # Never unpack an unknown WUA. Compare it with a fresh, verified
            # archive. Different encodings are conservatively rejected.
            if digest!=previous:
                raise ValueError("WUA différent de la copie vérifiée.")
        return _finish(e,result,dest,verification,digest,previous,stop)

def publish(e,result,dest,verification,stop):
    n=result.stat().st_size
    if n>=e.effective(): return "sans gain",0,"Fichier converti non conservé : aucune économie."
    # Publication sans écraser un fichier existant : lien atomique si permis, sinon mode exclusif.
    if stop(): raise InterruptedError("Annulé")
    try:
        os.link(result,dest)
    except FileExistsError as exc: raise ValueError("Destination créée entre-temps.") from exc
    except OSError:
        if os.name=="nt":
            # Sur un même volume Windows, rename échoue si le nom existe déjà.
            try: os.rename(result,dest)
            except FileExistsError as exc: raise ValueError("Destination créée entre-temps.") from exc
            return "converti",e.effective()-n,verification
        created=False
        try:
            with dest.open("xb") as f:
                created=True
                with result.open("rb") as inp:
                    shutil.copyfileobj(inp,f,4*1024*1024)
            if sha([dest],stop)!=sha([result],stop): raise ValueError("Copie de sortie différente")
        except FileExistsError as exc: raise ValueError("Destination créée entre-temps.") from exc
        except BaseException:
            if created: dest.unlink(missing_ok=True)
            raise
    return "converti",e.effective()-n,verification

def execute(root,out,entries,tools,stop=lambda:False,say=print,limit=0):
    root,out=check_roots(root,out); out.mkdir(parents=True,exist_ok=True)
    jobs=[e for e in entries if e.method and e.status=="auto"]
    if limit:
        # The limit bounds new work. It must not bypass existing output checks.
        selected=[]
        for job in jobs:
            if (out/"convertis"/job.target).exists():
                selected.append(job)
            elif limit > 0:
                selected.append(job)
                limit-=1
        jobs=selected
    tag=time.strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:6]
    logfile=out/f"conversion-{tag}.log"; resultfile=out/f"conversion-{tag}.csv"; results=[]
    with logfile.open("w",encoding="utf-8") as log, resultfile.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f,delimiter=";"); w.writerow(["source","destination","statut","gain_octets","verification"]); f.flush()
        for i,e in enumerate(jobs,1):
            if stop(): break
            say(f"[{i}/{len(jobs)}] {e.path}")
            existed=(out/"convertis"/e.target).exists()
            try: status,gain,note=convert_one(e,root,out,tools,stop,log)
            except ConverterTimeout as exc:
                status,gain,note="interrompu",0,str(exc)
                print(note,file=log,flush=True)
            except InterruptedError: status,gain,note="annule",0,"Annulation : original intact."
            except Exception as exc:
                status,gain,note="erreur",0,str(exc)
                if existed: note="Réutilisation refusée — "+note
                print(note,file=log,flush=True)
            row=[e.path,e.target,status,gain,note]
            w.writerow([csvsafe(x) for x in row]); f.flush(); results.append(row)
            say(f"  {status} — {gib(gain)} — {note}")
            if status=="annule": break
    say(f"Résultats dans {resultfile}. Gain des sorties vérifiées {gib(sum(r[3] for r in results))}.")
    if not results: say("Aucun nouveau fichier éligible. Voir le filtre et les sorties déjà présentes.")
    return results

def print_summary(s,say=print):
    say(f"{s['files']} fichiers physiques – {gib(s['total_bytes'])} ({s['total_bytes']/1e9:.2f} Go)")
    for k,v in s["console_bytes"].items(): say(f"  {k} : {gib(v)}")
    say(f"{s['auto_jobs']} conversions proposées, {gib(s['auto_input_bytes'])} de sources.")
    say("Formats activés — "+str(s["profiles"]))
    say("Les gains seront mesurés après contrôle. Aucune estimation Wii U ou Switch.")
    say("Statuts : "+", ".join(f"{k}={v}" for k,v in s["counts"].items()))

def gui():
    import interface
    interface.show(sys.modules[__name__])

def main():
    if len(sys.argv)==1: gui(); return
    from cli_language import CLI, command_args
    import atelier
    args=command_args(sys.argv[1:])
    if args[0] in ("gallery", "sync-sd", "device", "compare", "ota", "optimize", "firmware", "firmware-test","presets"):
        import companion_cli
        return companion_cli.main(sys.modules[__name__],args[0],args[1:])
    if args[0]=="check":
        import rp6_check
        return rp6_check.cli(sys.modules[__name__],args[1:])
    if args[0]=="usb":
        import usb_series
        return usb_series.cli(sys.modules[__name__],args[1:])
    if args[0] in ("conseils","advice"):
        return atelier.cli(sys.modules[__name__],args[1:],default_lang="en" if args[0]=="advice" else "fr")
    cli=CLI(args)
    choose=cli.choose
    ap=cli.parser(description=cli.text(__doc__),
                 epilog=cli.text("Recommandations par jeu : retroid_audit.py conseils --help"))
    ap.add_argument("action",choices=["audit","convert"])
    ap.add_argument("--source",required=True,metavar=choose("DOSSIER","DIR"),
                    help=choose("Dossier local des jeux","Local games folder"))
    ap.add_argument(*cli.aliases("--sortie","--out"),dest="sortie",required=True,metavar=choose("DOSSIER","DIR"),
                    help=choose("Dossier de sortie distinct","Separate output folder"))
    ap.add_argument(*cli.aliases("--console","--system"),dest="console",choices=list(ALIASES),metavar="ID",
                    help=cli.text("Limiter les conversions à une console")+" ("+", ".join(ALIASES)+")")
    ap.add_argument(*cli.aliases("--ps2-pilote","--ps2-trial"),"--ps2-pilot",dest="ps2_pilote",action="store_true",
                    help=choose("Activer les essais DVD PS2","Enable PS2 DVD trials"))
    ap.add_argument(*cli.aliases("--doublons","--duplicates"),dest="doublons",action="store_true",
                    help=choose("Chercher les doublons exacts","Look for exact duplicates"))
    ap.add_argument(*cli.aliases("--limite","--limit"),dest="limite",metavar="N",type=int,default=0,
                    help=choose("Limiter le nombre de nouveaux fichiers","Limit the number of new output files"))
    ap.add_argument(*cli.aliases("--oui","--yes"),dest="oui",action="store_true",
                    help=choose("Autoriser la conversion avec convert","Allow conversion with the convert command"))
    ap.add_argument("--wiiu",action="store_true",help=cli.text("Autoriser WUA et WUX"))
    ap.add_argument("--switch",action="store_true",help=cli.text(nt.SWITCH_PAUSED))
    ap.add_argument(*cli.aliases("--lot-teste","--tested-batch"),dest="lot_teste",action="store_true",
                    help=cli.text("Autoriser plusieurs essais Nintendo après validation sur console"))
    ap.add_argument("--format",choices=sorted(nt.NINTENDO),help=cli.text("Limiter la conversion à un format Nintendo"))
    for k in TOOLS:
        if k!="adb": ap.add_argument("--"+k,default="",metavar=choose("OUTIL","TOOL"))
    a=ap.parse_args(args)
    if a.action=="convert" and (a.switch or a.format in {"nsz","xcz"} or a.console=="switch"):
        ap.error(cli.text(nt.SWITCH_PAUSED))
    if a.limite<0: ap.error(choose("--limite doit être positive ou nulle","--limit must be zero or a positive integer"))
    root,out=check_roots(a.source,a.sortie)
    es,ws=scan(root,lambda:False,cli.say,a.ps2_pilote,a.doublons,a.wiiu,a.switch)
    j,c=save_reports(out,root,es,ws)
    print_summary(summarize(es),cli.say)
    print(cli.text("Rapports :"),j,c)
    module=sys.modules[__name__]
    raw=atelier.ids.entries(module,es,root,out,lambda:False)
    import collection_rp6
    raw=collection_rp6.save(module,out,"PC",raw)
    atelier.build(module,raw,out,say=cli.say,lang=a.lang)
    if a.action=="convert":
        if not a.oui:
            print(choose("Audit uniquement : ajouter --oui pour autoriser la conversion.",
                         "Audit only. Add --yes to allow conversion."))
            return
        toolpaths={k:find_tool(k,getattr(a,k)) for k in TOOLS if k!="adb"}
        jobs=[e for e in es if e.method and (not a.console or e.system==a.console) and (not a.format or e.method==a.format)]
        if any(e.method in nt.NINTENDO for e in jobs) and a.limite!=1 and not a.lot_teste:
            ap.error(choose("Pour Nintendo, utiliser --limite 1 ou --lot-teste après essai sur console.",
                            "For Nintendo, use --limit 1 or specify --tested-batch after testing on the device."))
        results=execute(root,out,jobs,toolpaths,say=cli.say,limit=a.limite)
        expanded=atelier.export_after(module,out,raw,results,say=cli.say)
        if expanded!=raw:
            cards=collection_rp6.save(module,out,"PC",expanded)
            atelier.build(module,cards,out,say=cli.say,lang=a.lang)
        if any(r[2] not in {"converti","existe","sans gain"} for r in results):
            sys.exit(2)


def _error_report(error=None):
    label="Erreur :"
    message="\nAnnulé." if error is None else str(error)
    if len(sys.argv)>1:
        from cli_language import CLI, command_args
        args=command_args(sys.argv[1:])
        cli=CLI(args,default="en" if args[0] in ("advice","usb","check","gallery","sync-sd","device","compare","ota","optimize","firmware","firmware-test","presets") else "fr")
        label=cli.choose(label,"Error —")
        message=cli.text(message)
    print(message if error is None else f"{label} {message}",file=sys.stderr)


if __name__=="__main__":
    try: main()
    except KeyboardInterrupt:
        _error_report()
        sys.exit(130)
    except Exception as e:
        _error_report(e)
        sys.exit(1)
