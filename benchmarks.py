"""Offline, single-game comparison of user-labelled USB observations.

These are untrusted local records, not launch instructions. Settings, scene
and loaded game update are player declarations. The device never gets written.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import json
from pathlib import Path
import re
from statistics import median

import diagnostic_usb as usb
import device_rp6


@dataclass(frozen=True)
class Protocol:
    demo: bool
    game_key: str
    revision: str
    scene: str
    device_key: str
    model: str
    firmware: str
    android: str | None
    patch: str | None
    package: str
    version: str
    build: int
    seconds: int
    screen: bool
    guided: bool
    process: str
    panel: tuple[int, int, float] | None = None
    saver: bool | None = None
    powered: bool | None = None
    charging: bool | None = None
    thermal_known: tuple[bool, ...] = (False, False, False)


@dataclass(frozen=True)
class Trial:
    protocol: Protocol
    run_id: str
    settings: str
    peak: float
    free: float | None
    source: str | None
    p95: float | None
    label: str


def read(path, lang="en"):
    """Read one bounded, regular diagnostic file. No report paths are followed."""
    p = Path(path)
    try:
        limit = 2 * 1024**2
        if not p.is_symlink() and p.is_file() and p.stat().st_size <= limit:
            with p.open("rb") as f:
                data = f.read(limit + 1)
            report = json.loads(data) if len(data) <= limit else None
            if isinstance(report, dict):
                return report
    except (OSError, ValueError, RecursionError):
        pass
    raise ValueError("Choisir un diagnostic JSON local valide (2 Mio maximum)." if lang == "fr"
                     else "Choose a valid local JSON diagnostic (maximum 2 MiB).")


def _text(value):
    return (isinstance(value, str) and 0 < len(value.strip()) <= 256 and value.isprintable()
            and value.strip().casefold() not in {"unknown", "null", "none", "?", "inconnu", "n/a"})


def _number(value, low=0, high=10**6):
    return type(value) in (float, int) and low <= value <= high


def _conditions(report, focused, fr):
    """Treat unavailable readings as a separate protocol, including 3.2 files."""
    invalid = ("Télémétrie invalide ou alimentation variable. Refaire cet essai." if fr else
               "Invalid telemetry or changing power conditions. Repeat this run.")
    samples = [s["telemetrie"] for s in focused if "telemetrie" in s]
    if not all(isinstance(s, dict) for s in samples):
        raise ValueError(invalid)
    known = []
    for key in ("thermique", "thermique_cpu", "thermique_gpu"):
        peak = report.get(key + "_max")
        values = [s[key] for s in samples if s.get(key) is not None]
        if any(type(v) is not int or not 0 <= v <= 6 for v in [peak, *values] if v is not None):
            raise ValueError(invalid)
        if any(v >= 3 for v in [peak, *values] if v is not None):
            raise ValueError("Limitation thermique sévère ou supérieure. Laisser refroidir puis refaire l’essai."
                             if fr else "Severe or higher thermal throttling. Let the device cool and repeat the run.")
        if samples and peak != max(values, default=None):
            raise ValueError(invalid)
        known.append(peak is not None)
    flags = []
    for key in ("alimentation_externe", "batterie_en_charge"):
        flag = report.get(key)
        values = [s.get(key) for s in samples]
        if any(type(v) is not bool for v in [flag, *values] if v is not None):
            raise ValueError(invalid)
        if samples and any(v is not flag for v in values):
            raise ValueError(invalid)
        flags.append(flag)
    if flags == [False, True]:
        raise ValueError(invalid)
    mode = device_rp6._checked_mode(report.get("display_mode"))
    saver = report.get("low_power")
    if ((report.get("display_mode") is not None and not mode) or
            (saver is not None and type(saver) is not bool)):
        raise ValueError(invalid)
    panel = (mode["width"],mode["height"],round(mode["hz"],2)) if mode else None
    return dict(powered=flags[0], charging=flags[1], thermal_known=tuple(known), panel=panel, saver=saver)


def trial(report, settings, scene, revision, lang="en"):
    """Validate a clean run before admitting any metrics to the comparison."""
    fr = lang == "fr"
    if not all(_text(v) for v in (settings, scene, revision)):
        raise ValueError("Indiquer les réglages, la scène et la version du jeu." if fr else
                         "Enter the applied settings, scene and game revision.")
    d = report if isinstance(report, dict) else {}
    if not all(isinstance(d.get(k), str) and re.fullmatch("[a-f0-9]{32}", d[k])
               for k in ("run_id", "game_key", "device_key")) or type(d.get("demo")) is not bool:
        raise ValueError("Choisir un diagnostic lié ou une série USB de la version 3.2 ou ultérieure." if fr else
                         "Choose a linked diagnostic or guided USB observation from 3.2 or newer.")
    if (not all(_text(d.get(k)) for k in ("modele_android", "firmware", "paquet", "version"))
            or any(d.get(k) is not None and not _text(d[k]) for k in ("version_android", "correctif_android"))
            or not re.fullmatch(usb.PATTERN, d["paquet"]) or type(d.get("version_code")) is not int
            or d["version_code"] < 0):
        raise ValueError("Modèle, firmware ou version de l’émulateur manquant." if fr else
                         "Missing model, firmware or emulator build.")
    guided = d.get("lancement_demande")
    render = d.get("rendu_observe")
    renderer = usb._render_process(d["paquet"])
    if (d.get("etat_observation") != "observe" or d.get("interrompu") is not False
            or d.get("premier_plan_observe") is not True or d.get("historique_accessible") is not True
            or d.get("codes_sortie_android") != [] or d.get("codes_sortie_rendu") != []
            or d.get("erreur") or d.get("processus_rendu_perdu") or d.get("retour_menu_possible")
            or (renderer and (render is not True or d.get("processus_rendu_observe") is not True))
            or type(guided) is not bool or (render is not None and render is not True)
            or (guided and (d.get("lancement_accepte") is not True or render is not True
                            or d.get("deja_au_premier_plan") is not False))
            or (not guided and d.get("lancement_accepte") is not None)):
        raise ValueError("Essai non concluant ou incident. Vérifier le diagnostic avant de comparer." if fr else
                         "Inconclusive run or incident. Review the diagnostic before comparing.")
    seconds = d.get("duree_demandee_s")
    samples = d.get("mesures")
    if (type(seconds) is not int or not 15 <= seconds <= 1800 or type(d.get("analyse_images")) is not bool
            or not isinstance(samples, list) or not all(isinstance(s, dict) for s in samples)):
        raise ValueError("Durée ou mesures invalides." if fr else "Invalid duration or samples.")
    focused = [s for s in samples if s.get("visible") is True
               and (render is None or s.get("rendu_visible") is True)]
    # Guided launches can spend time in a launcher before the timed activity.
    # Measure only the foreground process of interest, especially aPS3e :emu.
    target = renderer or d["paquet"]
    times = [s.get("s") for s in focused]
    elapsed = d.get("duree_observee_s")
    peaks = [s.get("PSS_Mio") for s in focused if s.get("PSS_Mio") is not None]
    free = [s.get("MemAvailable_Mio") for s in focused if _number(s.get("MemAvailable_Mio"))]
    if (len(peaks) < 3 or not all(_number(p, .01) for p in peaks)
            or not all(s.get("pss_cible") == target and s.get("actif") is True for s in focused)
            or not _number(elapsed, seconds, 2200) or not all(_number(t, 0, elapsed) for t in times)
            or any(t >= u for t, u in zip(times, times[1:]))
            or not seconds - 1 <= elapsed - times[0] <= seconds + 10
            or times[-1] - times[0] < seconds * .5
            or not _number(d.get("pss_premier_plan_max_mio")) or d["pss_premier_plan_max_mio"] != max(peaks)):
        raise ValueError("Il faut un essai complet et au moins trois mesures PSS au premier plan." if fr else
                         "A full run with at least three foreground PSS samples is required.")

    source = d.get("cadence_source")
    p95 = d.get("cadence_p95_ms")
    count = d.get("cadence_intervalles")
    span = d.get("cadence_duree_s")
    # Short Android buffers are partial samples. Do not rank sparse traces.
    if not (source in ("gfxinfo", "SurfaceFlinger") and _number(p95, .01, 60000)
            and type(count) is int and count >= 60
            and _number(span, seconds / 5, seconds + 10) and count <= 500 * span):
        source = p95 = None
    protocol = Protocol(d["demo"], d["game_key"], revision.strip(), scene.strip(), d["device_key"],
                        d["modele_android"], d["firmware"], d.get("version_android"), d.get("correctif_android"),
                        d["paquet"], d["version"], d["version_code"],
                        seconds, d["analyse_images"], guided, target, **_conditions(d, focused, fr))
    label = d["essai"] if _text(d.get("essai")) else ""
    return Trial(protocol, d["run_id"], " ".join(settings.split()), max(peaks), min(free, default=None),
                 source, p95, label)


def check_group(trials, lang="en"):
    """Also used before adding another batch of files in the dialog."""
    if len({t.run_id for t in trials}) != len(trials):
        raise ValueError("Un même essai a été ajouté plusieurs fois." if lang == "fr" else
                         "The same run was added more than once.")
    if len({t.protocol for t in trials}) > 1:
        raise ValueError("Ne pas mélanger démo et essais réels. Vérifier le jeu, la scène, l’appareil, "
                         "les versions, le mode d’écran, l’économiseur, l’alimentation, la télémétrie, la durée et les modes de lancement et de capture." if lang == "fr" else
                         "Keep demo and real tests separate. Check game, scene, device, versions, "
                         "display mode, battery saver, power, telemetry, duration, launch and screen sampling modes.")


def _timing_source(trials):
    sources = {t.source for t in trials}
    return trials[0].source if len(sources) == 1 else None


def compare(trials, lang="en"):
    """Use one metric for the entire cohort. Each independent run gets one vote."""
    trials = list(trials)
    check_group(trials, lang)
    groups = {}
    for t in trials:
        groups.setdefault(t.settings.casefold(), []).append(t)
    if len(groups) < 2:
        raise ValueError("Ajouter au moins deux réglages différents." if lang == "fr" else
                         "Add at least two different settings.")
    p = trials[0].protocol
    timing = _timing_source(trials) is not None
    rows = []
    for group in groups.values():
        values = [t.p95 if timing else t.peak for t in group]
        rows.append(dict(settings=group[0].settings, runs=len(group), run_ids=[t.run_id for t in group],
                         value=round(median(values), 3), low=min(values), high=max(values),
                         peak_pss_mib=median(t.peak for t in group),
                         min_free_mib=median(t.free for t in group) if all(t.free is not None for t in group) else None))
    baseline = rows[0]
    rows.sort(key=lambda r: r["value"])
    for i, row in enumerate(rows):
        row["rank"] = i + 1 if not i or row["value"] != rows[i-1]["value"] else rows[i-1]["rank"]
        row["delta"] = round(row["value"] - baseline["value"], 3)
    return dict(schema=1, demo=p.demo, gameplay_tested=False, scene=p.scene, revision=p.revision,
                first_test=trials[0].label,
                game_key=p.game_key, model=p.model, firmware=p.firmware, android=p.android,
                patch=p.patch, package=p.package, powered=p.powered, charging=p.charging,
                thermal_known=list(p.thermal_known), panel=p.panel, saver=p.saver,
                version=p.version, build=p.build, seconds=p.seconds, screen=p.screen, guided=p.guided,
                metric="p95_ms" if timing else "peak_pss_mib", source=trials[0].source if timing else None,
                baseline=baseline["settings"], ranking=rows, repeated=all(r["runs"] >= 3 for r in rows),
                overlap=any(rows[0]["high"] >= r["low"] for r in rows[1:]))


def _power_note(result, fr):
    labels = ("non", "oui") if fr else ("no", "yes")
    missing = "inconnue" if fr else "unknown"
    power = labels[result["powered"]] if type(result.get("powered")) is bool else missing
    charging = labels[result["charging"]] if type(result.get("charging")) is bool else missing
    saver = labels[result["saver"]] if type(result.get("saver")) is bool else missing
    panel = f'{result["panel"][2]} Hz' if result.get("panel") else "—"
    return (f"Alimentation externe · {power} · Charge · {charging} · Écran · {panel} · Économiseur · {saver}" if fr else
            f"External power · {power} · Charging · {charging} · Panel · {panel} · Battery saver · {saver}")


def format_result(result, lang="en"):
    fr = lang == "fr"
    timing = result["metric"] == "p95_ms"
    unit = "ms" if timing else ("Mio" if fr else "MiB")
    lines = []
    if result["demo"]:
        lines.append("DÉMO · Mesures fictives" if fr else "DEMO · Synthetic samples")
    if result["first_test"]:
        lines.append(("Premier essai · " if fr else "First test · ") + result["first_test"])
    lines.append(f'{result["model"]} · {result["package"]} {result["version"]} ({result["build"]}) · '
                 f'{result["seconds"]} s · {result["scene"]} · {result["revision"]}')
    if not result["demo"]:
        lines.append(_power_note(result, fr))
    if timing:
        lines.append(("Intervalles Android, 95e centile médian, plus court en premier" if fr else
                      "Android frame intervals, median 95th percentile, shortest first") + f' ({result["source"]})')
    else:
        lines.append("Rendu Android non comparable. Mémoire seule, pic PSS médian croissant." if fr else
                     "Android timing not comparable. Memory only, lowest median peak PSS first.")
    lines.append(("Écart par rapport à " if fr else "Change from ") + result["baseline"])
    precision = 3 if timing else 2
    for row in result["ranking"]:
        lines.append(f'{row["rank"]}. {row["settings"]}  (n={row["runs"]})   {row["value"]:.{precision}f} {unit} '
                     f'({row["delta"]:+.{precision}f})   [{row["low"]:g} – {row["high"]:g}]'
                     + (f'   PSS {row["peak_pss_mib"]:.1f} ' + ("Mio" if fr else "MiB") if timing else ""))
    if not result["repeated"]:
        lines.append("Résultat provisoire. Viser trois essais par réglage en alternance." if fr else
                     "Tentative. Alternate settings for at least three runs each.")
    if result["overlap"]:
        lines.append("Les plages se recoupent. Aucun avantage net." if fr else
                     "Ranges overlap. No clear advantage.")
    elif result["repeated"] and timing and not result["demo"]:
        lines.append(("À vérifier en partie · " if fr else "Try in play first · ") + result["ranking"][0]["settings"])
    lines.append("Ces échantillons Android ne mesurent pas les FPS du jeu. Vérifier fluidité, son et commandes." if fr else
                 "Android samples cannot establish game FPS. Check smoothness, sound and controls in play.")
    return "\n".join(lines)


def example():
    """Entirely synthetic memory comparison, kept separate from real sessions."""
    runs = []
    for i, peak in enumerate((850, 710, 820, 730, 810, 720)):
        package = "example.demo"
        report = dict(demo=True, run_id=f"{i:032x}", game_key="a"*32, device_key="b"*32,
                      modele_android="Demo", firmware="Sample", paquet=package, version="1", version_code=1,
                      etat_observation="observe", interrompu=False, premier_plan_observe=True,
                      historique_accessible=True, codes_sortie_android=[], codes_sortie_rendu=[],
                      lancement_demande=False, duree_demandee_s=16, duree_observee_s=16,
                      analyse_images=False, pss_premier_plan_max_mio=peak,
                      mesures=[dict(s=s, actif=True, visible=True, pss_cible=package,
                                    PSS_Mio=peak-s, MemAvailable_Mio=2000+s) for s in (0, 4, 8, 12)])
        runs.append(trial(report, ("2×", "1×")[i % 2], "Demo", "1.0"))
    return runs


def check_firmware(before, after, lang="en"):
    """Check even a partial pair so the UI can reject a bad batch atomically."""
    fr = lang == "fr"
    check_group(before, lang)
    check_group(after, lang)
    runs = [*before, *after]
    if any(t.protocol.demo or not _text(t.protocol.firmware) for t in runs):
        raise ValueError("Utiliser des mesures réelles avec un micrologiciel identifié." if fr else
                         "Use real observations with a known firmware build.")
    if len({t.settings for t in runs}) > 1:
        raise ValueError("Garder les mêmes réglages avant et après la mise à jour." if fr else
                         "Use identical settings before and after the update.")
    if not before or not after:
        return
    old, new = before[0].protocol, after[0].protocol
    if old.firmware.strip().casefold() == new.firmware.strip().casefold():
        raise ValueError("Il faut deux versions de micrologiciel différentes." if fr else
                         "Two different firmware builds are required.")
    # Android version and security patch can move with the firmware. Every
    # other protocol field and the unique-run constraint still apply.
    aligned = replace(new, firmware=old.firmware, android=old.android, patch=old.patch)
    check_group([*before, *(replace(t, protocol=aligned) for t in after)], lang)


def firmware_result(before, after, lang="en"):
    """Before/after medians and ranges. Do not rank or infer a cause."""
    check_firmware(before, after, lang)
    if min(len(before), len(after)) < 3:
        raise ValueError("Il faut au moins trois essais avant et trois après la mise à jour." if lang == "fr" else
                         "Use at least three runs before and three after the update.")
    first = before[0]
    p = first.protocol
    source = _timing_source([*before, *after])

    def batch(runs):
        protocol = runs[0].protocol
        return dict(firmware=protocol.firmware, android=protocol.android, patch=protocol.patch,
                    run_ids=[t.run_id for t in runs])

    def change(field):
        a = [getattr(t, field) for t in before]
        b = [getattr(t, field) for t in after]
        return dict(before=median(a), after=median(b), delta=round(median(b) - median(a), 3),
                    before_range=[min(a), max(a)], after_range=[min(b), max(b)],
                    overlap=max(min(a), min(b)) <= min(max(a), max(b)))

    return dict(schema="firmware-comparison-v1", gameplay_tested=False, model=p.model, game_key=p.game_key,
                first_test=first.label,
                scene=p.scene, revision=p.revision, settings=first.settings, package=p.package,
                version=p.version, build=p.build, seconds=p.seconds, screen=p.screen, guided=p.guided,
                powered=p.powered, charging=p.charging, thermal_known=list(p.thermal_known), panel=p.panel, saver=p.saver,
                before=batch(before), after=batch(after), peak_pss_mib=change("peak"),
                source=source, p95_ms=change("p95") if source else None)


def format_firmware(result, lang="en"):
    fr = lang == "fr"
    lines = [
        f'{result["model"]} · {result["package"]} {result["version"]} ({result["build"]}) · {result["seconds"]} s',
        f'{result["scene"]} · {result["revision"]} · {result["settings"]}',
        _power_note(result, fr),
    ]
    if result["first_test"]:
        lines.insert(0, ("Premier essai · " if fr else "First test · ") + result["first_test"])
    for key, label in (("before", "Avant" if fr else "Before"), ("after", "Après" if fr else "After")):
        group = result[key]
        lines.append(f'{label} · {group["firmware"]} · Android {group["android"] or "?"} · '
                     f'{group["patch"] or "—"} (n={len(group["run_ids"])})')
    lines.append("Médianes [min – max] et écart après − avant" if fr else
                 "Medians [min – max] and change after − before")

    def metric(key, label, unit):
        data = result[key]
        def span(phase):
            low, high = data[phase + "_range"]
            return f"{data[phase]:g} [{low:g} – {high:g}]"
        suffix = (" · plages superposées" if fr else " · ranges overlap") if data["overlap"] else ""
        return f'{label} ({unit}) · {span("before")} → {span("after")} ({data["delta"]:+g}){suffix}'

    if result["source"]:
        lines.append(metric("p95_ms", "P95 Android · " + result["source"], "ms"))
    else:
        lines.append("Cadence Android non comparable. Mémoire uniquement." if fr else
                     "Android timing not comparable. Memory only.")
    lines.append(metric("peak_pss_mib", "Pic PSS" if fr else "Peak PSS", "Mio" if fr else "MiB"))
    lines.append("Ces écarts ne prouvent ni un effet du micrologiciel ni un changement des FPS du jeu." if fr else
                 "These differences cannot establish a firmware effect or a change in game FPS.")
    return "\n".join(lines)


def compare_firmware(before: list[Trial], after: list[Trial], lang="en") -> str:
    return format_firmware(firmware_result(before, after, lang), lang)
