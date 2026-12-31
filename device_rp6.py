"""Read-only Android inventory. Device.call pins the USB transport in memory."""
from __future__ import annotations

from pathlib import Path
import re
import time
import uuid

import lanceurs_usb
from nintendo import check_stop

# These names identify package families. Several forks share the same package.
_FAMILIES = {
    "gc": "Dolphin", "psp": "PPSSPP", "ps1": "DuckStation",
    "ps2": "AetherSX2 / NetherSX2", "ps3": "aPS3e", "wiiu": "Cemu",
    "switch": "Eden", "3ds": "Azahar / Lime3DS", "nds": "melonDS",
    "n64": "Mupen64Plus AE",
}
_NAMES = {pkg: name for system, name in _FAMILIES.items()
          for pkg in lanceurs_usb.packages(system)}
_NAMES.update({
    "org.ppsspp.ppssppgold": "PPSSPP Gold",
    "org.azahar_emu.azahar": "Azahar",
    "com.retroarch": "RetroArch", "com.retroarch.aarch64": "RetroArch",
    "com.retroarch.ra32": "RetroArch", "org.vita3k.emulator": "Vita3K",
    "org.citra.citra_emu": "Citra", "org.yuzu.yuzu_emu": "yuzu",
    "org.yuzu.yuzu_emu.ea": "yuzu EA", "org.suyu.suyu_emu": "suyu",
    "org.sudachi.sudachi_emu": "Sudachi", "com.flycast.emulator": "Flycast",
    "com.dsemu.drastic": "DraStic", "io.recompiled.redream": "redream",
})


def identity(dev, stop=lambda: False):
    """Whitelist build fields. Never request the full Android property table."""
    def prop(key):
        check_stop(stop)
        value = dev.call("shell", "getprop", key, optional=True).strip()
        if (value.lower() in {"unknown", "null", "none", "permission denied"}
                or not re.fullmatch(r"[\w .()+/:,@-]{1,160}", value)):
            return None
        return value

    model = prop("ro.product.model")
    brand = prop("ro.product.brand")
    normalized = re.sub(r"[ _-]", "", model or "").lower()
    rp6 = normalized == "retroidpocket6" or (
        normalized in {"rp6", "pocket6"} and (brand or "").lower() in {"retroid", "retroidpocket"})
    build = prop("ro.build.display.id")
    revision = prop("ro.build.version.incremental")
    patch = prop("ro.build.version.security_patch")
    return dict(modele_android=model, marque_android=brand, rp6=rp6,
                version_android=prop("ro.build.version.release"),
                firmware=" / ".join(dict.fromkeys(x for x in (build, revision) if x)) or None,
                correctif_android=patch if re.fullmatch(r"\d{4}-\d{2}-\d{2}", patch or "") else None)


def inspect(dev, stop=lambda: False):
    """Read one device without launching an app or scanning for games."""
    from diagnostic_usb import _app_version, memory
    check_stop(stop)
    # The first shell call binds a fresh Device using -d get-serialno.
    info = identity(dev, stop)
    check_stop(stop)
    ram = memory(dev.call("shell", "cat", "/proc/meminfo", optional=True), "")
    check_stop(stop)
    volumes = dev.call("shell", "ls", "-1", "/storage", optional=True)
    roots = sorted({"/storage/" + name for name in volumes.splitlines()
                    if re.fullmatch(r"[A-Fa-f0-9]{4}-[A-Fa-f0-9]{4}", name)})
    check_stop(stop)
    emulators = []
    for pkg in sorted(set(dev.detect()).intersection(_NAMES)):
        check_stop(stop)
        raw = dev.call("shell", "dumpsys", "package", pkg, optional=True)
        version, code = _app_version(raw, pkg)
        emulators.append(dict(paquet=pkg, name=_NAMES[pkg], version=version, version_code=code))
    check_stop(stop)
    if dev.call("get-state") != "device":
        raise RuntimeError("Connexion USB interrompue.")
    return dict(info, ram_totale_mio=ram["MemTotal_Mio"], sd_roots=roots, emulators=emulators)


def report(info, lang="en"):
    fr = lang == "fr"
    missing = "indisponible" if fr else "unavailable"

    def field(en, french, key, unit=""):
        value = info.get(key)
        return (french if fr else en) + "  ·  " + (missing if value is None else str(value) + unit)

    if info["rp6"]:
        title = "Modèle reconnu · Retroid Pocket 6" if fr else "Model recognized · Retroid Pocket 6"
    else:
        title = "Modèle Retroid Pocket 6 non confirmé" if fr else "Retroid Pocket 6 model unconfirmed"
    lines = [
        title,
        field("Brand", "Marque", "marque_android"),
        field("Model", "Modèle", "modele_android"),
        field("Android", "Android", "version_android"),
        field("Firmware build", "Version du micrologiciel", "firmware"),
        field("Security patch", "Correctif de sécurité", "correctif_android"),
        field("Usable RAM", "RAM utilisable", "ram_totale_mio", " Mio" if fr else " MiB"),
        ("Volumes externes (microSD ou USB)" if fr else "External volumes (microSD or USB)")
        + "  ·  " + (", ".join(info["sd_roots"]) or ("aucun visible" if fr else "none visible")),
        "",
        "Émulateurs reconnus" if fr else "Recognized emulators",
    ]
    for app in info["emulators"]:
        code = app["version_code"]
        version = app["version"] or missing
        lines.append(f'{app["name"]}  ·  {app["paquet"]}  ·  {version}  '
                     f'(code {code if code is not None else missing})')
    if not info["emulators"]:
        lines.append("Aucun paquet reconnu visible." if fr else "No recognized packages visible.")
    lines.append("Plusieurs variantes peuvent partager un paquet. Vérifier la version dans l’application."
                 if fr else "Several forks may share a package. Check the version in the app.")
    if info["rp6"]:
        lines.append("Après une mise à jour, refais un essai de référence. Vérifie les axes du stick gauche, le vibreur, l’orientation et la sortie TV." if fr else
                     "After an update, repeat the baseline test. Check the left stick axes, vibration, orientation and TV output.")
    return "\n".join(lines)


def save(info, out, lang="en"):
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f'device-{time.strftime("%Y%m%d-%H%M%S")}-{uuid.uuid4().hex[:6]}.txt'
    with path.open("x", encoding="utf-8") as file:
        file.write(report(info, lang) + "\n")
    return path


def summary(result, lang="en"):
    """Human-readable observation metrics for either UI."""
    fr = lang == "fr"
    missing = "indisponible" if fr else "unavailable"
    pss = result.get("pss_premier_plan_max_mio")
    rate = result.get("cadence_ips")
    exits = ", ".join(map(str, result.get("codes_sortie_android", [])))
    if not exits:
        exits = (("aucune détectée" if fr else "none detected")
                 if result.get("historique_accessible") else missing)
    cadence = missing if rate is None else f'{rate} {"i/s" if fr else "frames/s"} ({result["cadence_source"]})'
    memory = missing if pss is None else f'{pss} {"Mio" if fr else "MiB"}'
    if fr:
        return (f"PSS max. au premier plan · {memory}\nCodes de sortie Android · {exits}\n"
                f"Cadence Android estimée · {cadence}\nLes FPS internes du jeu peuvent différer.")
    return (f"Peak foreground PSS · {memory}\nAndroid exit codes · {exits}\n"
            f"Estimated Android frame rate · {cadence}\nIn-game FPS may differ.")
