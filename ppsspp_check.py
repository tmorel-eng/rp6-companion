"""Offline UMD/PBP checks and PPSSPP v2.0.2 probes.

See hrydgard/ppsspp v2.0.2 Core/{CmdLine,PSPLoaders}.cpp,
Core/FileSystems/BlockDevices.cpp, Core/ELF/PBPReader.cpp, Windows/main.cpp,
UI/NativeApp.cpp and UI/EmuScreen.cpp::bootComplete. An ISO has no
whole-disc checksum. A readable CSO is not proof of an authentic image.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import zlib

import nintendo
import sony_disc as disc

EXTENSIONS = {".iso", ".cso", ".pbp", ".zso"}
_TEXT = {
    "iso": ("Structure PSP, PARAM.SFO et en-tête de démarrage contrôlés. Données du jeu non vérifiées.",
            "PSP layout, PARAM.SFO and boot header checked. Game data not verified."),
    "cso": ("Structure PSP contrôlée et tous les blocs CSO lus. Intégrité du jeu non garantie.",
            "PSP layout checked and every CSO block read. Game integrity unconfirmed."),
    "pbp": ("Table PBP et identifiant PSP lus. Installation et lancement automatiques écartés.",
            "PBP table and PSP ID read. No automated installation or launch."),
    "variant": ("Variante non prise en charge. Vérifier séparément dans PPSSPP.",
                "Unsupported variant. Review separately in PPSSPP."),
    "identity": ("Jeu PSP non confirmé. Vérifier le format et la console.",
                 "PSP game not confirmed. Check the format and console."),
    "other": ("Hors du contrôle PSP.", "Outside PSP scope."),
    "bad": ("Structure ou bloc PSP illisible. Contrôler la copie.",
            "Unreadable PSP structure or block. Check the copy."),
    "changed": ("Fichier modifié pendant le contrôle.", "File changed during verification."),
    "io": ("Fichier PSP inaccessible.", "Unreadable PSP file."),
}
_SECTOR = 2048


class _Review(ValueError):
    pass


def _check(condition, detail):
    if not condition:
        raise ValueError(detail)


def _umd(reader, compressed, stop):
    if compressed:
        magic, _, length, block, version, shift = struct.unpack("<4sIQIBB2x", reader.raw(0, 24))
        if magic != b"CISO" or version != 1 or block > 65536 or shift > 16:
            raise _Review("Expected CSO v1 DEFLATE")
        sector = reader.cso_reader()
        if length % block:
            raise _Review("Partial CSO frame")
    else:
        length = reader.size
        sector = reader.sector_reader(_SECTOR, 0, 0)
    if length > 4 * 1024**3:
        raise _Review("UMD size")
    _check(length % _SECTOR == 0, "Partial ISO sector")
    pvd = sector(16)
    if pvd[:7] != b"\1CD001\1":
        raise _Review("ISO 9660 descriptor")
    root = disc._extent(pvd[156:156+pvd[156]])
    candidates = disc._directory(sector, root, {b"SYSTEM.CNF": False, b"PSP_GAME": True, b"PS3_GAME": True})
    if set(candidates) != {b"PSP_GAME"}:
        raise _Review("Not a unique PSP volume")
    count, mirror = struct.unpack_from("<I", pvd, 80)[0], struct.unpack_from(">I", pvd, 84)[0]
    _check(count * _SECTOR <= length, "Truncated ISO volume")
    if (count != mirror or count * _SECTOR != length or
            pvd[128:132] != b"\0\x08\x08\0"):
        raise _Review("ISO volume length or sector size")
    game = disc._directory(sector, candidates[b"PSP_GAME"], {b"PARAM.SFO": False, b"SYSDIR": True})
    _check(len(game) == 2, "PARAM.SFO / SYSDIR")
    try:
        system, serial, _ = disc._sfo(disc._read(sector, game[b"PARAM.SFO"], 1024**2))
    except ValueError:
        raise _Review("Missing or ambiguous disc ID") from None
    if system != "psp":
        raise _Review("Non-PSP metadata")
    files = disc._directory(sector, game[b"SYSDIR"], {b"EBOOT.BIN": False, b"BOOT.BIN": False})
    _check(files, "Missing PSP executable")
    for start, size in files.values():
        _check(start*_SECTOR+size <= length, "Executable extent")
    exe = b""
    for name in (b"EBOOT.BIN", b"BOOT.BIN"):
        if name not in files:
            continue
        start, size = files[name]
        signature = sector(start)[:4]
        if size >= 52 and signature in (b"~PSP", b"\x7fELF"):
            exe = name
            break
    if not exe:
        raise _Review("Unsupported boot header")
    metadata = dict(disc_id=serial, logical_size=length)
    if compressed:
        # Match PPSSPP's logical disc CRC (Core/Reporting.cpp). The reader caches
        # the last decoded frame, which can span several 2048-byte sectors.
        sha1 = hashlib.sha1(usedforsecurity=False)
        crc = 0
        for index in range(length // _SECTOR):
            nintendo.check_stop(stop)
            data = sector(index)
            sha1.update(data)
            crc = zlib.crc32(data, crc)
        metadata.update(logical_sha1=sha1.hexdigest(), logical_crc32=f"{crc:08x}")
    return f"{serial} | {exe.decode()} | {length} B", metadata


def examine(path: Path, stop=lambda: False, lang="fr", *, original_name="") -> dict:
    path = Path(path)
    ext = path.suffix.casefold()

    def result(status, key, detail):
        return dict(status=status, kind=ext[1:].upper(), note=_TEXT[key][lang == "en"],
                    detail=detail, launchable=status == "ok" and ext in {".iso", ".cso"})

    nintendo.check_stop(stop)
    if ext not in EXTENSIONS:
        return result("skip", "other", ext)
    if ext == ".zso":
        return result("review", "variant", "ZSO")
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            return result("error", "io", "Expected regular file")
        with path.open("rb") as stream:
            before = os.fstat(stream.fileno())
            reader = disc._Reader(stream)
            metadata = {}
            if ext == ".pbp":
                magic, _, *offsets = struct.unpack("<4s9I", reader.raw(0, 40))
                _check(magic == b"\0PBP" and offsets == sorted(offsets)
                       and 40 <= offsets[0] < offsets[1] and offsets[-1] <= reader.size, "PBP table")
                try:
                    _, detail, _ = reader.pbp()
                except ValueError:
                    raise _Review("Not a PSP title with a unique ID") from None
                # A loose PBP can expose its containing folder to host0:.
                # Never auto-start packages, installers or firmware updaters.
            else:
                detail, metadata = _umd(reader, ext == ".cso", stop)
        nintendo.check_stop(stop)
        after = path.lstat()
        if (not os.path.samestat(before, after) or before.st_size != after.st_size
                or before.st_mtime_ns != after.st_mtime_ns):
            return result("review", "changed", "Source changed")
        return {**result("review" if ext == ".pbp" else "ok", ext[1:], detail), **metadata}
    except InterruptedError:
        raise
    except _Review as exc:
        return result("review", "identity", str(exc))
    except (ValueError, struct.error, zlib.error, OverflowError) as exc:
        return result("error", "bad", str(exc)[:160])
    except OSError as exc:
        return result("error", "io", type(exc).__name__)


def _stage(tool, work):
    # Windows initializes next to the executable or in Documents *before*
    # NativeInit consumes --memstick. Do not copy installed.txt or user data.
    assets = nintendo.checked(tool.parent / "assets", tool.parent, True)
    budget = 256 * 1024**2
    files = [tool]
    for src, directory, _ in nintendo.entries_under(assets, lambda: False):
        if directory or src.suffix.casefold() not in {
                ".ttf", ".pgf", ".fsh", ".csh", ".vsh", ".ini", ".png", ".wav",
                ".json", ".meta", ".zim", ".txt", ".svg", ".bin", ".xml", ".csv", ".map", ".ico"}:
            continue
        files.append(src)
        if len(files) > 2048:
            raise ValueError("PPSSPP assets")
    for src in files:
        nintendo.checked(src, tool.parent)
        budget -= src.stat().st_size
        if budget < 0:
            raise ValueError("PPSSPP distribution size")
        dst = work / src.relative_to(tool.parent)
        dst.parent.mkdir(parents=True, exist_ok=True)
        with src.open("rb") as inp, dst.open("xb") as out:
            shutil.copyfileobj(inp, out, 1024**2)


def prepare(tool: Path, work: Path):
    env = os.environ.copy()
    if os.name == "nt":
        _stage(tool, work)
    else:
        env.update(HOME=str(work), XDG_CONFIG_HOME=str(work / "config"),
                   XDG_DATA_HOME=str(work / "data"), XDG_CACHE_HOME=str(work / "cache"))
    (work / "memstick").mkdir()
    with (work / "trial.ini").open("x", encoding="utf-8") as file:
        file.write("[General]\nFirstRun=False\nCheckForNewVersion=False\nEnable Logging=True\n"
                   "DiscordRichPresence=False\nEnablePlugins=False\nEnableCheats=False\n"
                   "[Network]\nEnableWlan=False\n")
    return work, env, work / "ppsspp.log"


def command(tool: Path, image: Path, work: Path) -> list[str]:
    if image.suffix.lower() not in {".iso", ".cso"}:
        raise ValueError("PPSSPP trial requires an eligible UMD image")
    exe = work / tool.name if os.name == "nt" else tool
    return [str(exe.absolute()), "--windowed", "--no-save-config", "--pause-menu-exit",
            "--config=" + str(work / "trial.ini"), "--memstick=" + str(work / "memstick"),
            "--log=" + str(work / "ppsspp.log"), str(image.resolve())]


# PPSSPP Common/Log/LogManager.cpp has separate layouts with and without a thread.
_BOOT = re.compile(r"^\d\d:\d\d:\d{3} (?:.{1,12} ([NE])\[Boot\]: UI/EmuScreen\.cpp:\d+"
                   r"|UI/EmuScreen\.cpp:\d+ ([NE])\[Boot\]:) (.+)$")


def evidence(text: str, image: Path) -> str:
    if image.suffix.lower() not in {".iso", ".cso"}:
        return ""
    expected = f"Booted {image.resolve().as_posix()}..."
    found = False
    for line in text.splitlines():
        line = line.replace("\\", "/")
        match = _BOOT.fullmatch(line)
        if not match:
            continue
        level = match[1] or match[2]
        if level == "E" and match[3].startswith(("Boot failed:", "InitStart ProcessGameBoot error:")):
            return "failed"
        if level == "N" and match[3].startswith("Booted "):
            if found or match[3] != expected:
                return ""
            found = True
    return "started" if found else ""
