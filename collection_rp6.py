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

def _validate(r,g,source):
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
    if row["identity"]=="Conflit à vérifier": row["kind"]="conflit"
    if not row["kind"] and ids.is_extra(row["system"],row["gid"]): row["kind"]="complément"
    # Preserve the link for removing stale copies even when the game ID is unknown.
    for field in ("source_game_key","converted_from"):
        key=g.get(field)
        if (source=="PC" and not row["kind"] and key!=row["game_key"]
                and isinstance(key,str) and re.fullmatch("[a-f0-9]{32}",key)):
            row[field]=key
    return row

def save(r,out,source,games):
    if source not in SOURCES: raise ValueError("Unknown source")
    path=out/"collection"/(source+".json")
    r.safe_output(out,path)
    if not games:
        # Keep the last nonempty inventory for recovery and settings, but never
        # republish it to the kids shelf after a successful empty scan.
        if path.is_file():
            import gallery
            gallery.invalidate(out)
            marker=path.with_suffix(".empty")
            r.safe_output(out,marker)
            if not marker.exists():
                with marker.open("x", encoding="ascii") as f: f.write("empty")
        return []
    when=datetime.now().strftime("%Y-%m-%d %H:%M")
    rows=[_validate(r,g,source) for g in games]
    if len({g["game_key"] for g in rows})!=len(rows): raise ValueError("Duplicate catalogue key")
    data=json.dumps(dict(schema=1,date=when,games=rows),
                    ensure_ascii=False).encode("utf-8")
    if len(data)>_LIMIT: raise ValueError("Library over 64 MiB")
    import gallery
    gallery.invalidate(out)
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(uuid.uuid4().hex+".tmp")
    try:
        with tmp.open("xb") as f: f.write(data)
        os.replace(tmp,path)
        marker=path.with_suffix('.empty')
        r.safe_output(out,marker)
        if marker.is_file() and marker.stat().st_size==5 and marker.read_bytes()==b'empty': marker.unlink()
    finally:
        tmp.unlink(missing_ok=True)
    return [dict(g,origin=source,inventory_date=when) for g in rows]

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
        games.extend(dict(_validate(r,g,source),origin=source,inventory_date=d["date"]) for g in d["games"])
    if len({g["game_key"] for g in games})!=len(games): raise ValueError("Duplicate catalogue key")
    if not games: raise ValueError("Commencer par un audit PC ou une lecture USB.")
    return sorted(games,key=lambda g:(g["title"].casefold(),g["system"],g["origin"],g["path"]))
