"""Prepare a separate Dolphin global graphics profile from an exported GFX.ini."""
from __future__ import annotations

import codecs
import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile


_LIMIT = 512 * 1024
_GOALS = {"balanced": ("Balanced", "Équilibré"), "battery": ("Battery", "Autonomie"),
          "quality": ("Quality", "Qualité")}
_KEYS = ("InternalResolution", "MSAA", "SSAA")
_SETTINGS = {name.lower(): name for name in _KEYS}


def _path(value, *, source):
    """Check all ancestors, including Windows junctions, before reading or creating."""
    if not os.fspath(value).strip():
        raise ValueError
    path = Path(value).expanduser().absolute()
    if ".." in path.parts or path.drive.startswith("\\\\"):
        raise ValueError
    if source and path.name.lower() != "gfx.ini":
        raise ValueError
    folders = path.parent if source else path
    names = [name.casefold() for name in folders.parts]
    if ("gamesettings" in names or (not source and "config" in names)
            or any(a == "android" and b in {"data", "obb"} for a, b in zip(names, names[1:]))):
        raise ValueError
    for folder in (*reversed(folders.parents), folders):
        if not source:
            folder.mkdir(exist_ok=True)
        _stat(folder, directory=True)
    return path


def _stat(path, directory=False):
    info = path.lstat()
    if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError
    if directory:
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError
    elif not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= _LIMIT:
        raise ValueError
    return info


def _read(path):
    before = _stat(path)
    with path.open("rb") as stream:
        if not os.path.samestat(before, os.fstat(stream.fileno())):
            raise ValueError
        data = stream.read(_LIMIT + 1)
    after = _stat(path)
    if (len(data) != before.st_size or len(data) != after.st_size
            or before.st_mtime_ns != after.st_mtime_ns or not os.path.samestat(before, after)):
        raise ValueError
    return data


def _target(key, old, goal):
    if key == "InternalResolution" and re.fullmatch(r"[0-9]|1[0-2]", old):
        if goal == "balanced":
            return "2" if int(old) >= 2 else "1"
        return "2" if goal == "quality" else "1"
    if key == "MSAA" and old in {"1", "2", "4", "8"}:
        return "1"
    if key == "SSAA":
        if old in {"1", "0"}:
            return "0"
        if old.lower() == "false":
            return old
        if old.lower() == "true":
            return "false" if old.islower() else "FALSE" if old.isupper() else "False"
    raise ValueError


def _prepare(raw, goal):
    """Preserve UTF-8 bytes outside recognized value spans, including BOM and CRLF."""
    bom = codecs.BOM_UTF8 if raw.startswith(codecs.BOM_UTF8) else b""
    text = raw[len(bom):].decode("utf-8")
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\x85\u2028\u2029]|\r(?!\n)|\ufeff", text):
        raise ValueError
    lines = text.split("\n")
    sections, keys, values = set(), set(), {}
    section = None
    for index, line in enumerate(lines):
        body = line.removesuffix("\r")
        if not body.strip() or body.lstrip().startswith(("#", ";")):
            continue
        if body.lstrip().startswith("["):
            header = re.fullmatch(r"\[([^\[\]]+)\][ \t]*", body)
            if not header or header[1] != header[1].strip():
                raise ValueError
            section = header[1].casefold()
            if section in sections or section == "video_settings":
                raise ValueError
            sections.add(section)
            continue
        name, sep, field = body.partition("=")
        key = name.strip(" \t").casefold()
        if not section or not sep or not key or (section, key) in keys:
            raise ValueError
        keys.add((section, key))
        if section != "settings" or key not in _SETTINGS:
            continue
        match = re.fullmatch(r'[ \t]*("?)([0-9]+|[a-zA-Z]+)\1[ \t]*', field)
        if not match:
            raise ValueError
        canonical = _SETTINGS[key]
        old = match[2]
        new = _target(canonical, old, goal)
        values[canonical] = old, new
        first = len(name) + 1 + match.start(2)
        lines[index] = line[:first] + new + line[first + len(old):]
    if not values:
        raise ValueError
    return bom + "\n".join(lines).encode("utf-8"), values


def _plan(path, goal, lang):
    fr = lang == "fr"
    if not isinstance(goal, str) or goal not in _GOALS or lang not in ("fr", "en"):
        raise ValueError("Objectif ou langue inconnu." if fr else "Unknown goal or language.")
    try:
        path = _path(path, source=True)
        original = _read(path)
        proposed, values = _prepare(original, goal)
        if _prepare(proposed, goal)[0] != proposed or len(proposed) > _LIMIT:
            raise ValueError
    except (OSError, ValueError, TypeError, RuntimeError):
        raise ValueError(
            "Choisis une copie exportée de GFX.ini en UTF-8, sans lien ni doublon, avec au moins "
            "une option reconnue dans [Settings] (InternalResolution, MSAA ou SSAA)." if fr else
            "Choose an exported UTF-8 GFX.ini copy without links or duplicates and with at least "
            "one supported [Settings] option (InternalResolution, MSAA or SSAA).") from None
    title = "Dolphin · Réglages globaux" if fr else "Dolphin · Global graphics settings"
    lines = [title + " · " + _GOALS[goal][int(fr)], "", "GFX.ini · [Settings]"]
    for key in _KEYS:
        if key in values:
            old, new = values[key]
            lines.append(f"{key}  ·  {old} → {new}")
        else:
            lines.append(key + ("  ·  absent, non ajouté" if fr else "  ·  absent, left out"))
    if original == proposed:
        lines.append("Aucune modification nécessaire." if fr else "No changes needed.")
    lines.append("")
    if fr:
        lines.extend([
            "InternalResolution 1 = résolution native, 2 = 2×. MSAA 1 désactive l’anticrénelage.",
            "La résolution 2× peut ralentir certains jeux. Compare la même scène et vérifie le son et les effets.",
            "Les profils de jeu peuvent primer sur ces réglages. Aucun profil de jeu ni fichier installé ne change.",
            "",
            "Après export, ferme Dolphin et garde une sauvegarde à jour. Utilise uniquement l’accès autorisé "
            "à sa configuration pour appliquer proposed/Config/GFX.ini à la même version.",
            "Pour annuler, utilise original/Config/GFX.ini si aucun autre réglage n’a changé depuis.",
            "Ces copies peuvent contenir des chemins privés. Ne partage pas le dossier.",
        ])
    else:
        lines.extend([
            "InternalResolution 1 = native, 2 = 2×. MSAA 1 disables anti-aliasing.",
            "2× can slow some games. Compare the same scene and check audio and visual effects.",
            "Game profiles can override these defaults. No game profiles or installed files are changed.",
            "",
            "After export, close Dolphin and keep a current backup. Use only authorized configuration access "
            "to apply proposed/Config/GFX.ini to the same build.",
            "To undo, use original/Config/GFX.ini if no other settings have changed since export.",
            "Copies may contain private paths. Keep the folder private.",
        ])
    lines.append("SHA-256 · " + hashlib.sha256(original).hexdigest())
    return path, original, proposed, "\n".join(lines)


def preview(path, goal="balanced", lang="en"):
    """Read only the chosen export. Show selected options without disclosing other values."""
    return _plan(path, goal, lang)[3]


def export(path, out, goal="balanced", lang="en", *, expected_preview=None):
    """Return a fresh local folder containing verified copies and recovery instructions."""
    source, original, proposed, report = _plan(path, goal, lang)
    if expected_preview is not None and report != expected_preview:
        raise ValueError("Le fichier ou le réglage a changé. Refaire l’aperçu." if lang == "fr" else
                         "File or setting changed. Preview again.")
    root = None
    try:
        parent = _path(out, source=False)
        root = Path(tempfile.mkdtemp(prefix=f"dolphin-{goal}-", dir=parent))
        for name, data in (("original/Config/GFX.ini", original), ("proposed/Config/GFX.ini", proposed),
                           ("README.txt", (report + "\n").encode("utf-8"))):
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as file:
                file.write(data)
            if _read(target) != data:
                raise ValueError
        if _read(source) != original:
            raise ValueError
        return root
    except (OSError, ValueError, TypeError, RuntimeError):
        if root is not None:
            shutil.rmtree(root, ignore_errors=True)
        raise ValueError("Échec de l’export Dolphin. Vérifie la copie source et choisis un dossier "
                         "local distinct de la configuration de Dolphin." if lang == "fr" else
                         "Dolphin export failed. Check the source copy and choose a local folder "
                         "outside the Dolphin configuration.") from None
