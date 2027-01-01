"""Catalogue des fichiers accessibles, profils et raccourcis. Aucun accès aux données privées des applications."""
from __future__ import annotations
import csv
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shlex
import time
import uuid

PSID = r"[A-Z]{4}\d{5}"
NAME = r"[^\x00-\x1f\\/:*?\"<>|]{1,140}"
def clean_name(value):
    value=value.strip()
    if not re.fullmatch(NAME,value) or value.endswith(".") or re.fullmatch(r"(?i)(?:COM\d|LPT\d|CON|AUX|NUL|PRN)(?:\..*)?",value):
        raise ValueError("Nom de jeu incompatible avec un fichier Windows")
    return value

def tag():
    return time.strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:8]

def shortcut(r,out,title,serial):
    if not re.fullmatch(PSID,serial): raise ValueError("Identifiant attendu, par exemple NPEB02461")
    dest=out/"ES-DE"/"ROMs"/"ps3"/(clean_name(title)+".ps3")
    r.safe_output(out,dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open("xb") as f: f.write(serial.encode("ascii"))
    return dest

def llvm_test(data):
    # Seul le champ direct du bloc Core d'un profil exporté est éligible.
    text=data.decode("utf-8-sig")
    core=re.findall(r"(?m)^Core:[ \t]*\r?\n((?:[ \t]+[^\n]*\n|\r?\n|[ \t]+[^\n]*\Z)+)",text)
    pattern=r"(?m)^([ \t]+Max LLVM Compile Threads:[ \t]+)4([ \t]*\r?)$"
    if len(core)!=1 or len(re.findall(pattern,core[0]))!=1 or len(re.findall("Max LLVM Compile Threads:",text))!=1:
        raise ValueError("Le profil doit contenir exactement une valeur 4 pour Max LLVM Compile Threads dans Core.")
    # Remplacement binaire pour garder les fins de ligne et l'encodage.
    return re.sub(pattern.encode("ascii"),rb"\g<1>2\g<2>",data,count=1)

def profile(r,out,title,serial,emu,notes,assoc="",native="",trial=False):
    title=clean_name(title)
    if not emu.strip(): raise ValueError("Préciser le nom de l'émulateur.")
    if serial and not re.fullmatch("[a-zA-Z0-9._-]{3,48}",serial):
        raise ValueError("Identifiant de jeu non valide")
    record=dict(jeu=title,identifiant=serial,emulateur=emu,appareil="Retroid Pocket 6 • 8 Go",
                association=assoc,notes=notes,application_automatique=False)
    files={}
    if native:
        src=Path(native)
        if src.suffix.lower() not in {".ini",".yaml",".yml",".cfg",".json"} or not src.is_file() or src.stat().st_size>2*1024**2:
            raise ValueError("Fichier de réglages texte requis, 2 Mio maximum.")
        data=src.read_bytes()
        if not data or b"\0" in data: raise ValueError("Fichier vide ou binaire")
        data.decode("utf8")
        files["original/"+clean_name(src.name)]=data
        if trial:
            if emu.lower()!="aps3e" or not re.fullmatch(PSID,serial) or src.name.lower()!=serial.lower()+".yml":
                raise ValueError("Choisir aPS3e et le fichier YML portant l'identifiant exact du jeu.")
            files["essai/"+serial+".yml"]=llvm_test(data)
            record["essai"]="Max LLVM Compile Threads 4 → 2. Essai local à appliquer manuellement, sans garantie."
    elif trial: raise ValueError("Sélectionner le profil aPS3e d'origine exporté.")
    record["sha256"]={k:hashlib.sha256(v).hexdigest() for k,v in files.items()}
    directory=out/"profils"/(title+"_"+tag())
    r.safe_output(out,directory)
    directory.mkdir(parents=True,exist_ok=False)
    for name,value in files.items():
        dest=directory/name
        dest.parent.mkdir(exist_ok=True)
        with dest.open("xb") as f: f.write(value)
    with (directory/"profil.json").open("x",encoding="utf-8") as f: json.dump(record,f,ensure_ascii=False,indent=2)
    return directory

def remote_folder(value):
    path=value.strip().rstrip("/")
    if not re.fullmatch(r"/(?:sdcard|storage/(?:emulated/0|[a-fA-F0-9]{4}-[a-fA-F0-9]{4}))/(?:[\w .()+'’-]+/)*[\w .()+'’-]+",path):
        raise ValueError("Exemple de chemin attendu /sdcard/ROMs ou /storage/ABCD-1234/ROMs")
    if any(x.casefold() in {"..",".","android","data","obb"} for x in path.split("/")):
        raise ValueError("Indiquer un dossier de jeux partagé, hors données des applications.")
    return path

def listed(r,lines,folder):
    group={}
    for path in lines.split("\0"):
        p=PurePosixPath(path)
        if not path or not p.is_relative_to(folder) or ".." in p.parts: continue
        ext=p.suffix.lower()
        if ext not in (r.GAME_EXT|{".ps3",".3dsx",".nds",".32x",".z64",".sms",".gb",".a26",".gg",".md",".smd",".ngp",".m3u",".cdi",".mrv",".n64",".cia",".3ds",".dsi",".fba",".adf",".d64",".fds",".ws",".ngc",".pce"}): continue
        if ext in {".bin",".sub",".exe",".elf",".rap",".rif",".mdf",".xex"}: continue
        if any(s.lower() in {"bios","media","downloaded_media","saves","firmware","textures","cheats","patches","updates","dlc"} for s in p.parts): continue
        system=r.path_hint(Path(path),Path(folder))
        if system=="?": system=r.EXT_HINT.get(ext,"ps3" if ext==".ps3" else "?")
        title=p.stem
        if ext==".rpx" and p.parent.name.lower()=="code":
            title=p.parent.parent.name
        kind="raccourci" if ext==".ps3" else "à vérifier" if ext in {".pkg",".zip",".7z",".rar",".cia"} else "fichier"
        group[path]=(title,r.NAMES.get(system,system),ext[1:].upper(),kind,path)
    return group

def catalog(r,dev,folders,out,stop,say):
    paths=[remote_folder(v) for v in folders.split(";") if v.strip()]
    if not paths: raise ValueError("Indiquer le dossier de jeux sur la Retroid.")
    items={}
    for folder in dict.fromkeys(paths):
        if stop(): raise InterruptedError("Lecture annulée")
        say("Recensement des fichiers dans "+folder)
        data=dev.call("shell","find",shlex.quote(folder),"-type","f","-print0",timeout=180)
        items.update(listed(r,data,folder))
    rows=sorted(items.values(),key=lambda row:row[0].casefold())
    out.mkdir(parents=True,exist_ok=True)
    target=out/("bibliotheque-"+tag()+".csv")
    with target.open("x",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f,delimiter=";")
        writer.writerow(["Titre présumé","Console","Format","Type","Chemin Android"])
        writer.writerows([[r.csvsafe(cell) for cell in row] for row in rows])
    say(f"{len(rows)} entrées possibles, sans validation du lancement. {target}")
    return rows
