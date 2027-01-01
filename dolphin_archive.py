"""Read one disc through 7-Zip's stdout. Never let a member select an output path."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path, PureWindowsPath
import re
import subprocess
import threading
import time
import zlib

ARCHIVES = {".7z", ".zip"}
DISCS = {".nkit", ".iso", ".gcm", ".rvz", ".wia", ".gcz", ".wbfs", ".ciso"}
MAX_DISC = 9 * 1024**3
MAX_LIST = 1024**2


class Hold(ValueError):
    """The input needs attention. Not evidence of corruption."""


class Skip(ValueError):
    """Out of scope for this verifier. Keep a single member name for routing."""

    def __init__(self, reason, *, member="", system="?"):
        super().__init__(reason)
        self.member = member
        self.system = system


def _stream(tool, src, work, stop, *, output=None, limit=MAX_LIST, timeout=60):
    # No shell, wildcard, list-file, prompt, recursive unpacking or writes by 7-Zip.
    listing = output is None
    mode = ["l", "-slt"] if listing else ["x", "-so"]
    cmd = [str(tool), *mode, "-t" + src.suffix.lower()[1:], "-p-", "-bd",
           "-sccUTF-8", "-bsp0", "-spd", "--", str(src)]
    child = subprocess.Popen(cmd, cwd=work, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    captured, errors, failures = bytearray(), bytearray(), []
    length, crc, sha = 0, 0, hashlib.sha256()

    def pump(pipe, err):
        nonlocal length, crc
        try:
            with pipe:
                while data := pipe.read(256 * 1024):
                    if err:
                        errors.extend(data[:max(0, 4096-len(errors))])
                        continue
                    length += len(data)
                    if length > limit:
                        raise Hold("limit")
                    if listing:
                        captured.extend(data)
                    else:
                        output.write(data)
                        crc = zlib.crc32(data, crc)
                        sha.update(data)
        except Exception as exc:
            failures.append(exc)

    readers = [threading.Thread(target=pump, args=(pipe, err), daemon=True)
               for pipe, err in [(child.stdout, False), (child.stderr, True)]]
    deadline = time.monotonic() + timeout
    try:
        for reader in readers:
            reader.start()
        while child.poll() is None or any(t.is_alive() for t in readers):
            if stop():
                raise InterruptedError()
            if failures:
                raise failures[0]
            if time.monotonic() >= deadline:
                raise Hold("timeout")
            time.sleep(.05)
    finally:
        if child.poll() is None:
            child.kill()
        child.wait()
        for reader in readers:
            if reader.ident is not None:
                reader.join()
    if failures:
        raise failures[0]
    if stop():
        raise InterruptedError()
    if child.returncode != 0 or errors:
        raise Hold("7-Zip (%d) %s" % (child.returncode, errors.decode("utf-8","replace")[:400]))
    if listing:
        return captured.decode("utf-8", "strict").replace("\r\n", "\n")
    return length, f"{crc:08X}", sha.hexdigest()


def _member(block):
    fields = {}
    for line in block.splitlines():
        key, sep, value = line.partition(" = ")
        if not sep or key in fields:
            raise Hold("layout")
        fields[key] = value
    name = fields.get("Path", "")
    path = PureWindowsPath(name)
    attr = fields.get("Attributes", "")
    if (not name or path.anchor or ".." in path.parts or ":" in name or
            any(ord(c) < 32 for c in name) or re.search(r"(^|\s)l[rwx-]", attr) or
            any(k in fields for k in ("Symbolic Link", "Hard Link", "Reparse", "Alternate Stream"))):
        raise Hold("unsafe")
    if fields.get("Encrypted") != "-":
        raise Hold("encrypted")
    if fields.get("Folder") == "+" or attr.startswith("D"):
        if fields.get("Size") != "0":
            raise Hold("layout")
        return None
    return fields


def parse_listing(text, archive_size, *, allowed=DISCS, maximum=MAX_DISC):
    # -ba suppresses archive warnings, including trailing bytes. Keep the header.
    if text.count("\n----------\n") != 1:
        raise Hold("layout")
    header, body = text.split("\n----------\n")
    if re.search(r"^(?:Volumes = (?!1$)|Multivolume = \+|Volume Index = [1-9])", header, re.M):
        raise Skip("multiple")
    physical = re.findall(r"^Physical Size = (\d+)$", header, re.M)
    warn = (physical != [str(archive_size)] or
            bool(re.search(r"^(?:WARNINGS:|ERRORS:|Tail Size = |Offset = )", header, re.M)))
    if re.search(r"\nWarnings: [0-9]+\s*\Z", body):
        warn = True
        body = re.sub(r"\nWarnings: [0-9]+\s*\Z", "", body)
    members = [m for block in body.strip("\n").split("\n\n")
               if block and (m := _member(block))]
    if len(members) != 1:
        raise Skip("multiple")
    m = members[0]
    if Path(m["Path"]).suffix.lower() not in allowed:
        raise Skip("other", member=m["Path"])
    if not re.fullmatch(r"[0-9]{1,12}", m.get("Size", "")) or not 0 < int(m["Size"]) <= maximum:
        raise Hold("limit")
    if not re.fullmatch("[a-fA-F0-9]{8}", m.get("CRC", "")):
        raise Hold("no_crc")
    return m["Path"], int(m["Size"]), m["CRC"].upper(), warn


def inspect(tool, src, work, stop, **limits):
    return parse_listing(_stream(tool, src, work, stop), src.stat().st_size, **limits)


def extract(tool, src, dest, size, crc, stop):
    with dest.open("xb") as output:
        length, actual, digest = _stream(tool, src, dest.parent, stop, output=output,
                                         limit=size, timeout=1800)
    if length != size or actual != crc:
        raise Hold("crc")
    return digest
