"""Offline, ID-specific Wii U and Switch trials. See SOURCES-SWITCH-WIIU.md.

Only restore the explicit accurateShaderMul value from a matching Android Cemu
profile in a private COPY. No installation, game access or Eden config writes.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile

import titres
import titres_en

_BASE = ("https://github.com/SSimco/Cemu/blob/"
         "7c2324eda01a3974ff89aa1e4ee7a594d278662a/bin/gameProfiles/default/")
# Exact lowercase source filenames only. No inference from adjacent IDs or regions.
_MUL = {
    "0005000010106100": "false", "0005000010145c00": "false", "0005000010145d00": "false",
    "0005000010180500": "false", "0005000010180600": "false", "0005000010180700": "false",
    "00050000101c9400": "true", "00050000101c9500": "true",
}
_CHECK = {
    "balanced": ("Replay the same scene twice after warm-up. Check pacing, audio and input.",
                 "Après la chauffe, rejouer deux fois la même scène. Vérifier la fluidité, le son et les commandes."),
    "quality": ("Compare fine details, shadows and text at the same camera angle.",
                "Comparer les détails, les ombres et le texte avec le même angle de caméra."),
    "battery": ("Compare battery drain unplugged at equal brightness and duration. Repeat before deciding.",
                "Comparer la décharge sans câble, à luminosité et durée identiques. Répéter avant de décider."),
}


def suggest(system, gid, goal="balanced", lang="en"):
    """Build a checklist. 'auto' means *eligible* for a local preview only."""
    fr = lang == "fr"
    if lang not in ("en", "fr") or not isinstance(goal, str) or goal not in _CHECK:
        raise ValueError("Objectif ou langue inconnu." if fr else "Unknown goal or language.")
    empty = dict(title="", steps=[], source="", sources=[], auto=False)
    if (system not in ("switch", "wiiu") or not isinstance(gid, str)
            or not re.fullmatch(r"[a-fA-F0-9]{16}", gid)):
        return empty
    rows = titres.lookup(system, gid.upper())
    if not rows:
        return empty
    title = titres.TITLES[system, gid.upper()]
    value = _MUL.get(gid.lower()) if system == "wiiu" else None
    sources = [r["source"] for r in rows]
    steps = []
    if value:
        sources.insert(0, _BASE + gid.lower() + ".ini")
        steps.append(("Référence Cemu Android" if fr else "Android Cemu reference")
                     + f" · [Graphics] accurateShaderMul = {value}. "
                     + ("Prévisualiser uniquement sur une copie du profil personnel existant."
                        if fr else "Preview only with a copy of the existing user profile."))
    elif system == "switch":
        steps.append("Dans Eden, noter la version et le pilote. Utiliser uniquement les options du jeu si disponibles."
                     if fr else "Record the Eden version and driver. Use only per-game options where available.")
    for row in rows:
        setting, target, reason = (row[k] if fr else titres_en.TEXT[row[k]]
                                   for k in ("setting", "value", "reason"))
        steps.append(f"{setting} · {target} — {reason}")
    steps.extend([_CHECK[goal][fr],
                  "Tester un seul changement à la fois. Rétablir la valeur précédente en cas de régression."
                  if fr else "Test one change at a time. Restore the previous value if anything regresses."])
    return dict(title=title, steps=steps, source=sources[0], sources=list(dict.fromkeys(sources)),
                auto=value is not None)


def _local(value, fr, *, output=False):
    """Reject symlinks, junctions, special files and remote Windows paths."""
    error = ("Choisir une copie locale et un dossier séparé, sans lien ni jonction." if fr else
             "Choose a local copy and separate output folder without links or junctions.")
    path = Path(value).expanduser()
    if not os.fspath(value).strip() or ".." in path.parts or path.drive.startswith("\\\\"):
        raise ValueError(error)
    path = path.absolute()
    parts = {p.lower() for p in path.parts}
    if "gameprofiles" in parts and (output or "default" in parts):
        raise ValueError(error)
    for entry in (*reversed(path.parents), path):
        try:
            info = entry.lstat()
        except FileNotFoundError:
            if output:
                break
            raise ValueError(error) from None
        file = entry == path and not output
        if (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                or not (stat.S_ISREG if file else stat.S_ISDIR)(info.st_mode)
                or (file and info.st_nlink != 1)):
            raise ValueError(error)
    return path


def _span(data, fr):
    """Recognize a strict subset of Cemu's syntax and retain byte offsets."""
    message = ("Profil UTF-8 requis avec une seule section [Graphics] et une valeur accurateShaderMul = true ou false."
               if fr else "Expected a UTF-8 profile with one [Graphics] section and one accurateShaderMul = true or false.")
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError(message) from None
    raw = data.removeprefix(b"\xef\xbb\xbf")
    if re.search(rb"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]|\r(?!\n)", raw) or b"\xef\xbb\xbf" in raw:
        raise ValueError(message)
    offset = len(data) - len(raw)
    section = None
    sections = set()
    keys = set()
    span = None
    for line in raw.splitlines(keepends=True):
        start = offset
        offset += len(line)
        line = line.rstrip(b"\r\n")
        content = line.lstrip(b" \t")
        if not content or content.startswith((b"#", b";")):
            continue
        if content.startswith(b"["):
            header = re.fullmatch(rb"\[([a-zA-Z0-9_]+)\][ \t]*(?:[#;].*)?", content)
            if not header or header[1].lower() in sections:
                raise ValueError(message)
            section = header[1].lower()
            sections.add(section)
            keys.clear()
            continue
        assignment = re.fullmatch(rb"[ \t]*([a-zA-Z0-9_]+)[ \t]*=(.*)", line)
        if not section or not assignment or assignment[1].lower() in keys:
            raise ValueError(message)
        key = assignment[1].lower()
        keys.add(key)
        if key == b"accurateshadermul":
            token = re.fullmatch(rb"[ \t]*(true|false)[ \t]*(?:[#;].*)?", assignment[2])
            if not token or section != b"graphics" or span is not None:
                raise ValueError(message)
            base = start + assignment.start(2)
            span = (base + token.start(1), base + token.end(1))
    if span is None:
        raise ValueError(message)
    return span


def _prepare(path, gid, goal, lang):
    fr = lang == "fr"
    plan = suggest("wiiu", gid, goal, lang)
    if not plan["auto"]:
        raise ValueError("Aucune référence Cemu pour cet identifiant." if fr else
                         "No supported Cemu reference for this ID.")
    name = gid.lower() + ".ini"
    source = _local(path, fr)
    if source.name != name:
        raise ValueError(("Fichier attendu" if fr else "Expected filename") + f" · {name}")
    before = source.lstat()
    with source.open("rb") as handle:
        data = handle.read(131073)
        after = os.fstat(handle.fileno())
    if (not os.path.samestat(before, after) or before.st_mtime_ns != after.st_mtime_ns
            or len(data) != after.st_size or len(data) > 131072):
        raise ValueError("Fichier modifié ou trop grand (128 Kio)." if fr else "File changed or too large (128 KiB).")
    left, right = _span(data, fr)
    old = data[left:right]
    new = _MUL[gid.lower()].encode("ascii")
    proposed = data[:left] + new + data[right:]
    a, b = _span(proposed, fr)
    if proposed[a:b] != new or proposed[:a] + old + proposed[b:] != data:
        raise ValueError("Échec du contrôle de réversibilité." if fr else "Reversibility check failed.")
    lines = [
        f"Cemu · {plan['title']} · {name}",
        f"[Graphics] accurateShaderMul · {old.decode()} → {new.decode()}",
        ("Les deux copies sont identiques." if fr else "Both copies are identical.") if new == old else
        ("Seule cette valeur change dans la copie." if fr else "Only this value changes in the copy."),
        ("Référence du port Android. Vérifier le rendu sur la console. Garder les copies privées."
         if fr else "Android port reference. Verify rendering on device. Keep both copies private."),
        _CHECK[goal][fr],
        "SHA-256 · " + hashlib.sha256(data).hexdigest(),
    ]
    return data, proposed, "\n".join(lines), plan


def preview(path, gid, goal="balanced", lang="en"):
    """Return a summary without disclosing paths or unrelated settings."""
    return _prepare(path, gid, goal, lang)[2]


def export(path, folder, gid, goal="balanced", lang="en", *, expected_preview=None):
    """Write a unique review bundle. Never install a profile or create one from scratch."""
    fr = lang == "fr"
    data, proposed, summary, plan = _prepare(path, gid, goal, lang)
    if expected_preview is not None and summary != expected_preview:
        raise ValueError("Le profil ou le choix a changé. Refaire l’aperçu." if fr else
                         "Profile or selection changed. Preview again.")
    parent = _local(folder, fr, output=True)
    parent.mkdir(parents=True, exist_ok=True)
    name = gid.lower() + ".ini"
    if fr:
        notes = [
            "Fermer Cemu. Vérifier que le profil personnel actif correspond toujours à original/" + name + ".",
            "En cas de différence, refaire l’export. Ne jamais modifier gameProfiles/default.",
            f"Pour essayer, remplacer uniquement gameProfiles/{name} par proposed/{name}.",
            f"Pour annuler, fermer Cemu et remettre original/{name}. Les changements ultérieurs seront perdus.",
        ]
    else:
        notes = [
            "Close Cemu. Verify that the active user profile still matches original/" + name + ".",
            "If different, export again. Never edit gameProfiles/default.",
            f"To try, replace only gameProfiles/{name} with proposed/{name}.",
            f"To undo, close Cemu and restore original/{name}. This discards later profile changes.",
        ]
    guide = "\n".join([summary, "", *notes, "", *plan["steps"][1:-2], plan["steps"][-1], "", *plan["sources"], ""])
    bundle = Path(tempfile.mkdtemp(prefix="cemu-" + gid.lower() + "-", dir=parent))
    try:
        for directory, content in (("original", data), ("proposed", proposed)):
            sub = bundle / directory
            sub.mkdir()
            dest = sub / name
            with dest.open("xb") as handle:
                handle.write(content)
            if dest.read_bytes() != content:
                raise OSError("Échec de la copie." if fr else "Copy verification failed.")
        with (bundle / "README.txt").open("x", encoding="utf-8") as handle:
            handle.write(guide)
    except BaseException:
        shutil.rmtree(bundle, ignore_errors=True)
        raise
    return bundle
