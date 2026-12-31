"""Offline RP6 Android 13 / 17 comparison of two inventories and linked trials.

The player confirms the physical console, memory variant, ROM provenance and
gameplay conditions. Neither Android version nor fingerprint establishes them.
"""
from __future__ import annotations

from dataclasses import replace
import re
from statistics import median

import benchmarks as bench
import device_rp6
import telemetry


_BUILD = ("modele_android", "marque_android", "version_android", "firmware", "correctif_android")
_HEAT = ("thermique", "thermique_cpu", "thermique_gpu")
_DEMO_DEVICE = "demo_rp6"


def _memory(value):
    # MemTotal excludes kernel reservations. This is only a plausibility check.
    return value is None or bench._number(value, 6144, 8192)


def _inventory(info, release, fr):
    invalid = (f"Choisir un inventaire RP6 complet sous Android {release}." if fr else
               f"Choose a complete Android {release} RP6 inventory.")
    try:
        apps = info["emulators"]
        clean = device_rp6.snapshot(info)
        if (clean != info or info["rp6"] is not True or info["version_android"] != release
                or not all(bench._text(info[key]) for key in (*_BUILD, "device"))
                or info["modele_android"].casefold() not in ("rp6", "retroid pocket 6")
                or info["marque_android"].casefold() not in ("retroid", "retroidpocket")
                or not info["fingerprint"] or not info["display_mode"] or type(info["low_power"]) is not bool
                or not _memory(info.get("ram_totale_mio"))
                or not apps or len({a["paquet"] for a in apps}) != len(apps)):
            raise ValueError
        return clean
    except (AttributeError, KeyError, TypeError, ValueError):
        raise ValueError(invalid) from None


def _context(info, report, trial, fr):
    p = trial.protocol
    app = next((a for a in info["emulators"] if a["paquet"] == p.package), None)
    if (report.get("rp6") is not True or any(report.get(k) != info[k] for k in _BUILD)
            or not app or app["version"] != p.version or app["version_code"] != p.build
            or report.get("display_mode") != info["display_mode"] or p.saver is not info["low_power"]):
        raise ValueError("Le diagnostic diffère de son inventaire. Vérifier la console, les versions et l’écran."
                         if fr else "Diagnostic and inventory differ. Check the console, builds and display.")
    if (p.demo != (info["device"].casefold() == _DEMO_DEVICE)
            or p.demo != info["firmware"].startswith("DEMO-RP6-")):
        raise ValueError("Séparer les exemples fictifs et les relevés réels." if fr else
                         "Keep demo inventories and runs separate from real data.")

    rows = report["mesures"]
    rendered = report.get("rendu_observe")
    renderer = p.process != p.package
    images = [row.get("noir") for row in rows if row.get("noir") is not None]
    if (report.get("erreur") != "" or report.get("jeu_valide") is not False
            or report.get("images_analysees") != len(images) or p.screen != bool(images)
            or any(type(image) is not bool for image in images)
            or report.get("retour_menu_possible") is not (False if rendered else None)
            or report.get("processus_rendu_perdu") is not (False if renderer else None)
            or any(s.get("visible") is not True or s.get("rendu_visible") is not rendered
                   or (renderer and s.get("processus_rendu_vu") is not True) for s in rows)
            or report.get("mesures_premier_plan") != len(rows)):
        raise ValueError("Vérifier le premier plan, les erreurs, les retours au menu et les captures demandées."
                         if fr else "Check foreground focus, errors, menu transitions and requested screen samples.")

    total = report.get("ram_totale_mio")
    pss = [s.get("PSS_Mio") for s in rows]
    if (not _memory(total) or (info.get("ram_totale_mio") is not None and info["ram_totale_mio"] != total)
            or any(s.get("MemTotal_Mio") != total for s in rows)
            or not all(bench._number(v, .01, total or 8192) for v in pss)
            or report.get("pss_premier_plan_echantillons") != len(pss)
            or report.get("pss_premier_plan_mediane_mio") != round(median(pss), 1)
            or any(not bench._number(s.get("MemAvailable_Mio"), 0, total or 8192) for s in rows)
            or trial.free != report.get("ram_disponible_premier_plan_min_mio")):
        raise ValueError("Mesures RAM ou PSS incomplètes ou incohérentes pour le modèle 8 Go." if fr else
                         "Incomplete or inconsistent RAM or PSS readings for the 8 GB model.")

    # bench.trial validated severity ranges, maxima and stable power flags.
    polls = [s["telemetrie"] for s in rows if "telemetrie" in s]
    peaks = tuple(report.get(k + "_max") for k in _HEAT)
    if (len(polls) < 2 or p.powered is None or p.charging is None or peaks[0] is None
            or any(report.get(k + "_echantillons") != (len(polls) if peak is not None else 0)
                   or any(r.get(k) != peak for r in polls) for k, peak in zip(_HEAT, peaks))):
        raise ValueError("Il faut au moins deux relevés stables de l’alimentation, de la charge et du niveau thermique."
                         if fr else "At least two stable power, charging and thermal readings are required.")
    return peaks, total is not None


def compare(before_info: dict, after_info: dict, before_reports: list[dict], after_reports: list[dict],
            settings: str, scene: str, revision: str, lang="en", *, charts=None) -> str:
    """Compare equally weighted runs. Never infer the ROM type from a release number."""
    fr = lang == "fr"
    old = _inventory(before_info, "13", fr)
    new = _inventory(after_info, "17", fr)
    if (old["lineage_version"] is not None
            or any("lineage" in old[k].casefold() for k in ("firmware", "fingerprint"))
            or (new["lineage_version"] is not None
                and not re.fullmatch(r"24\.[0-9]+(?:[-+._][A-Za-z0-9.+_-]+)?", new["lineage_version"]))):
        raise ValueError("Origine du système incohérente. Vérifier Android 13 d’origine et LineageOS 24.x sous Android 17."
                         if fr else "Conflicting OS markers. Check stock Android 13 and LineageOS 24.x on Android 17.")
    if (old["device"].casefold() != new["device"].casefold()
            or any(old[k] != new[k] for k in ("display_mode", "low_power"))
            or old["fingerprint"] == new["fingerprint"] or old["firmware"].casefold() == new["firmware"].casefold()):
        raise ValueError("Il faut deux versions distinctes sur la même RP6, avec écran et économiseur identiques."
                         if fr else "Use different builds on the same RP6 with identical display and battery saver settings.")
    if any(not isinstance(batch, list) or len(batch) < 3 for batch in (before_reports, after_reports)):
        raise ValueError("Choisir au moins trois essais indépendants par système." if fr else
                         "Choose at least three independent runs per Android version.")

    contexts = set()
    groups = []
    for info, batch in ((old, before_reports), (new, after_reports)):
        runs = []
        for report in batch:
            trial = bench.trial(report, settings, scene, revision, lang)
            contexts.add(_context(info, report, trial, fr))
            runs.append(trial)
        bench.check_group(runs, lang)
        groups.append(runs)
    before, after = groups
    p = before[0].protocol
    abis = [next(a.get("abi") for a in info["emulators"] if a["paquet"] == p.package)
            for info in (old, new)]
    if any(abi and abi != "arm64-v8a" for abi in abis):
        raise ValueError("Vérifie la même version ARM64 de l’émulateur sur les deux systèmes." if fr else
                         "Check the same ARM64 emulator build is installed on both systems.")
    # Normalize only version fields and verified aliases. check_group still
    # enforces physical device and game keys, demo status and unique run IDs.
    aligned = replace(after[0].protocol, model=p.model, firmware=p.firmware, android=p.android, patch=p.patch)
    bench.check_group([*before, *(replace(t, protocol=aligned) for t in after)], lang)
    if len(contexts) != 1:
        raise ValueError("Les niveaux thermiques ou les relevés RAM diffèrent entre les essais." if fr else
                         "Thermal levels or RAM coverage differ between runs.")
    peaks, _ = contexts.pop()

    lines = []
    if p.demo:
        lines.append("DÉMO · Mesures fictives. Aucun test sur console." if fr else
                     "DEMO · Synthetic readings. No console test.")
    if None in abis:
        lines.append("ABI inconnue. Vérifie manuellement la version ARM64." if fr else
                     "Unknown ABI. Confirm the ARM64 version manually.")
    if any(old[k] != new[k] for k in ("modele_android", "marque_android")):
        lines.append("Attention · La marque ou le modèle utilise une autre appellation reconnue de la RP6."
                     if fr else "Warning · The brand or model changed to another recognized RP6 alias.")
    lines.extend([
        "RP6 · Android 13 → Android 17",
        f"{p.package} · {p.version} ({p.build}) · {p.seconds} s",
        f"{p.scene} · {p.revision} · {before[0].settings}",
        bench._power_note(vars(p), fr),
        ("Niveaux thermiques" if fr else "Thermal levels") + " · " +
        " · ".join(f"{key} {level}/6" for key, level in zip(("Android", "CPU", "GPU"), peaks)
                   if level is not None),
    ])
    for info, runs in ((old, before), (new, after)):
        lines.append(f'Android {info["version_android"]} · {info["firmware"]} · {info["correctif_android"]} · n={len(runs)}')
    marker = new["lineage_version"] or ("indisponible" if fr else "unavailable")
    lines.append(f"Android 17 · ro.lineage.version · {marker}")
    lines.extend(["", "Médianes [min – max] · écart Android 17 − Android 13" if fr else
                  "Medians [min – max] · difference Android 17 − Android 13"])

    def metric(field, title, unit):
        a, b = ([getattr(t, field) for t in runs] for runs in groups)
        if charts is not None:
            charts.append((title, unit, tuple(a), tuple(b)))
        ranges = [f"{median(v):g} [{min(v):g} – {max(v):g}]" for v in (a, b)]
        line = f"{title} ({unit}) · {ranges[0]} → {ranges[1]} ({median(b) - median(a):+.3f})"
        if max(min(a), min(b)) <= min(max(a), max(b)):
            line += " · plages superposées" if fr else " · ranges overlap"
        lines.append(line)

    source = bench._timing_source(before + after)
    # The longest five percent of intervals alone must fit the sampled
    # duration. Allow for rounding to milliseconds in exported diagnostics.
    if source and any((r["cadence_intervalles"] // 20 + 1) * (r["cadence_p95_ms"] - .005)
                      > r["cadence_duree_s"] * 1000 + .5 for r in before_reports + after_reports):
        source = None
    if source:
        metric("p95", ("Intervalles Android P95" if fr else "Android P95 intervals") + " · " + source, "ms")
    else:
        lines.append("Cadence Android indisponible ou non comparable. Mémoire uniquement." if fr else
                     "Android timing unavailable or incompatible. Memory only.")
    unit = "Mio" if fr else "MiB"
    metric("peak", "Pic PSS au premier plan" if fr else "Peak foreground PSS", unit)
    metric("free", "RAM disponible minimale" if fr else "Minimum available RAM", unit)
    lines += [
        "Ces écarts ne prouvent ni un effet du système ni une variation des FPS du jeu ou de l’autonomie."
        if fr else "These differences cannot establish an OS effect or a change in game FPS or battery life.",
        "L’origine de la ROM, la variante 8 Go et les conditions de jeu reposent sur les déclarations du joueur."
        if fr else "ROM provenance, the 8 GB variant and gameplay conditions rely on player confirmation.",
    ]
    return "\n".join(lines)


def demo_inputs():
    """Fresh, entirely fictional inputs. Inventory labels use the v1 allowlist."""
    package = "org.ppsspp.ppsspp"

    def snapshot(version):
        return device_rp6.snapshot(dict(
            modele_android="Retroid Pocket 6", marque_android="Retroid", device=_DEMO_DEVICE,
            version_android=version, display_id=f"DEMO-RP6-{version}", incremental=f"DEMO{version}",
            fingerprint=f"demo/rp6/{_DEMO_DEVICE}:{version}/DEMO/{version}:user/test-keys",
            correctif_android="2026-01-05" if version == "13" else "2026-08-05",
            lineage_version="24.0-DEMO" if version == "17" else None,
            display_mode=dict(width=1920, height=1080, hz=60.0), low_power=False, ram_totale_mio=7168,
            emulators=[dict(paquet=package, version="DEMO.1", version_code=100, abi="arm64-v8a")]))

    def report(info, n, peak, p95):
        rows = []
        for second in range(0, 60, 4):
            row = dict(s=second, actif=True, visible=True, rendu_visible=True, processus_rendu_vu=None,
                       pss_cible=package, PSS_Mio=peak - second, MemAvailable_Mio=3100 - peak + second,
                       MemTotal_Mio=7168, noir=None)
            if second % 12 == 0:
                row["telemetrie"] = dict(thermique=0, thermique_cpu=None, thermique_gpu=None,
                                         alimentation_externe=True, batterie_en_charge=True,
                                         batterie_c=32 + second / 40, batterie_pct=60.0)
            rows.append(row)
        return dict(
            **{k: info[k] for k in _BUILD}, rp6=True, display_mode=info["display_mode"].copy(),
            low_power=False, demo=True, essai="DEMO", jeu_valide=False,
            run_id=f"{n:032x}", game_key="c"*32, device_key="b"*32,
            paquet=package, version="DEMO.1", version_code=100, abi="arm64-v8a",
            etat_observation="observe", interrompu=False, lancement_demande=True,
            lancement_accepte=True, deja_au_premier_plan=False, premier_plan_observe=True,
            retour_menu_possible=False, rendu_observe=True, processus_rendu_observe=None,
            processus_rendu_perdu=None, codes_sortie_android=[], codes_sortie_rendu=[],
            erreur="", historique_accessible=True, analyse_images=False, images_analysees=0,
            duree_demandee_s=60, duree_observee_s=60, mesures_premier_plan=len(rows), mesures=rows,
            pss_premier_plan_echantillons=len(rows), pss_premier_plan_mediane_mio=peak - 28,
            pss_premier_plan_max_mio=peak, ram_disponible_premier_plan_min_mio=3100 - peak,
            ram_totale_mio=7168, pss_max_mio=peak, ram_disponible_min_mio=3100 - peak,
            cadence_source="SurfaceFlinger", cadence_ips=50, cadence_intervalles=750,
            cadence_duree_s=15, cadence_p95_ms=p95, **telemetry.metrics(rows))

    old, new = snapshot("13"), snapshot("17")
    a = [report(old, i, peak, p95) for i, (peak, p95) in enumerate(((790, 26), (850, 23), (820, 24)), 1)]
    b = [report(new, i, peak, p95) for i, (peak, p95) in enumerate(((800, 27), (870, 24), (830, 25)), 4)]
    return old, new, a, b
