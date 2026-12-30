"""Prise en charge Wii U et Switch. Fichiers temporaires isolés, vérification systématique."""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import stat
import struct
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

NINTENDO = {"wua", "wux", "nsz", "xcz"}
PROFILES = {"wua": "Wii U · WUA", "wux": "Wii U · WUX", "nsz": "Switch · NSZ", "xcz": "Switch · XCZ"}
SIZES = {"wua": 2, "wux": 1, "nsz": 2, "xcz": 2}
WII_TYPES = {"00050000": "base", "0005000e": "mise à jour", "0005000c": "DLC"}
WII_DIRS = ("code", "content", "meta")
SECTOR = 32768
WUX_ID = b"WUX0\x2e\xd0\x99\x10"
WUX_HEAD = struct.Struct("<8sI4xQI4x")
U32 = struct.Struct("<I")
CHUNK = 4 * 1024**2

def check_stop(stop):
    if stop():
        raise InterruptedError("Opération annulée")

def checked(path, root, directory=False):
    """Refuse les chemins ambigus, les liens et les fichiers spéciaux."""
    parts = path.relative_to(root).parts
    if ".." in parts or not path.resolve().is_relative_to(root):
        raise ValueError("Chemin hors de la source")
    loc = root
    for part in parts:
        loc = loc / part
        s = loc.lstat()
        if stat.S_ISLNK(s.st_mode) or getattr(s, "st_file_attributes", 0) & 0x400:
            raise ValueError("Lien ou jonction dans " + str(path))
    if not (path.is_dir() if directory else path.is_file()):
        raise ValueError("Chemin absent ou non ordinaire " + str(path))
    return path

def filehash(src, stop, copy_to=None):
    h = hashlib.sha256()
    def read_blocks(f, dest):
        while b := f.read(CHUNK):
            check_stop(stop)
            h.update(b)
            if dest is not None:
                dest.write(b)
    with src.open("rb") as f:
        if copy_to is None:
            read_blocks(f, None)
        else:
            with copy_to.open("xb") as dest:
                read_blocks(f, dest)
    return h.hexdigest()

def xml_document(path, root):
    checked(path, root)
    if path.stat().st_size > 2 * 1024**2:
        raise ValueError("XML trop grand")
    data = path.read_bytes()
    if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper() or b"\0" in data:
        raise ValueError("Structure XML non prise en charge")
    try:
        return ET.fromstring(data)
    except (ET.ParseError, LookupError) as exc:
        raise ValueError("XML invalide " + path.name) from exc

def xml_item(doc, name):
    matches = [n for n in doc if n.tag.split("}")[-1] == name]
    if len(matches) != 1 or not matches[0].text:
        raise ValueError("Champ XML absent ou ambigu " + name)
    return matches[0].text.strip().lower()

def title_info(folder, root):
    for sub in WII_DIRS:
        checked(folder / sub, root, True)
    app = xml_document(folder / "code/app.xml", root)
    meta = xml_document(folder / "meta/meta.xml", root)
    xml_document(folder / "code/cos.xml", root)
    tid = xml_item(app, "title_id")
    ver = xml_item(app, "title_version")
    if not re.fullmatch(r"[a-f0-9]{16}", tid) or tid[:8] not in WII_TYPES:
        raise ValueError("Identifiant Wii U inconnu, titre système ou démo")
    if not re.fullmatch(r"[a-f0-9]{1,8}", ver) or int(ver,16) > 65535:
        raise ValueError("Version Wii U invalide")
    # Cemu lit app.xml en hexadécimal. Pour un correctif, meta.xml peut décrire le jeu de base.
    allowed = {tid}
    if tid.startswith("0005000e"):
        allowed.add("00050000" + tid[8:])
    if xml_item(meta, "title_id") not in allowed:
        raise ValueError("Identifiants app.xml et meta.xml incompatibles")
    if tid.startswith("00050000") and not any(p.suffix.lower()==".rpx" and p.is_file() for p in (folder/"code").iterdir()):
        raise ValueError("Exécutable RPX absent pour la base")
    return tid, int(ver,16)

def entries_under(folder, stop):
    """Visite tous les éléments, y compris les répertoires vides."""
    def fail(exc):
        raise exc
    for base, dirs, names in os.walk(folder, followlinks=False, onerror=fail):
        check_stop(stop)
        seen = set()
        for name in sorted(dirs + names):
            path = Path(base) / name
            s = path.lstat()
            if stat.S_ISLNK(s.st_mode) or getattr(s,"st_file_attributes",0) & 0x400:
                raise ValueError("Lien ou jonction dans " + str(path))
            if not (stat.S_ISDIR(s.st_mode) or stat.S_ISREG(s.st_mode)):
                raise ValueError("Entrée non ordinaire dans " + str(path))
            if name.casefold() in seen or name in (".","..") or any(c in name for c in '\\/:*?"<>|') or name.endswith((" ", ".")):
                raise ValueError("Nom ambigu ou incompatible avec Windows " + name)
            seen.add(name.casefold())
            yield path, stat.S_ISDIR(s.st_mode), s.st_size

def collect_wii(root, files, stop, warnings):
    """Prépare un travail par jeu. Les ancres sont des fichiers déjà comptés dans l'audit."""
    members, plans, reasons = set(), {}, {}
    candidates = set()
    for path, _ in files:
        if (path.parent.name.lower(),path.name.lower()) in {("code","app.xml"),("meta","meta.xml")}:
            parent = path.parent.parent
            if parent.is_relative_to(root) and not any(x.lower() in {"mlc01","dev_hdd0","dev_flash","shadercache","saves","savedata"} for x in (root.name,*parent.relative_to(root).parts)):
                if (parent/"code").is_dir() or (parent/"content").is_dir():
                    candidates.add(parent)
    if not candidates:
        return members, plans, reasons
    sizes = defaultdict(int)
    for path, size in files:
        check_stop(stop)
        for parent in path.parents:
            if parent in candidates and path.relative_to(parent).parts[0].lower() in WII_DIRS:
                members.add(path)
                sizes[parent] += size
                break
            if parent==root:
                break
    groups = defaultdict(list)
    rejected = set()
    for folder in sorted(candidates):
        check_stop(stop)
        anchor = folder / "code/app.xml"
        if not anchor.is_file():
            anchor = folder / "meta/meta.xml"
        try:
            if any(parent in candidates for parent in folder.parents):
                raise ValueError("Titre Wii U imbriqué")
            tid, ver = title_info(folder,root)
            groups[tid[8:]].append((tid,ver,folder,anchor))
        except (ValueError,OSError) as exc:
            reasons[anchor] = str(exc)
            warnings.append(f"{folder.relative_to(root)} — {exc}")
            for xml in (folder/"code/app.xml",folder/"meta/meta.xml"):
                try:
                    tid = xml_item(xml_document(xml,root),"title_id")
                    if re.fullmatch(r"0005000[0ce][a-f0-9]{8}",tid):
                        rejected.add(tid[8:])
                except (ValueError,OSError):
                    pass
    for suffix, items in groups.items():
        bases = [row for row in items if row[0][:8]=="00050000"]
        problem = ""
        if suffix in rejected:
            problem = "Métadonnées d'un composant associé invalides"
        elif not bases:
            problem = "Mise à jour ou DLC sans jeu de base dans la source"
        elif len({row[0] for row in items}) != len(items):
            problem = "Plusieurs exemplaires ou versions du même composant"
        if problem:
            for _,_,_,anchor in items:
                reasons[anchor] = problem
            warnings.append("Wii U " + suffix + " — " + problem)
            continue
        tid,_,base,anchor = bases[0]
        group = sorted(items)
        tag = f"{base.name or 'WiiU'} [{tid}].wua"
        dest = base.relative_to(root).parent / tag
        info = {str(f.relative_to(root)): f"{i}_v{v}" for i,v,f,_ in group}
        plans[anchor] = (info, sum(sizes[f] for _,_,f,_ in group), str(dest))
        for _,_,_,other in group:
            if other != anchor:
                reasons[other] = "Associé à " + str(dest)
    return members, plans, reasons

def manifest(root, mapping, stop, stage=None):
    result = {}
    for location, label in mapping.items():
        folder = checked(root/location, root, True)
        tid, ver = title_info(folder, root)
        if label != f"{tid}_v{ver}":
            raise ValueError("Métadonnées modifiées depuis l'audit")
        result[label] = None
        for sub in WII_DIRS:
            check_stop(stop)
            key = label + "/" + sub
            result[key] = None
            if stage is not None:
                (stage/key).mkdir(parents=True, exist_ok=False)
            for path, is_dir, size in entries_under(folder/sub, stop):
                name = label + "/" + path.relative_to(folder).as_posix()
                dest = stage/name if stage is not None else None
                if is_dir:
                    if dest is not None:
                        dest.mkdir()
                    result[name] = None
                else:
                    result[name] = (size, filehash(path,stop,dest))
    return result

def make_wua(root, mapping, source_bytes, work, result, tool, call, stop):
    stage, restored = work/"pack", work/"restored"
    stage.mkdir()
    original = manifest(root, mapping, stop, stage)
    if sum(value[0] for value in original.values() if value) != source_bytes:
        raise ValueError("Taille des dossiers modifiée depuis l'audit")
    call([tool,stage.name,result.name],work)
    checked(result, work)
    shutil.rmtree(stage)
    check_stop(stop)
    call([tool,result.name,restored.name],work)
    checked(restored,work,True)
    check = {}
    for path, is_dir, size in entries_under(restored,stop):
        name = path.relative_to(restored).as_posix()
        check[name] = None if is_dir else (size,filehash(path,stop))
        if name not in original or original[name] != check[name]:
            raise ValueError("Écart après extraction WUA — " + name)
    if original != check:
        raise ValueError("Fichier ou dossier absent après extraction WUA")
    if manifest(root,mapping,stop) != original:
        raise ValueError("Contenu Wii U modifié pendant le traitement")
    count = sum(x is not None for x in original.values())
    return f"WUA — {len(mapping)} composant(s), {count} fichiers, chemins, dossiers et SHA-256 conformes"

def is_wud(path):
    if not 3*SECTOR <= path.stat().st_size <= 32*1024**3 or path.stat().st_size % SECTOR:
        return False
    with path.open('rb') as src:
        head = src.read(4)
        src.seek(0x10000)
        return head == b"WUP-" and src.read(4)==b"\xcc\x54\x9e\xb9"

def payload_offset(count):
    return ((WUX_HEAD.size + 4*count + SECTOR-1)//SECTOR)*SECTOR

def verify_wux(path, expected_size, stop):
    h = hashlib.sha256()
    with path.open("rb") as f:
        fields = WUX_HEAD.unpack(f.read(WUX_HEAD.size))
        if fields != (WUX_ID,SECTOR,expected_size,0):
            raise ValueError("En-tête WUX invalide")
        count = expected_size//SECTOR
        table = f.read(4*count)
        if len(table)!=4*count:
            raise ValueError("Table WUX tronquée")
        start = payload_offset(count)
        last_index = None
        for (index,) in struct.iter_unpack("<I",table):
            check_stop(stop)
            if index != last_index:
                offset = start + SECTOR*index
                if f.tell()!=offset:
                    f.seek(offset)
                block = f.read(SECTOR)
                if len(block)!=SECTOR:
                    raise ValueError("Secteur WUX manquant")
                last_index = index
            h.update(block)
    return h.hexdigest()

def make_wux(src, result, stop):
    if not is_wud(src):
        raise ValueError("En-tête WUD absent ou taille invalide")
    size = src.stat().st_size
    count = size//SECTOR
    table, index = bytearray(count*4), {}
    h = hashlib.sha256()
    with src.open("rb") as f, result.open("xb") as output:
        output.write(WUX_HEAD.pack(WUX_ID,SECTOR,size,0))
        output.seek(payload_offset(count))
        for i in range(count):
            check_stop(stop)
            block = f.read(SECTOR)
            if len(block)!=SECTOR:
                raise ValueError("WUD incomplet")
            h.update(block)
            key = hashlib.sha256(block).digest()
            if key not in index:
                index[key] = len(index)
                output.write(block)
            U32.pack_into(table,4*i,index[key])
        output.seek(WUX_HEAD.size)
        output.write(table)
    del index, table
    if verify_wux(result,size,stop)!=h.hexdigest() or filehash(src,stop)!=h.hexdigest():
        raise ValueError("La relecture du disque WUX diffère de la source WUD")
    return "WUX — SHA-256 du disque reconstruit en flux conforme au WUD " + h.hexdigest()

# Lecture des tables de fichiers publiques. Les contenus NCA restent opaques.
def read_at(stream, offset, length, end):
    if offset < 0 or length < 0 or offset+length > end:
        raise ValueError("Adresse hors du conteneur Switch")
    stream.seek(offset)
    data = stream.read(length)
    if len(data)!=length:
        raise ValueError("Fichier Switch incomplet")
    return data

def directory(stream, start, end, magic):
    ident, count, string_len = struct.unpack_from("<4sII",read_at(stream,start,16,end))
    if ident!=magic or not 1<=count<=32768 or not 1<=string_len<=8*1024**2:
        raise ValueError("Table Switch invalide ou non prise en charge")
    stride = 24 if magic==b"PFS0" else 64
    records = read_at(stream,start+16,stride*count,end)
    names = read_at(stream,start+16+stride*count,string_len,end)
    base = start+16+stride*count+string_len
    items = {}
    for i in range(count):
        off, size, offset = struct.unpack_from("<QQI",records,i*stride)
        if offset>=string_len or base+off+size>end:
            raise ValueError("Entrée Switch tronquée ou non standard")
        pos = names.find(b"\0",offset,min(offset+513,string_len))
        if pos<0:
            raise ValueError("Nom d'entrée Switch hors limites")
        name=names[offset:pos].decode("utf-8").lower()
        if not name or name in items or name in (".","..") or any(c in name for c in "/\\:"):
            raise ValueError("Nom d'entrée Switch non reconnu ou répété")
        items[name] = (base+off,size)
    return items

def ncz_block(stream, start, size):
    end = start+size
    magic, n = struct.unpack("<8sQ", read_at(stream,start+0x4000,16,end))
    if magic!=b"NCZSECTN" or not 1<=n<=65536:
        raise ValueError("Structure NCZ inconnue")
    pos=start+0x4010+n*64
    block=read_at(stream,pos,24,end)
    if block[:8]!=b"NCZBLOCK":
        raise ValueError("Compression solide ou format non lisible par blocs")
    exponent=block[11]
    count, unpacked=struct.unpack_from("<IQ",block,12)
    if block[8]!=2 or not (14<=exponent<=32) or not unpacked or count != ((unpacked-1)>>exponent)+1 or count>2**23:
        raise ValueError("Table de blocs NCZ incohérente")
    sizes=read_at(stream,pos+24,count*4,end)
    if sum(x[0] for x in struct.iter_unpack("<I",sizes)) != end-(pos+24+count*4):
        raise ValueError("Taille des blocs NCZ incohérente")
    return exponent

def inspect_switch(path):
    ext = path.suffix.lower()
    with path.open("rb") as f:
        end = path.stat().st_size
        if ext in {".nsp",".nsz"}:
            items = directory(f,0,end,b"PFS0")
        elif ext in {".xci",".xcz"}:
            if read_at(f,0x100,4,end)!=b"HEAD":
                raise ValueError("En-tête XCI non standard ou incomplet")
            off = struct.unpack("<Q",read_at(f,0x130,8,end))[0]
            table = directory(f,off,end,b"HFS0")
            if "secure" not in table:
                raise ValueError("Partition de jeu introuvable")
            start,size = table["secure"]
            items = directory(f,start,min(start+size,end),b"HFS0")
        else:
            raise ValueError("Format Switch inconnu")
        blocks = [ncz_block(f,*item) for name,item in items.items() if name.endswith(".ncz")]
        if ext in {".nsz",".xcz"}:
            if not blocks:
                raise ValueError("Aucune piste NCZ compressée par blocs")
            return len(blocks)
        if blocks or not any(name.endswith(".nca") and size>0x4000 for name,(_,size) in items.items()):
            raise ValueError("Aucun contenu Switch de jeu identifié")
        # Indices visibles seulement. Les noms ne prouvent pas le type de contenu.
        ids=set(re.findall(r"(?i)(?<![a-f0-9])(01[a-f0-9]{14})(?![a-f0-9])",path.stem.lower()))
        ids.update(name[:16] for name in items if re.fullmatch(r"01[a-f0-9]{30}\.tik",name))
        if any(not ident.endswith("000") for ident in ids) or len(ids)>1:
            raise ValueError("Indice de mise à jour, DLC ou paquet combiné")
    return 0

def switch_method(path,root):
    names=path.relative_to(root).parts
    if re.search(r"(?i)(?:^|[^a-z0-9])(?:switch[ _-]*2|nx2|ns2)(?:$|[^a-z0-9])", " ".join((root.name,*names))):
        raise ValueError("Switch 2 hors conversion")
    if re.search(r"(?i)(?:^|[^\w]|_)(?:upd|update[s]?|patch(?:es)?|dlcs?|add[- ]?ons?|maj|mise[s]? à jour|extras)(?:$|[^\w]|_)", " ".join((root.name,*names))):
        raise ValueError("DLC ou mise à jour probable, paquet conservé")
    inspect_switch(path)
    return {".nsp":"nsz",".xci":"xcz"}[path.suffix.lower()]

def make_switch(root,src,work,result,tool,call,stop):
    if switch_method(src,root) != result.suffix[1:]:
        raise ValueError("Format différent de l'audit")
    # Une copie isolée évite tout accès en écriture de NSZ à la source.
    local=work/("input"+src.suffix.lower())
    original=filehash(src,stop,local)
    packed=work/"packed"
    restored=work/"restored"
    packed.mkdir()
    restored.mkdir()
    check_stop(stop)
    call([tool,"-C","--block","--bs","20","--keep","--verify","--level","5",
          "--threads","2","--multi","1","--output",packed,local],work)
    produced=checked(packed/("input"+result.suffix),work)
    count=inspect_switch(produced)
    local.unlink()
    check_stop(stop)
    call([tool,"-D","--output",restored,produced],work)
    recovered=checked(restored/local.name,work)
    if recovered.stat().st_size!=src.stat().st_size or filehash(recovered,stop)!=original:
        raise ValueError("Conteneur restauré non identique à l'original, conversion rejetée")
    if filehash(src,stop)!=original:
        raise ValueError("Source modifiée pendant la conversion")
    produced.rename(result)
    return f"{count} fichier(s) NCZ par blocs, SHA-256 du conteneur complet identique {original}"
