"""Local snapshots. Saved catalogue entries are display data, never launch instructions."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import uuid
from datetime import datetime

import identification as ids

SOURCES=("PC","USB")
_LIMIT=64*1024**2
_FIELDS=("path","format","title","system","gid","identity","game_key","kind","proposed")

def _validate(r,g):
    if not isinstance(g,dict) or not all(isinstance(g.get(k),str) for k in _FIELDS):
        raise ValueError("Invalid catalogue entry")
    rev=g.get("revision")
    if (g["system"] not in r.NAMES or (g["gid"] and ids.normalize(g["system"],g["gid"])!=g["gid"])
        or not re.fullmatch("[a-f0-9]{32}",g["game_key"])
        or (rev is not None and (type(rev)!=int or not 0<=rev<=255))
        or g["kind"] not in ("","complément","conflit")
        or not isinstance(g.get("notes"),list) or not all(isinstance(n,str) for n in g["notes"])):
        raise ValueError("Invalid catalogue metadata")
    row={k:g[k] for k in _FIELDS}
    row.update(revision=rev,notes=g["notes"])
    key=g.get("source_game_key")
    if isinstance(key,str) and re.fullmatch("[a-f0-9]{32}",key): row["source_game_key"]=key
    return row

def save(r,out,source,games):
    if not games: return []
    if source not in SOURCES: raise ValueError("Unknown source")
    path=out/"collection"/(source+".json")
    r.safe_output(out,path)
    when=datetime.now().strftime("%Y-%m-%d %H:%M")
    data=json.dumps(dict(schema=1,date=when,games=[_validate(r,g) for g in games]),
                    ensure_ascii=False).encode("utf-8")
    if len(data)>_LIMIT: raise ValueError("Library over 64 MiB")
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(uuid.uuid4().hex+".tmp")
    try:
        with tmp.open("xb") as f: f.write(data)
        os.replace(tmp,path)
    finally:
        tmp.unlink(missing_ok=True)
    return [dict(g,origin=source,inventory_date=when) for g in games]

def load(r,out):
    games=[]
    for source in SOURCES:
        path=out/"collection"/(source+".json")
        if not path.exists(): continue
        r.safe_output(out,path)
        if not path.is_file() or path.stat().st_size>_LIMIT: raise ValueError("Invalid catalogue size")
        d=json.loads(path.read_bytes())
        if (not isinstance(d,dict) or d.get("schema")!=1 or not isinstance(d.get("games"),list)
            or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}",str(d.get("date")))):
            raise ValueError("Invalid catalogue")
        games.extend(dict(_validate(r,g),origin=source,inventory_date=d["date"]) for g in d["games"])
    if not games: raise ValueError("Commencer par un audit PC ou une lecture USB.")
    return sorted(games,key=lambda g:(g["title"].casefold(),g["system"],g["origin"],g["path"]))
