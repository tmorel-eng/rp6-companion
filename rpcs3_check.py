"""Public PS3 container fields and optional RPCS3 disc probe. Never install a PKG.

Reference RPCS3 cf7c9806a956d587f725139cfd479f3dea6ea229
Utilities/File.cpp, rpcs3/{rpcs3.cpp,Crypto/unpkg.h,Emu/System.cpp,
Emu/Cell/PPUModule.cpp,Emu/Cell/PPUThread.cpp}.
"""
from __future__ import annotations

import os
from pathlib import Path
import re
import struct

from nintendo import check_stop
import retroid_audit as audit
import sony_disc as disc

EXTENSIONS = {".iso", ".bin", ".pkg"}
_NOTES = {
    "disc": ("Identifiant, signature du disque et en-tête de l’exécutable PS3 contrôlés. Données du jeu à tester.",
             "PS3 title ID, disc signature and executable header checked. Game data requires testing."),
    "pkg": ("En-tête et limites du paquet PS3 contrôlés. Contenu non testé. Installation manuelle uniquement.",
            "PS3 package header and bounds checked. Contents untested. Manual installation only."),
    "extra": ("Disque avec installation potentielle de contenu supplémentaire. Essai automatique écarté.",
              "Disc may trigger extra package installation. Automatic trial skipped."),
    "layout": ("Dossier ou image PS3 à vérifier. Aucun essai automatique.",
               "Check the PS3 folder or image manually. No automatic trial."),
    "bad": ("Structure PS3 incohérente ou tronquée.", "Inconsistent or truncated PS3 structure."),
    "skip": ("Format hors périmètre PS3.", "Outside PS3 check scope."),
    "changed": ("Source indisponible ou modifiée.", "Source unavailable or changed."),
}


class _Hold(ValueError):
    pass


def _regular(p):
    if any(audit.linked(part) for part in (p, *p.parents)) or not p.is_file():
        raise _Hold("Missing or linked file")
    return p.stat()


def _pkg(f, size, stop):
    header = f.read(96)
    if not header.startswith(b"\x7fPKG"):
        return "skip", ""
    _, release, platform, start, count, length, files, declared, offset, payload, cid = struct.unpack(
        ">4sHHIIIIQQQ48s", header)
    if platform != 1:
        return "skip", "Platform " + str(platform)
    if not (declared == size and 128 <= start <= start + length <= offset
            and 0 < files*32 <= payload and offset + payload <= size):
        raise ValueError("PKG bounds")
    if release not in (0, 0x8000) or not 1 <= count <= 4096 or length > 16*1024**2:
        raise _Hold("PKG variant")
    pos = start
    for _ in range(count):
        check_stop(stop)
        f.seek(pos)
        _, width = struct.unpack(">II", f.read(8))
        pos += 8 + width
        if pos > start + length:
            raise ValueError("PKG metadata range")
    match = re.match(rb"[A-Z]{2}\d{4}-([A-Z]{4}\d{5})_", cid)
    return "pkg", f"{match[1].decode() if match else 'PS3'} | {files} entries"


def _metadata(data):
    system, title, _ = disc._sfo(data)
    if system != "ps3":
        raise _Hold("PS3 TITLE_ID")
    _, _, keys, values, n = struct.unpack_from("<4sIIII", data)
    for i in range(n):
        pos, kind, size, _, offset = struct.unpack_from("<HHIII", data, 20+16*i)
        if data.startswith(b"CATEGORY\0", keys+pos) and kind == 0x0204:
            if data[values+offset:values+offset+size].rstrip(b"\0") == b"DG":
                return title
    raise _Hold("Not a base disc")


def _disc(sfb, sfo, header, size):
    title = _metadata(sfo)
    if not sfb.startswith(b".SFB"):
        raise _Hold("PS3_DISC.SFB")
    if header.startswith(b"SCE\0"):
        _, _, _, kind, _, header_size, data_size = struct.unpack_from(">4sIHHIQQ", header)
        if kind != 1 or not 32 <= header_size < size or not data_size:
            raise _Hold("SELF header")
    elif header.startswith(b"\x7fELF\x02\x02\x01"):
        if len(header) < 64 or header[18:20] != b"\x00\x15":
            raise _Hold("ELF machine")
        phoff, = struct.unpack_from(">Q", header, 32)
        width, count = struct.unpack_from(">HH", header, 54)
        if not (width == 56 and count and 64 <= phoff <= size - count*width):
            raise _Hold("ELF program headers")
    else:
        raise _Hold("EBOOT.BIN format")
    return "disc", title


def _folder(path, stream, size, stop):
    if tuple(x.upper() for x in path.parts[-3:]) != ("PS3_GAME", "USRDIR", "EBOOT.BIN"):
        return "skip", ""
    game = path.parent.parent
    root = game.parent
    if root == root.parent:
        raise _Hold("Disc root")
    # RPCS3's BootGame probes these directories for packages before booting.
    if any(os.path.lexists(p) for p in (game/"PKGDIR", game/"INSDIR", root/"PS3_EXTRA")):
        return "extra", ""
    sfb, sfo = root/"PS3_DISC.SFB", game/"PARAM.SFO"
    for p in (sfb, sfo):
        info = _regular(p)
        if not 4 <= info.st_size <= 1024**2:
            raise _Hold(p.name)
    check_stop(stop)
    with sfb.open("rb") as a, sfo.open("rb") as b:
        return _disc(a.read(4), b.read(1024**2), stream.read(64), size)


def _iso(f, size, stop):
    if size % 2048:
        raise _Hold("Unsupported sector layout")
    sector = disc._Reader(f).sector_reader(2048, 0, 0)
    for block in range(16, 32):
        check_stop(stop)
        pvd = sector(block)
        if pvd[1:7] != b"CD001\x01" or pvd[0] == 255:
            raise _Hold("ISO 9660 descriptor")
        if pvd[0] == 1:
            break
    else:
        raise _Hold("Missing ISO 9660 PVD")
    if struct.unpack_from("<H", pvd, 128)[0] != 2048:
        raise _Hold("ISO sector size")
    root = disc._directory(sector, disc._extent(pvd[156:156+pvd[156]]), {
        b"PS3_GAME": True, b"PS3_DISC.SFB": False, b"PS3_EXTRA": True,
        b"PSP_GAME": True, b"SYSTEM.CNF": False})
    if b"PS3_GAME" not in root or b"PSP_GAME" in root or b"SYSTEM.CNF" in root:
        return "skip", ""
    game = disc._directory(sector, root[b"PS3_GAME"], {
        b"PARAM.SFO": False, b"USRDIR": True, b"INSDIR": True, b"PKGDIR": True})
    if b"PS3_EXTRA" in root or b"INSDIR" in game or b"PKGDIR" in game:
        return "extra", ""
    if b"PS3_DISC.SFB" not in root or b"PARAM.SFO" not in game or b"USRDIR" not in game:
        raise _Hold("Disc layout")
    files = disc._directory(sector, game[b"USRDIR"], {b"EBOOT.BIN": False})
    if b"EBOOT.BIN" not in files:
        raise _Hold("Missing EBOOT.BIN")
    start, length = files[b"EBOOT.BIN"]
    if start*2048 + length > size:
        raise ValueError("EBOOT.BIN exceeds image")
    return _disc(disc._read(sector, root[b"PS3_DISC.SFB"], 1024**2),
                 disc._read(sector, game[b"PARAM.SFO"], 1024**2),
                 sector(start)[:min(64, length)], length)


def examine(path: Path, stop=lambda: False, lang="fr", *, original_name="") -> dict:
    path = Path(path).absolute()
    ext = path.suffix.casefold()

    def result(key, detail):
        return dict(status={"disc": "ok", "skip": "skip", "bad": "error"}.get(key, "review"),
                    note=_NOTES[key][lang == "en"], detail=detail,
                    kind="EBOOT" if ext == ".bin" else ext[1:].upper(), launchable=key == "disc")

    check_stop(stop)
    if ext not in EXTENSIONS:
        return result("skip", "")
    try:
        before = _regular(path)
        with path.open("rb") as f:
            if ext == ".bin":
                decision = _folder(path, f, before.st_size, stop)
            elif ext == ".pkg":
                decision = _pkg(f, before.st_size, stop)
            else:
                decision = _iso(f, before.st_size, stop)
        check_stop(stop)
        after = _regular(path)
        if not os.path.samestat(before, after) or (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            return result("changed", "")
        return dict(result(*decision), ps3_package=decision[0] == "pkg")
    except InterruptedError:
        raise
    except _Hold as exc:
        return result("layout", str(exc))
    except (ValueError, struct.error) as exc:
        return result("bad", str(exc))
    except (OSError, RuntimeError) as exc:
        return result("changed", type(exc).__name__)


def prepare(tool: Path, work: Path):
    """Use only the explicitly selected dedicated portable test copy."""
    portable = tool.absolute().parent / "portable"
    if not portable.is_dir() or audit.linked(portable):
        return "portable"
    try:
        if not _regular(portable/"dev_flash/sys/external/liblv2.sprx").st_size:
            return "setup"
    except (OSError, _Hold):
        return "setup"
    for directory in ("config", "log", "dev_hdd0", "dev_hdd1", "dev_flash", "dev_flash2", "dev_flash3"):
        child = portable / directory
        if os.path.lexists(child) and (not child.is_dir() or audit.linked(child)):
            return "unsafe"
    if any(os.path.lexists(portable/f) for f in ("config/vfs.yml", "vfs.yml")):
        return "setup"
    env = os.environ.copy()
    env.pop("RPCS3_CONFIG_DIR", None)
    if os.name == "nt":
        log = portable/"log/RPCS3.log"
    else:
        env.update(HOME=str(work), XDG_CACHE_HOME=str(work/"cache"), XDG_CONFIG_HOME=str(work/"config"),
                   XDG_DATA_HOME=str(work/"data"))
        log = work/"cache/rpcs3/RPCS3.log"
    if os.path.lexists(log) and (audit.linked(log) or not log.is_file()):
        return "unsafe"
    return tool.absolute().parent, env, log


def command(tool: Path, image: Path, work: Path) -> list[str]:
    path = Path(image).absolute()
    if path.suffix.lower() != ".iso" and tuple(x.upper() for x in path.parts[-3:]) != ("PS3_GAME", "USRDIR", "EBOOT.BIN"):
        raise ValueError("Only a PS3 disc game is eligible")
    return [str(tool.absolute()), "--no-gui", str(path)]


# RPCS3 logs a PPU executable hash before initializing guest code. The hash
# alone does not demonstrate a load. Wait for a later PPU initialization marker.
_LOG = re.compile(r"^·([!WSEF]) \d+:\d\d:\d\d\.\d{6} (?:\{[^{}]*\} )?(SYS|ppu_loader|PPU): (.*)$")


def evidence(text: str, image: Path) -> str:
    """Require the exact target and title ID. Never infer rendered frames."""
    path = Path(image).absolute()
    target = path.as_posix()
    seen = selected = hashed = loaded = False
    serial = ""
    for line in text.splitlines():
        match = _LOG.fullmatch(line)
        if not match:
            continue
        level, channel, message = match.groups()
        normalized = message.replace("\\", "/")
        if channel == "SYS" and message.startswith("Booting application from command line: "):
            if seen or normalized != "Booting application from command line: " + target:
                return ""
            seen = True
        if not seen:
            continue
        if channel == "SYS":
            if message.startswith("Path: "):
                if selected or normalized != "Path: " + target:
                    return ""
                selected = True
            if message.startswith("Serial: "):
                if serial or not selected:
                    return ""
                serial = message[8:]
            if message.startswith(("Updates found at ", "Found INSDIR:", "Found PKGDIR:", "Found PS3_EXTRA:")):
                return ""
            if message.startswith("Firmware not installed.") or message.startswith("The game's required firmware version is higher"):
                return "setup"
            if message.startswith("Booting '") and "with cli argument failed: reason:" in message:
                return "setup" if message.endswith(("Firmware is missing", "Firmware is too old")) else "failed"
            if level == "F" or message.startswith(("Failed to decrypt SELF:", "Invalid or unsupported", "Invalid disc directory")):
                return "failed"
        elif channel == "ppu_loader" and message.startswith("PS3 firmware is not installed"):
            return "setup"
        elif channel == "ppu_loader" and re.fullmatch(r"PPU executable hash: PPU-[a-fA-F0-9]{40}(?: \(<- \d+\))?", message):
            if not serial or not selected:
                return ""
            hashed = True
        elif channel == "PPU" and hashed and message == "Entering ppu_initialize(const ppu_module&..)":
            loaded = True
    if loaded and re.fullmatch(r"[A-Z]{4}[0-9]{5}", serial):
        source = path if path.suffix.lower() == ".iso" else path.parent.parent/"PARAM.SFO"
        if disc.identify(source)[:2] == ("ps3", serial):
            return "loaded"
    return ""
