"""Bases de référence en lecture seule. Seule refresh() peut contacter Internet."""
from __future__ import annotations
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import time
import unicodedata
import urllib.error
import urllib.request
from urllib.parse import urlencode,urlsplit
import uuid
import dolphin_data
import ppsspp_data
from nintendo import check_stop

RAW="https://raw.githubusercontent.com/"
SONY={"ps1":("gamedb.yaml","stenzek/duckstation/master/data/resources/gamedb.yaml"),
      "ps2":("GameIndex.yaml","PCSX2/pcsx2/master/bin/resources/GameIndex.yaml")}
DOLPHIN=RAW+"dolphin-emu/dolphin/master/Data/Sys/GameSettings/"
ER="https://www.emuready.com/api/mobile/trpc/"
LIMIT=12*1024**2
def source(system):
    return "https://github.com/"+SONY[system][1].replace("/master/","/blob/master/")

def clean(s):
    return " ".join(re.sub("[^a-z0-9]+"," ",unicodedata.normalize("NFKD",str(s)).encode("ascii","ignore").decode().lower()).split())

def fits(model):
    return clean(model) in {"pocket 6","retroid pocket 6","pocket 6 8gb","retroid pocket 6 8gb","retroid pocket 6 8 gb","pocket 6 8 gb"}

def compact(info):
    """Sélection stricte des champs publics du rapport. Ignore commentaires, utilisateurs et pièces jointes."""
    if info.get("status")!="APPROVED" or not re.fullmatch(r"[a-z0-9-]{8,70}",str(info.get("id","")),re.I): return
    dev=info.get("device") or {}
    if clean((dev.get("brand") or {}).get("name"))!="retroid" or not fits(dev.get("modelName","")): return
    soc=clean((dev.get("soc") or {}).get("name",""))
    if soc and "8 gen 2" not in soc and "sm8550" not in soc: return
    model=dev.get("modelName","")
    ram="8 Go" if "8" in model else "RAM non précisée"
    details=[]
    for field in (info.get("customFieldValues") or [])[:100]:
        defi=field.get("customFieldDefinition") or {}
        title=defi.get("label") or defi.get("name") or ""
        value=field.get("value")
        if not isinstance(value,(int,float,str,bool)): continue
        value=str(value).strip()
        if clean(title) in {"ram","memory","ram size","device ram","system ram"}:
            if clean(value) in {"8","8gb","8 gb","8192 mb","8 go","8 gib"}: ram="8 Go"
            elif value: return
        if not re.search(r"\b(?:resolution|vulkan|graphics|renderer|driver|turnip|backend|accuracy|shader|emulator version|firmware|frame rate|fps|mode|scale|filtering|vsync|anti aliasing|build)\b",clean(title)): continue
        if not value or len(value)>86 or len(title)>56 or not re.fullmatch(r"[\w .+°%()×,:/~-]+",value) or re.search(r"https?[:/]|@|/storage",value,re.I): continue
        details.append(str(title)+" = "+value)
    title=info["game"]["title"]
    if not isinstance(title,str) or not title or len(title)>220: return
    return dict(model=ram,game=title,system=info["game"]["system"]["name"],emu=info["emulator"]["name"],
                label=info["performance"]["label"],date=str(info["createdAt"])[:10],details=details[:12],id=info["id"])

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def fetch(url,cap):
    parsed=urlsplit(url)
    if parsed.scheme!="https" or parsed.netloc not in {"raw.githubusercontent.com","www.emuready.com"}: raise ValueError("Source non autorisée")
    req=urllib.request.Request(url,headers={"User-Agent":"RP6Atelier/3.3-dev","Accept-Encoding":"identity"})
    with urllib.request.build_opener(NoRedirect).open(req,timeout=12) as res:
        data=res.read(cap+1)
        if not data or len(data)>cap or b"\0" in data: raise ValueError("Réponse vide, binaire ou trop volumineuse")
        return data

def community(stop,reader=fetch):
    def query(method,params):
        check_stop(stop)
        url=ER+method+"?"+urlencode({"input":json.dumps({"json":params},separators=(",",":"))})
        return json.loads(reader(url,4*1024**2))["result"]["data"]["json"]
    devices=query("devices.get",{"search":"Pocket 6","limit":20})["devices"]
    ids=[d["id"] for d in devices if clean(d.get("brandName"))=="retroid" and fits(d.get("modelName",""))
         and re.fullmatch(r"[a-z0-9-]{8,70}",d["id"],re.I)]
    if not ids: raise ValueError("RP6 absente du catalogue public ou nom différent.")
    rows={}
    for page in range(1,11):
        time.sleep(.25)
        data=query("listings.get",{"deviceIds":ids[:6],"page":page,"limit":50,"includeCustomFieldValues":True})
        for item in data["listings"]:
            try: row=compact(item)
            except (TypeError,KeyError,AttributeError,IndexError): continue
            if row: rows[row["id"]]=row
        if not data["pagination"].get("hasNextPage"): break
    if not rows: raise ValueError("Aucun rapport approuvé et pertinent pour ce modèle.")
    return list(rows.values())

def put(folder,rel,data):
    import retroid_audit as r
    p=folder/rel
    r.safe_output(folder.parent,p)
    p.parent.mkdir(parents=True,exist_ok=True)
    t=p.with_name("."+uuid.uuid4().hex+".tmp")
    try:
        with t.open("xb") as file: file.write(data)
        os.replace(t,p)
    finally:
        t.unlink(missing_ok=True)

def refresh(out,games,mode,stop,say,reader=fetch):
    """Trois consentements indépendants. Aucun paramètre réseau provenant du nom de fichier."""
    folder=out/"bases"
    saved,missing,errors=0,0,0
    if mode=="catalogues":
        jobs=[(n,RAW+u,LIMIT) for n,u in SONY.values()]
        jobs.append(("compat.ini",ppsspp_data.DOWNLOAD_URL,1024**2))
    elif mode=="dolphin":
        names=sorted({n for g in games if g["system"] in {"gc","wii"} and not g["kind"]
                      for n in dolphin_data.filenames(g["gid"],g["revision"])})
        jobs=[("GameSettings/"+n,DOLPHIN+n,512*1024) for n in names]
    elif mode=="communaute":
        rows=community(stop,reader)
        put(folder,"rp6.json",json.dumps(rows,ensure_ascii=False).encode("utf-8"))
        say(f"EmuReady • {len(rows)} rapports RP6, appariement local par titre, système et émulateur.")
        return len(rows)
    else: raise ValueError("Choisir une des trois sources")
    failed=0
    for i,(name,url,cap) in enumerate(jobs,1):
        check_stop(stop)
        say(f"Références {i}/{len(jobs)} • {name}")
        try:
            data=reader(url,cap)
            text=data.decode("utf-8-sig")
            if name=="compat.ini" and hashlib.sha256(data).hexdigest()!=ppsspp_data.DOWNLOAD_SHA256:
                raise ValueError("Empreinte de la version PPSSPP inattendue")
            if name.endswith(".yaml") and (len(re.findall(r"(?m)^[A-Z]{4}-\d{5}: *\r?$",text))<500 or "  name:" not in text):
                raise ValueError("Base de titres incomplète ou inconnue")
            if name.startswith("GameSettings/") and ("<html" in text.lower() or not re.search(r"(?m)^\s*\[[^\]]+\]",text)):
                raise ValueError("INI Dolphin sans rubrique")
            put(folder,name,data)
            saved+=1
            failed=0
        except InterruptedError: raise
        except urllib.error.HTTPError as ex:
            if ex.code==404 and mode=="dolphin":
                missing+=1
                failed=0
            else:
                say(f"{name} • HTTP {ex.code}, conservation du cache précédent.")
                errors+=1
                failed+=1
                if ex.code in (403,429): break
        except (ValueError,OSError) as exc:
            say(f"{name} • {exc}. Ancienne copie éventuelle conservée.")
            failed+=1
            errors+=1
        if failed>=3: break
        if mode=="dolphin" and i<len(jobs): time.sleep(.15)
    say(f"{saved} bases ou profils mis à jour • {missing} sans fichier publié • {errors} erreurs.")
    return saved

def title_key(title):
    """Conserve les numéros et les variantes. Seule la région isolée est ignorée."""
    title=re.sub(r"(?i)[(\[](?:USA|Europe|Japan|France|EUR|World|US|EU)[])]"," ",title)
    return " ".join(re.sub(r"[\W_]+"," ",unicodedata.normalize("NFC",title).casefold()).split())

def sony_entries(path,wanted,by_name=None):
    """Lecteur limité à des champs de données du premier niveau. Aucun chargement de code YAML."""
    found={}
    if not (wanted or by_name) or not path.is_file() or path.is_symlink() or path.stat().st_size>LIMIT: return found
    current=None
    with path.open(encoding="utf-8-sig") as file:
        for line in file:
            if not line.strip() or line.lstrip().startswith("#"): continue
            if line[0]!=" ":
                current=None
                ident=line.split(":",1)[0].strip()
                if (ident in wanted or by_name) and re.fullmatch(r"[A-Z]{4}-\d{5}",ident):
                    current={"flags":set(),"name":""}
                    if ident in wanted: found[ident]=current
                    section=""
            elif current is not None and len(line)<1200:
                if not line.startswith("    "):
                    section,_,value=line.strip().partition(":")
                    if section=="name":
                        value=value.strip()
                        if len(value)>=2 and value[0] in "\"'" and value[0]==value[-1]:
                            value=value[1:-1]
                        current["name"]=value[:200]
                        if by_name:
                            key=title_key(current["name"])
                            if key and key in by_name: by_name[key].add(ident)
                elif section in {"traits","gameFixes","gsHWFixes"}:
                    text=line.strip().split("#")[0].strip()
                    if section=="gsHWFixes" and ":" in text: current["flags"].add(text.split(":")[0])
                    elif text.startswith("- "): current["flags"].add(text[2:].strip())
                elif section=="metadata":
                    k,_,v=line.strip().partition(":")
                    if k=="maxPlayers" and v.strip().isdigit() and len(v.strip())<3: current["players"]=int(v)
                    if k=="multitap" and v.strip() in {"true","false"}: current["tap"]=v.strip()=="true"
    return found

SYSTEM_NAMES={"switch":{"switch","nintendo switch"},"wiiu":{"wii u","nintendo wii u"},"wii":{"wii","nintendo wii"},
    "gc":{"nintendo gamecube","gamecube"},"ps1":{"sony playstation","ps1","playstation","playstation 1"},
    "ps2":{"sony playstation 2","ps2","playstation 2"},"psp":{"playstation portable","psp","sony playstation portable"},
    "ps3":{"sony playstation 3","playstation 3","ps3"},"3ds":{"nintendo 3ds","3ds"},"vita":{"playstation vita","ps vita"}}
def er_matches(rows,g,emu):
    if g["kind"] or g["system"] not in SYSTEM_NAMES: return []
    valid=SYSTEM_NAMES[g["system"]]
    title=clean(re.sub(r"(?i)\s*[\[(](USA|Europe|World|Japan|France|EUR|En,Fr|EU|US|v\d+(?:\.\d+)*|[0-9a-f]{16})[\])]"," ",g["title"]))
    if not title: return []
    result=[]
    for row in rows:
        try:
            if not isinstance(row,dict) or not all(isinstance(row.get(k),str) for k in ("game","system","model","emu","label","date","id")): continue
            if not re.fullmatch(r"[a-z0-9-]{8,70}",row["id"],re.I): continue
            if clean(row["system"]) not in valid or clean(row["emu"])!=clean(emu) or clean(row["game"])!=title: continue
            if row["model"] not in {"8 Go","RAM non précisée"} or not isinstance(row["details"],list): continue
            result.append(row)
        except (KeyError,TypeError): continue
    return sorted(result,key=lambda d:(d["model"]=="8 Go",str(d.get("date",""))),reverse=True)[:3]

class Cache:
    def __init__(self,out,games,say,ppsspp="",dolphin=""):
        folder=out/"bases"
        self.psp=str(ppsspp or folder/"compat.ini")
        self.dolphin=str(dolphin or folder/"GameSettings")
        self.db={}
        self.candidates={}
        self.er=[]
        self.ref=[]
        for system,(name,_) in SONY.items():
            src=folder/name
            try:
                wanted={g["gid"] for g in games if g["system"]==system and g["gid"]}
                suggestions={title_key(g["title"]):set() for g in games if g["system"]==system
                             and not g["gid"] and not g.get("kind") and g.get("title")}
                self.db[system]=sony_entries(src,wanted,suggestions)
                self.candidates[system]=suggestions
            except (OSError,ValueError) as err: say("Base illisible — "+str(err))
        p=folder/"rp6.json"
        try:
            if p.is_file() and not p.is_symlink() and p.stat().st_size<LIMIT:
                data=json.loads(p.read_bytes())
                if isinstance(data,list): self.er=data[:500]
        except (OSError,ValueError,RecursionError): say("Cache EmuReady ignoré.")
        for p in (folder/"gamedb.yaml",folder/"GameIndex.yaml",Path(self.psp),Path(self.dolphin),folder/"rp6.json"):
            try:
                if p.exists(): self.ref.append(p.name+" • "+datetime.fromtimestamp(p.stat().st_mtime,timezone.utc).date().isoformat())
            except OSError: pass
