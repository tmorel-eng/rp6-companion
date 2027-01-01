"""One audited selection, one image at a time. No conversion or deployment."""
from __future__ import annotations

import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import tempfile
import time

import local_reference
import sony_disc
import pcsx2_check
import ppsspp_check
import rpcs3_check
import azahar_check
import cemu_check
import dolphin_archive as arc
import dolphin_batch as common
import eden_check
import nintendo as wii
import nintendo_launch as launch
import retroid_audit as audit

ENGINES = {"Eden": eden_check, "Azahar": azahar_check, "Cemu": cemu_check}
SONY = {"PCSX2": pcsx2_check, "PPSSPP": ppsspp_check, "RPCS3": rpcs3_check}
ALL = {**ENGINES, **SONY}
BY_SYSTEM = {"psp":"PPSSPP", "ps2":"PCSX2", "ps3":"RPCS3", "wii":"Dolphin", "gc":"Dolphin"}
ROUTE = {ext: name for name, engine in ALL.items() for ext in engine.EXTENSIONS}
EXTENSIONS = arc.DISCS | ROUTE.keys()
MAX_IMAGE = 64 * 1024**3
SWITCH2 = re.compile(r"(?i)\bswitch[ _-]*2\b")
TEXT = {
    "ambiguous": ("Console indéterminée ou indications contradictoires. Aucun lancement.",
                  "Unknown system or conflicting hints. Launch skipped."),
    "tracks": ("Jeu sur plusieurs pistes. Conserver le descripteur et toutes ses pistes ensemble.",
               "Multi-track title. Keep its descriptor and all tracks together."),
    "ps3": ("Dossier PS3 incomplet ou hors de la source.", "Incomplete PS3 folder or outside the source."),
    "empty": ("Aucun jeu ou archive compatible dans le filtre.", "No supported games or archives in the filter."),
    "unknown": ("Format hors du périmètre des sept émulateurs.", "File type outside the seven supported emulators."),
    "switch2": ("Switch 2 hors périmètre.", "Switch 2 is out of scope."),
    "folder": ("Dossier Wii U incomplet ou plusieurs fichiers RPX. Vérifier séparément.",
               "Incomplete Wii U folder or multiple RPX files. Check separately."),
}


def msg(code, lang):
    return TEXT[code][lang == "en"]


def candidates(entries):
    """The audit also lists internal files. Use the base title's XML once."""
    paths = []
    for entry in entries:
        path = Path(entry.path)
        ext = path.suffix.casefold()
        if entry.system == "switch2" or entry.status in {"interne", "piste", "annexe"}:
            continue
        if audit.ps3_boot(path):
            paths.append(entry.path)
        elif ext in {".cue", ".gdi"} and entry.system in {"ps2", "psp", "ps3"}:
            paths.append(entry.path)
        elif entry.system == "wiiu" and entry.titles and path.name.casefold() == "app.xml":
            paths.append(entry.path)
        elif ext in EXTENSIONS | arc.ARCHIVES:
            paths.append(entry.path)
    return list(dict.fromkeys(paths))


def _route(image, root, src, member, lang):
    """Route by content after a single extraction. An ISO suffix is ambiguous."""
    ext = image.suffix.casefold()
    if ext not in {".iso", ".bin", ".img", ".cso", ".chd", ".zso"}:
        return "Dolphin" if ext in arc.DISCS else ROUTE.get(ext)
    if audit.ps3_boot(src) and image == src:
        return "RPCS3"
    hints = {audit.path_hint(src, root), audit.path_hint(root / Path(*PureWindowsPath(member).parts), root)}
    hints.discard("?")
    if len(hints) > 1:
        raise arc.Hold(msg("ambiguous", lang))
    hint = next(iter(hints), "?")
    if ext in {".chd", ".zso"}:
        if hint not in {"ps2", "psp"} or ext not in ALL[BY_SYSTEM[hint]].EXTENSIONS:
            raise arc.Hold(msg("ambiguous", lang))
        return BY_SYSTEM[hint]
    systems = {sony_disc.identify(image)[0]}
    if ext in {".iso", ".img", ".bin"}:
        systems.add(audit.iso_hint(image))
    systems -= {"", "?"}
    if not systems and ext in {".bin", ".img", ".cso", ".iso"} and pcsx2_check.recognizes(image):
        systems.add("ps2")
    if len(systems) > 1 or (systems and hint != "?" and hint not in systems):
        raise arc.Hold(msg("ambiguous", lang))
    system = next(iter(systems), hint)
    if system == "?":
        if ext == ".bin":
            raise arc.Skip(msg("unknown",lang))
        raise arc.Hold(msg("ambiguous", lang))
    name = BY_SYSTEM.get(system)
    if name and ((name == "Dolphin" and ext in arc.DISCS) or
                 (name != "Dolphin" and ext in ALL[name].EXTENSIONS)):
        return name
    raise arc.Skip(msg("unknown", lang))


def _folder_exe(root, anchor, lang):
    if (anchor.name.lower() != "app.xml" or anchor.parent.name.lower() != "code"
            or not audit.inside(anchor.parent.parent, root)):
        raise arc.Hold(msg("folder", lang))
    games = [p for p in anchor.parent.iterdir() if p.suffix.lower() == ".rpx"]
    if len(games) != 1:
        raise arc.Hold(msg("folder", lang))
    return common._check_path(root, games[0].relative_to(root), {".rpx"})


def _folder_snapshot(root, src, lang, stop):
    """Watch the surrounding tree without treating the RPX digest as a game digest."""
    ps3 = audit.ps3_boot(src)
    folder = src.parents[2] if ps3 else src.parent.parent
    if ps3 and not audit.inside(folder, root):
        raise arc.Hold(msg("ps3", lang))
    if not ps3 and (not audit.inside(folder, root) or src.parent.name.casefold() != "code"):
        raise arc.Hold(msg("folder", lang))
    result = {}
    cutoff = time.time() - common.MIN_AGE
    parts = (src.parents[1].name,) if ps3 else wii.WII_DIRS
    if ps3:
        sfb = folder/"PS3_DISC.SFB"
        if os.path.lexists(sfb):
            _, info = common._check_path(root, sfb.relative_to(root), {".sfb"})
            result[sfb] = (info.st_ino, info.st_mtime_ns, info.st_size)
    for part in parts:
        start = folder / part
        if not start.is_dir() or audit.linked(start):
            raise arc.Hold(msg("folder", lang))
        for p, directory, _ in wii.entries_under(start, stop):
            if (audit.temporary_name(p.name) or p.name.casefold() in common.DEFER
                    or p.name.casefold().endswith((".tmp", ".partial", ".download"))):
                raise arc.Skip("busy")
            stat = p.stat()
            if stat.st_mtime > cutoff and not directory:
                raise arc.Skip("busy")
            if len(result) >= 250000 or len(p.parts)-len(folder.parts) > 64:
                raise arc.Hold("limit")
            result[p] = (stat.st_ino, stat.st_mtime_ns, stat.st_size)
    return result


def _trial(row, options, engine, result, image, tmp, lang, stop):
    code, forced = "off", False
    if options["launch"] and options["trial_names"] is not None and row["emulator"] not in options["trial_names"]:
        code = "off" if options.get(row["emulator"]) else "absent"
    elif options["launch"]:
        code = "blocked"
        if row["status"] == "ok" and result["launchable"]:
            name = row["emulator"]
            if name in options["paused"]:
                code = options["paused"][name]
            else:
                code, forced = launch.observe(name, engine, options.get(name), image, tmp, stop)
                if code in {"missing", "setup", "unsafe", "busy", "portable"}:
                    options["paused"][name] = code
            if code not in {"started", "loaded", "absent"} or forced:
                row["status"] = "review"
    row["launch"] = code
    row["launch_note"] = launch.note(code, lang, row["emulator"])
    if forced:
        row["launch_note"] += " " + launch.note("closed", lang)


def _check(row, root, folder, index, options, seven, keep, lang, stop):
    if Path(row["source"]).suffix.lower() in {".cue", ".gdi"}:
        raise arc.Hold(msg("tracks", lang))
    src, before = common._check_path(root, row["source"], EXTENSIONS | {".xml"})
    if src.suffix.casefold() == ".xml":
        row["emulator"] = "Cemu"
        src, before = _folder_exe(root, src, lang)
        row["source"] = str(src.relative_to(root))
    archived = src.suffix.lower() in arc.ARCHIVES
    with tempfile.TemporaryDirectory(prefix=".rp6-work-", dir=folder) as temp:
        tmp = Path(temp)
        size, member, listing, warning = before.st_size, src.name, None, False
        if archived:
            if seven is None:
                raise arc.Hold("no7z")
            try:
                listing = arc.inspect(seven, src, tmp, stop, allowed=EXTENSIONS, maximum=MAX_IMAGE)
            except arc.Skip as exc:
                if str(exc) != "other":
                    raise
                raise arc.Skip(msg("unknown", lang), member=exc.member) from exc
            member, size, crc, warning = listing
            common._unchanged(src, before)
            row.update(member=member, archive_warning=warning)
        ext = PureWindowsPath(member).suffix.casefold()
        row["size"] = size
        if ext in eden_check.EXTENSIONS and (SWITCH2.search(member) or SWITCH2.search(row["source"])):
            raise arc.Skip(msg("switch2", lang))
        if ext in arc.DISCS - {".iso"} and size > arc.MAX_DISC:
            raise arc.Hold("limit")
        if size > MAX_IMAGE:
            raise arc.Hold("limit")
        if archived and shutil.disk_usage(tmp).free < size + common.RESERVE:
            raise arc.Hold("space")
        tree = _folder_snapshot(root, src, lang, stop) if not archived and (ext == ".rpx" or audit.ps3_boot(src)) else None
        row["source_sha256"] = audit.sha([src], stop)
        common._unchanged(src, before)
        image = src
        if archived:
            # Preserve a single literal title ID for correlation, never a path.
            ids = re.findall(r"\[(01[0-9a-fA-F]{14})\]", member)
            hint = " [" + ids[0] + "]" if ext in eden_check.EXTENSIONS and len(ids) == 1 else ""
            if ext in {".iso", ".gcm"} and audit.nkit_name(member):
                hint = ".nkit"
            image = tmp / ("image" + hint + ext)
            row["image_sha256"] = arc.extract(seven, src, image, size, crc, stop)
            row["extraction"] = "ok"
        else:
            row["image_sha256"] = row["source_sha256"]
        common._unchanged(src, before)
        name = _route(image, root, src, member, lang)
        if not name:
            raise arc.Skip(msg("unknown",lang))
        row["emulator"] = name
        if name == "Dolphin":
            if size > arc.MAX_DISC:
                raise arc.Hold("limit")
            common._require_nintendo(image)
            if not options.get("Dolphin"):
                raise arc.Skip("nodolphin")
            common._verify_disc(row, src, before, image, folder, index, options["Dolphin"], keep, lang, stop)
            return
        engine = ALL[name]
        kwargs = {"original_name": member + " " + row["source"]} if name == "Eden" or name in SONY else {}
        result = engine.examine(image, stop=stop, lang=lang, **kwargs)
        row.update(structure=result["status"], status=result["status"], kind=result.get("kind", ""),
                   note=result["note"], detail=result["detail"])
        if name in SONY:
            row["reference"], row["reference_note"] = local_reference.compare(
                name, options.get(name), image, result, options["references"], lang, stop)
        if warning:
            if row["status"] == "ok":
                row["status"] = "review"
            row["note"] += " " + common.msg("archive", lang)
        common._unchanged(src, before)
        if tree is not None and _folder_snapshot(root, src, lang, stop) != tree:
            raise arc.Hold("changed")
        _trial(row, options, engine, result, image, tmp, lang, stop)
        common._unchanged(src, before)
        if audit.sha([src], stop) != row["source_sha256"]:
            raise arc.Hold("changed")
        common._unchanged(src, before)
        if tree is not None and _folder_snapshot(root, src, lang, stop) != tree:
            raise arc.Hold("changed")
        if stop():
            raise InterruptedError()
        if archived and keep and row["status"] == "ok":
            target = folder / "images" / (f"{index:04d} - " + common._name(member, False))
            audit.safe_output(folder, target)
            target.parent.mkdir(exist_ok=True)
            if os.path.lexists(target):
                raise FileExistsError(target)
            common._retain(image, target, row["image_sha256"], src, before, stop)
            row["kept"] = str(target.relative_to(folder))
        elif archived and audit.sha([image], stop) != row["image_sha256"]:
            raise arc.Hold("changed")


def run(root, out, paths, seven="", *, tools=None, keep=False, launch_games=False, trial_names=None,
        lang="fr", stop=lambda: False, say=lambda s: None):
    paths = list(paths)
    if not paths:
        raise ValueError(msg("empty", lang))
    options = dict(tools or {})
    options["launch"] = launch_games
    options["trial_names"] = trial_names
    options["paused"] = {}
    options["references"] = {}
    if os.name == "nt" and seven and Path(seven).name.lower() not in {"7z.exe", "7zz.exe", "7za.exe"}:
        raise ValueError(common.msg("no7z", lang))
    if os.name == "nt" and options.get("Dolphin") and Path(options["Dolphin"]).name.lower() != "dolphintool.exe":
        raise ValueError(common.msg("nodolphin", lang))
    if options.get("Dolphin"):
        options["Dolphin"] = common._tool(options["Dolphin"], "nodolphin", lang)
    return common._run(root, out, paths, _check, options, seven, keep, lang, stop, say, multi=True)
