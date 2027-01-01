"""Read-only checks + optional Azahar Qt smoke-test adapter (2127.1.1).

Source in azahar-emu/azahar at 5f885223e336d9059835cc37255a3999f7dcb042
under src/core/file_sys/{ncch_container,cia_container}.{h,cpp} and
src/core/loader/{loader,ncch}.cpp. No CIA installation or encrypted content
processing. Only the executable and selected metadata have their SHA-256
checked. A valid layout does not establish a good dump or a playable game.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import struct

_IMAGES = {".3ds", ".cci", ".cxi"}
EXTENSIONS = _IMAGES | {".cia", ".3dsx", ".bcci", ".bcxi", ".bcia",
                        ".zcci", ".zcxi", ".zcia", ".z3dsx"}

# Write exclusively to a disposable, new user/config/qt-config.ini.
# Qt logs the *path* at Loader:Debug. Default Info only records the ID.
PORTABLE_INI = r"""[Miscellaneous]
log_filter=*:Info Loader:Debug
log_filter\default=false
check_for_update_on_start=false
check_for_update_on_start\default=false
[UI]
firstStart=false
firstStart\default=false
confirmClose=false
confirmClose\default=false
enable_discord_presence=false
enable_discord_presence\default=false
"""

_MESSAGES = {
    "skip": ("Format hors périmètre 3DS.", "Not a supported 3DS format."),
    "extra": ("Format 3DS à contrôler manuellement.", "Check this 3DS format manually."),
    "cia": ("Paquet CIA à examiner. Aucune installation automatique.",
            "Review this CIA package. Automatic installation is disabled."),
    "encrypted": ("Image chiffrée non prise en charge par Azahar.",
                  "Azahar does not support encrypted images."),
    "title": ("Titre non identifié comme jeu de base.", "Not identified as a base game."),
    "variant": ("Variante non vérifiable automatiquement.", "Variant requires manual review."),
    "override": ("Des fichiers voisins peuvent modifier le jeu chargé par Azahar.",
                 "Adjacent files may override the image in Azahar."),
    "bad": ("Structure 3DS incohérente ou tronquée.", "Inconsistent or truncated 3DS layout."),
    "digest": ("Empreinte interne 3DS incorrecte.", "Internal 3DS hash mismatch."),
    "changed": ("Fichier modifié pendant le contrôle.", "File changed during the check."),
    "io": ("Lecture de l’image 3DS impossible.", "Could not read the 3DS image."),
    "ok": ("Structure 3DS et empreintes de l’exécutable contrôlées. Jeu complet non vérifié.",
           "3DS layout and executable hashes checked. Full image not verified."),
}


class _Review(Exception):
    pass


def _check(condition, detail):
    if not condition:
        raise ValueError(detail)


def _read(file, pos, size):
    file.seek(pos)
    data = file.read(size)
    _check(len(data) == size, f"Short read at 0x{pos:X}")
    return data


def _ranges(items, low, high, label):
    end = low
    for start, count in sorted(items):
        _check(start >= end and count > 0 and start + count <= high, label)
        end = start + count


def _cia(file, size):
    data = _read(file, 0, 0x2020)
    header, _, _, cert, ticket, tmd, meta, content = struct.unpack_from("<IHHIIIIQ", data)
    _check(header == 0x2020 and ticket and tmd and content and any(data[32:]), "CIA header")
    end = header
    for length in (cert, ticket, tmd, content, meta):
        if length:
            end = ((end + 63) & ~63) + length
    _check(end <= size, "CIA section outside file")
    raise _Review("cia", f"CIA content {content} B")


def _main(file, size, ext):
    if ext == ".cxi":
        return 0, size
    data = _read(file, 0, 512)
    _check(data[0x100:0x104] == b"NCSD", "NCSD magic")
    capacity = struct.unpack_from("<I", data, 0x104)[0] * 512
    # Images may omit unused padding beyond the last partition.
    table = [(start * 512, count * 512) for start, count in
             struct.iter_unpack("<II", data[0x120:0x160])]
    _check(table[0][1] > 0, "Missing NCSD partition 0")
    _ranges([p for p in table if p != (0, 0)], 512, min(capacity, size), "NCSD partitions")
    if size > capacity or size % 512:
        raise _Review("variant", "NCSD trailing data")
    return table[0]


def _digest(file, pos, size, expected, label, stop):
    if expected == bytes(32):
        raise _Review("variant", f"Missing SHA-256 ({label})")
    digest = hashlib.sha256()
    while size:
        if stop():
            raise InterruptedError("Azahar check cancelled.")
        piece = _read(file, pos, min(size, 1024 * 1024))
        digest.update(piece)
        size -= len(piece)
        pos += len(piece)
    if digest.digest() != expected:
        raise _Review("digest", f"SHA-256 ({label})")


def _image(file, size, ext, stop):
    base, length = _main(file, size, ext)
    data = _read(file, base, 512)
    _check(data[0x100:0x104] == b"NCCH", "NCCH magic")
    blocks = struct.unpack_from("<I", data, 0x104)[0]
    if blocks == length or data[0x18E] != 0:
        raise _Review("variant", "NCCH media units")
    _check(0 < blocks * 512 <= length, "NCCH length")
    title = struct.unpack_from("<Q", data, 0x118)[0]
    if not data[0x18F] & 4:
        raise _Review("encrypted", "NCCH NoCrypto=0")
    if title >> 32 != 0x40000 or not (title & 0xFFFFFFFF) or (data[0x18D] & 0x1E) != 2:
        raise _Review("title", f"NCCH {title:016X}")
    if blocks * 512 != length or struct.unpack_from("<I", data, 0x180)[0] != 1024:
        raise _Review("variant", "NCCH content or extended header size")

    # One main header plus four units reserved for the full extended header.
    sections = [struct.unpack_from("<II", data, i) for i in (0x190, 0x198, 0x1A0, 0x1B0)]
    _ranges([p for p in sections if p != (0, 0)], 5, blocks, "NCCH section bounds")
    if not sections[3][1] and not (data[0x18F] & 2):
        raise _Review("variant", "Missing RomFS without NoRomFS flag")
    offset, count = sections[2]
    _check(count > 1, "Missing ExeFS")
    if struct.unpack_from("<I", data, 0x1A8)[0] != 1:
        raise _Review("variant", "ExeFS hash region size")
    exefs = base + offset * 512
    header = _read(file, exefs, 512)
    entries = []
    code = []
    for index, (name, start, n) in enumerate(struct.iter_unpack("<8sII", header[:128])):
        if name == bytes(8) and not start and not n:
            continue
        entries.append((start, n))
        if name == b".code\0\0\0":
            code.append((index, start, n))
    _ranges(entries, 0, (count - 1) * 512, "ExeFS bounds")
    _check(len(code) == 1, "Expected one .code section")
    index, start, n = code[0]
    if n > 128 * 1024**2:
        raise _Review("variant", "Executable exceeds 128 MiB")
    _digest(file, base + 512, 1024, data[0x160:0x180], "ExHeader", stop)
    _digest(file, exefs, 512, data[0x1C0:0x1E0], "ExeFS", stop)
    h = 512 - (index + 1) * 32
    _digest(file, exefs + 512 + start, n, header[h:h+32], ".code", stop)
    return title


def examine(path: Path, stop=lambda: False, lang="fr") -> dict:
    path = Path(path)
    ext = path.suffix.lower()

    def result(status, key, detail):
        note = _MESSAGES[key][lang == "en"]
        if ext == ".3ds":
            note += (" Azahar 2127.1.1 accepte directement .3ds.",
                     " Azahar 2127.1.1 accepts .3ds directly.")[lang == "en"]
        return dict(status=status, kind=ext[1:].upper(), note=note,
                    detail=detail, launchable=status == "ok")

    if stop():
        raise InterruptedError("Azahar check cancelled.")
    if ext not in EXTENSIONS:
        return result("skip", "skip", ext)
    try:
        if path.is_symlink() or not path.is_file():
            return result("error", "io", "Expected a regular file")
        with path.open("rb") as file:
            before = os.fstat(file.fileno())
            _check(before.st_size > 0, "Empty file")
            if ext == ".cia":
                _cia(file, before.st_size)
            if ext not in _IMAGES:
                return result("review", "extra", ext)
            title = _image(file, before.st_size, ext, stop)
        # Azahar also checks these paths *outside* its portable profile.
        for suffix in (".exheader", ".exefs", ".exefsdir", ".romfs"):
            if os.path.lexists(str(path) + suffix):
                return result("review", "override", f"NCCH override {suffix}")
        after = path.stat()
        if (not os.path.samestat(before, after) or before.st_size != after.st_size
                or before.st_mtime_ns != after.st_mtime_ns or path.is_symlink()):
            return result("review", "changed", "Source changed")
        return result("ok", "ok", f"NCCH {title:016X} | SHA-256 ExHeader, ExeFS, .code")
    except InterruptedError:
        raise
    except _Review as issue:
        key, detail = issue.args
        return result("error" if key == "digest" else "review", key, detail)
    except ValueError as issue:
        return result("error", "bad", str(issue))
    except OSError as issue:
        return result("error", "io", type(issue).__name__)


def command(tool: Path, image: Path, work: Path) -> list[str]:
    """The runner supplies a private portable copy and an eligible image."""
    if Path(image).suffix.lower() not in _IMAGES:
        raise ValueError("Azahar launch requires a cartridge image or CXI.")
    return [str(Path(tool).resolve()), "-w", str(Path(image).resolve())]


# src/core/core.cpp:498-528 calls LoadCheatFile only after the loader returned
# success and the kernel selected the process. It logs the title even when
# the *optional* cheats file does not exist. Program ID alone is too early.
_LOG = re.compile(r"^\[\s*\d+\.\d+\] ([\w.]+) <(\w+)> "
                  r"(?:[^\s]*[/\\])?(\w+\.cpp):(\w+):\d+: (.*)$")


def evidence(text: str, image: Path) -> str:
    """Parse only the fresh log from a single private test, never a shared log."""
    image = Path(image)
    ext = image.suffix.lower()
    if ext not in _IMAGES:
        return ""
    try:
        with image.open("rb") as file:
            base, _ = _main(file, os.fstat(file.fileno()).st_size, ext)
            header = _read(file, base, 512)
            if header[0x100:0x104] != b"NCCH":
                return ""
            title = f"{struct.unpack_from('<Q', header, 0x118)[0]:016X}"
    except (OSError, ValueError, _Review):
        return ""
    expected = f"Loading file {image.resolve().as_posix()} as " + ("NCCH..." if ext == ".cxi" else "NCSD...")
    seen = program = loaded = False
    for line in text.splitlines():
        match = _LOG.fullmatch(line)
        if not match:
            continue
        category, level, source, func, message = match.groups()
        if level == "Critical" and category in {"Core", "Loader", "Frontend", "Debug.Emulated"}:
            return "failed"
        if (category, level, source, func) == ("Loader", "Debug", "loader.cpp", "GetLoader"):
            if message.replace("\\", "/") != expected or program:
                return ""
            seen = True
        if (category, level, source, func) == ("Loader", "Info", "ncch.cpp", "Load"):
            if not seen or message != f"Program ID: {title}" or program:
                return ""
            program = True
        if (category, level, source, func) == ("Core.Cheats", "Info", "cheats.cpp", "LoadCheatFile"):
            if not (program and message.startswith("Attempting to load cheats file: ")
                    and message.replace("\\", "/").endswith(f"/cheats/{title}.txt")):
                return ""
            loaded = True
    return "loaded" if loaded else ""
