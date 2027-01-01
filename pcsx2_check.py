"""Bounded PS2 disc checks and an opt-in trial using a dedicated PCSX2 profile.

PCSX2 v2.8.2: pcsx2-qt/QtHost.cpp, pcsx2/CDVD/InputIsoFile.cpp:212,
pcsx2/VMManager.cpp:2858-2878, pcsx2/Pcsx2Config.cpp:2188-2275.
No BIOS files are handled here. CHD headers do not establish platform identity.
"""
from __future__ import annotations

import os
from pathlib import Path
import re
import struct
import zlib

import retroid_audit as audit
import sony_disc as disc

EXTENSIONS = {".iso", ".bin", ".img", ".cso", ".zso", ".chd"}
_DISC = EXTENSIONS - {".chd", ".zso"}
_ERRORS = (ValueError, struct.error, zlib.error, OverflowError)
_MESSAGES = {
    "ok": ("Volume PS2, BOOT2 et structure de l’exécutable cohérents. Données de jeu à tester.",
           "Consistent PS2 volume, BOOT2 and executable layout. Game data still needs testing."),
    "unknown": ("Image PS2 non confirmée. Examiner séparément.", "Unconfirmed PS2 image. Review separately."),
    "skip": ("Image hors du contrôle PS2.", "Not a PS2 image."),
    "bad": ("Structure PS2 incomplète ou incohérente.", "Incomplete or inconsistent PS2 layout."),
    "extra": ("Disque avec fichiers associés. Vérifier l’ensemble séparément.",
              "Companion files found. Check the entire disc set separately."),
    "compressed": ("En-tête contrôlé. Console et contenu à vérifier séparément.",
                   "Header checked. Console and content need separate verification."),
    "io": ("Image inaccessible ou modifiée.", "Image unreadable or changed."),
}


def _sectors(reader, ext):
    if ext == ".cso":
        sector = reader.cso_reader()
        yield sector, int.from_bytes(reader.raw(8, 8), "little"), 2048
    elif ext in _DISC:
        for stride, offset in ((2048, 0), (2352, 24), (2352, 16)):
            yield reader.sector_reader(stride, offset, 0), reader.size, stride


def _identity(reader, ext):
    for sector, length, stride in _sectors(reader, ext):
        try:
            system, serial, _ = disc._iso(sector)
            return system, serial, sector, length, stride
        except _ERRORS:
            continue
    return "", "", None, 0, 0


def recognizes(path):
    path = Path(path)
    try:
        if path.suffix.lower() not in _DISC or audit.linked(path) or not path.is_file():
            return False
        with path.open("rb") as file:
            return _identity(disc._Reader(file), path.suffix.lower())[0] == "ps2"
    except (OSError, *_ERRORS):
        return False


def _program(sector, size, stride, stop):
    # PCSX2 requires CD001 at sector 16. Use the actual BOOT2 path, not a
    # substring in a name or an unrelated file in the same directory.
    pvd = sector(16)
    if pvd[:7] != b"\x01CD001\x01":
        return None
    blocks, = struct.unpack_from("<I", pvd, 80)
    if (size % stride or not 17 <= blocks <= size // stride or
            int.from_bytes(pvd[84:88], "big") != blocks or pvd[128:132] != b"\x00\x08\x08\x00"):
        raise ValueError("ISO9660 volume bounds")
    directory = disc._extent(pvd[156:156+pvd[156]])
    def find(name, folder):
        if stop():
            raise InterruptedError()
        if directory[0]*2048 + directory[1] > blocks*2048:
            raise ValueError("Directory outside volume")
        item = disc._directory(sector, directory, {name:folder}).get(name)
        if not item or item[0]*2048+item[1] > blocks*2048:
            raise ValueError("Missing or truncated BOOT2 target")
        return item
    cnf = disc._read(sector, find(b"SYSTEM.CNF", False), 65536)
    lines = re.findall(rb"(?im)^[ \t]*BOOT2[ \t]*=[ \t]*([^\r\n\x00]+)", cnf)
    if len(lines) != 1:
        return None
    match = re.fullmatch(rb'CDROM0?:[\\/]*([A-Z0-9._\\/-]+)(?:;1)?', lines[0].strip().strip(b'"').upper())
    if not match:
        return None
    parts = match[1].replace(b"/", b"\\").split(b"\\")
    if len(parts) > 8 or any(p in (b".", b"..", b"") for p in parts):
        return None
    for part in parts[:-1]:
        directory = find(part, True)
    block, length = find(parts[-1], False)
    first = sector(block)
    if length < 52 or first[:7] != b"\x7fELF\x01\x01\x01":
        return None
    kind, machine, version, entry, offset = struct.unpack_from("<HHIII", first, 16)
    head, width, count = struct.unpack_from("<HHH", first, 40)
    if (kind, machine, version, head, width) != (2, 8, 1, 52, 32) or not 1 <= count <= 128:
        return None
    end = offset+width*count
    if offset < head or end > length or not entry:
        raise ValueError("ELF program table or entry point")
    if end > 65536:
        return None
    data = disc._read(sector, (block, end), 65536)
    executable = False
    for i in range(count):
        tag, start, address, _, payload, memory, flags, _ = struct.unpack_from("<8I", data, offset+i*width)
        if tag == 1:
            if start+payload > length or payload > memory:
                raise ValueError("ELF load range")
            if flags & 1 and address <= entry < address+payload:
                executable = True
    return (entry, match[1].replace(b"/", b"\\")) if executable else None


def _compressed(reader, ext):
    if ext == ".chd":
        header = reader.raw(0, 124)
        if header[:8] != b"MComprHD":
            raise ValueError("CHD signature")
        if header[8:16] != struct.pack(">II", 124, 5):
            return "CHD version"
        length, index, meta, hunk, unit = struct.unpack_from(">3QII", header, 32)
        if not (hunk and unit and length and hunk % unit == length % unit == 0 and
                124 <= index < reader.size and (not meta or 124 <= meta <= reader.size-16)):
            raise ValueError("CHD v5 size or table bounds")
        if header[104:124] != bytes(20):
            return "CHD with parent"
        return f"CHD v5 | {length} B | unit {unit}"
    magic, _, length, block, version, shift = struct.unpack("<4sIQIBB2x", reader.raw(0, 24))
    if (magic != b"ZISO" or not length or block < 2048 or block & (block-1)
            or length % 2048 or 24 + 4*((length+block-1)//block + 1) >= reader.size):
        raise ValueError("ZSO size or table bounds")
    return f"ZSO v{version} | {length} B | shift {shift}"


def examine(path: Path, stop=lambda: False, lang="fr", *, original_name="") -> dict:
    path = Path(path)
    ext = path.suffix.lower()
    def result(status, key, detail=""):
        return dict(status=status, kind=ext[1:].upper(), note=_MESSAGES[key][lang == "en"],
                    detail=detail, launchable=status == "ok")
    if stop():
        raise InterruptedError()
    if ext not in EXTENSIONS:
        return result("skip", "skip")
    try:
        if audit.linked(path) or not path.is_file():
            return result("review", "io")
        with path.open("rb") as file:
            before = os.fstat(file.fileno())
            reader = disc._Reader(file)
            if ext not in _DISC:
                return result("review", "compressed", _compressed(reader, ext))
            if ext == ".cso" and int.from_bytes(reader.raw(8, 8), "little") > disc._MAX_CSO:
                return result("review", "unknown", "CSO > 4 GiB")
            system, serial, sector, length, stride = _identity(reader, ext)
            if not system:
                return result("review", "unknown")
            if system != "ps2":
                return result("skip", "skip", system)
            program = _program(sector, length, stride, stop)
            if not program or stride == 2352 and sector(16) != reader.raw(16*stride+24, 2048):
                return result("review", "unknown", serial)
        if any(os.path.lexists(path.with_suffix(s)) for s in (".cue", ".mds", ".dvd", ".i00", ".CUE", ".MDS")):
            return result("review", "extra", serial)
        if stop():
            raise InterruptedError()
        after = path.stat()
        if (audit.linked(path) or not os.path.samestat(before, after)
                or (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns)):
            return result("review", "io")
        return result("ok", "ok", f"{serial} | ELF32 MIPS | entry {program[0]:08X}")
    except InterruptedError:
        raise
    except _ERRORS:
        return result("error", "bad")
    except OSError:
        return result("review", "io")


def prepare(tool: Path, work: Path):
    # -datapath alone cannot isolate PCSX2 NVM/MEC writes beside a BIOS.
    # Require an already configured portable test copy. No files are created.
    root = Path(tool).absolute().parent
    flag, ini = root/"portable.txt", root/"inis/PCSX2.ini"
    if not (flag.is_file() or (root/"portable.ini").is_file()) or not ini.is_file():
        return "portable"
    if any(audit.linked(p) for p in (root, ini.parent, ini, flag, root/"portable.ini") if os.path.lexists(p)):
        return "portable"
    if flag.exists():
        if not flag.is_file():
            return "portable"
        with flag.open("rb") as f:
            if f.read(129).strip() or f.read(1):
                return "portable"
    with ini.open("rb") as f:
        settings = f.read(65536)
    if (not re.search(rb"(?im)^SettingsVersion\s*=\s*\d+", settings)
            or re.search(rb"(?im)^SetupWizardIncomplete\s*=\s*(true|1)", settings)):
        return "setup"
    env = os.environ.copy()
    env.pop("APPIMAGE", None)
    return work, env, work/"pcsx2.log"


def command(tool: Path, image: Path, work: Path) -> list[str]:
    if image.suffix.lower() not in _DISC:
        raise ValueError("Unverified PS2 format")
    return [str(tool.absolute()), "-batch", "-nogui", "-portable", "-logfile",
            str((work/"pcsx2.log").absolute()), "-fastboot", "-nofullscreen", "--", str(image.absolute())]


def evidence(text: str, image: Path) -> str:
    """An ISO open alone may be a scanner. Match the executable entry too."""
    selected = started = loading_bios = False
    for raw in text.splitlines():
        line = re.sub(r"^\[ *\d+\.\d{4}\] ", "", raw)
        if line == "Loading BIOS...":
            loading_bios = True
        if loading_bios and (line == "Unable to auto locate a BIOS image" or
                line.endswith("PCSX2 requires a PlayStation 2 BIOS in order to run.")):
            return "setup"
        if line.startswith("isoFile open ok: "):
            if Path(line[len("isoFile open ok: "):]) != image.absolute():
                return ""
            selected = True
        if selected and line.startswith(("Failed to load ELF info for ", "Failed to get ELF name:", "ReportErrorAsync: Startup Error:")):
            return "failed"
        if selected and line.startswith("ELF ") and line.endswith(" is executing."):
            match = re.fullmatch(r"ELF (.+) with entry point at 0x([0-9A-F]{8}) is executing\.", line)
            if not match:
                return ""
            try:
                with image.open("rb") as f:
                    system, serial, sector, length, stride = _identity(disc._Reader(f), image.suffix.lower())
                    if system != "ps2" or disc._boot(b"BOOT2="+match[1].encode("ascii"))[1] != serial:
                        return ""
                    boot = match[1].encode("ascii").upper().split(b":", 1)[1]
                    boot = boot.split(b";", 1)[0].replace(b"/", b"\\").lstrip(b"\\")
                    if _program(sector, length, stride, lambda:False) != (int(match[2],16), boot):
                        return ""
            except (OSError, *_ERRORS):
                return ""
            started = True
    return "started" if started else ""
