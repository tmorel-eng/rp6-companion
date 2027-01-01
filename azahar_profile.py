"""One reversible preset for Azahar Android 2127.1.1 global config copies.

Only inspect a single exported config.ini. A generic filename cannot identify
the app or the installed fork. See SOURCES-AZAHAR.md for applicability.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile


TARGETS = {"balanced": 2, "battery": 1, "quality": 3}
_LIMIT = 2 * 1024**2
_FILENAME = "config.ini"
_APP = "Azahar Android 2127.1.1"
_FIELDS = ("resolution_factor", "graphics_api")


def _local(value, fr, output=False):
    """Reject symlinks, Windows reparse points, traversal and device directories."""
    invalid = ("Choisir une copie locale de config/config.ini et un dossier de résultats séparé, sans liens."
               if fr else "Choose a local copy of config/config.ini and a separate output folder without links.")
    path = Path(value).expanduser()
    if (not os.fspath(value).strip() or ".." in path.parts
            or (os.name == "nt" and path.drive.startswith("\\\\"))):
        raise ValueError(invalid)
    path = path.absolute()
    if not output and path.name.lower() != _FILENAME:
        raise ValueError(invalid)
    parts = [p.casefold() for p in (path if output else path.parent).parts]
    if (set(parts).intersection({"custom", "sdmc", "nand", "saves", "states"})
            or (output and "config" in parts)
            or any(a == "android" and b in ("data", "obb") for a, b in zip(parts, parts[1:]))):
        raise ValueError(invalid)
    for entry in (*reversed(path.parents), path):
        try:
            info = entry.lstat()
        except FileNotFoundError:
            if output:
                break
            raise ValueError(invalid) from None
        regular = entry == path and not output
        check = stat.S_ISREG if regular else stat.S_ISDIR
        if (not check(info.st_mode) or (regular and info.st_nlink != 1)
                or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError(invalid)
    return path


def _span(data, fr):
    """Require agreement between the Kotlin key reader and the section-aware JNI reader."""
    invalid = ("Copie Azahar ambiguë. Vérifier [Renderer], graphics_api et resolution_factor dans config.ini."
               if fr else "Ambiguous Azahar export. Check [Renderer], graphics_api and resolution_factor in config.ini.")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError(invalid) from None
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\x85\u2028\u2029\ufeff]|\r(?!\n)", text):
        raise ValueError(invalid)
    cursor = len(data) - len(text.encode("utf8"))
    seen = False
    section = None
    fields = {}
    for raw in text.splitlines(keepends=True):
        offset = cursor
        cursor += len(raw.encode("utf8"))
        line = raw.rstrip("\r\n")
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", ";")):
            continue
        if stripped.startswith("["):
            header = re.fullmatch(r"\[([^\[\]]+)\]", line)
            if not header:
                raise ValueError(invalid)
            section = header[1]
            if section.strip().casefold() == "renderer":
                # Kotlin sees a leading BOM as part of the first header.
                if seen or section != "Renderer" or (offset == 3 and data.startswith(b"\xef\xbb\xbf")):
                    raise ValueError(invalid)
                seen = True
            continue
        name, sep, value = line.partition("=")
        key = name.strip().casefold()
        if not sep or not key or ":" in key or section is None:
            raise ValueError(invalid)
        if key not in _FIELDS:
            if any(key.startswith(k + "/") or key.startswith(k + "\\") for k in _FIELDS):
                raise ValueError(invalid)
            continue
        if key in fields or section != "Renderer" or name.rstrip(" \t") != key:
            raise ValueError(invalid)
        # Android writes blank fields when a setting inherits the default.
        number = re.fullmatch(r"[ \t]*([0-9]|1[0-8])?[ \t]*", value)
        if not number:
            raise ValueError(invalid)
        token = number[1] or ""
        pos = len(value) if not token else number.start(1)
        fields[key] = (offset + len(name.encode("utf8")) + 1 + pos, token)
    if set(fields) != set(_FIELDS):
        raise ValueError(invalid)
    if fields["graphics_api"][1] not in ("", "1", "2"):
        raise ValueError("Rendu logiciel ou inconnu. Conserver la résolution actuelle." if fr else
                         "Software or unknown renderer. Keep the existing resolution.")
    start, value = fields["resolution_factor"]
    return start, start + len(value)


def _prepare(path, goal, lang):
    fr = lang == "fr"
    if lang not in ("en", "fr") or not isinstance(goal, str) or goal not in TARGETS:
        raise ValueError("Objectif ou langue inconnu." if fr else "Unknown goal or language.")
    source = _local(path, fr)
    with source.open("rb") as stream:
        data = stream.read(_LIMIT + 1)
    if len(data) > _LIMIT:
        raise ValueError("Fichier trop grand (2 Mio maximum)." if fr else "File too large (maximum 2 MiB).")
    left, right = _span(data, fr)
    old = data[left:right]
    new = str(TARGETS[goal]).encode("ascii")
    proposed = data[:left] + new + data[right:]
    a, b = _span(proposed, fr)
    if len(proposed) > _LIMIT or proposed[a:b] != new or proposed[:a] + old + proposed[b:] != data:
        raise ValueError("Échec du contrôle de réversibilité." if fr else "Reversibility check failed.")
    label = {"balanced": "Équilibre", "quality": "Qualité", "battery": "Autonomie"}[goal] if fr else goal.title()
    before = ("Par défaut" if fr else "Default") if not old else "Auto" if old == b"0" else old.decode() + "×"
    lines = [
        f"{_APP} · {label} · RP6 8 " + ("Go" if fr else "GB"),
        f"[Renderer] resolution_factor · {before} → {TARGETS[goal]}× 3DS",
        ("Vérifier l’origine du fichier. Azahar RF et Citra ne sont pas validés." if fr else
         "Confirm the file came from this release. Azahar RF and Citra are unverified."),
        ("Seule la résolution globale peut changer dans la copie. Les profils par jeu restent prioritaires."
         if fr else "Only global resolution can change in the copy. Per-game overrides take priority."),
    ]
    if old == new:
        lines.append("Valeur déjà appliquée. Copies identiques." if fr else "Already set. Copies are identical.")
    elif old == b"0":
        lines.append("Le mode automatique devient fixe. Comparer la charge en jeu." if fr else
                     "The fixed scale replaces Auto. Compare rendering load in play.")
    elif int(old or b"1") < int(new):
        lines.append("Le rendu peut consommer plus d’énergie." if fr else "Rendering may use more power.")
    lines.extend([
        ("Conserver les fichiers en privé. La console reste inchangée." if fr else
         "Keep both files private. No changes were made to the console."),
        "SHA-256 · " + hashlib.sha256(data).hexdigest(),
    ])
    return source, data, proposed, "\n".join(lines)


def preview(path, goal="balanced", lang="en"):
    return _prepare(path, goal, lang)[3]


def _instructions(summary, fr):
    if fr:
        steps = [
            "1. Fermer Azahar et vérifier que config/config.ini correspond toujours à original/config.ini.",
            "2. Utiliser uniquement proposed/config.ini à la place du fichier global. Ne rien copier dans config/custom.",
            "3. Relancer Azahar. Sans profil spécifique, vérifier la résolution, la fluidité et le tactile de l’écran inférieur.",
            "4. Pour annuler, fermer Azahar et remettre original/config.ini. Les autres changements ultérieurs seront aussi annulés.",
        ]
    else:
        steps = [
            "1. Close Azahar and verify that config/config.ini still matches original/config.ini.",
            "2. Replace only the global file with proposed/config.ini. Keep config/custom untouched.",
            "3. Restart Azahar. Check resolution, frame pacing and lower-screen touch without a per-game override.",
            "4. To roll back, close Azahar and restore original/config.ini. Later settings changes will be lost too.",
        ]
    return "\n".join([summary, "", *steps, "", "https://github.com/azahar-emu/azahar/releases/tag/2127.1.1", ""])


def export(path, out, goal="balanced", lang="en", *, expected_preview=None):
    """Create a fresh bundle and verify each file. No settings are installed."""
    fr = lang == "fr"
    source, data, proposed, summary = _prepare(path, goal, lang)
    if expected_preview is not None and summary != expected_preview:
        raise ValueError("Le fichier ou le réglage a changé. Refaire l’aperçu." if fr else
                         "File or setting changed. Preview again.")
    parent = _local(out, fr, output=True)
    if parent.resolve() == source.parent.resolve():
        raise ValueError("Utiliser un dossier séparé du dossier source." if fr else
                         "Choose an output folder separate from the source folder.")
    parent.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=f"azahar-{goal}-", dir=parent))
    try:
        for directory, buf in (("original", data), ("proposed", proposed)):
            sub = folder / directory
            sub.mkdir()
            dest = sub / _FILENAME
            with dest.open("xb") as stream:
                stream.write(buf)
            if dest.read_bytes() != buf:
                raise OSError("Échec de la copie." if fr else "Copy verification failed.")
        with (folder / "README.txt").open("x", encoding="utf-8") as stream:
            stream.write(_instructions(summary, fr))
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return folder
