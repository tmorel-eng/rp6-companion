"""Read-only checks for a two-OS experiment. Reports contain no serial or file paths."""
from __future__ import annotations

import json
import os
from pathlib import Path
import uuid

import firmware
import os_page
import os_trials
import sync_sd


def _index(root, stop):
    """Reject linked, shared or changing files. Requires a quiet local directory."""
    entries = {}
    volume = sync_sd._identity(root)
    for path in sync_sd._files(root, volume[0], stop):
        data = sync_sd._stat(path, False)
        if data.st_nlink != 1:
            sync_sd._unsafe(path)
        key = path.relative_to(root)
        entries[key.as_posix()] = (data.st_dev, data.st_ino, data.st_size, data.st_mtime_ns)
    return entries


def verify_copies(source, backup, lang="en", stop=lambda: False):
    """Audit the bytes of two existing save exports. Never create or repair files."""
    fr = lang == "fr"
    try:
        roots = [sync_sd._root(v) for v in (source, backup)]
        a, b = roots
        if a.is_relative_to(b) or b.is_relative_to(a) or os.path.samefile(a, b):
            raise ValueError
        volumes = [sync_sd._identity(p) for p in roots]
        first, second = (_index(p, stop) for p in roots)
        common = first.keys() & second.keys()
        if not first or not any(v[2] for v in first.values()):
            return ("Export vide. Aucune sauvegarde vérifiable." if fr else
                    "Empty export. No save data to verify.")
        changed = []
        for name in sorted(common):
            relative = Path(name)
            if first[name][:2] == second[name][:2]:
                raise ValueError
            digests = [sync_sd._digest(sync_sd._checked_path(p, v, relative), stop)
                       for p, v in zip(roots, volumes)]
            if digests[0] != digests[1]:
                changed.append(name)
        for p, v, index in zip(roots, volumes, (first, second)):
            if sync_sd._identity(p) != v or _index(p, stop) != index:
                raise ValueError
    except InterruptedError:
        raise
    except (OSError, ValueError, RecursionError):
        raise ValueError("Utilise deux dossiers locaux distincts et stables, sans liens ni jonctions."
                         if fr else "Use separate, stable local folders without links or junctions.") from None
    diff = [(("Manquants" if fr else "Missing"), sorted(first.keys() - common)),
            (("Modifiés" if fr else "Changed"), changed),
            (("En plus" if fr else "Additional"), sorted(second.keys() - common))]
    count = len(common) - len(changed)
    lines = [("Fichiers identiques" if fr else "Identical files") + f" · {count} / {len(first)}  (SHA-256)"]
    for title, items in diff:
        if items:
            lines += [f"{title} · {len(items)}", *("   " + item for item in items[:10])]
            if len(items) > 10:
                lines.append("   …")
    if any(items for title, items in diff):
        lines.append("Les deux dossiers diffèrent." if fr else "The two folders differ.")
    else:
        lines.append("Les contenus des fichiers correspondent." if fr else "File contents match.")
    if volumes[0][0] == volumes[1][0]:
        lines.append("Même volume détecté. Prévois une copie sur un autre support." if fr else
                     "Same volume detected. Keep a copy on a separate drive.")
    lines.append("Lecture seule. Vérifie que chaque émulateur a tout exporté, puis teste le chargement "
                 "d’une copie. Cette vérification ne restaure pas Android." if fr else
                 "Read only. Check each emulator exported all saves and try loading a copy. "
                 "This check cannot restore Android.")
    return "\n".join(lines)


def _reject_constant(_):
    raise ValueError


def _diagnostic(path, lang):
    try:
        path = Path(path)
        if path.is_file() and not path.is_symlink():
            with path.open("rb") as f:
                raw = f.read(2 * 1024**2 + 1)
            if len(raw) <= 2 * 1024**2:
                obj = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=firmware._unique,
                                 parse_constant=_reject_constant)
                if isinstance(obj, dict) and obj.get("demo") is False:
                    return obj
    except (OSError, TypeError, RecursionError, ValueError):
        pass
    raise ValueError("Choisis un diagnostic réel et valide de 2 Mio au maximum." if lang == "fr" else
                     "Choose a valid real diagnostic up to 2 MiB.")


def export(folder, lang, *, demo=False, baseline=None, target=None, batches=None,
           settings="", scene="", revision="", confirmed=False, stop=lambda: False):
    """Build a lab notebook with either a checklist, a demo or paired real runs."""
    if lang not in ("fr", "en"):
        raise ValueError("Invalid language")
    fr = lang == "fr"
    if (demo and any(x is not None for x in (baseline, target, batches))
            or ((batches is None) != (target is None)) or (target is not None and baseline is None)):
        raise ValueError("Sépare la simulation et les essais réels." if fr else "Keep demo and real trials separate.")
    before = after = result = None
    charts = []
    if demo:
        before, after, a, b = os_trials.demo_inputs()
        result = os_trials.compare(before, after, a, b, "Vulkan 1×", "Pont" if fr else "Bridge", "1.0", lang, charts=charts)
    elif baseline is not None:
        before = firmware.load_snapshot(baseline, lang)
        if (not before["rp6"] or before["version_android"] != "13" or before["lineage_version"]
                or any("lineage" in (before[k] or "").lower() for k in ("firmware", "fingerprint"))
                or before["device"] == "demo_rp6" or (before["firmware"] or "").startswith("DEMO-RP6-")
                or (before["ram_totale_mio"] is not None and not 6144 <= before["ram_totale_mio"] <= 8192)):
            raise ValueError("Vérifie l’inventaire de départ de la RP6 8 Go sous Android 13 Retroid." if fr else
                             "Check the starting RP6 8 GB inventory on Retroid Android 13.")
        if target is not None:
            if (confirmed is not True or len(batches) != 2 or not all(3 <= len(x) <= 12 for x in batches)):
                raise ValueError("Confirme les conditions et choisis 3 à 12 essais par système." if fr else
                                 "Confirm conditions and select 3 to 12 runs per system.")
            after = firmware.load_snapshot(target, lang)
            readings = []
            for group in batches:
                runs = []
                for path in group:
                    sync_sd._cancel(stop)
                    runs.append(_diagnostic(path, lang))
                readings.append(runs)
            result = os_trials.compare(before, after, *readings, settings, scene, revision, lang, charts=charts)
    sync_sd._cancel(stop)
    html = os_page.render(before, after, result, demo, lang, charts)
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    file = out / (("demo-" if demo else "") + f"android-{lang}-{uuid.uuid4().hex[:12]}.html")
    with file.open("x", encoding="utf-8") as f:
        f.write(html)
    return file
