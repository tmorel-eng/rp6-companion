"""Read-only Android inventory. Device.call pins the USB transport in memory."""
from __future__ import annotations

from datetime import date
import json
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


def _recognized(model, brand):
    normalized = re.sub(r"[ _-]", "", model or "").lower()
    return normalized == "retroidpocket6" or (
        normalized in {"rp6", "pocket6"} and (brand or "").lower() in {"retroid", "retroidpocket"})


_DISPLAY = r"[\w .()+/:,-]{1,160}"
_DEVICE = r"[A-Za-z0-9_+.-]{1,160}"
_FINGERPRINT = r"[A-Za-z0-9._+/:,-]{1,512}"


def _value(value, pattern=_DISPLAY):
    if (isinstance(value, str) and value == value.strip()
            and value.casefold() not in {"unknown", "null", "none", "permission denied"}
            and re.fullmatch(pattern, value)):
        return value
    return None


def patch_date(value):
    if _value(value, r"[0-9]{4}-[0-9]{2}-[0-9]{2}"):
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError:
            pass
    return None


def _build(display, incremental):
    return " / ".join(dict.fromkeys(x for x in (display, incremental) if x)) or None


def identity(dev, stop=lambda: False, *, inventory=False):
    """The observer keeps its original six properties. Only inventory reads OTA fields."""
    def prop(key, pattern=_DISPLAY):
        check_stop(stop)
        return _value(dev.call("shell", "getprop", key, optional=True).strip(), pattern)

    model = prop("ro.product.model")
    brand = prop("ro.product.brand")
    build = prop("ro.build.display.id")
    revision = prop("ro.build.version.incremental")
    patch = prop("ro.build.version.security_patch")
    info = dict(modele_android=model, marque_android=brand, rp6=_recognized(model, brand),
                version_android=prop("ro.build.version.release"),
                firmware=_build(build, revision), correctif_android=patch_date(patch))
    if inventory:
        info.update(display_id=build, incremental=revision,
                    device=prop("ro.product.device", _DEVICE),
                    lineage_version=prop("ro.lineage.version", _DEVICE),
                    vendor_patch=patch_date(prop("ro.vendor.build.security_patch")),
                    fingerprint=prop("ro.build.fingerprint", _FINGERPRINT))
    return info


def _checked_mode(mode):
    if not isinstance(mode, dict) or set(mode) != {"width", "height", "hz"}:
        return None
    if not all(type(mode[k]) is int and 1 <= mode[k] <= 16384 for k in ("width", "height")):
        return None
    hz = mode["hz"]
    if type(hz) in (float, int) and 1 <= hz <= 1000:
        return dict(width=mode["width"], height=mode["height"], hz=round(hz, 6))
    return None


_MODE = re.compile(
    r"id=([1-9][0-9]{0,8}), width=([1-9][0-9]{0,4}), height=([1-9][0-9]{0,4}), "
    r"fps=([0-9]{1,4}(?:\.[0-9]{1,6})?)(?:, vsync=[0-9.]+)?(?:, synthetic=false)?"
    r"(?:, alternativeRefreshRates=\[[0-9., ]*\])?(?:, supportedHdrTypes=\[[0-9, ]*\])?"
)


def display_mode(text):
    """Resolve the current physical mode, ignoring defaults, overrides and app frame rates."""
    if not isinstance(text, str) or len(text) > 1024**2:
        return None
    sizes = re.findall(r"(?m)^[ \t]*Display Devices: size=([^\r\n]*)", text)
    if sizes and sizes != ["1"]:
        return None
    rows = [line.strip() for line in text.splitlines() if line.lstrip().startswith("DisplayDeviceInfo{")]
    if len(rows) != 1 or len(rows[0]) > 16384 or not rows[0].endswith("}"):
        return None
    row = rows[0]
    if (re.findall(r", type ([^,}]+)", row) != ["INTERNAL"]
            or re.findall(r", state ([^,}]+)", row) != ["ON"]
            or re.findall(r", committedState ([^,}]+)", row) not in ([], ["ON"])
            or row.count(", supportedModes ") != 1):
        return None
    active = re.findall(r", modeId ([^,}]+)", row)
    if len(active) != 1:
        return None
    _, start, rest = row.partition(", supportedModes [{")
    modes, end, trailing = rest.partition("}]")
    if not start or not end or not trailing.startswith(", "):
        return None
    by_id = {}
    for item in modes.split("}, {"):
        match = _MODE.fullmatch(item)
        if not match or match[1] in by_id:
            return None
        by_id[match[1]] = _checked_mode(dict(width=int(match[2]), height=int(match[3]), hz=float(match[4])))
    return by_id.get(active[0])


def observations(info, lang="en"):
    """Localized point-in-time readings for both saved reports and comparisons."""
    fr = lang == "fr"
    missing = "indisponible" if fr else "unavailable"
    mode, power = _checked_mode(info.get("display_mode")), info.get("low_power")
    display = f'{mode["width"]} × {mode["height"]} · {mode["hz"]:.9g} Hz' if mode else missing
    saver = ("activé" if fr else "on") if power else ("désactivé" if fr else "off")
    return {
        "display_mode": ("Écran interne" if fr else "Internal display", display),
        "low_power": ("Économiseur de batterie Android" if fr else "Android battery saver",
                      saver if type(power) is bool else missing),
    }


def display_note(lang):
    return ("Les Hz décrivent le mode de l’écran au moment du relevé. Les FPS du jeu peuvent différer."
            if lang == "fr" else
            "Hz describes the display mode at capture time. In-game FPS may differ.")


def _abi(value):
    return value if value in ("arm64-v8a", "armeabi-v7a", "armeabi") else None


def _primary_abi(raw, package):
    """Read only the exact, active Package block of the AOSP Packages section."""
    lines = raw.splitlines()
    sections = [i for i, line in enumerate(lines) if line.rstrip() == "Packages:"]
    if len(sections) != 1:
        return None
    matches, values = 0, []
    active = False
    package_depth = field_depth = None
    for line in lines[sections[0] + 1:]:
        if not line.strip():
            continue
        if not line.startswith((" ", "\t")):
            break  # Renamed packages, hidden system packages, dexopt, etc.
        text = line.strip()
        depth = len(line) - len(line.lstrip())
        if package_depth is None:
            package_depth = depth
        if depth == package_depth:
            header = re.fullmatch(r"Package \[([^\]]+)\](?: \([0-9a-fA-F]+\))?:?", text)
            active = bool(header and header[1] == package)
            if active:
                matches += 1
                field_depth = None
        elif depth < package_depth or text.startswith("Package ["):
            return None
        elif active:
            if field_depth is None:
                field_depth = depth
            if re.match(r"primaryCpuAbi\b", text):
                if depth != field_depth or not text.startswith("primaryCpuAbi="):
                    return None
                values.append(text.partition("=")[2])
    return _abi(values[0]) if matches == len(values) == 1 else None


def inspect(dev, stop=lambda: False):
    """Read one device without launching an app or scanning for games."""
    from diagnostic_usb import _app_version, memory
    check_stop(stop)
    # The first shell call binds a fresh Device using -d get-serialno.
    info = identity(dev, stop, inventory=True)
    check_stop(stop)
    info["display_mode"] = display_mode(dev.call("shell", "dumpsys", "display", optional=True))
    check_stop(stop)
    power = dev.call("shell", "settings", "get", "global", "low_power", optional=True)
    info["low_power"] = {"1": True, "0": False}.get(power.strip())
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
        emulators.append(dict(paquet=pkg, name=_NAMES[pkg], version=_value(version), version_code=code,
                              abi=_primary_abi(raw, pkg)))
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
        field("Device codename", "Nom de code", "device"),
        field("Android", "Android", "version_android"),
        field("LineageOS property", "Propriété LineageOS", "lineage_version"),
        field("Vendor security patch", "Correctif fournisseur", "vendor_patch"),
        field("Firmware build", "Version du micrologiciel", "firmware"),
        field("Build fingerprint", "Empreinte de compilation", "fingerprint"),
        field("Security patch", "Correctif de sécurité", "correctif_android"),
        field("Usable RAM", "RAM utilisable", "ram_totale_mio", " Mio" if fr else " MiB"),
        *(f"{label}  ·  {value}" for label, value in observations(info, lang).values()),
        display_note(lang),
        ("Volumes externes (microSD ou USB)" if fr else "External volumes (microSD or USB)")
        + "  ·  " + (", ".join(info["sd_roots"]) or ("aucun visible" if fr else "none visible")),
        "",
        "Émulateurs reconnus" if fr else "Recognized emulators",
    ]
    abi_label = "ABI principale" if fr else "Primary ABI"
    for app in info["emulators"]:
        code = app["version_code"]
        version = app["version"] or missing
        abi = _abi(app.get("abi")) or ("inconnue" if fr else "unknown")
        lines.append(f'{app["name"]}  ·  {app["paquet"]}  ·  {version}  '
                     f'(code {code if code is not None else missing})  ·  {abi_label} {abi}')
    if not info["emulators"]:
        lines.append("Aucun paquet reconnu visible." if fr else "No recognized packages visible.")
    else:
        lines.append("Android indique l’ABI principale de l’application installée. Le contenu de l’APK reste inconnu."
                     if fr else "Android reports the installed app’s primary ABI. APK contents remain unknown.")
        if any(app.get("abi") in ("armeabi", "armeabi-v7a") for app in info["emulators"]):
            lines.append("ABI 32 bits détectée. Avant de passer à un système 64 bits uniquement, vérifier la disponibilité d’une version arm64-v8a."
                         if fr else "32-bit ABI detected. Before moving to a 64-bit-only system, check for an arm64-v8a build.")
    lines.append("Plusieurs variantes peuvent partager un paquet. Vérifier la version dans l’application."
                 if fr else "Several forks may share a package. Check the version in the app.")
    if info["rp6"]:
        lines.append("Après une mise à jour, refais un essai de référence. Vérifie les axes du stick gauche, le vibreur, l’orientation et la sortie TV." if fr else
                     "After an update, repeat the baseline test. Check the left stick axes, vibration, orientation and TV output.")
    return "\n".join(lines)


def snapshot(info):
    """Export allowlisted build, display, battery saver and emulator fields."""
    model = _value(info.get("modele_android"))
    brand = _value(info.get("marque_android"))
    build = _value(info.get("display_id"))
    revision = _value(info.get("incremental"))
    apps = []
    for app in info["emulators"]:
        pkg = app["paquet"]
        if pkg not in _NAMES:
            continue
        code = app.get("version_code")
        apps.append(dict(paquet=pkg, name=_NAMES[pkg], version=_value(app.get("version")),
                         version_code=code if type(code) is int and 0 <= code < 10**19 else None))
        if "abi" in app:
            apps[-1]["abi"] = _abi(app["abi"])
    ram = info.get("ram_totale_mio")
    return dict(schema="rp6-device-v1",
                ram_totale_mio=ram if type(ram) in (float, int) and 0 < ram <= 1048576 else None,
                lineage_version=_value(info.get("lineage_version"), _DEVICE),
                vendor_patch=patch_date(info.get("vendor_patch")), modele_android=model, marque_android=brand,
                rp6=_recognized(model, brand), version_android=_value(info.get("version_android")),
                display_id=build, incremental=revision, firmware=_build(build, revision),
                correctif_android=patch_date(info.get("correctif_android")),
                device=_value(info.get("device"), _DEVICE),
                fingerprint=_value(info.get("fingerprint"), _FINGERPRINT),
                display_mode=_checked_mode(info.get("display_mode")),
                low_power=info.get("low_power") if type(info.get("low_power")) is bool else None,
                emulators=apps)


def save(info, out, lang="en"):
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f'device-{time.strftime("%Y%m%d-%H%M%S")}-{uuid.uuid4().hex[:6]}.txt'
    files = [(path, report(info, lang)),
             (path.with_suffix(".json"), json.dumps(snapshot(info), indent=2, ensure_ascii=False))]
    created = []
    try:
        for target, content in files:
            with target.open("x", encoding="utf-8") as file:
                created.append(target)
                file.write(content + "\n")
    except OSError:
        for target in created:
            target.unlink(missing_ok=True)
        raise
    return path


def summary(result, lang="en"):
    """Human-readable observation metrics for either UI."""
    import telemetry
    context = "\n" + telemetry.summary(result, lang) if "thermique_max" in result else ""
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
                f"Cadence Android estimée · {cadence}\nLes FPS internes du jeu peuvent différer.{context}")
    return (f"Peak foreground PSS · {memory}\nAndroid exit codes · {exits}\n"
            f"Estimated Android frame rate · {cadence}\nIn-game FPS may differ.{context}")
