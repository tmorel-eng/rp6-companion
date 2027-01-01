"""Prepare a reversible PPSSPP rendering preset from one exported INI.

Never open neighboring game profiles, resolve paths from the INI, write to the
source, or apply the proposed settings. See SOURCES-PPSSPP.md.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile


TARGETS = {"balanced": 3, "battery": 2, "quality": 4}
_LIMIT = 2 * 1024**2
_FILENAME = "ppsspp.ini"
_GAME = re.compile(r"[A-Z]{4}[0-9]{5}_ppsspp\.ini")
# Structural checks for saved title profiles, never a template for creation.
_MARKERS = {
    "general": {"enablecheats"},
    "cpu": {"cpucore"},
    "graphics": {"softwarerenderer", "frameskip", "internalresolution"},
    "sound": {"enable"},
    "systemparam": {"pspmodel"},
    "controlmapping": {"cross", "circle", "start", "select"},
}
_HEADER = re.compile(r"\[([^\[\]]+)\][ \t]*(?:[#;].*)?")
_VALUE = re.compile(r"[ \t]*(10|[0-9])(?:[ \t]+[#;].*)?[ \t]*")
_SOURCE = "https://www.ppsspp.org/docs/settings/graphics/"


def _check_path(value, fr, *, output=False, game=False):
    """Check each existing component before opening or creating any files."""
    path = Path(value).expanduser()
    error = ("Choisir un chemin local sans lien, jonction ni remontée de dossier." if fr else
             "Choose a local path without links, junctions or parent traversal.")
    if not os.fspath(value).strip() or ".." in path.parts or (os.name == "nt" and path.drive.startswith("\\\\")):
        raise ValueError(error)
    path = path.absolute()
    if game and not _GAME.fullmatch(path.name):
        raise ValueError("Choisir un profil de jeu PPSSPP existant, par exemple ULUS01234_ppsspp.ini." if fr else
                         "Select an existing PPSSPP game profile such as ULUS01234_ppsspp.ini.")
    if not output and not game and path.name.lower() != _FILENAME:
        raise ValueError("Choisir uniquement une copie du fichier global ppsspp.ini." if fr else
                         "Select only an exported copy of the global ppsspp.ini.")
    if output:
        parts = [s.lower() for s in path.parts]
        if any(a == "psp" and b in ("system", "savedata", "ppsspp_state")
               for a, b in zip(parts, parts[1:])):
            raise ValueError("Choisir un dossier de résultats séparé de PPSSPP." if fr else
                             "Choose an output folder separate from PPSSPP.")
    for item in (*reversed(path.parents), path):
        try:
            info = item.lstat()
        except FileNotFoundError:
            if output:
                break
            raise ValueError("Copie du profil PPSSPP introuvable." if fr else "Exported PPSSPP profile not found.") from None
        regular = not output and item == path
        if (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                or not (stat.S_ISREG if regular else stat.S_ISDIR)(info.st_mode)
                or (regular and info.st_nlink != 1)):
            raise ValueError(error)
    return path


def _locate(data, fr, game_id=None):
    """Locate just the decimal token. Leave all other bytes and line endings intact."""
    invalid = ("Fichier PPSSPP invalide. Vérifier le format UTF-8 et les sections." if fr else
               "Invalid PPSSPP file. Check UTF-8 encoding and section headers.")
    ambiguous = ("Il faut une seule section [Graphics] et une seule valeur InternalResolution de 0 à 10." if fr else
                 "Expected one [Graphics] section and one InternalResolution value from 0 to 10.")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError(invalid) from None
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\x85\u2028\u2029\ufeff]|\r(?!\n)", text):
        raise ValueError(invalid)
    incomplete = ("Profil PPSSPP incomplet ou identifiant différent. Exporter le profil complet depuis PPSSPP."
                  if fr else "Incomplete PPSSPP profile or different ID. Export the entire profile from PPSSPP.")
    section = None
    fields = {}
    span = None
    cursor = len(data) - len(text.encode("utf8"))  # UTF-8 BOM, if any
    for line in text.splitlines(keepends=True):
        offset = cursor
        cursor += len(line.encode("utf8"))
        stripped = line.strip(" \t\r\n")
        if game_id and stripped.startswith("# Game config for "):
            if not stripped.startswith(f"# Game config for {game_id} - "):
                raise ValueError(incomplete)
        if not stripped or stripped.startswith(("#", ";")):
            continue
        if stripped.startswith("["):
            header = _HEADER.fullmatch(stripped)
            if not header or not line.startswith("["):
                raise ValueError(invalid)
            group = header[1]
            section = group.strip().lower()
            if (section == "graphics" or game_id) and (section in fields or group != group.strip()):
                raise ValueError(ambiguous if section == "graphics" else incomplete)
            fields[section] = set()
            continue
        if section != "graphics" and not game_id:
            continue
        if not section:
            raise ValueError(incomplete)
        keys = fields[section]
        key, equals, value = line.rstrip("\r\n").partition("=")
        name = key.strip(" \t").lower()
        if not equals or not name or name in keys:
            raise ValueError(ambiguous if section == "graphics" else incomplete)
        if game_id and name in _MARKERS.get(section, ()) and not value.split("#", 1)[0].strip():
            raise ValueError(incomplete)
        keys.add(name)
        if section != "graphics":
            continue
        if name in ("softwarerendering", "softwarerenderer"):
            if not re.fullmatch(r"[ \t]*(?:false|0)(?:[ \t]+[#;].*)?[ \t]*", value, re.I | re.ASCII):
                raise ValueError("Rendu logiciel actif ou inconnu. Conserver la résolution actuelle." if fr else
                                 "Software rendering enabled or unclear. Keep the existing resolution.")
        if name == "internalresolution":
            match = _VALUE.fullmatch(value)
            if not match:
                raise ValueError(ambiguous)
            start = offset + len(key.encode("utf8")) + 1 + match.start(1)
            span = (start, start + len(match[1]))
    if span is None:
        raise ValueError(ambiguous)
    if game_id and any(not names.issubset(fields.get(s, ())) for s, names in _MARKERS.items()):
        raise ValueError(incomplete)
    return span


def _prepare(path, goal, lang, *, game=False):
    fr = lang == "fr"
    if lang not in ("en", "fr") or not isinstance(goal, str) or goal not in TARGETS:
        raise ValueError("Objectif ou langue inconnu." if fr else "Unknown goal or language.")
    source = _check_path(path, fr, game=game)
    game_id = source.name[:9] if game else None
    with source.open("rb") as handle:
        data = handle.read(_LIMIT + 1)
    if len(data) > _LIMIT:
        raise ValueError("Fichier trop grand (2 Mio maximum)." if fr else "File too large (maximum 2 MiB).")
    start, end = _locate(data, fr, game_id)
    old = data[start:end]
    target = str(TARGETS[goal]).encode("ascii")
    proposed = data[:start] + target + data[end:]
    left, right = _locate(proposed, fr, game_id)
    if proposed[left:right] != target or proposed[:left] + old + proposed[right:] != data:
        raise ValueError("Échec du contrôle de réversibilité." if fr else "Reversibility check failed.")
    label = {"balanced": "Équilibre", "quality": "Qualité", "battery": "Autonomie"}[goal] if fr else goal.title()
    before = "Auto" if old == b"0" else old.decode("ascii") + "×"
    lines = [
        f"PPSSPP · {label} · RP6 8 " + ("Go" if fr else "GB"),
        f"[Graphics] InternalResolution · {before} → {TARGETS[goal]}× PSP",
    ]
    if old == target:
        lines.append("Valeur déjà en place. Copies identiques." if fr else "Already set. Copies are identical.")
    elif old == b"0":
        lines.append("La valeur fixe remplace le mode automatique. Comparer la charge en jeu." if fr else
                     "The fixed value replaces Auto. Compare rendering load in play.")
    elif int(old) < int(target):
        lines.append("La résolution augmente. La consommation peut aussi augmenter." if fr else
                     "This raises the resolution and may increase power use.")
    if game:
        lines.append((f"Profil du jeu · {source.name}. Le réglage global reste inchangé." if fr else
                      f"Game profile · {source.name}. The global setting stays unchanged."))
    else:
        lines.append("Essai global de résolution. Les profils par jeu peuvent conserver leur propre valeur."
                     if fr else "Global rendering trial. Per-game profiles may keep their own value.")
    lines.extend([
        ("Seule cette valeur peut changer dans la copie proposée. Aucun réglage appliqué sur la console."
         if fr else "Only this value can change in the proposed copy. No settings applied to the console."),
        ("Conserver les copies en privé. Elles peuvent contenir des chemins et des données personnelles."
         if fr else "Keep both files private. They may contain paths and personal data."),
        "SHA-256 · " + hashlib.sha256(data).hexdigest(),
    ])
    return data, proposed, "\n".join(lines)


def preview(path, goal="balanced", lang="en"):
    """Read only the exported global file. Do not echo its contents or paths."""
    return _prepare(path, goal, lang)[2]


def preview_game(path, goal="balanced", lang="en"):
    """Preview a single, already saved game profile. Never synthesize a file."""
    return _prepare(path, goal, lang, game=True)[2]


def _instructions(summary, fr, name):
    if name != _FILENAME:
        steps = [
            f"1. Fermer PPSSPP. Comparer PSP/SYSTEM/{name} à original/{name}. Si le profil diffère, refaire l’export.",
            f"2. Pour l’essai, remplacer uniquement PSP/SYSTEM/{name} par proposed/{name}. Garder le fichier global intact.",
            "3. Ouvrir ce jeu et comparer la même scène. Vérifier netteté, vitesse, effets, son et commandes.",
            f"4. Pour annuler, fermer PPSSPP et remettre original/{name}. La restauration annule aussi les modifications ultérieures du profil.",
        ] if fr else [
            f"1. Close PPSSPP. Compare PSP/SYSTEM/{name} to original/{name}. Export again if the profile differs.",
            f"2. To test, replace only PSP/SYSTEM/{name} with proposed/{name}. Leave the global file untouched.",
            "3. Launch this game and compare the same scene. Check clarity, speed, effects, sound and controls.",
            f"4. To undo, close PPSSPP and restore original/{name}. This discards later changes to the game profile.",
        ]
    elif fr:
        steps = [
            "1. Fermer PPSSPP. Vérifier que le fichier actif PSP/SYSTEM/ppsspp.ini est toujours identique à original/ppsspp.ini. Sinon, repartir d’une copie récente.",
            "2. Pour appliquer ce réglage une fois, utiliser uniquement proposed/ppsspp.ini à la place du fichier global. Ne copier aucun dossier complet.",
            "3. Relancer PPSSPP. Vérifier la résolution puis comparer le même passage sans profil spécifique. Contrôler fluidité, menus, son et commandes.",
            "4. En cas de défaut, fermer PPSSPP et remettre original/ppsspp.ini à la place du fichier global. Une restauration complète annule aussi les autres changements effectués depuis la copie.",
        ]
    else:
        steps = [
            "1. Close PPSSPP. Verify that the active PSP/SYSTEM/ppsspp.ini still matches original/ppsspp.ini. If it differs, start from a fresh copy.",
            "2. To apply the setting once, use only proposed/ppsspp.ini in place of the global file. Do not copy entire folders.",
            "3. Reopen PPSSPP. Check rendering resolution and compare the same scene without a custom game profile. Check smoothness, menus, sound and controls.",
            "4. If there are problems, close PPSSPP and restore original/ppsspp.ini in place of the global file. Restoring the file also undoes any other settings changed since the copy.",
        ]
    return "\n".join([summary, "", *steps, "", _SOURCE, ""])


def export(path, out, goal="balanced", lang="en", *, expected_preview=None):
    """Create one private, unique global profile bundle."""
    return _export(path, out, goal, lang, expected_preview, game=False)


def export_game(path, folder, goal="balanced", lang="en", *, expected_preview=None):
    """Create one private, unique game profile bundle."""
    return _export(path, folder, goal, lang, expected_preview, game=True)


def _export(path, out, goal, lang, expected_preview, *, game):
    fr = lang == "fr"
    data, proposed, summary = _prepare(path, goal, lang, game=game)
    name = Path(path).name if game else _FILENAME
    if expected_preview is not None and summary != expected_preview:
        raise ValueError("Le fichier ou le réglage a changé. Refaire l’aperçu." if fr else
                         "File or setting changed. Preview again.")
    parent = _check_path(out, fr, output=True)
    parent.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=f"ppsspp-{goal}-", dir=parent))
    try:
        for directory, content in (("original", data), ("proposed", proposed)):
            sub = folder / directory
            sub.mkdir()
            dest = sub / name
            with dest.open("xb") as handle:
                handle.write(content)
            if dest.read_bytes() != content:
                raise OSError("Copie non vérifiée." if fr else "Copy verification failed.")
        with (folder / "README.txt").open("x", encoding="utf-8") as handle:
            handle.write(_instructions(summary, fr, name))
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return folder
