"""One-at-a-time, local verification of GameCube/Wii discs from an audit selection."""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import stat
import tempfile
import time
import uuid

import dolphin_archive as arc
import dolphin_report
import dolphin_verify
import retroid_audit as audit

# No file-age heuristic can certify a complete torrent. Also recheck the bytes.
DEFER = {"en cours", "incomplete", "downloading", "torrent-migration-test",
         "$recycle.bin", "system volume information", ".unwanted"}
MIN_AGE = 60
RESERVE = 512 * 1024**2
MESSAGES = {
    "limit": ("Taille hors limite ou liste trop longue.", "Size or listing limit exceeded."),
    "timeout": ("Délai de 7-Zip dépassé.", "7-Zip timed out."),
    "layout": ("Liste 7-Zip ambiguë.", "Ambiguous 7-Zip listing."),
    "unsafe": ("Chemin ou lien refusé.", "Unsafe path or link."),
    "encrypted": ("Archive protégée ou indéterminée.", "Protected or ambiguous archive."),
    "multiple": ("Une seule image par archive est acceptée.", "Only single-image archives are supported."),
    "other": ("Format hors périmètre Dolphin.", "Not a supported Dolphin format."),
    "no_crc": ("CRC absent de la liste.", "Missing member CRC."),
    "crc": ("Taille ou CRC incohérent après extraction.", "Extracted size or CRC mismatch."),
    "busy": ("Téléchargement possible ou dossier exclu.", "Possible download or excluded folder."),
    "changed": ("Fichier modifié pendant le contrôle. Relancer après stabilisation.",
                "File changed during the check. Retry after it settles."),
    "space": ("Espace insuffisant pour l’image et 512 Mio de réserve.",
              "Not enough space for the image and a 512 MiB reserve."),
    "no7z": ("7-Zip absent. Choisir 7z.exe.", "7-Zip missing. Select 7z.exe."),
    "nodolphin": ("Choisir DolphinTool.exe dans le dossier de Dolphin.",
                  "Select DolphinTool.exe in your Dolphin folder."),
    "ok": ("Aucune anomalie signalée par Dolphin.", "No problems reported by Dolphin."),
    "review": ("Vérifier le diagnostic Dolphin.", "Review the Dolphin report."),
    "error": ("Échec ou anomalie grave signalée par Dolphin.", "Dolphin failed or reported a serious issue."),
    "nkit": ("NKit détecté. Garder l’original, conversion automatique bloquée.",
             "NKit detected. Keep the original. Automatic conversion blocked."),
    "split": ("Image WBFS en plusieurs parties. Contrôle séparé requis.",
              "Split WBFS image. Review all parts separately."),
    "archive": ("Avertissement 7-Zip ou données supplémentaires.", "7-Zip warning or extra data."),
    "failed": ("Contrôle incomplet.", "Check incomplete."),
    "stopped": ("Arrêt demandé.", "Stopped by user."),
    "empty": ("Aucune archive ou image Dolphin dans le filtre.", "No archive or Dolphin image in this filter."),
}


def msg(key, lang):
    return MESSAGES.get(key, (key, key))[lang == "en"]


def candidates(entries):
    return [e.path for e in entries if Path(e.path).suffix.lower() in arc.ARCHIVES | arc.DISCS]


def find_tools(dolphin="", seven=""):
    """Use explicit choices, normal installation directories, or the user's PATH."""
    if dolphin:
        p = Path(dolphin).expanduser()
        if p.name.lower() == "dolphin.exe":
            p = p.with_name("DolphinTool.exe")
        dolphin = str(p)
    else:
        dolphin = audit.find_tool("dolphin") or ""
    if seven:
        p = Path(seven).expanduser()
        if p.name.lower() in {"7zfm.exe", "7zg.exe"}:
            p = p.with_name("7z.exe")
        seven = str(p)
    else:
        for var in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)"):
            if os.environ.get(var):
                p = Path(os.environ[var]) / "7-Zip" / "7z.exe"
                if p.is_file():
                    seven = str(p)
                    break
        seven = seven or shutil.which("7zz") or shutil.which("7z") or ""
    return dolphin, seven


def _tool(path, key, lang):
    p = Path(path).expanduser()
    if not p.is_file() or (os.name == "nt" and p.suffix.lower() != ".exe"):
        raise ValueError(msg(key, lang))
    return p.resolve()


def _check_path(root, relative, extensions=arc.DISCS):
    p = Path(relative)
    win = PureWindowsPath(relative)
    if p.is_absolute() or p.drive or ".." in p.parts or ".." in win.parts or win.anchor or ":" in str(relative):
        raise arc.Hold("unsafe")
    src = root / p
    if any(s.casefold() in DEFER or audit.temporary_name(s) or
           s.casefold().endswith((".tmp",".partial",".download")) for s in src.parts):
        raise arc.Skip("busy")
    if any(audit.linked(q) for q in (src, *src.parents)) or not audit.inside(src.resolve(), root):
        raise arc.Hold("unsafe")
    s = src.stat()
    if not stat.S_ISREG(s.st_mode):
        raise arc.Hold("unsafe")
    if not s.st_size or s.st_mtime > time.time() - MIN_AGE:
        raise arc.Skip("busy")
    if p.suffix.lower() not in arc.ARCHIVES | extensions:
        raise arc.Skip("other")
    return src, s


def _unchanged(path, before):
    now = path.stat()
    if (audit.linked(path) or not os.path.samestat(before, now) or
            now.st_size != before.st_size or now.st_mtime_ns != before.st_mtime_ns):
        raise arc.Hold("changed")


def _reject_split(path):
    # Dolphin opens .wbf1 … .wbf9 implicitly. Their bytes would not be covered
    # by the SHA-256 of the .wbfs alone, and a sidecar might even be a link.
    with path.open("rb") as stream:
        if stream.read(4) != b"WBFS" and path.suffix.casefold() != ".wbfs":
            return
    if any(os.path.lexists(str(path)[:-1] + str(i)) for i in range(1, 10)):
        raise arc.Hold("split")


def _retain(image, target, digest, src, before, stop):
    # Both files are under the same run directory. Windows rename refuses
    # collisions. On POSIX a hard link gives the same no-clobber guarantee.
    expected = image.lstat()
    if not stat.S_ISREG(expected.st_mode) or audit.linked(image):
        raise arc.Hold("unsafe")
    if os.name == "nt":
        image.rename(target)
    else:
        os.link(image, target)
    try:
        _unchanged(target, expected)
        if audit.sha([target], stop) != digest:
            raise arc.Hold("changed")
        _unchanged(target, expected)
        _unchanged(src, before)
        if stop():
            raise InterruptedError()
    except BaseException:
        if target.exists() and os.path.samestat(expected, target.lstat()):
            target.unlink()
        raise


def _name(member, nkit):
    # A stable, short leaf only. Never reuse paths supplied by the archive.
    p = PureWindowsPath(member)
    stem = re.sub(r"[^\w .()+-]", "_", p.stem, flags=re.UNICODE)[:65].strip(" .")
    if nkit and p.suffix.lower() != ".nkit" and not stem.lower().endswith(".nkit"):
        stem += ".nkit"
    return (stem or "disc") + p.suffix.lower()


def _require_nintendo(image):
    if image.suffix.lower() in {".iso", ".gcm", ".nkit"}:
        system = audit.iso_hint(image)
        if system not in {"gc", "wii"}:
            raise arc.Skip("other", system=system)


def _other_hint(exc, lang):
    # A routing clue, never a successful check of a different platform.
    system = audit.EXT_HINT.get(Path(exc.member).suffix.lower(), exc.system)
    emulator = {"switch":"Eden", "3ds":"Azahar", "wiiu":"Cemu",
                "psp":"PPSSPP", "ps2":"PCSX2", "ps1":"DuckStation"}.get(system)
    if not emulator:
        return msg("other", lang)
    family = audit.NAMES[system]
    if lang == "en":
        return f"Possible {family} title. Check separately in {emulator}."
    return f"Indice {family}. Contrôle séparé à prévoir avec {emulator}."


def _check(row, root, folder, index, tool, seven, keep, lang, stop, *, listing=None):
    src, before = _check_path(root, row["source"])
    archived = src.suffix.lower() in arc.ARCHIVES
    with tempfile.TemporaryDirectory(prefix=".rp6-work-", dir=folder) as tmp:
        warning = False
        image = src
        size = before.st_size
        if archived:
            if seven is None:
                raise arc.Hold("no7z")
            member, size, crc, warning = listing or arc.inspect(seven, src, tmp, stop)
            if size > arc.MAX_DISC:
                raise arc.Hold("limit")
            row.update(member=member, size=size, archive_warning=warning)
            if shutil.disk_usage(tmp).free < size + RESERVE:
                raise arc.Hold("space")
            suffix = Path(member).suffix.lower()
            tag = ".nkit" if audit.nkit_name(member) and suffix != ".nkit" else ""
            image = Path(tmp) / ("disc" + tag + suffix)
        elif size > arc.MAX_DISC:
            raise arc.Hold("limit")
        row["size"] = size
        if not archived:
            _require_nintendo(src)
        row["source_sha256"] = audit.sha([src], stop)
        if archived:
            _unchanged(src, before)
            row["image_sha256"] = arc.extract(seven, src, image, size, crc, stop)
            _require_nintendo(image)
        else:
            row["image_sha256"] = row["source_sha256"]
        _verify_disc(row, src, before, image, folder, index, tool, keep, lang, stop)


def _verify_disc(row, src, before, image, folder, index, tool, keep, lang, stop):
    """Both batch views use the same verified bytes and retention policy."""
    archived = src.suffix.lower() in arc.ARCHIVES
    member, warning = row["member"], row["archive_warning"]
    _reject_split(image)
    result = dolphin_verify.verify(tool, image, stop)
    _reject_split(image)
    row.update(result)
    row["nkit"] = result["nkit"] or audit.is_nkit(image)
    _unchanged(src, before)
    if row["source_sha256"] != audit.sha([src], stop):
        raise arc.Hold("changed")
    _unchanged(src, before)
    if stop():
        raise InterruptedError()
    if row["status"] == "ok" and (row["nkit"] or warning):
        row["status"] = "review"
    notes = [msg(row["status"], lang)]
    if row["nkit"]:
        notes.append(msg("nkit", lang))
    if warning:
        notes.append(msg("archive", lang))
    row["note"] = " ".join(notes)
    # Only retain a complete extraction with a recognized Dolphin verdict.
    if (keep and archived and row["status"] in {"ok", "review"} and result["sha1"]
            and (result["status"] == "ok" or result["severity"] in {"Medium", "Low"})):
        sub = "images" if row["status"] == "ok" else "review"
        target = folder / sub / (f"{index:04d} - " + _name(member, row["nkit"]))
        audit.safe_output(folder, target)
        target.parent.mkdir(exist_ok=True)
        if target.exists() or target.is_symlink():
            raise FileExistsError(target)
        _retain(image, target, row["image_sha256"], src, before, stop)
        row["kept"] = str(target.relative_to(folder))
    elif archived and row["image_sha256"] != audit.sha([image], stop):
        raise arc.Hold("changed")


def run(root, out, paths, dolphin, seven="", *, keep=False, lang="fr",
        stop=lambda: False, say=lambda s: None):
    """Produce a private report per run. No transfer or conversion receipts."""
    return _run(root, out, paths, _check, dolphin, seven, keep, lang, stop, say)


def _run(root, out, paths, check, dolphin, seven, keep, lang, stop, say, *, multi=False):
    """Common worker for both dialogs. Flush each decision before the next image."""
    paths = list(paths)
    if not paths:
        raise ValueError(msg("empty", lang))
    if any(audit.linked(p) for p in (Path(root), *Path(root).parents)):
        raise ValueError(msg("unsafe", lang))
    if any(p.exists() and audit.linked(p) for p in (Path(out), *Path(out).parents)):
        raise ValueError(msg("unsafe", lang))
    root, out = audit.check_roots(root, out)
    tool = dolphin if multi else _tool(dolphin, "nodolphin", lang)
    seven = _tool(seven, "no7z", lang) if seven else None
    prefix = "Games" if multi else "Dolphin"
    folder = out / (prefix + time.strftime("-%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:8])
    audit.safe_output(out, folder)
    folder.mkdir(parents=True, exist_ok=False)
    rows = []
    seen = {}
    cancelled = False
    with (folder / "report.csv").open("x", encoding="utf-8-sig", newline="") as stream:
        for i, relative in enumerate(paths, 1):
            if stop():
                cancelled = True
                break
            row = dict(source=str(relative), member="", status="review", note="", nkit=False,
                       size=0, kept="", detail="", sha1="", crc32="", image_sha256="",
                       source_sha256="", severity="", archive_warning=False)
            if multi:
                row.update(emulator="", kind="", extraction="", structure="", launch="", launch_note="", reference="", reference_note="")
            if i == 1:
                writer = csv.DictWriter(stream, fieldnames=list(row), delimiter=";")
                writer.writeheader()
            say(f"[{i}/{len(paths)}] {relative}")
            completed = False
            try:
                check(row, root, folder, i, tool, seven, keep, lang, stop)
                completed = True
                if row["image_sha256"] and row.get("kind") != "RPX" and Path(row["source"]).name.lower() != "eboot.bin" and (row["sha1"] or row.get("structure") == "ok") and row["status"] in {"ok", "review"}:
                    first = seen.setdefault(row["image_sha256"], relative)
                    if first != relative:
                        label = "Same image SHA-256 as" if lang == "en" else "Même SHA-256 pour l’image que"
                        row["note"] += f" {label} « {first} »."
            except InterruptedError:
                row.update(status="review", note=msg("stopped", lang))
                cancelled = True
            except arc.Skip as exc:
                row.update(status="skip", member=exc.member or row["member"],
                           note=_other_hint(exc,lang) if str(exc)=="other" and not multi else msg(str(exc),lang))
            except arc.Hold as exc:
                row.update(status="review", note=msg(str(exc), lang))
            except (OSError, ValueError, RuntimeError) as exc:
                row.update(status="error", note=msg("failed", lang), detail=str(exc)[:800])
            if multi and not completed:
                row.update(launch="", launch_note="", structure="", reference="", reference_note="")
            rows.append(row)
            writer.writerow({k:audit.csvsafe(v) for k,v in row.items()})
            stream.flush()
            say(row["note"])
            if cancelled:
                break
    data = dict(version=audit.VERSION, source=str(root), requested=len(paths),
                cancelled=cancelled, rows=rows)
    (folder / "report.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
    page = folder / "report.html"
    page.write_text(dolphin_report.render(rows, lang, cancelled, multi=multi), "utf-8")
    return page, rows
