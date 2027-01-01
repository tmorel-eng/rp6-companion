"""Android launch contracts, documented in SOURCES-LANCEURS.md.

Pass the returned tuple to Device.call(*args) directly. These functions
perform no I/O, run no shell and grant no permissions.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import PurePosixPath
from urllib.parse import quote


_DOLPHIN = ("org.dolphinemu.dolphinemu",)
_PACKAGES = {
    "gc": _DOLPHIN,
    "wii": _DOLPHIN,
    "psp": ("org.ppsspp.ppsspp", "org.ppsspp.ppssppgold"),
    "ps1": ("com.github.stenzek.duckstation",),
    "ps2": ("xyz.aethersx2.android", "xyz.aethersx2.tturnip", "xyz.aethersx2.cturnip"),
    "ps3": ("aenu.aps3e",),
    "wiiu": ("info.cemu.cemu",),
    "switch": ("dev.eden.eden_emulator",),
    "3ds": ("org.azahar_emu.azahar", "io.github.lime3ds.android"),
    "nds": ("me.magnum.melonds",),
    "n64": ("org.mupen64plusae.v3.fzurita", "org.mupen64plusae.v3.fzurita.pro",
            "org.mupen64plusae.v3.alpha"),
}
_EXT = {
    "gc": (".iso", ".rvz", ".wia", ".gcm"),
    "wii": (".iso", ".rvz", ".wia", ".wbfs"),
    "psp": (".iso", ".cso", ".chd"),
    "ps1": (".chd", ".cue"),
    "ps2": (".iso", ".chd"),
    "ps3": (".ps3",),
    "wiiu": (".wua", ".wux", ".wud"),
    "switch": (".xci", ".nsp", ".xcz", ".nsz"),
    "3ds": (".cci",),
    "nds": (".nds",),
    "n64": (".n64", ".z64", ".v64"),
}
_MAIN = "android.intent.action.MAIN"
_VIEW = "android.intent.action.VIEW"
_STORAGE = re.compile(r"/(?:sdcard|storage/(?:emulated/0|([A-Fa-f0-9]{4}-[A-Fa-f0-9]{4})))/(.+)")
_SAFE_ARG = re.compile(r"[A-Za-z0-9_./:%~-]+")


def packages(system: str) -> tuple[str, ...]:
    """Return supported packages. Leave the choice to the caller."""
    return _PACKAGES.get(system, ()) if isinstance(system, str) else ()


def _parts(value: str) -> tuple[str, tuple[str, ...]]:
    if not isinstance(value, str) or not 1 <= len(value) <= 4096:
        raise ValueError("Chemin de jeu Android ou dossier autorisé manquant ou trop long.")
    match = _STORAGE.fullmatch(value)
    if not match or "\\" in value or any(unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for c in value):
        raise ValueError("Utiliser un chemin partagé sous /sdcard, /storage/emulated/0 ou /storage/XXXX-XXXX.")
    segments = tuple(match[2].split("/"))
    for name in segments:
        normalized = unicodedata.normalize("NFKC", name).strip().casefold()
        if (normalized in {"", ".", "..", "android", "data", "obb"} or "/" in normalized
                or "\\" in normalized or re.search(r"%(?:2e|2f|5c|00|25)", normalized)):
            raise ValueError("Chemin ambigu ou dossier réservé. Utiliser un dossier de jeux partagé.")
    return match[1] or "primary", segments


def _uri(path: str, root: str) -> str:
    """Build a document URI within the tree already granted to this emulator."""
    volume, entry = _parts(path)
    tree_volume, tree = _parts(root.removesuffix("/") if isinstance(root, str) else root)
    if volume != tree_volume or len(entry) <= len(tree) or entry[:len(tree)] != tree:
        raise ValueError("Jeu hors du dossier autorisé dans l’émulateur. Vérifier la casse et le volume.")

    def encode(parts):
        # ADB joins its arguments before invoking the Android shell.
        # Each SAF ID, including any slashes, forms one URI segment.
        return quote(volume + ":" + "/".join(parts), safe="")

    return ("content://com.android.externalstorage.documents/tree/" + encode(tree)
            + "/document/" + encode(entry))


def command(system: str, pkg: str, path: str, root: str, gid: str = "") -> tuple[str, ...]:
    """Prepare a launch request for a file found during a live device scan.

    For aPS3e the caller must read the .ps3 shortcut and verify the game ID.
    No file is read by this module.
    """
    if not isinstance(pkg, str) or pkg not in packages(system):
        raise ValueError("Association console et paquet inconnue. Utiliser le lancement manuel.")
    uri = _uri(path, root)
    if PurePosixPath(path).suffix.lower() not in _EXT[system]:
        raise ValueError("Format non pris en charge par ce lanceur. Essayer manuellement.")

    def start(activity, action, *extra):
        args = ("shell", "am", "start", "-W", "-n", pkg + "/" + activity, "-a", action, *extra)
        if not all(_SAFE_ARG.fullmatch(arg) for arg in args):
            raise ValueError("Paramètre Android non reconnu.")
        return args

    if system == "ps3":
        if not isinstance(gid, str) or not re.fullmatch(r"[A-Z]{4}[0-9]{5}", gid):
            raise ValueError("aPS3e nécessite le numéro de série vérifié du raccourci .ps3.")
        # The app itself opens the installed title in its data directory.
        directory = "/storage/emulated/0/Android/data/aenu.aps3e/files/aps3e/config/dev_hdd0/game/" + gid
        return start(".EmulatorActivity", "aenu.intent.action.APS3E", "--es", "game_dir", directory)
    if system in {"gc", "wii"}:
        return start(".ui.main.MainActivity", _MAIN, "--es", "AutoStartFile", uri)
    if system == "ps1":
        return start(".EmulationActivity", _MAIN, "--es", "bootPath", uri)
    if system == "ps2":
        return start("xyz.aethersx2.android.EmulationActivity", _MAIN, "--es", "bootPath", uri)
    if system == "nds":
        return start(".ui.emulator.EmulatorActivity", pkg + ".LAUNCH_ROM", "--es", "uri", uri)
    if system == "switch":
        if gid and (not isinstance(gid, str) or not re.fullmatch(r"01[A-Fa-f0-9]{11}000", gid)):
            raise ValueError("Identifiant Switch invalide ou complément. Sélectionner le jeu de base.")
        return start("org.yuzu.yuzu_emu.activities.EmulationActivity",
                     "android.nfc.action.TECH_DISCOVERED", "-d", uri)

    activity = {
        "psp": "org.ppsspp.ppsspp.PpssppActivity",
        "wiiu": ".emulation.EmulationActivity",
        "3ds": "org.citra.citra_emu.activities.EmulationActivity",
        "n64": "paulscode.android.mupen64plusae.SplashActivity",
    }[system]
    return start(activity, _VIEW, "-d", uri, "-t", "application/octet-stream")


def accepted(output: str, expected_package: str = "") -> bool:
    """Check that Android accepted the request. The game still needs verification."""
    if not isinstance(output, str):
        return False
    lines = [line.strip() for line in output.splitlines()]
    if [line for line in lines if line.lower().startswith("status:")] != ["Status: ok"]:
        return False
    for line in lines:
        if re.search(r"^(?:warning|error|exception|failure|securityexception|permission deni)"
                     r"|^launchstate:\s*hot\b|\bactivity not started\b", line, re.I):
            return False
        if expected_package and line.startswith("Activity:") and not line[9:].strip().startswith(expected_package + "/"):
            return False
    return True
