"""Offline Switch container checks and conservative Eden PC load evidence.

References: git.eden-emu.dev/eden-emu/eden, v0.2.1 and b0af49172778.
src/core/loader/{nsp,xci,nca}.cpp check ordinary NCA names against the
first 16 bytes of SHA-256, skipping .cnmt.nca and non-secure XCI partitions.
The public directory cannot establish completeness or authenticity.
No installation, user configuration, keys or content decoding here.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import struct

from nintendo import check_stop, directory, read_at

EXTENSIONS = {".nsp", ".xci", ".nsz", ".xcz"}
_PLAIN = {".nsp", ".xci"}
_ID = re.compile(r"(?<![a-f0-9])01[a-f0-9]{14}(?![a-f0-9])", re.I)
_EXTRA = re.compile(
    r"(?<![a-z0-9])(?:(?:upd|updates?|patch(?:es)?|dlcs?|add[ _-]?ons?|maj|màj|"
    r"mises?[ _-]+à[ _-]+jour|extras?|bundles?)(?:v?\d+)?|switch[ _-]*2|nx2|ns2)"
    r"(?![a-z0-9])", re.I)
_NCA = re.compile(r"[0-9a-f]{32}\.nca")
_META = re.compile(r"[0-9a-f]{32}\.cnmt\.nca")
_TICKET = re.compile(r"01[0-9a-f]{30}\.tik")
_CERT = re.compile(r"01[0-9a-f]{30}\.cert")
_CHUNK = 4 * 1024**2
_MESSAGES = {
    "ok": ("Empreintes des contenus NCA concordantes, hors métadonnées. Jouabilité à tester.",
           "Content NCA hashes match, excluding metadata. Gameplay needs testing."),
    "unknown": ("Jeu de base non confirmé. Examiner séparément dans Eden.",
                "Base game not confirmed. Inspect separately in Eden."),
    "extra": ("Indice de mise à jour, extension, lot ou Switch 2. Essai écarté.",
              "Possible update, add-on, bundle or Switch 2 title. Trial skipped."),
    "compressed": ("Conteneur compressé. Vérifier la prise en charge dans la version installée d’Eden.",
                   "Compressed container. Check support in your installed version of Eden."),
    "mismatch": ("Une empreinte NCA diffère du nom attendu. Contrôler la copie avant tout essai.",
                 "An NCA hash differs from its expected name. Check this copy before testing."),
    "changed": ("Fichier modifié pendant le contrôle.", "File changed during verification."),
    "bad": ("Conteneur Switch incomplet ou non reconnu.", "Incomplete or unrecognized Switch container."),
    "io": ("Fichier Switch inaccessible ou non ordinaire.", "Unreadable or non-regular Switch file."),
    "skip": ("Format hors du contrôle Eden.", "Outside Eden check scope."),
}


def _table(f, start, end, magic):
    items = directory(f, start, end, magic)  # caps entry count, name table and individual names
    previous = start
    for pos, size in sorted(items.values()):
        if not size or pos < previous:
            raise ValueError("Empty or overlapping entry")
        previous = pos + size
    return items


def _contents(f, ext, end):
    # Eden also recognizes PFS0-shaped XCZ containers (loader.cpp).
    if ext in {".nsp", ".nsz"} or (ext == ".xcz" and read_at(f, 0, 4, end) == b"PFS0"):
        return _table(f, 0, end, b"PFS0")
    if read_at(f, 0x100, 4, end) != b"HEAD":
        raise ValueError("Missing card header")
    root, = struct.unpack("<Q", read_at(f, 0x130, 8, end))
    if root < 0x200:
        raise ValueError("Invalid root offset")
    parts = _table(f, root, end, b"HFS0")
    if "secure" not in parts:
        raise ValueError("Missing secure partition")
    start, size = parts["secure"]
    return _table(f, start, start + size, b"HFS0")


def _ids(items, label):
    ids = {tid.lower() for tid in _ID.findall(label)}
    ids.update(name[:16] for name in items if _TICKET.fullmatch(name) or _CERT.fullmatch(name))
    return ids


def _base(tid):
    # Eden core/file_sys/common_funcs.h GetBaseTitleID masks 13 low bits.
    value = int(tid, 16)
    return tid.startswith("0100") and value >= 0x0100000000010000 and value & 0x1FFF == 0


def _hash_matches(f, name, pos, size, stop):
    h = hashlib.sha256()
    f.seek(pos)
    while size:
        check_stop(stop)
        chunk = f.read(min(_CHUNK, size))
        if not chunk:
            raise ValueError("Truncated NCA")
        h.update(chunk)
        size -= len(chunk)
    return h.hexdigest()[:32] == name[:32]


def _inspect(f, ext, label, size, stop):
    items = _contents(f, ext, size)
    check_stop(stop)
    ids = _ids(items, label)
    regular = [n for n in items if _NCA.fullmatch(n)]
    meta = [n for n in items if _META.fullmatch(n)]
    tickets = [n for n in items if _TICKET.fullmatch(n)]
    packed = [n for n in items if n.endswith(".ncz")]
    scope = "XCI (secure)" if ext == ".xci" else ext[1:].upper()
    summary = f"{scope} | NCA {len(regular)} | CNMT {len(meta)} | NCZ {len(packed)}"
    if _EXTRA.search(label) or len(meta) > 1 or len(tickets) > 1 or len(ids) > 1 or any(
            not _base(tid) for tid in ids):
        return "extra", summary
    if ext not in _PLAIN or packed:
        # Never pass compressed files through as launchable after a table check.
        # Solid vs block support varies across Eden builds (upstream PR 4552).
        if not packed:
            return "unknown", summary
        for n in packed:
            check_stop(stop)
            pos, length = items[n]
            if read_at(f, pos + 0x4000, 8, pos + length) != b"NCZSECTN":
                raise ValueError("Invalid NCZ header")
        return "compressed", summary
    # fssystem_nca_header.h specifies a 1 KiB header and four 512-byte
    # filesystem headers. Small metadata NCAs need not reach NCZ's 16 KiB.
    if not regular or not meta or any(items[n][1] <= 0xC00 or items[n][1] % 0x200
                                      for n in regular + meta):
        return "unknown", summary
    if any(not (_NCA.fullmatch(n) or _META.fullmatch(n) or _TICKET.fullmatch(n)
                or _CERT.fullmatch(n)) for n in items):
        return "unknown", summary
    for n in regular:
        if not _hash_matches(f, n, *items[n], stop):
            return "mismatch", summary + " | SHA-256[0:16] mismatch"
    summary += " | SHA-256[0:16] OK (non-meta)"
    if not ids or (ext == ".nsp" and not tickets):
        return "unknown", summary
    return "ok", summary + " | " + next(iter(ids)).upper()


def examine(path: Path, stop=lambda: False, lang="fr", *, original_name="") -> dict:
    path = Path(path)
    ext = path.suffix.lower()

    def result(status, key, detail):
        return dict(status=status, kind=ext[1:].upper(), note=_MESSAGES[key][lang == "en"],
                    detail=detail, launchable=status == "ok")

    check_stop(stop)
    if ext not in EXTENSIONS:
        return result("skip", "skip", ext)
    try:
        if path.is_symlink() or not path.is_file():
            return result("error", "io", "Expected a regular file")
        with path.open("rb") as f:
            before = os.fstat(f.fileno())
            label = f"{path.name} {original_name}"
            key, detail = _inspect(f, ext, label, before.st_size, stop)
        check_stop(stop)
        after = path.stat()
        if (path.is_symlink() or not os.path.samestat(before, after)
                or (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns)):
            return result("review", "changed", "Source changed")
        return result("ok" if key == "ok" else "review", key, detail)
    except InterruptedError:
        raise
    except (ValueError, struct.error):
        return result("error", "bad", "Invalid Switch container or entry bounds")
    except OSError as exc:
        return result("error", "io", type(exc).__name__)


def command(tool: Path, image: Path, work: Path) -> list[str]:
    """The runner checks a dedicated portable Eden install and eligible base game."""
    if Path(image).suffix.lower() not in _PLAIN or _EXTRA.search(Path(image).name):
        raise ValueError("An eligible NSP or XCI is required.")
    return [str(Path(tool).resolve()), "-g", str(Path(image).resolve())]


# Eden src/common/logging.cpp FormatLogMessage, src/core/core.cpp System::Impl::Load.
# The INFO line follows application loading but precedes graphics initialization.
_LOG = re.compile(r"^\[ *\d+\.\d{6}\] (Core|Loader|Frontend) <(Info|Critical|Debug)> "
                  r"([\w./\\]+\.cpp):\d+:(\w+): (.*)$")
# Missing setup components in src/core/loader/loader.h (v0.2.1).
# Do not infer this from Error 52, malformed content or a generic failure.
_MISSING = {13, 14, 18, 19, 21}


def evidence(text: str, image: Path) -> str:
    """Only call with this process's fresh log. Never infer gameplay or frame output."""
    image = Path(image)
    ext = image.suffix.lower()
    if ext not in _PLAIN:
        return ""
    loaded = []
    filenames = set()
    for line in text.splitlines():
        match = _LOG.fullmatch(line)
        if not match:
            continue
        category, level, src, fn, msg = match.groups()
        src = src.replace("\\", "/")
        if (category, src, fn) == ("Core", "core/core.cpp", "Load"):
            error = re.fullmatch(r"Failed to load ROM \(Error (\d{1,5})\)!", msg)
            if level == "Critical" and error and int(error[1]) in _MISSING:
                return "setup"
            if level == "Critical" and msg.startswith(("Failed to load ROM", "Failed to obtain loader",
                                                       "Failed to initialize system")):
                return "failed"
            if level == "Info" and (m := re.fullmatch(r"Loading .+ \(([A-F0-9]{16})\) \.\.\.", msg)):
                loaded.append(m[1].lower())
        elif (category, level, src, fn) == ("Loader", "Debug", "core/loader/loader.cpp", "GetLoader"):
            if m := re.fullmatch(r"Loading file (.+) as (NSP|XCI)\.\.\.", msg):
                filenames.add((m[1], m[2]))
        elif category == "Frontend" and level == "Critical" and msg.startswith((
                "Failed to load ROM!", "Failed to obtain loader for ", "Failed to initialize VideoCore!",
                "While attempting to load the ROM requested,")):
            error = re.fullmatch(r"Failed to load ROM! \(0007-([0-9A-F]{4})\)", msg)
            if (src == "yuzu/main_window.cpp" and fn == "LoadROM" and error
                    and int(error[1], 16) in _MISSING):
                return "setup"
            return "failed"
    if len(loaded) != 1 or not _base(loaded[0]):
        return ""
    if filenames and filenames != {(image.name, ext[1:].upper())}:
        return ""
    try:
        if image.is_symlink() or not image.is_file():
            return ""
        with image.open("rb") as f:
            ids = _ids(_contents(f, ext, os.fstat(f.fileno()).st_size), image.name)
    except (OSError, ValueError, struct.error):
        return ""
    return "loaded" if ids == set(loaded) or (not ids and filenames) else ""
