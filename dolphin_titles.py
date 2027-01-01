"""Generate reviewable, one-option Dolphin GameINIs from raw local advice cards."""
from __future__ import annotations

from collections import Counter
from pathlib import Path
import re
import shutil
import tempfile

import dolphin_profile


_GOALS = {"balanced": ("Balanced", "Équilibré"), "battery": ("Battery", "Autonomie"),
          "quality": ("Quality", "Qualité")}
_DISC = ("ISO", "GCM", "WIA", "RVZ", "WBFS")
_GUIDE = (
    "Only [Video_Settings] InternalResolution is proposed. 1× is native. Compare 2× in the same scene after shader compilation.",
    "Seul le réglage [Video_Settings] InternalResolution est proposé. Compare 1× (natif) et 2× sur la même scène après compilation.",
)
_SAFETY = (
    "These files apply to every revision with the same ID. No settings have been installed. "
    "Close Dolphin and back up your user data before testing. Check the ID, region and existing "
    "resolution overrides. Keep the emulator’s corrections. Never replace an existing INI. "
    "Try one title in Dolphin’s game settings. To undo, restore the previous value or remove only a newly added profile.",
    "Ces fichiers visent toutes les révisions d’un même ID. Aucun réglage installé. "
    "Ferme Dolphin et sauvegarde tes données avant l’essai. Vérifie l’ID, la région et les éventuels "
    "réglages de résolution existants. Garde les correctifs de l’émulateur. Ne remplace jamais un INI existant. "
    "Teste un titre dans les réglages du jeu de Dolphin. Pour annuler, rétablis la valeur précédente ou retire uniquement un profil que tu viens d’ajouter.",
)


def _identity(card):
    """Only direct disc reads or recorded manual confirmation can grant eligibility."""
    if (card.get("kind") != "" or card.get("source_game_key")
            or card.get("status") not in ("À tester", "Validé à la main")
            or card.get("format") not in _DISC
            or card.get("emu") != "Dolphin"):
        return None
    if card.get("identity") == "Saisie manuelle":
        return ("confirmed ID", "ID confirmé")
    rev = card.get("revision")
    if card.get("identity") == "Métadonnées" and type(rev) is int and 0 <= rev <= 255:
        return ("disc", "disque")
    return None


def _prepare(cards, goal, lang):
    fr = lang == "fr"
    if not isinstance(goal, str) or goal not in _GOALS or lang not in ("fr", "en"):
        raise ValueError("Objectif ou langue inconnu." if fr else "Unknown goal or language.")
    rows = [c for c in cards if isinstance(c, dict) and c.get("origin") == "PC"
            and c.get("system") in ("gc", "wii")]
    # Dolphin uses a common namespace for Wii, GameCube and all disc revisions.
    counts = Counter(c["gid"] for c in rows if isinstance(c.get("gid"), str)
                     and re.fullmatch(r"[A-Z0-9]{6}", c["gid"]))
    files = {}
    details = []
    for card in rows:
        code = card.get("gid")
        if not isinstance(code, str) or counts[code] != 1:
            continue
        evidence = _identity(card)
        if not evidence:
            continue
        tested = card["status"] == "Validé à la main"
        scale = 2 if goal == "quality" or (goal == "balanced" and tested) else 1
        name = code + ".ini"
        files[name] = f"[Video_Settings]\nInternalResolution = {scale}\n".encode("ascii")
        system = "Wii" if card["system"] == "wii" else "GameCube"
        state = ("testé" if fr else "tested") if tested else ("à tester" if fr else "untested")
        details.append(f"{name} · {system} · {evidence[fr]} · {state} · {scale}×")

    if not files:
        raise ValueError(
            "Aucun profil admissible. Lance un audit PC GameCube ou Wii. Vérifie les ID à six caractères "
            "dans Dolphin et confirme les ID inconnus dans « Noter un essai ». Écarte doublons et incidents."
            if fr else
            "No eligible profiles. Run a PC audit for GameCube or Wii. Check six-character IDs in Dolphin "
            "and confirm unknown IDs in your test notes. Resolve duplicates and incidents.")
    duplicate_count = sum(n > 1 for n in counts.values())
    skipped = len(rows) - len(files)
    stats = (f"{len(files)} profils · {skipped} fiches PC ignorées · {duplicate_count} ID en double"
             if fr else f"{len(files)} profiles · {skipped} PC cards skipped · {duplicate_count} duplicate IDs")
    title = "Dolphin · " + ("Profils par jeu" if fr else "Per-game profiles") + " · " + _GOALS[goal][fr]
    report = "\n".join([title, stats, "", *sorted(details), "", _GUIDE[fr], _SAFETY[fr]])
    return files, report


def plan(cards, goal="balanced", lang="en") -> str:
    """Preview unlocalized conseils.advise cards without opening paths from the catalogue."""
    return _prepare(cards, goal, lang)[1]


def export(cards, folder, goal="balanced", lang="en", *, expected_preview=None) -> Path:
    """Write a fresh local bundle. Refuse emulator folders and stale previews."""
    files, report = _prepare(cards, goal, lang)
    if expected_preview is not None and report != expected_preview:
        raise ValueError("La sélection a changé. Refaire l’aperçu." if lang == "fr" else
                         "Selection changed. Preview again.")
    root = None
    try:
        parent = dolphin_profile._path(folder, source=False)
        root = Path(tempfile.mkdtemp(prefix=f"dolphin-titles-{goal}-", dir=parent))
        settings = root / "GameSettings"
        settings.mkdir()
        for filename, data in files.items():
            target = settings / filename
            with target.open("xb") as stream:
                stream.write(data)
            if dolphin_profile._read(target) != data:
                raise ValueError
        with (root / "README.txt").open("x", encoding="utf-8") as stream:
            stream.write(report + "\n")
        return root
    except (OSError, ValueError, TypeError, RuntimeError):
        if root is not None:
            shutil.rmtree(root, ignore_errors=True)
        raise ValueError("Échec de l’export. Choisis un dossier local hors de la configuration de Dolphin."
                         if lang == "fr" else
                         "Export failed. Choose a local folder outside Dolphin settings.") from None
