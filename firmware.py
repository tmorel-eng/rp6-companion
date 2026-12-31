"""Offline comparison of allowlisted USB inventories and AOSP text metadata."""
from __future__ import annotations

import json
from pathlib import Path

import device_rp6
import ota_info


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


def load_snapshot(path, lang="en"):
    """Reject ambiguous, oversized or non-inventory files without echoing their contents."""
    try:
        path = Path(path)
        if path.is_symlink() or not path.is_file():
            raise ValueError
        with path.open("rb") as stream:
            raw = stream.read(65537)
        if len(raw) > 65536:
            raise ValueError
        info = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique)
        if not isinstance(info, dict) or type(info["rp6"]) is not bool or not isinstance(info["emulators"], list):
            raise ValueError
        # Early v1 inventories predate these optional readings.
        info.setdefault("display_mode", None)
        info.setdefault("low_power", None)
        for field in ("ram_totale_mio", "lineage_version", "vendor_patch"):
            info.setdefault(field, None)
        if isinstance(info.get("ram_totale_mio"), bool):
            raise ValueError
        apps = info["emulators"]
        if len({a["paquet"] for a in apps}) != len(apps) or device_rp6.snapshot(info) != info:
            raise ValueError
        return info
    except (ValueError, KeyError, TypeError, RecursionError, OSError):
        raise ValueError("Choisir un inventaire device-*.json créé par la détection USB." if lang == "fr" else
                         "Choose a device-*.json inventory created by USB detection.") from None


def _retest(fr):
    if fr:
        return [
            "", "Essais à refaire après une mise à jour",
            "1. Vérifie les deux sticks, les gâchettes L2/R2, les vibrations, l’orientation et la sortie TV.",
            "2. Vérifie l’accès à la microSD, le son et le chargement d’une copie de sauvegarde.",
            "3. Rejoue la même scène avec les mêmes réglages et le même mode de performance.",
            "   Compare la cadence dans le jeu, la mémoire PSS et les interruptions après compilation.",
        ]
    return [
        "", "Retest after an update",
        "1. Check both sticks, analog L2/R2, vibration, orientation and TV output.",
        "2. Check microSD access, audio and loading a backup copy of a save.",
        "3. Replay the same scene with the same settings and performance mode.",
        "   Compare in-game FPS, PSS memory and interruptions after compilation.",
    ]


def _patch_warning(old, new, fr):
    if old and new and new < old:
        return ["Alerte · La date du second correctif de sécurité est antérieure." if fr else
                "Warning · The second security patch date is older."]
    return []


def compare_ota(snapshot_path, ota_path, lang="en"):
    """Display each declared precondition independently, without deriving eligibility."""
    info = load_snapshot(snapshot_path, lang)
    fields = ota_info.inspect(ota_path, lang)
    fr = lang == "fr"
    missing = "indisponible" if fr else "unavailable"
    lines = ["Inventaire USB → Prérequis OTA" if fr else "USB inventory → OTA requirements"]
    if not info["rp6"]:
        lines.append("Modèle Retroid Pocket 6 non confirmé." if fr else "Retroid Pocket 6 model unconfirmed.")
    checks = [
        ("device", "pre-device", "Nom de code" if fr else "Device codename"),
        ("incremental", "pre-build-incremental", "Révision requise" if fr else "Required revision"),
        ("fingerprint", "pre-build", "Empreinte requise" if fr else "Required fingerprint"),
    ]
    mismatch = False
    for key, prerequisite, title in checks:
        current, required = info[key], fields.get(prerequisite)
        if required is None:
            status = "non déclaré" if fr else "not declared"
        elif current is None:
            status = "indéterminé" if fr else "unknown"
        elif current in required.split("|"):
            status = "correspondance" if fr else "match"
        else:
            status = "écart" if fr else "mismatch"
            mismatch = True
        lines.append(f"{title}  ·  {status}  ·  {current or missing} → {required or missing}")
    if mismatch:
        lines.append("Attention · Au moins un prérequis déclaré ne correspond pas." if fr else
                     "Warning · At least one declared requirement differs.")
    elif any(not info[key] or name not in fields for key, name, _ in checks):
        lines.append("Comparaison partielle des prérequis." if fr else "Partial comparison of requirements.")
    lines.extend(["", "Cible déclarée" if fr else "Declared target"])
    patch = info["correctif_android"]
    lines.append(("Correctif actuel" if fr else "Current security patch") + "  ·  " + (patch or missing))
    for key in ota_info.LABELS:
        if key.startswith("post-") or (key in fields and not key.startswith("pre-")):
            lines.append(ota_info.field(key, fields.get(key, missing), lang))
    lines.extend(_patch_warning(patch, fields.get("post-security-patch-level"), fr))
    lines.append("La conservation des données reste incertaine, même sans alerte." if fr else
                 "Data preservation is uncertain even without a warning.")
    lines.append("Métadonnées déclaratives. Signature, variante 8 Go et compatibilité non vérifiées. "
                 "Aucune installation. Consulte les consignes officielles de Retroid." if fr else
                 "Declared metadata only. Signature, 8 GB variant and compatibility unverified. "
                 "Nothing installed. Check Retroid’s official guidance.")
    return "\n".join(lines + _retest(fr))


def _change(before, after, keys, fr):
    """Report differences only for pairs of observed values."""
    pairs = [(before[key], after[key]) for key in keys]
    if any(a is not None and b is not None and a != b for a, b in pairs):
        return "modifié" if fr else "changed"
    if any(None in pair for pair in pairs):
        return "indéterminé" if fr else "unknown"
    return "identique" if fr else "unchanged"


def compare_snapshots(before_path, after_path, lang="en"):
    before = load_snapshot(before_path, lang)
    after = load_snapshot(after_path, lang)
    fr = lang == "fr"
    missing = "indisponible" if fr else "unavailable"
    lines = ["Inventaires USB · Avant → Après" if fr else "USB inventories · Before → After"]
    if any(before[k] and after[k] and before[k] != after[k]
           for k in ("modele_android", "marque_android", "device")):
        lines.append("Attention · Modèle, marque ou nom de code différent. Vérifie les deux fichiers." if fr else
                     "Warning · Model, brand or codename mismatch. Check both files.")
    if not all(s["rp6"] and s["device"] for s in (before, after)):
        lines.append("Modèle RP6 ou nom de code non confirmé." if fr else "RP6 model or codename unconfirmed.")
    lines.append("Les fichiers ne permettent pas de vérifier qu’il s’agit de la même console." if fr else
                 "These files cannot confirm that both inventories came from the same console.")
    for key, en, french in (
        ("modele_android", "Model", "Modèle"), ("marque_android", "Brand", "Marque"),
        ("device", "Device codename", "Nom de code"), ("version_android", "Android", "Android"),
        ("lineage_version", "LineageOS property", "Propriété LineageOS"),
        ("vendor_patch", "Vendor security patch", "Correctif fournisseur"),
        ("ram_totale_mio", "Usable RAM (MiB)", "RAM utilisable (Mio)"),
        ("firmware", "Firmware build", "Version du micrologiciel"),
        ("fingerprint", "Build fingerprint", "Empreinte de compilation"),
        ("correctif_android", "Security patch", "Correctif de sécurité"),
    ):
        keys = ("display_id", "incremental") if key == "firmware" else (key,)
        status = _change(before, after, keys, fr)
        lines.append(f"{french if fr else en}  ·  {status}  ·  {before[key] or missing} → {after[key] or missing}")
    lines.extend(_patch_warning(before["correctif_android"], after["correctif_android"], fr))
    lines.extend(["", "Relevés au moment de la détection" if fr else "Readings at detection time"])
    newer = device_rp6.observations(after, lang)
    for key, (title, value) in device_rp6.observations(before, lang).items():
        status = _change(before, after, (key,), fr)
        lines.append(f"{title}  ·  {status}  ·  {value} → {newer[key][1]}")
    lines.append(device_rp6.display_note(lang))
    lines.extend(["", "Émulateurs reconnus" if fr else "Recognized emulators"])

    def version(app):
        if not app:
            return "—"
        code = app["version_code"]
        return f'{app["version"] or missing} ({missing if code is None else code})'

    old, new = ({a["paquet"]: a for a in s["emulators"]} for s in (before, after))
    for pkg in sorted(old.keys() | new.keys()):
        a, b = old.get(pkg), new.get(pkg)
        if not a:
            status = "visible après seulement" if fr else "only visible after"
        elif not b:
            status = "visible avant seulement" if fr else "only visible before"
        else:
            status = _change(a, b, ("version", "version_code"), fr)
        lines.append(f'{(b or a)["name"]}  ·  {status}  ·  {version(a)} → {version(b)}  ·  {pkg}')
    if not old and not new:
        lines.append("Aucun paquet reconnu visible." if fr else "No recognized packages visible.")
    lines.append("Un même paquet peut désigner plusieurs variantes. Un écart n’en indique pas la cause." if fr else
                 "Forks may share a package name. These differences do not establish cause.")
    return "\n".join(lines + _retest(fr))
