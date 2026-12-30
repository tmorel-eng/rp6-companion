"""Recommandations PSP d'après le fichier de compatibilité de PPSSPP.

lookup("ULES01234", chemin) accepte une copie locale de compat.ini, le
répertoire qui le contient, celui qui contient assets/compat.ini ou un APK
PPSSPP de confiance. Privilégier les données de la version installée.
Aucune connexion, installation ou écriture. Un APK est uniquement lu comme
un ZIP, sans extraction sur disque. Identifiants PSP ordinaires uniquement.

Interprétation fondée sur le projet PPSSPP, sans embarquer sa base de jeux.
https://github.com/hrydgard/ppsspp/blob/v2.0.2/Core/Compatibility.cpp
https://github.com/hrydgard/ppsspp/blob/v2.0.2/Core/System.cpp#L324-L346
https://github.com/hrydgard/ppsspp/blob/v2.0.2/GPU/Common/FramebufferManagerCommon.cpp
https://github.com/hrydgard/ppsspp/blob/v2.0.2/assets/lang/fr_FR.ini

Sur la Pocket 6, compatvr.ini ne concerne que la réalité virtuelle. Le
programme ne lit pas le profil utilisateur de l'émulateur ni ses éventuelles
exceptions (IgnoreCompatSettings). Il ne déduit donc pas l'état actif d'un
réglage, et ne modifie aucun fichier. Les sections ALL de débogage et les
options inconnues ne constituent pas une recommandation pour un jeu précis.
"""
from __future__ import annotations

import hashlib
import functools
from pathlib import Path
import re
import stat
import struct
import zipfile
import zlib

DOWNLOAD_URL = "https://raw.githubusercontent.com/hrydgard/ppsspp/v2.0.2/assets/compat.ini"
DOWNLOAD_SHA256 = "4dd771e5c64904afff148c881b780719c47b76c04c3aebd3bbe57432275088c5"
_UPSTREAM = "https://github.com/hrydgard/ppsspp/blob/"
# Empreintes de référence après normalisation CRLF en LF uniquement.
_RELEASES = {
    "e19fcfc9026f8cb80fda99ae657321597da987f8d99e1c105e28f3dc25713dbf": "v2.0.2",
    "cef3cccb51744c8fd890c0af7fc8d39d51b7a583fcd711f3ac43f8b40749e5ce": "v2.0.1",
    "bddf7c27f96f2a04d7c124e5d954529e5fee871caa6b6469df12d06e0c7e9fb3": "v2.0",
    "a97451e0c389a6f707e1da93d4e65e20f9949692c693b8888eb27c098d3a434e": "v1.20.4",
    "6bc6fbb1d34f145fd07ded1fdab1a791acc72706bb6db6af6ac0137306337f77": "v1.19.3",
}
_MAX_INI = 1024 * 1024
_MAX_APK = 256 * 1024 * 1024
_ID = re.compile(r"([a-zA-Z]{4})[-_ ]?([0-9]{5})", re.ASCII)

# Les avertissements de Core/System.cpp impliquent une vérification par le
# joueur. Les correctifs internes sont conservés sans inventer d'option de menu.
_CHECKS = {
    "RequireBufferedRendering": (
        "Graphismes → Pas d’effets en mémoire tampon",
        "Désactivé",
        "En rendu matériel, le jeu exige les effets en mémoire tampon. Les ignorer peut masquer l’image.",
    ),
    "RequireBlockTransfer": (
        "Graphismes → Ignorer les lectures du GPU",
        "Non",
        "Le jeu dépend des lectures du processeur graphique. Les omettre peut altérer l’affichage.",
    ),
    "RequireDefaultCPUClock": (
        "Système → Fréquence d’horloge du système PSP",
        "Par défaut (0)",
        "Supprimer toute fréquence PSP forcée pour ce jeu. Ce réglage concerne le processeur émulé.",
    ),
    "SaveStatesNotRecommended": (
        "Progression",
        "Utiliser les sauvegardes du jeu",
        "PPSSPP déconseille les sauvegardes instantanées pour ce titre. Vérifier le chargement après relance.",
    ),
}
_AUTO = {
    "ForceSoftwareRenderer": (
        "Moteur de rendu", "Rendu logiciel prévu par le profil",
        "PPSSPP peut sélectionner le rendu logiciel à l’initialisation. Ne pas imposer Vulkan pour ce titre.",
    ),
    "ForceEnableGPUReadback": (
        "Graphismes → Ignorer les lectures du GPU", "Non, imposé par le profil",
        "Le correctif rétablit les lectures nécessaires au rendu.",
    ),
    "ForceLowerResolutionForEffectsOn": (
        "Graphismes → Réduire la définition des effets", "Activé par le profil",
        "Seuls certains effets sont concernés. Il est inutile de diminuer d’emblée la résolution du jeu entier.",
    ),
    "ForceLowerResolutionForEffectsOff": (
        "Graphismes → Réduire la définition des effets", "Désactivé par le profil",
        "Le jeu peut afficher des défauts quand certains effets sont calculés en basse définition.",
    ),
    "LimitFrameRateTo30": (
        "Graphismes → Limiter à 30 images/s", "Automatique",
        "Le profil adapte la cadence de ce titre. Vérifier le rythme du jeu avant de viser 60 images/s.",
    ),
    "LimitFrameRateTo30InAdhoc": (
        "Graphismes → Limiter à 30 images/s", "Automatique en multijoueur ad hoc",
        "Ce comportement concerne les parties en groupe ad hoc. Ne pas imposer 30 images/s à toutes les parties solo.",
    ),
    "ForceMax60FPS": (
        "Cadence", "Respecter le plafond interne à 60 images/s",
        "Le plafond ne signifie pas que le jeu atteint 60 images/s. Conserver sa vitesse normale.",
    ),
    "ForceCircleButtonConfirm": (
        "Validation", "Bouton cercle prévu par le profil",
        "Contrôler la validation des menus avant de changer le mappage général de la Retroid.",
    ),
    "EnglishOrJapaneseOnly": (
        "Langue PSP", "Anglais ou japonais selon le profil",
        "Si le jeu reste en anglais ou en japonais, vérifier les langues prises en charge par cette édition.",
    ),
    "ForceUMDDelay": (
        "Lecture du disque UMD", "Délais gérés par PPSSPP",
        "Des délais de lecture peuvent être nécessaires au démarrage. Comparer les chargements avant et après conversion.",
    ),
    "ForceUMDReadSpeed": (
        "Lecture du disque UMD", "Vitesse gérée par PPSSPP",
        "Le jeu est sensible aux délais de lecture. Éviter les accélérations forcées.",
    ),
    "DaxterRotatedAnalogStick": (
        "Précision du stick analogique", "Correction gérée par PPSSPP",
        "Vérifier les diagonales en jeu avant de remapper le stick au niveau d’Android.",
    ),
}
# Signalements regroupés, sans recopier de texte ni de données arbitraires du fichier.
_INTERNAL = set("""
VertexDepthRounding PixelDepthRounding ClearToRAM Force04154000Download
DrawSyncEatCycles KernelGetSystemTimeLowEatMoreCycles DrawSyncInstant FakeMipmapChange
MGS2AcidHack SonicRivalsHack TiledDepalHack BlockTransferAllowCreateFB
IntraVRAMBlockTransferAllowCreateFB GoWFramerateHack60 FramerateHack30
DarkStalkersPresentHack ReportSmallMemstick MemstickFixedFree BlueToAlpha
NoBlueToAlphaWithFetch ForceMaxDepthResolution MpegAvcWarmUp CenteredLines
ZZT3SelectHack AllowLargeFBTextureOffsets FramebufferAllowLargeVerticalOffset
AtracLoopHack DeswizzleDepth SplitFramebufferMargin UseFFMPEGFindStreamInfo
NearestFilteringOnFramebufferCreate AllowDownloadCLUT DisallowFramebufferAtOffset
RockmanDash2SoundFix SoftwareRasterDepth DepthRasterNoCallbackWait BlockTransferDepth
LoadCLUTFromCurrentFrameOnly TacticsOgreEliminateDebugReadback DisableMemcpySlicing
DisableHLESceFont ForceHLEPsmf MsgDialogAutoStatus NullPageValid DetectDestBlendSquared
BoostExactFramebufferMatch PersistentFramebuffers FileCreatedTimeHack FastEmulatedGPU
CorrectCullAfterClip SpriteBorderFix TextureCLUTInShader DisableRangeCulling
BlockTransferReadbackSmall DepthCLUTIntoHalves AccurateSplines ReadbackShadow
ColorPickingDrawSyncReadback FixedFramebuffer NativeResolutionFramebuffer
SeparateLogicOpDraws SnapHalfPixelSprites MatchingCancelUnknownTargetSucceeds
MatchingStartUnknownIdSucceeds SelfTextureCopyTracksDraws SelfTextureShareCopy
SnapVertexXY TruncateBilinear ScreenLinearColors HideOtherGamesSaveData RtcActualSystemClock
""".split())
_FLAGS = {name.lower(): name for name in set(_CHECKS) | set(_AUTO) | _INTERNAL}

# Lorsqu'aucun réglage manuel n'est conseillé, indiquer ce que le joueur peut
# vérifier au lieu de renvoyer uniquement le nom technique du correctif.
_PRACTICAL = (
    ({"VertexDepthRounding", "PixelDepthRounding", "ForceMaxDepthResolution",
      "SoftwareRasterDepth", "DeswizzleDepth", "BlockTransferDepth",
      "DepthRasterNoCallbackWait", "DepthCLUTIntoHalves"},
     "Vérifier la lisibilité des textes et les superpositions d’objets en mouvement."),
    ({"SpriteBorderFix", "SnapHalfPixelSprites", "SnapVertexXY", "CenteredLines",
      "TruncateBilinear", "CorrectCullAfterClip", "AccurateSplines", "DisableRangeCulling"},
     "Vérifier les contours des éléments en 2D et les bords de l’image, surtout en haute résolution."),
    ({"FastEmulatedGPU", "GoWFramerateHack60", "FramerateHack30",
      "DrawSyncEatCycles", "DrawSyncInstant", "KernelGetSystemTimeLowEatMoreCycles"},
     "Tester la vitesse des animations et le son à vitesse normale avant toute limitation de cadence."),
    ({"ReportSmallMemstick", "MemstickFixedFree", "FileCreatedTimeHack", "HideOtherGamesSaveData"},
     "Vérifier que le jeu peut créer une sauvegarde et la recharger après un redémarrage."),
    ({"MpegAvcWarmUp", "UseFFMPEGFindStreamInfo", "ForceHLEPsmf"},
     "Tester une cinématique et la reprise du jeu à la fin de la vidéo."),
    ({"RockmanDash2SoundFix", "AtracLoopHack"},
     "Écouter les transitions et les boucles audio, y compris au chargement d’une sauvegarde."),
    ({"MatchingCancelUnknownTargetSucceeds", "MatchingStartUnknownIdSucceeds"},
     "Si le multijoueur est utilisé, tester la création et la fermeture d’une session ad hoc."),
    ({"BlueToAlpha", "NoBlueToAlphaWithFetch", "DetectDestBlendSquared", "TextureCLUTInShader",
      "ScreenLinearColors", "LoadCLUTFromCurrentFrameOnly", "TiledDepalHack"},
     "Contrôler les couleurs et les effets de transparence en cours de partie."),
    ({"FixedFramebuffer", "NativeResolutionFramebuffer", "PersistentFramebuffers", "ReadbackShadow",
      "SeparateLogicOpDraws", "AllowLargeFBTextureOffsets", "BlockTransferAllowCreateFB",
      "FramebufferAllowLargeVerticalOffset", "IntraVRAMBlockTransferAllowCreateFB",
      "DisallowFramebufferAtOffset", "SelfTextureShareCopy", "SelfTextureCopyTracksDraws"},
     "Contrôler les effets visuels après les transitions entre les menus et le jeu."),
)


def _enabled(flag: str, raw: str) -> bool:
    # Les trois valeurs numériques sont des paramètres internes, pas des boutons.
    if flag == "SpriteBorderFix":
        return bool(re.fullmatch(r"[+-]?(?:\d{1,2}(?:\.\d{1,7})?|\.\d{1,7})", raw, re.ASCII)) and float(raw) != 0
    if flag == "FixedFramebuffer":
        return bool(re.fullmatch(r"(?:0x)?[a-f0-9]{1,8},[1-9][0-9]{0,4},[1-9][0-9]{0,4}", raw))
    if flag == "NativeResolutionFramebuffer":
        return bool(re.fullmatch(r"(?:0x)?[a-f0-9]{1,8}", raw))
    return raw in {"true", "1"}


def _parse(data: bytes) -> tuple[str, dict[str, dict[str, int]]]:
    """Index strict par identifiant de jeu, avec renvois aux lignes de l'édition reconnue."""
    if len(data) > _MAX_INI or b"\0" in data:
        return "", {}
    tag = _RELEASES.get(hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest(), "")
    flags: dict[str, dict[str, int]] = {}
    seen = set()
    name = None
    for line_no, line in enumerate(data.decode("utf-8-sig").splitlines(), 1):
        line = line.partition("#")[0].strip()
        if not line or line.startswith(";"):
            continue
        if line.startswith("["):
            name = _FLAGS.get(line[1:-1].lower()) if line.endswith("]") else None
            continue
        if not name or "=" not in line:
            continue
        code, raw = line.split("=", 1)
        code = code.strip()
        if not re.fullmatch(r"[a-zA-Z]{4}[0-9]{5}", code):
            continue
        code = code.upper()
        # Le lecteur de PPSSPP renvoie la première clé correspondante.
        if (code, name) in seen:
            continue
        seen.add((code, name))
        if _enabled(name, raw.lower().strip()):
            flags.setdefault(code, {})[name] = line_no
    return tag, flags


@functools.lru_cache(maxsize=3)
def _load(path: Path, size: int, modified: int, changed: int) -> tuple[str, dict[str, dict[str, int]]]:
    """Le cache est invalidé si taille, date de modification ou métadonnées changent."""
    if path.suffix.lower() == ".apk":
        if not 0 < size <= _MAX_APK:
            return "", {}
        with zipfile.ZipFile(path, "r") as apk:
            found = [i for i in apk.infolist() if i.filename == "assets/compat.ini"]
            if len(found) != 1 or not 0 < found[0].file_size <= _MAX_INI:
                return "", {}
            member = found[0]
            if member.flag_bits & 1 or member.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                return "", {}
            with apk.open(member) as f:
                return _parse(f.read(_MAX_INI + 1))
    if not 0 < size <= _MAX_INI or path.name.lower() == "compatvr.ini":
        return "", {}
    with path.open("rb") as f:
        return _parse(f.read(_MAX_INI + 1))


def _profiles(file):
    if not file:
        return "", {}
    try:
        path = Path(file).expanduser()
        if path.is_dir():
            child = path / "assets" / "compat.ini"
            path = child if child.is_file() else path / "compat.ini"
        if path.is_symlink():
            return "", {}
        info = path.stat()
        if not stat.S_ISREG(info.st_mode):
            return "", {}
        return _load(path.absolute(), info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    except (OSError, RuntimeError, TypeError, ValueError, EOFError, zipfile.BadZipFile, struct.error, zlib.error):
        return "", {}


def lookup(game_id: str, file: str = "") -> list[dict[str, str]]:
    """Conseils pour un ID exact (ex. ULUS12345 ou ULUS-12345), [] si aucun profil utilisable."""
    if not isinstance(game_id, str):
        return []
    match = _ID.fullmatch(game_id.strip())
    if not match:
        return []
    game = "".join(match.groups()).upper()
    tag, profiles = _profiles(file)
    flags = profiles.get(game)
    if not flags:
        return []
    confidence = f"Profil officiel PPSSPP {tag}" if tag else "Profil PPSSPP local, édition non vérifiée"
    items = []

    def add(key, setting, value, reason, action):
        # Un fichier local non reconnu ne reçoit pas de faux lien vers une ligne précise.
        source = (_UPSTREAM + tag + "/assets/compat.ini#L" + str(flags[key]) if tag else
                  _UPSTREAM + "v2.0.2/Core/Compatibility.cpp")
        items.append(dict(setting=setting, value=value,
                          reason=f"{game} · {key}. {reason}", source=source,
                          confidence=confidence, action=action))

    for name, info in _CHECKS.items():
        if name not in flags:
            continue
        if name == "RequireBlockTransfer" and "ForceEnableGPUReadback" in flags:
            continue
        if name == "RequireBufferedRendering" and "ForceSoftwareRenderer" in flags:
            continue
        add(name, *info, "vérifier")
    for name, info in _AUTO.items():
        if name not in flags:
            continue
        if name == "ForceLowerResolutionForEffectsOff" and "ForceLowerResolutionForEffectsOn" in flags:
            continue
        if name == "LimitFrameRateTo30InAdhoc" and "LimitFrameRateTo30" in flags:
            continue
        add(name, *info, "conserver")
    rest = sorted(_INTERNAL.intersection(flags))
    if rest:
        tests = [note for affected, note in _PRACTICAL if affected.intersection(rest)]
        add(rest[0], "Correctifs internes PPSSPP", "Automatiques",
            "Conserver les correctifs de la version installée. "
            + (" ".join(tests[:2]) or "Aucun réglage manuel équivalent n’est requis.")
            + ((" Autres indicateurs du profil — " + ", ".join(rest[1:]) + ".") if len(rest) > 1 else ""),
            "conserver")
    return items
