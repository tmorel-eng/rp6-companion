"""Recommandations Dolphin d'après les GameINI fournis en lecture seule.

lookup("RMCP01", 0, dossier) lit les profils de la distribution de Dolphin.
Indiquer le répertoire Sys/GameSettings, un APK ou un ZIP de confiance.
Le fichier n'est jamais exécuté ni extrait. Aucune connexion réseau.
Le résultat décrit ce profil et non les éventuelles surcharges de la console.
Le lien indique le fichier de référence chez Dolphin. Une copie locale peut
être différente. Les commentaires, correctifs, codes et chemins sont exclus.

Références du dépôt https://github.com/dolphin-emu/dolphin/tree/master/
  Source/Core/Core/ConfigLoaders/GameConfigLoader.cpp  (priorité et alias)
  Source/Core/Core/Config/{GraphicsSettings,MainSettings}.cpp  (clés)
  Source/Android/app/src/main/java/org/dolphinemu/dolphinemu/
    features/settings/ui/SettingsFragmentPresenter.kt  (cases inversées)
    utils/DirectoryInitialization.kt  (assets/Sys)
  Source/Android/app/src/main/res/values/arrays.xml  (cache de textures)
"""
from __future__ import annotations

from pathlib import Path
import os
import re
import stat
import struct
import zipfile
import zlib

_REFERENCE = "https://github.com/dolphin-emu/dolphin/blob/master/Data/Sys/GameSettings/"
_PREFIXES = ("assets/Sys/GameSettings/", "Sys/GameSettings/", "assets/GameSettings/",
             "Data/Sys/GameSettings/", "GameSettings/", "")
_MAX_INI = 512 * 1024
_MAX_ARCHIVE = 512 * 1024 * 1024


def filenames(game_id: str, revision: int | None = None) -> tuple[str, ...]:
    """Noms de moindre à plus forte priorité. La révision zéro est significative."""
    if not isinstance(game_id, str) or len(game_id) not in (3, 4, 6):
        return ()
    if not re.fullmatch(r"[a-zA-Z0-9]+", game_id):
        return ()
    if revision is not None and (type(revision) is not int or not 0 <= revision <= 65535):
        return ()
    ident = game_id.upper()
    # Un ID de disque à six caractères n'hérite jamais d'un fichier ID4.
    ids = [ident[0], ident[:3], ident] if len(ident) == 6 else [ident]
    if revision is not None:
        ids.append(f"{ident}r{revision}")
    return tuple(i + ".ini" for i in ids)


def _normal(path: Path, directory: bool = False) -> bool:
    info = path.lstat()
    if getattr(info, "st_file_attributes", 0) & 0x400:
        return False
    return (stat.S_ISDIR if directory else stat.S_ISREG)(info.st_mode)


def _read(stream) -> str:
    data = stream.read(_MAX_INI + 1)
    if len(data) > _MAX_INI or b"\0" in data:
        raise ValueError("Profil trop grand ou binaire")
    return data.decode("utf-8-sig")


def _files(path: Path, names: tuple[str, ...]) -> dict[str, str]:
    """Les clés recherchées proviennent uniquement d'un identifiant contrôlé."""
    if _normal(path, directory=True):
        result = {}
        for name in names:
            ini = path / name
            if os.name == 'nt' and re.fullmatch(r'(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])', ini.stem):
                continue
            try:
                regular = _normal(ini)
            except FileNotFoundError:
                continue
            if not regular:
                raise ValueError("Lien ou fichier spécial dans les profils")
            with ini.open("rb") as stream:
                result[name] = _read(stream)
        return result

    if path.suffix.lower() not in (".apk", ".zip") or not _normal(path):
        return {}
    if path.stat().st_size > _MAX_ARCHIVE:
        return {}
    with zipfile.ZipFile(path, "r") as archive:
        # Un seul répertoire pour toutes les couches, sans mélange entre versions.
        prefixes = _PREFIXES[:1] if path.suffix.lower() == ".apk" and any(
            x.filename.startswith(_PREFIXES[0]) for x in archive.infolist()
        ) else _PREFIXES
        for prefix in prefixes:
            targets = {prefix + name: name for name in names}
            result = {}
            for entry in archive.infolist():
                name = targets.get(entry.filename)
                if name is None:
                    continue
                if (name in result or entry.orig_filename != entry.filename
                        or entry.flag_bits & 1 or entry.file_size > _MAX_INI
                        or entry.compress_size > 2 * _MAX_INI
                        or entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                        or stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFREG)):
                    raise ValueError("Profil ambigu, spécial ou non pris en charge")
                with archive.open(entry) as stream:
                    result[name] = _read(stream)
            if result:
                return result
    return {}


# L'interface Android présente certaines options sous forme négative.
_BOOL = {"true": "Activé", "false": "Désactivé", "1": "Activé", "0": "Désactivé"}
_INVERSE = {"true": "Désactivé", "false": "Activé", "1": "Désactivé", "0": "Activé"}
_TEXTURE = {"0": "Sûr", "128": "Rapide", "512": "Moyen", "2048": "2048 échantillons"}
_ASPECT = {"0": "Automatique", "1": "16:9", "2": "4:3"}
_FILTER = {"0": "Par défaut", "1": "Au plus proche", "2": "Linéaire"}
_AA = {"0": "Désactivé", "1": "Désactivé", "2": "2×", "4": "4×", "8": "8×"}
_SECTIONS = {
    "Core": "Dolphin.Core", "Video_Hacks": "Graphics.Hacks",
    "Video_Settings": "Graphics.Settings", "Video_Enhancements": "Graphics.Enhancements",
    "Video": "Graphics.GameSpecific",
}
# Une clé n'est admise que dans sa propre section. Aucune valeur libre.
_OPTIONS = {
    "Dolphin.Core": {
        "CPUThread": ("Double cœur", _BOOL, "La synchronisation du jeu peut dépendre de cette option."),
        "MMU": ("Émulation de la MMU", _BOOL, "Conserver la gestion mémoire prévue pour ce jeu."),
        "DSPHLE": ("Émulation audio DSP HLE", _BOOL, "Vérifier le son en jeu et dans les cinématiques."),
        "SyncGPU": ("Synchronisation CPU et GPU", _BOOL, "Vérifier la stabilité des scènes chargées."),
        "AccurateCPUCache": ("Cache CPU précis", _BOOL, "Ce réglage concerne la fidélité de l’émulation du processeur."),
        "FPRF": ("Calcul de l’indicateur FPRF", _BOOL, "Conserver la précision des calculs prévue par le profil."),
        "AccurateNaNs": ("Calcul précis des NaN", _BOOL, "Ce réglage influence certains calculs du jeu."),
        "SyncOnSkipIdle": ("Synchronisation des boucles d’attente", _BOOL, "Respecter la synchronisation du titre."),
    },
    "Graphics.Hacks": {
        "EFBAccessEnable": ("Ignorer les accès du CPU à l’EFB", _INVERSE, "Case inversée sur Android. Vérifier les effets interactifs."),
        "EFBEmulateFormatChanges": ("Ignorer les changements de format EFB", _INVERSE, "Case inversée sur Android. Vérifier les effets de rendu."),
        "BBoxEnable": ("Désactiver la boîte englobante", _INVERSE, "Case inversée sur Android. Certains jeux utilisent cette détection."),
        "EFBToTextureEnable": ("Copier l’EFB uniquement vers une texture", _BOOL, "Cette option détermine si la copie passe par la RAM."),
        "XFBToTextureEnable": ("Copier le XFB uniquement vers une texture", _BOOL, "Vérifier les images et vidéos relues depuis la RAM."),
        "EFBAccessDeferInvalidation": ("Différer l’invalidation du cache EFB", _BOOL, "Vérifier les effets qui dépendent de la lecture du tampon vidéo."),
        "DeferEFBCopies": ("Différer les copies EFB vers la RAM", _BOOL, "Vérifier les effets et les transitions."),
        "ImmediateXFBEnable": ("Afficher immédiatement le XFB", _BOOL, "Cette option influe sur le moment où l’image est affichée."),
        "SkipDuplicateXFBs": ("Ignorer les images dupliquées", _BOOL, "Vérifier la régularité des mouvements."),
        "EFBScaledCopy": ("Mettre les copies EFB à l’échelle", _BOOL, "Vérifier les effets lors d’un changement de résolution."),
        "VertexRounding": ("Arrondir les coordonnées des sommets", _BOOL, "Vérifier les contours 2D à résolution supérieure à la résolution native."),
        "VISkip": ("Saut d’interruptions vidéo (VBI Skip)", _BOOL, "Éviter de forcer cette option globalement pour gagner en fluidité."),
        "ForceProgressive": ("Forcer le balayage progressif", _BOOL, "Vérifier les vidéos entrelacées et les transitions."),
    },
    "Graphics.Settings": {
        "SafeTextureCacheColorSamples": ("Précision du cache de textures", _TEXTURE, "Vérifier que les textures changent au bon moment."),
        "CPUCull": ("Éliminer les sommets invisibles sur le CPU", _BOOL, "Le moteur du jeu peut modifier la charge de rendu."),
        "SuggestedAspectRatio": ("Format d’image suggéré", _ASPECT, "Laisser le profil guider le mode automatique."),
        "AspectRatio": ("Format d’image", _ASPECT, "Contrôler les proportions de l’image et des menus."),
        "FastDepthCalc": ("Calcul rapide de la profondeur", _BOOL, "Vérifier les objets qui se chevauchent."),
        "MSAA": ("Anticrénelage MSAA", _AA, "Éviter de forcer un niveau global différent pour ce titre."),
        "EnableGPUTextureDecoding": ("Décodage des textures par le GPU", _BOOL, "Vérifier les textures et les chargements."),
        "BackendMultithreading": ("Rendu graphique multithread", _BOOL, "Comparer la stabilité des scènes complexes."),
    },
    "Graphics.Enhancements": {
        "ArbitraryMipmapDetection": ("Détecter les mipmaps arbitraires", _BOOL, "Vérifier les effets et textures à distance."),
        "ForceTextureFiltering": ("Filtrage des textures", _FILTER, "Un filtre forcé peut perturber certains effets."),
        "ForceTrueColor": ("Forcer les couleurs vraies", _BOOL, "Contrôler les couleurs dans les dégradés."),
        "DisableCopyFilter": ("Désactiver le filtre de copie", _BOOL, "Comparer la netteté des effets avec les réglages natifs."),
    },
    "Graphics.GameSpecific": {
        "PerfQueriesEnable": ("Requêtes de performance émulées", _BOOL, "Réglage interne au profil, à laisser géré par Dolphin."),
    },
}


def _parse(files: dict[str, str], names: tuple[str, ...]) -> list[dict[str, str]]:
    # Comme Dolphin, fusionner les fichiers INI d'abord, puis traduire les alias.
    sections = {}
    for filename in names:
        section = None
        for line in files.get(filename, "").split("\n"):
            if line.lstrip().startswith("["):
                label = line.partition("]")[0][1:] if line.startswith("[") and "]" in line else ""
                if _SECTIONS.get(label, label) in _OPTIONS:
                    section = sections.setdefault(label, {})
                else:
                    section = None
                continue
            if section is None or not line or line[0] in "#$*+;":
                continue
            key, eq, raw = line.partition("=")
            if not eq:
                continue
            key, raw = key.strip(), raw.strip()
            if len(raw) >= 2 and raw[0] == raw[-1] == '"':
                raw = raw[1:-1]
            section[key.lower()] = (raw.lower(), filename)

    resolved = {}
    for original, entries in sections.items():
        name = _SECTIONS.get(original, original)
        for key in _OPTIONS[name]:
            if key.lower() in entries:
                resolved[name, key] = entries[key.lower()]

    result = []
    for (section, key), (raw, file) in resolved.items():
        label, choices, explanation = _OPTIONS[section][key]
        if raw not in choices:
            continue
        result.append({
            "setting": label,
            "value": choices[raw],
            "reason": f"{file} · {key} = {raw}. {explanation}",
            "source": _REFERENCE + file,
            "confidence": "Profil Dolphin fourni",
            "action": "Conserver",
        })
    return result


def lookup(game_id: str, revision: int | None = None, folder: str = "") -> list[dict[str, str]]:
    """Valeurs du profil fourni, sans modification de réglage.

    Un dossier vide ou non fourni, un fichier illisible, une révision invalide,
    ou un profil qui ne contient aucune option admise donnent une liste vide.
    Une révision inconnue (None) exclut tous les fichiers propres à une révision.
    """
    names = filenames(game_id, revision)
    if not folder or not names:
        return []
    try:
        return _parse(_files(Path(folder), names), names)
    except (OSError, UnicodeError, ValueError, TypeError, struct.error,
            zipfile.BadZipFile, NotImplementedError, EOFError, zlib.error):
        return []
