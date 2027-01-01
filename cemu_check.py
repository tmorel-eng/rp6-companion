"""Read-only Wii U preflight. Cemu 2.6 has --game and --mlc, no verify CLI.

References: Cemu src/Cafe/{TitleList/TitleInfo,CafeSystem,Filesystem/WUD/wud}.cpp,
Exzap/ZArchive include/zarchive/zarchivecommon.h and src/zarchivewriter.cpp.
No keys, installation, content extraction or emulator profile access here.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import stat
import struct

import nintendo as wii


EXTENSIONS = {".wua", ".wux", ".wud", ".rpx"}
_DISC = 0x5D3A00000  # wiiu-env/wudd source/WUDDumperState.h, WUD_FILE_SIZE
_NODES = 250_000
_FOOTER = struct.Struct(">12Q32sQII")
_TITLE = re.compile(r"(0005000[0ce][0-9a-f]{8})_v(0|[1-9][0-9]{0,4})")
_NOTES = {
    "disc": ("Structure du disque cohérente. Contenu non vérifié.",
             "Disc structure consistent. Contents not verified."),
    "wua": ("Index WUA et SHA-256 interne concordants. Fichiers internes non testés.",
            "WUA index and internal SHA-256 consistent. Inner files not tested."),
    "rpx": ("En-tête RPX et organisation du titre cohérents. Contenu du jeu non vérifié.",
            "RPX header and title layout consistent. Game data not verified."),
    "layout": ("Titre Wii U incomplet, ambigu ou hors limites. Vérification manuelle.",
               "Incomplete, ambiguous or out-of-scope Wii U title. Check manually."),
    "bad": ("Structure, taille ou empreinte Wii U incohérente.",
            "Inconsistent Wii U structure, size or digest."),
    "other": ("Format hors périmètre Cemu.", "Outside Cemu scope."),
    "extra": ("Mise à jour ou extension sans jeu de base. Aucun lancement.",
              "Update or DLC with no base game. No launch."),
    "blocked": ("Lecture impossible, lien ou fichier en cours de modification.",
                "Read failed, link or changing file."),
}


class _Review(Exception):
    pass


def _require(condition, diagnostic):
    if not condition:
        raise ValueError(diagnostic)


def _disc(path, size, stop):
    if path.suffix.lower() == ".wud":
        _require(wii.is_wud(path), "WUD signatures / alignment")
        logical = size
    else:
        with path.open("rb") as stream:
            magic, sector, logical, flags = wii.WUX_HEAD.unpack(stream.read(32))
            _require(magic == wii.WUX_ID, "WUX signature")
            if sector != wii.SECTOR or flags:
                raise _Review("WUX sector size / flags")
            _require(3*sector <= logical <= 32*1024**3 and not logical % sector, "WUX length")
            count = logical // sector
            start = wii.payload_offset(count)
            _require(start < size <= start + logical and not size % sector, "WUX data length")
            data_count = (size-start) // sector
            table = stream.read(4*count)
            _require(len(table) == 4*count, "WUX index length")
            for i, (num,) in enumerate(struct.iter_unpack("<I", table)):
                if not i % 4096:
                    wii.check_stop(stop)
                _require(num < data_count, "WUX sector outside payload")
            for i, magic in ((0, b"WUP-"), (2, bytes.fromhex("cc549eb9"))):
                stream.seek(start + sector*wii.U32.unpack_from(table, 4*i)[0])
                _require(stream.read(4) == magic, "WUX disc signatures")
    if logical != _DISC:
        raise _Review(f"WUD size {logical} != {_DISC}")
    return "disc", f"WUD {logical} B"


def _rpx(path, size, stop):
    # Cemu selects the first .rpx in code. Never attribute a multi-executable
    # folder, a lone extracted .rpx or a standalone fallback to the chosen game.
    root = path.parent.parent
    if path.parent.name.lower() != "code" or root == root.parent:
        raise _Review("Missing code/content/meta")
    pending = []
    for name in wii.WII_DIRS:
        try:
            pending.append(wii.checked(root / name, root, True))
        except (ValueError, FileNotFoundError):
            raise _Review("Missing or linked code/content/meta") from None
    executables, total, has_data = 0, 0, False
    while pending:
        parent = pending.pop()
        wii.check_stop(stop)
        with os.scandir(parent) as entries:
            for entry in entries:
                total += 1
                if not total % 256:
                    wii.check_stop(stop)
                if total > _NODES or len(parent.parts)-len(root.parts) > 64:
                    raise _Review("Folder limits")
                info = entry.stat(follow_symlinks=False)
                if (getattr(info, "st_file_attributes", 0) & 0x400 or
                        entry.name.lower().endswith((".part", ".crdownload", ".!qb", ".tmp"))):
                    raise _Review("Reparse point / partial file")
                if stat.S_ISDIR(info.st_mode):
                    pending.append(Path(entry.path))
                elif not stat.S_ISREG(info.st_mode):
                    raise _Review("Non-regular entry")
                elif parent == path.parent and entry.name.lower().endswith(".rpx"):
                    executables += 1
                elif parent.is_relative_to(root / "content") and info.st_size:
                    has_data = True
    try:
        tid, version = wii.title_info(root, root)
        for rel, expected in (("code/app.xml", "app"), ("code/cos.xml", "app"), ("meta/meta.xml", "menu")):
            if wii.xml_document(root / rel, root).tag != expected:
                raise _Review("XML root: " + rel)
    except (ValueError, FileNotFoundError):
        raise _Review("code/app.xml, code/cos.xml, meta/meta.xml") from None
    if not tid.startswith("00050000"):
        return "extra", tid
    if executables != 1 or not has_data:
        raise _Review("Ambiguous RPX or empty content")
    with path.open("rb") as stream:
        header = stream.read(52)
        _require(len(header) == 52 and header.startswith(b"\x7fELF\x01\x02\x01\xca\xfe"),
                 "RPX magic")
        offset, = struct.unpack_from(">I", header, 32)
        stride, count, names = struct.unpack_from(">HHH", header, 46)
        _require(52 <= offset and stride == 40 and names < count and
                 offset+stride*count <= size, "RPX section table")
        stream.seek(offset)
        table = stream.read(stride*count)
        _require(len(table) == stride*count, "RPX section table length")
        info_section = executable = False
        for _, tag, flags, _, pos, length, *_ in struct.iter_unpack(">10I", table):
            if tag not in (0, 8) and length:  # ELF NULL, NOBITS have no payload
                _require(pos+length <= size, "RPX section outside file")
                executable |= tag == 1 and bool(flags & 4)
                info_section |= tag == 0x80000004
        _require(executable and info_section, "RPX code / file info")
    return "rpx", f"{tid}_v{version}, RPX {count} sections"


def _tree(names, table, capacity, stop):
    # Validate the whole graph. Only keep labels needed for the base-game
    # layout. Limit expansion even for repeated long names in a tiny archive.
    count = len(table)//16
    pending = [(0, "", 0)]
    visited = bytearray(count)
    visited[0] = 1
    titles, layout = set(), set()
    executable_count = 0
    name_bytes = 0
    while pending:
        index, parent, depth = pending.pop()
        wii.check_stop(stop)
        tag, first, n, _ = struct.unpack_from(">4I", table, 16*index)
        _require(not tag >> 31 and first+n <= count, "WUA directory range")
        if depth > 64:
            raise _Review("WUA depth")
        siblings = set()
        for i in range(first, first+n):
            if not i % 256:
                wii.check_stop(stop)
            _require(not visited[i], "WUA repeated node")
            visited[i] = 1
            tag, lo, size, high = struct.unpack_from(">4I", table, 16*i)
            pos = tag & 0x7fffffff
            _require(pos < len(names), "WUA name index")
            length = names[pos]
            pos += 1
            if length & 128:
                _require(pos < len(names), "WUA name prefix")
                length = (length & 127) | (names[pos] << 7)
                pos += 1
            _require(length > 0 and pos+length <= len(names), "WUA name length")
            name_bytes += length
            if length > 1024 or name_bytes > 16*1024**2:
                raise _Review("WUA name limits")
            name = names[pos:pos+length].decode("utf-8").lower()
            _require(name not in (".", "..") and not re.search(r"[/\\:\x00-\x1f]", name)
                     and name not in siblings, "WUA unsafe or duplicate name")
            siblings.add(name)
            file = bool(tag >> 31)
            if file:
                size |= (high >> 16) << 32
                _require(lo + ((high & 65535) << 32) + size <= capacity, "WUA file range")
            label = ""
            if depth == 0:
                title = _TITLE.fullmatch(name)
                if file or not title or int(title[2]) > 65535 or title[1] in titles:
                    raise _Review("WUA title directories")
                titles.add(title[1])
                if name.startswith("00050000"):
                    label = "base"
            elif parent == "base" and name in wii.WII_DIRS and not file:
                label = name
                layout.add(name)
            elif file and size:
                if parent == "content":
                    layout.add("data")
                elif parent == "code" and name.endswith(".rpx") and size >= 52:
                    executable_count += 1
                elif (parent, name) in (("code", "app.xml"), ("code", "cos.xml"), ("meta", "meta.xml")):
                    layout.add(name)
            elif not file and parent == "content":
                label = "content"
            if not file:
                pending.append((i, label, depth+1))
    _require(all(visited) and titles, "WUA unreachable nodes or no titles")
    bases = [t for t in titles if t.startswith("00050000")]
    if not bases:
        return "extra", "WUA"
    if (len(bases) != 1 or any(t[8:] != bases[0][8:] for t in titles) or
            executable_count != 1 or not {"meta.xml", "cos.xml", "app.xml", "data"}.issubset(layout)):
        raise _Review("WUA base layout / components")
    return "wua", f"{bases[0]}, {count} nodes, SHA-256"


def _wua(path, size, stop):
    end = size-_FOOTER.size
    _require(end > 0, "WUA length")
    if size > 64*1024**3:
        raise _Review("WUA size limit")
    with path.open("rb") as f:
        f.seek(end)
        footer = f.read(_FOOTER.size)
        *sections, digest, length, version, magic = _FOOTER.unpack(footer)
        _require((length, magic) == (size, 0x169f52d6), "WUA length / magic")
        if version != 0x61bf3a01:
            raise _Review("WUA version")
        previous = 0
        for position, width in zip(sections[::2], sections[1::2]):
            _require(previous <= position <= position+width <= end, "WUA section range")
            previous = position+width
        origin, data, index, ni, names, nn, tree, nt = sections[:8]
        _require(not origin and data and ni and not ni % 40 and nt and not nt % 16,
                 "WUA section sizes")
        if ni > 65536*40 or nn > 16*1024**2 or nt > _NODES*16:
            raise _Review("WUA table limits")
        f.seek(index)
        offset = blocks = 0
        for _ in range(ni//40):
            wii.check_stop(stop)
            start, *widths = struct.unpack(">Q16H", f.read(40))
            _require(start == offset < data, "WUA block index")
            for width in widths:
                if offset == data:
                    break
                offset += width+1
                blocks += 1
        _require(offset == data, "WUA compressed size")
        f.seek(names)
        strings = f.read(nn)
        f.seek(tree)
        table = f.read(nt)
        _require(len(strings) == nn and len(table) == nt, "WUA truncated tables")
        result = _tree(strings, table, blocks*65536, stop)
        # ZArchiveWriter::WriteFooter hashes all bytes with the hash field zeroed.
        h = hashlib.sha256()
        f.seek(0)
        while end:
            wii.check_stop(stop)
            data = f.read(min(wii.CHUNK, end))
            _require(data, "WUA truncated payload")
            h.update(data)
            end -= len(data)
        h.update(footer[:96]+bytes(32)+footer[128:])
        _require(h.digest() == digest, "WUA SHA-256 mismatch")
        return result


def examine(path: Path, stop=lambda: False, lang="fr") -> dict:
    """Check container structure only. Never infer playability from this result."""
    path = Path(os.path.abspath(path))
    suffix = path.suffix.lower()

    def result(status, key, detail):
        return dict(status=status, note=_NOTES[key][lang == "en"], detail=detail,
                    launchable=status == "ok", kind=suffix.lstrip(".").upper())

    wii.check_stop(stop)
    if suffix not in EXTENSIONS:
        return result("skip", "other", "")
    try:
        wii.checked(path, Path(path.anchor))
        before = path.stat()
        check = {".wua": _wua, ".rpx": _rpx}.get(suffix, _disc)
        key, detail = check(path, before.st_size, stop)
        wii.check_stop(stop)
        after = path.stat()
        if (not os.path.samestat(before, after) or before.st_size != after.st_size
                or before.st_mtime_ns != after.st_mtime_ns):
            return result("review", "blocked", "changed")
        return result("skip" if key == "extra" else "ok", key, detail)
    except InterruptedError:
        raise
    except _Review as exc:
        return result("review", "layout", str(exc))
    except (ValueError, struct.error) as exc:
        return result("error", "bad", str(exc))
    except (OSError, RuntimeError) as exc:
        return result("review", "blocked", type(exc).__name__)


def command(tool: Path, image: Path, work: Path) -> list[str]:
    """The caller supplies a trusted executable and a fresh, isolated profile."""
    return [str(tool.absolute()), "--game", str(image.absolute()), "--mlc", str(work.absolute() / "mlc01")]


def evidence(text: str, image: Path) -> str:
    """Only trust a fresh Cemu log for this invocation. Run title precedes GPU init."""
    suffix = image.suffix.lower()
    if suffix not in EXTENSIONS:
        return ""
    origin = image.parent.parent if suffix == ".rpx" else image
    label = {".wua": "WUA", ".rpx": "Folder"}.get(suffix, "WUD")
    tail = r" \[(00050000[0-9a-fA-F]{8})_v[0-9]{1,5}\]" if label == "WUA" else ""
    pattern = re.compile(r"Base: (.+) \[" + label + r"\]" + tail)
    selected = loaded = False
    state = ""
    for line in text.splitlines():
        line = re.sub(r"^\[\d\d:\d\d:\d\d\.\d{3}\] ", "", line)
        if line.startswith("Base: "):
            match = pattern.fullmatch(line)
            if not match or Path(match[1]) != origin.absolute() or selected:
                return ""
            selected = True
            base = match[2].lower() if label == "WUA" else None
        elif selected:
            if (line in ("Mounting failed", "Unable to find RPX executable") or
                    line.startswith(("Failed to load \"", "Mounting failed:", "Failed to mount title"))):
                return "failed"
            if line == "------- Loaded title -------":
                loaded = True
            elif loaded and line.startswith("TitleId: "):
                title = re.fullmatch(r"TitleId: 00050000-([0-9a-fA-F]{8})", line)
                if not title or base and base[8:] != title[1].lower():
                    return ""
                state = "loaded"
            elif state == "loaded" and line == "------- Run title -------":
                state = "started"
    return state
