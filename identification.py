"""Lecture bornée des métadonnées publiques, sans charger le jeu ni exécuter son contenu."""
from __future__ import annotations
from pathlib import Path, PurePosixPath
import hashlib
import os
import json
import re
import struct
import uuid
import nintendo as nt
import sony_disc

ID_RULES={
    "ps1":r"[A-Z]{4}-[0-9]{5}","ps2":r"[A-Z]{4}-[0-9]{5}",
    "psp":r"[A-Z]{4}[0-9]{5}","ps3":r"[A-Z]{4}[0-9]{5}","vita":r"[A-Z]{4}[0-9]{5}",
    "gc":r"[A-Z0-9]{6}","wii":r"[A-Z0-9]{6}",
    "wiiu":r"0005000[0CE][0-9A-F]{8}", "switch":r"01[0-9A-F]{14}",
    "gba":r"[A-Z0-9]{4}","nds":r"[A-Z0-9]{4}"
}
def normalize(system,x):
    val=x.strip().upper() if isinstance(x,str) else ""
    if system in {"ps1","ps2","ps3","psp","vita"}:
        m=re.fullmatch(r"([A-Z]{4})[-_ ]?(\d{3})\.?(\d{2})",val)
        if m: val=m[1]+("-" if system in {"ps1","ps2"} else "")+m[2]+m[3]
    return val if system in ID_RULES and re.fullmatch(ID_RULES[system],val) else ""

def from_name(system,path):
    if system not in ID_RULES: return set()
    pattern=ID_RULES[system]
    if system in {"ps1","ps2","ps3","psp","vita"}: pattern=r"[A-Z]{4}[-_ ]?\d{3}\.?\d{2}"
    stem=path.stem
    if system in {"gc","wii","nds","gba"}:
        # Éviter de prendre un mot de quatre ou six lettres pour un ID.
        chunks=re.findall(r"[\[(]([A-Z0-9]+)[\])]",stem)
        if stem.isupper() and any(c.isdigit() for c in stem): chunks.append(stem)
        return {x for x in chunks if normalize(system,x) and any(c.isdigit() for c in x) and not x.isdigit()}
    return {normalize(system,x) for x in re.findall(r"(?<![A-Z0-9])("+pattern+r")(?![A-Z0-9])",stem.upper())}

def nintendo_disc(f,ext):
    f.seek(0)
    head=f.read(128)
    if ext in {".rvz",".wia"}:
        if head[:4] not in {b"RVZ\1",b"WIA\1"}: return None
        f.seek(0x58)
        head=f.read(128)
    elif ext==".wbfs":
        if len(head)<13 or head[:4]!=b"WBFS" or not 9<=head[8]<=16: return None
        f.seek(1<<head[8])
        head=f.read(128)
    if len(head)<32: return None
    if head[24:28]==bytes.fromhex("5d1c9ea3"): sysid="wii"
    elif head[28:32]==bytes.fromhex("c2339f3d"): sysid="gc"
    else: return None
    code=normalize(sysid,head[:6].decode("ascii","replace"))
    if code: return sysid,code,head[7]
    return None

def read_switch(path,f):
    """Seuls les noms des entrées .tik de la table publique sont lus."""
    size=path.stat().st_size
    if path.suffix.lower() in {".nsp",".nsz"}: items=nt.directory(f,0,size,b"PFS0")
    else:
        if nt.read_at(f,0x100,4,size)!=b"HEAD": return set()
        off=struct.unpack("<Q",nt.read_at(f,0x130,8,size))[0]
        table=nt.directory(f,off,size,b"HFS0")
        if "secure" not in table: return set()
        start,length=table["secure"]
        items=nt.directory(f,start,start+length,b"HFS0")
    return {k[:16].upper() for k in items if re.fullmatch(r"01[a-f0-9]{30}\.tik",k)}

def read_meta(path,sysid):
    ext=path.suffix.lower()
    with path.open("rb") as f:
        if ext in {".iso",".gcm",".rvz",".wia",".wbfs"}:
            match=nintendo_disc(f,ext)
            if match: return (*match,"")
        if ext==".ps3":
            return "ps3",normalize("ps3",f.read(64).decode("ascii").strip()),None,""
        if ext==".pkg" and sysid in {"?","ps3"}:
            data=f.read(96)
            if data[:4]==b"\x7fPKG":
                m=re.match(rb"[A-Z]{2}\d{4}-([A-Z]{4}\d{5})_",data[48:])
                if m and m[1][:2] in {b"NP",b"BC",b"BL"}: return "ps3",m[1].decode(),None,""
        if ext in {".nsp",".nsz",".xci",".xcz"} and sysid!="switch2":
            ids=read_switch(path,f)
            if len(ids)>1: return "switch","multiple",None,""
            if ids: return "switch",ids.pop(),None,""
        if ext in {".gba",".nds"}:
            target=ext[1:]
            f.seek(0xAC if ext==".gba" else 12)
            return target,normalize(target,f.read(4).decode("ascii")),None,""
        if path.name.upper()=="PARAM.SFO" and path.stat().st_size<=1024*1024:
            code,title=sony_disc.read_sfo(f.read(1024*1024))
            return sysid,normalize(sysid,code),None,title
    if ext in {".iso",".cso",".pbp",".bin",".img"} and sysid in {"?","psp","ps1","ps2","ps3"}:
        system,code,title=sony_disc.identify(path)
        if code: return system,normalize(system,code),None,title
    return sysid,"",None,""

def hashkey(*args):
    return hashlib.sha256(json.dumps(args,ensure_ascii=True).encode()).hexdigest()[:32]

def receipt_id(path):
    stat=path.stat()
    return hashkey(str(path.resolve()),stat.st_size,stat.st_mtime_ns)

def _record(out,path):
    # A stable slot keeps a known digest available even if length or mtime changes.
    relative = path.relative_to(out/"convertis")
    return out/"correspondances"/(hashkey("v2",os.path.normcase(str(relative)))+".json")


def _read_record(out,p):
    if nt.checked(p,out).stat().st_size>1024*1024:
        raise ValueError("Preuve de conversion absente ou non concordante.")
    return json.loads(p.read_bytes())


def _write_record(out,path,data):
    import retroid_audit as r
    p=_record(out,path)
    r.safe_output(out,p)
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_name(".rp6-"+uuid.uuid4().hex+".part")
    try:
        with tmp.open("x", encoding="utf-8") as file:
            json.dump(data,file,ensure_ascii=True)
            file.flush()
            os.fsync(file.fileno())
        os.replace(tmp,p)
        # A stale withdrawn record cannot authorize a transfer.
        try: p.with_suffix(".revoked").unlink(missing_ok=True)
        except OSError: pass
    finally:
        tmp.unlink(missing_ok=True)


def begin_recheck(out,path):
    """Withdraw authority before any attempt. Keep the last digest for early rejection."""
    p=_record(out,path)
    revoked=p.with_suffix(".revoked")
    if p.exists():
        # Rename first. No new file or space is needed to withdraw the proof.
        nt.checked(p,out)
        if revoked.exists(): p.replace(revoked)
        else: p.rename(revoked)
    if revoked.exists():
        p=revoked
    elif path.is_file():
        p=out/"correspondances"/(receipt_id(path)+".json")
        if not p.exists(): return None
    else:
        return None
    try:
        data=_read_record(out,p)
    except (ValueError,RecursionError):
        data={}
    prior=data.get("output_sha256") if isinstance(data,dict) else None
    if not isinstance(prior,str) or not re.fullmatch("[a-f0-9]{64}",prior): prior=None
    return prior


def record_verified(out,path,root,entry,version,source,digest,stop):
    """Only the round-trip verifier can supply this pair of digests."""
    import conseils
    import retroid_audit as r
    original=game(entry.system,entry.path,root,entry,stop=stop)
    conseils.personalise(original,conseils.records(out).get(original["game_key"],[]))
    data={k:original[k] for k in ("system","gid","revision","title","path","game_key","identity")}
    data.update(schema=2, verified=True, root=str(root), titles=entry.titles,
                method=entry.method,tool=r.CONVERTERS[entry.method],version=version,
                target=path.relative_to(out/"convertis").as_posix(),
                source_sha256=source, output_sha256=digest)
    if r.source_digest(root,entry.path,entry.method,entry.titles,stop)!=source:
        raise ValueError("Sources modifiées pendant conversion.")
    if r.existing_digest(path,out,stop)!=digest:
        raise ValueError("Sortie modifiée pendant la vérification.")
    nt.check_stop(stop)
    _write_record(out,path,data)


def receipt(out,path,stop=lambda:False):
    import retroid_audit as r
    try:
        managed=path.is_relative_to(out/"convertis")
        p=_record(out,path) if managed else out/"correspondances"/(receipt_id(path)+".json")
        d=_read_record(out,p)
        if not isinstance(d,dict) or not isinstance(d.get("game_key"),str) or not re.fullmatch("[a-f0-9]{32}",d["game_key"]): return {}
        allowed={".chd": {"ps1","ps2","saturn","dc","pcecd","segacd"},
                 ".wua":{"wiiu"},".wux":{"wiiu"},".nsz":{"switch"},".xcz":{"switch"},
                 ".cso":{"psp"},".rvz":{"gc","wii"}}
        if d.get("system") not in allowed.get(path.suffix.lower(),set()): return {}
        if d.get("gid")!=normalize(d["system"],d.get("gid")) or is_extra(d["system"],d["gid"]): return {}
        rev=d.get("revision")
        if rev is not None and (type(rev) is not int or not 0<=rev<=255): return {}
        digest=d.get("output_sha256")
        if not isinstance(digest,str) or not re.fullmatch("[a-f0-9]{64}",digest): return {}
        if managed:
            method=d.get("method")
            if (d.get("schema")!=2 or d.get("verified") is not True
                    or r.FORMATS.get(method)!=path.suffix.lower()
                    or d.get("tool")!=r.CONVERTERS[method]
                    or not isinstance(d.get("version"),str) or not d["version"]
                    or Path(d["target"])!=path.relative_to(out/"convertis")
                    or not isinstance(d["titles"],dict)
                    or Path(d["path"]).is_absolute() or ".." in Path(d["path"]).parts):
                return {}
            if r.source_digest(Path(d["root"]),d["path"],method,d["titles"],stop)!=d["source_sha256"]:
                return {}
        if nt.filehash(nt.checked(path,out if managed else path.parent),stop)!=digest: return {}
        # A concurrent recheck may have invalidated this record during hashing.
        if managed and _read_record(out,p)!=d: return {}
        return d
    except InterruptedError: raise
    except (OSError,ValueError,TypeError,KeyError,AttributeError,RecursionError): return {}

def is_extra(system,gid):
    return bool((system=="switch" and gid and not gid.endswith("000")) or
                (system=="wiiu" and gid[:8] in {"0005000C","0005000E"}))

def _bundle_key(key,entry,root):
    """Track media and update changes without reading the full payload again."""
    if not entry or not (entry.refs or entry.titles): return key
    files=list(entry.refs)
    if entry.titles:
        files.extend(str(Path(folder)/"code"/"app.xml") for folder in sorted(entry.titles))
    stamps=[]
    for rel in files:
        info=nt.checked(root/rel,root).stat()
        stamps.append((rel,info.st_size,info.st_mtime_ns))
    return hashkey(key,entry.bundle_bytes,sorted(entry.titles.items()),stamps)

def comparisons(rows):
    """Return copy/source indexes after identity overrides, never from USB."""
    unique={}
    for i,row in enumerate(rows):
        key=row.get("game_key")
        if isinstance(key,str) and re.fullmatch("[a-f0-9]{32}",key):
            unique[key]=i if key not in unique else None
    for i,row in enumerate(rows):
        key,source=row.get("game_key"),row.get("source_game_key")
        if not isinstance(source,str) or not isinstance(key,str) or unique.get(key)!=i: continue
        j=unique.get(source)
        if j is None or j==i: continue
        original=rows[j]
        if original.get("source_game_key") or original.get("kind") or row.get("kind") or not row.get("gid"): continue
        if row.get("origin")=="USB" or original.get("origin")!=row.get("origin"): continue
        if any(original.get(k)!=row.get(k) for k in ("system","gid","revision")): continue
        yield i,j

def game(system,path,root=None,entry=None,out=None,*,stop=lambda:False,_checked_receipt=None):
    """Avec root=None, index de noms uniquement. Ne jamais ouvrir un chemin tiré d'un rapport."""
    import retroid_audit as r
    path=str(path).replace("\\","/")
    shown=PurePosixPath(path)
    ext=shown.suffix.lower()
    if system not in r.NAMES: system="?"
    hint=r.EXT_HINT.get(ext,"ps3" if ext==".ps3" else "?")
    if system=="?": system=hint
    mismatch=hint not in {"?",system} and not (system=="switch2" and hint=="switch")
    title=shown.stem
    identity="Non identifié"
    gid=""
    rev=None
    evidence=""
    notes=[]
    detected=system
    internal_title=""
    src=None
    file_info=None
    ref={}
    if root is not None:
        try:
            src=nt.checked(root/path,root)
            file_info=src.stat()
        except (OSError,ValueError,TypeError):
            src=None
            notes.append("Métadonnées internes inaccessibles ou non reconnues.")
    if entry and entry.titles:
        gids={normalize("wiiu",v[:16]) for v in entry.titles.values() if v.lower().startswith("00050000")}
        gid=next(iter(gids),"") if len(gids)<=1 else "multiple"
        title=shown.parent.parent.name or (root.name if root else "Jeu Wii U")
        identity="Métadonnées Wii U"
        ext=".dossier"
    elif src is not None:
        try:
            if out and ext in {".cso",".rvz",".wua",".wux",".nsz",".xcz",".chd"}:
                ref=_checked_receipt if _checked_receipt is not None else receipt(out,src,stop)
            if ext==".cue" and entry and entry.refs: src=nt.checked(root/entry.refs[0],root)
            detected,gid,rev,internal_title=read_meta(src,system)
            if gid: identity="Métadonnées"
            elif ref.get("gid") and system in {ref["system"],"?"}:
                detected=ref["system"]
                gid=normalize(detected,ref["gid"])
                rev=ref.get("revision") if type(ref.get("revision"))==int else None
                identity="Correspondance de conversion"
            if shown.name.upper()=="PARAM.SFO":
                title=internal_title or shown.parent.name
                ext=".dossier"
        except InterruptedError: raise
        except (OSError,ValueError,TypeError,IndexError,struct.error,OverflowError):
            ref={}
            notes.append("Métadonnées internes inaccessibles ou non reconnues.")
    if detected and system=="?": system=detected
    names=from_name(system,shown)
    if mismatch or gid=="multiple" or (gid and detected!=system) or len(names)>1 or (gid and names and gid not in names):
        gid,rev,identity="",None,"Conflit à vérifier"
        notes.append("Identifiants ou consoles contradictoires. Profil par titre suspendu.")
    elif not gid and names:
        gid=next(iter(names))
        identity="Nom du fichier"
    if internal_title and gid: title=internal_title
    if gid and identity=="Nom du fichier":
        notes.append("Confirmer l’identifiant dans l’émulateur avant tout essai.")
    if gid and identity!="Conflit à vérifier":
        title=re.sub(r"[\[(]"+re.escape(gid)+r"[\])]","",title,flags=re.I).strip() or title
    if system=="?" and ext==".pkg": notes.append("Fichier PKG de plateforme à confirmer.")
    if ext==".rpx" and shown.parent.name.lower()=="code": title=shown.parent.parent.name
    if is_extra(system,gid) or (system in {"switch","wiiu"} and re.search(r"(?i)(?:^|[\W_])(?:updates?|dlc|patch|maj|upd)(?:$|[\W_])",path)):
        evidence="complément"
    if identity=="Conflit à vérifier": evidence="conflit"
    if ext in {".zip",".7z",".rar",".pkg",".cia"}: notes.append("Paquet ou archive. Vérifier la nature du contenu et son installation.")
    key=hashkey(system,path,ext,gid,rev)
    if file_info is not None:
        key=hashkey(key,str(root),file_info.st_size,file_info.st_mtime_ns)
        try:
            key=_bundle_key(key,entry,root)
        except (OSError,ValueError,TypeError):
            evidence="conflit"
            key=hashkey(key,"incomplete")
            notes.append("Métadonnées internes inaccessibles ou non reconnues.")
    result=dict(system=system,path=path,format=ext.lstrip(".").upper() or "DOSSIER",title=title[:250],
                gid=gid,identity=identity,revision=rev,game_key=key,notes=notes,kind=evidence,
                proposed=str(entry.target).replace("\\","/") if entry and entry.target else "")
    source_key=ref.get("game_key")
    if (not evidence and gid and ref.get("system")==system and normalize(system,ref.get("gid"))==gid
            and rev==ref.get("revision") and isinstance(source_key,str)
            and re.fullmatch(r"[a-f0-9]{32}",source_key) and source_key!=key):
        result["source_game_key"]=source_key
    return result


def previous_copy(original,out,wua_target="",stop=lambda:False):
    """Cherche une sortie déjà vérifiée à son emplacement prévu, sans parcourir le dossier."""
    if original["kind"] or original.get("source_game_key"): return
    target=original["proposed"] or wua_target
    if not target:
        # L'audit en lecture seule n'active pas tous les formats de conversion.
        suffix={("wiiu","WUD"):".wux",("switch","NSP"):".nsz",
                ("switch","XCI"):".xcz",("ps2","ISO"):".chd"}.get((original["system"],original["format"]))
        if not suffix: return
        target=str(PurePosixPath(original["path"]).with_suffix(suffix))
    folder=out/"convertis"
    try:
        dest=nt.checked(folder/target,out)
        saved=receipt(out,dest,stop)
        if saved.get("game_key")!=original["game_key"] or saved.get("system")!=original["system"]: return
        # Reuse this check within this call only to avoid hashing large files twice.
        copy=game(original["system"],target,folder,out=out,_checked_receipt=saved)
    except InterruptedError: raise
    except (ValueError,OSError): return
    if copy.get("source_game_key")==original["game_key"] or (not saved.get("gid") and not copy["kind"]):
        copy["converted_from"]=original["game_key"]
        copy["notes"].append("Copie retrouvée dans les résultats. Vérifier séparément son fonctionnement en jeu.")
        return copy

def entries(r,es,root,out,stop):
    accepted=r.GAME_EXT|{".ps3",".gg",".pce",".cia",".smd",".32x",".dsi",".fds",".ws",".ngp"}
    result=[]
    for e in es:
        nt.check_stop(stop)
        p=PurePosixPath(str(e.path).replace("\\","/"))
        if any(x.casefold() in {"bios","firmware","textures","saves","cheats","savestates","savedata","downloaded_media","dev_flash","shadercache"} for x in p.parts[:-1]): continue
        if p.name.upper()=="PARAM.SFO" and (p.parent.name.upper()=="PS3_GAME" or
                (e.system=="ps3" and re.fullmatch(r"[A-Z]{4}\d{5}",p.parent.name))):
            result.append(game("ps3",e.path,root,e,out))
            continue
        if e.status in {"interne","piste"}: continue
        if not e.titles and (p.suffix.lower() not in accepted or p.suffix.lower() in {".rap",".rif",".sub",".exe",".mdf",".elf"}): continue
        if p.suffix.lower()==".bin" and e.system not in {"ps1","ps2","md","saturn","segacd","pcecd"}: continue
        original=game(e.system,e.path,root,e,out,stop=stop)
        result.append(original)
        if root is not None and out is not None:
            wua_target=""
            if e.titles and original["gid"] and not e.target:
                # Same naming as nintendo.collect_wii, even with conversion turned off.
                base=p.parent.parent
                label=base.name or root.name or "WiiU"
                wua_target=str(base.parent/f"{label} [{original['gid'].lower()}].wua")
            copy=previous_copy(original,out,wua_target,stop)
            if copy: result.append(copy)
    return result
