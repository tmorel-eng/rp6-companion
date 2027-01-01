"""Optional read-only comparisons with databases shipped or installed locally.

No network, no database updates, no inferred integrity from a missing record.
Only data from a selected emulator folder is read. Never use a reference
match as a launch permission or substitute for the source SHA-256 checks.
"""
from __future__ import annotations

import csv
import hashlib
import io
import os
from pathlib import Path
import re
from xml.etree import ElementTree
import zlib

import emulator_paths

_LIMIT = 32 * 1024**2
_MESSAGES = {
    "matched": ("Taille et empreinte identiques à une référence locale", "Size and digest match a local record"),
    "unknown": ("Aucune correspondance locale. Résultat indéterminé", "No local match. Inconclusive"),
    "unavailable": ("Base locale absente ou illisible", "Local database unavailable"),
}


def _records(name, raw):
    text = raw.decode("utf-8-sig").replace("\r\n", "\n")
    if name == "PCSX2":
        # Deliberately narrow subset of PCSX2's bundled single-track YAML.
        for item in text.split("- hashes:\n")[1:]:
            m = re.match(r"  - md5: ([0-9a-fA-F]{32})\n    size: ([0-9]{1,12})\n  name: ",item)
            if m:
                yield int(m[2]), m[1].lower()
    elif name == "PPSSPP":
        for row in csv.DictReader(io.StringIO(text)):
            if row.get("System") != "Sony PlayStation Portable":
                continue
            if (re.fullmatch("[0-9]{1,12}",row.get("Size") or "")
                    and re.fullmatch("[0-9a-fA-F]{8}",row.get("CRC32") or "")
                    and re.fullmatch("[0-9a-fA-F]{40}",row.get("SHA1") or "")):
                for prefix, digits in re.findall(r"\b([A-Z]{4})[ -]?([0-9]{5})(?![0-9])",row.get("Serial") or ""):
                    yield int(row["Size"]), (prefix+digits,row["CRC32"].lower(),row["SHA1"].lower())
    else:
        if "<!ENTITY" in text.upper() or "\0" in text:
            return
        stack = []
        for event, elem in ElementTree.iterparse(io.StringIO(text),events=("start","end")):
            if event == "start":
                stack.append(elem.tag)
                if len(stack)>32:
                    raise ValueError("DAT depth")
                continue
            if stack == ["datafile","game","rom"]:
                size, md5 = elem.get("size",""), elem.get("md5","")
                if re.fullmatch("[0-9]{1,12}",size) and re.fullmatch("[0-9a-fA-F]{32}",md5):
                    yield int(size), md5.lower()
            stack.pop()
            elem.clear()


def _database(name, root, ext, stop):
    if name == "PCSX2":
        files = [root/"resources/RedumpDatabase.yaml"]
    elif name == "PPSSPP":
        files = [root/"assets/redump.csv"]
    else:
        if os.path.lexists(root/"portable"):
            root = root/"portable"
        names = ["redump.dat"] if ext == ".iso" else ["psn_content.dat","psn_update.dat","psn_dlc.dat"]
        files = [root/"config"/n for n in names]
    records = {}
    for path in files:
        if not emulator_paths.safe(path) or not path.is_file():
            continue
        try:
            with path.open("rb") as f:
                raw = f.read(_LIMIT+1)
            if len(raw)>_LIMIT:
                continue
            entries = []
            for item in _records(name,raw):
                if len(entries) % 512 == 0 and stop():
                    raise InterruptedError()
                if len(entries) >= 150000:
                    raise ValueError("Oversized catalogue")
                entries.append(item)
        except InterruptedError:
            raise
        except (OSError,ValueError,csv.Error,ElementTree.ParseError):
            continue
        for size, digest in entries:
            records.setdefault(size,set()).add(digest)
    return records


def compare(name, tool, image, result, cache, lang, stop):
    """Report separate evidence. Whole PS2/PS3 ISO or PS3 PKG, logical PSP UMD."""
    ext = image.suffix.lower()
    eligible = (result.get("status")=="ok" and (ext==".iso" or
                (ext==".cso" and name=="PPSSPP"))) or result.get("ps3_package")
    if not eligible or not tool:
        return "", ""
    label = {"PCSX2":"PCSX2 · Redump · MD5","PPSSPP":"PPSSPP · Redump · CRC32 + SHA-1",
             "RPCS3":"RPCS3 · "+("PSN" if ext==".pkg" else "Redump")+" · MD5"}[name]
    def answer(code):
        return code, label + " · " + _MESSAGES[code][lang=="en"] + "."
    key = (name, "package" if ext==".pkg" else "disc")
    try:
        if key not in cache:
            cache[key] = _database(name, Path(tool).absolute().parent, ext, stop)
        if not cache[key]:
            return answer("unavailable")
        size = result["logical_size"] if name=="PPSSPP" else image.stat().st_size
        options = cache[key].get(size)
        if not options:
            return answer("unknown")
        if ext == ".cso":
            fingerprint = (result["disc_id"],result["logical_crc32"],result["logical_sha1"])
        else:
            psp = name=="PPSSPP"
            digest = hashlib.new("sha1" if psp else "md5", usedforsecurity=False)
            crc = 0
            with image.open("rb") as stream:
                while data:=stream.read(4*1024**2):
                    if stop():
                        raise InterruptedError()
                    digest.update(data)
                    if psp:
                        crc = zlib.crc32(data,crc)
            fingerprint = (result["disc_id"],f"{crc:08x}",digest.hexdigest()) if psp else digest.hexdigest()
        return answer("matched" if fingerprint in options else "unknown")
    except InterruptedError:
        raise
    except (OSError,ValueError):
        return answer("unavailable")
