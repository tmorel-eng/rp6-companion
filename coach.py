"""Offline RP6 coach. Only explicit, displayable fields enter the HTML file."""
from __future__ import annotations

import json
from pathlib import Path
import re
import tempfile
import uuid

import benchmarks
import collection_rp6
import conseils
import device_rp6
import firmware
import i18n
import identification as ids
from nintendo import check_stop
import optimizer
import coach_page

STRATEGY = {"balanced": "Équilibre", "quality": "Qualité", "battery": "Autonomie"}
# Identifiers are only used to illustrate the built-in edition-specific guidance.
# The seven observations themselves are invented, independent of title and revision.
_CASES = {
    "thermal": "Mario Kart 8 Deluxe [0100152000022000].xci",
    "memory": "FIFA 19 [NPEB02461].ps3",
    "crash": "Mario Kart Double Dash [GM4P01].rvz",
    "battery": "PSP.cso",
    "pacing": "Splatoon 3 [0100C2500FC20000].nsp",
    "quality": "Mario Kart Wii [RMCP01].rvz",
    "incomplete": "PS2.chd",
}


def firmware_demo(lang="en"):
    """Run the actual comparison on throwaway fixtures, isolated from the library."""
    with tempfile.TemporaryDirectory() as temp:
        reports = []
        for name, patch, version in (("A", "2025-01-01", 1), ("B", "2025-03-01", 2)):
            info = dict(modele_android="Retroid Pocket 6", marque_android="Retroid",
                        display_id="DEMO-" + name, incremental="TEST-" + name,
                        version_android="13", device="DemoRP6", correctif_android=patch,
                        fingerprint="sample/demo/" + name, low_power=name=="B",
                        display_mode=dict(width=1920,height=1080,hz=120 if name=="A" else 60),
                        emulators=[dict(paquet="org.dolphinemu.dolphinemu",
                                        version="demo" + name, version_code=version)])
            path = Path(temp) / (name + ".json")
            path.write_text(json.dumps(device_rp6.snapshot(info)), "utf8")
            reports.append(path)
        message = firmware.compare_snapshots(*reports, lang)
        ota = Path(temp) / "metadata"
        ota.write_text("pre-device=DemoRP6\npre-build-incremental=TEST-A\n"
                       "pre-build=sample/demo/A\npost-build-incremental=TEST-B\n", "ascii")
        return message + "\n\n" + firmware.compare_ota(reports[0], ota, lang)


def _matches(d, system):
    """Do not attribute an unrelated or simulated capture to a library copy."""
    return (d.get("demo") is False and d.get("paquet") in optimizer.supported_packages(system)
            and isinstance(d.get("etat_observation"), str)
            and isinstance(d.get("run_id"), str) and re.fullmatch("[0-9a-f]{32}", d["run_id"])
            and isinstance(d.get("mesures"), list))


def _measures(d, lang):
    fr = lang == "fr"
    unit = " Mio" if fr else " MiB"
    def value(key, suffix, lo=0, hi=1000000, integer=False):
        x = d.get(key)
        if ((type(x) is int or (not integer and type(x) is float)) and lo <= x <= hi):
            return f"{x:g}".replace(".", "," if fr else ".") + suffix
        return "—"
    def pair(suffix, unit, low, high):
        return " → ".join(value(f"batterie_{name}_{suffix}", unit, low, high) for name in ("debut","fin"))
    power = d.get("alimentation_externe")
    return [
        ["Pic PSS" if fr else "Peak PSS", value("pss_premier_plan_max_mio", unit)],
        ["RAM dispo. min." if fr else "Min available RAM",
         value("ram_disponible_premier_plan_min_mio", unit)],
        ["Thermique Android" if fr else "Android thermal", value("thermique_max", " / 6", 0, 6, True)],
        ["Intervalle P95" if fr else "P95 interval", value("cadence_p95_ms", " ms", .01, 60000)
         if d.get("cadence_source") in ("SurfaceFlinger", "gfxinfo") else "—"],
        ["Batterie" if fr else "Battery", pair("pct", " %", 0, 100)],
        ["Temp. batterie" if fr else "Battery temp.", pair("c", " °C", -40, 100)],
        ["Alimentation" if fr else "Power", ("Externe" if fr else "External") if power is True or d.get("batterie_en_charge") is True else
         ("Batterie" if fr else "Battery") if power is False and d.get("batterie_en_charge") is False else "—"],
        ["Durée observée" if fr else "Observed time", value("duree_observee_s", " s")],
        ["CPU · max.",value("thermique_cpu_max"," / 6",0,6,True)],
        ["GPU · max.",value("thermique_gpu_max"," / 6",0,6,True)],
        *[list(row) for row in device_rp6.observations(d,lang).values()],
    ]


def _plan(d, game, goal, lang):
    fr = lang == "fr"
    summary = ("Vérifier le contenu et l’édition avant tout essai." if fr else
               "Check content and edition before testing.") if game.get("kind") else (
               "Utiliser les conseils de la fiche pour cette plateforme." if fr else
               "Use the game notes for this platform.")
    if game.get("kind") or game["system"] not in optimizer.SYSTEMS:
        return dict(summary=summary, actions=[], limitations=[])
    plan = optimizer.optimize(d, game["system"], goal, lang)
    return {k: plan[k] for k in ("summary", "actions", "limitations")}


def _item(game, d, state, lang):
    identity = game.get("identity", "")
    if identity not in {i18n.text(v,lang) for v in ("Nom du fichier","Saisie manuelle","Métadonnées",
                "Correspondance de conversion","Métadonnées Wii U","Conflit à vérifier","Non identifié")}:
        identity = ""
    if not game.get("gid"):
        identity = ""
    return dict(title=game["title"][:180], console=game["console"], gid=game.get("gid", ""), identity=identity,
                ext=i18n.text(game.get("format","")[:12],lang), origin=game.get("origin",""), state=state,
                metrics=_measures(d,lang) if d else [], plans={}, tips={},
                context=" · ".join(device_rp6._value(d.get(k)) or "" for k in
                                   ("modele_android", "firmware", "paquet", "version")).strip(" ·"))


def prepare(r, out, *, lang="en", demo=False, diagnostic=None, system=None, stop=lambda: False):
    """Never infer a game title from the free-form diagnostic label."""
    if lang not in ("fr", "en") or (demo and diagnostic) or bool(diagnostic) != bool(system):
        raise ValueError("Invalid mode")
    if diagnostic:
        d = benchmarks.read(diagnostic, lang)
        if system not in optimizer.SYSTEMS or not _matches(d, system):
            raise ValueError("Choisir un diagnostic USB réel et sa plateforme compatible." if lang=="fr" else
                             "Choose a real USB diagnostic and its matching supported platform.")
        g = dict(system=system, console=r.NAMES[system],
                 title="Diagnostic USB" if lang=="fr" else "USB diagnostic")
        item = _item(g,d,"usb",lang)
        item["plans"] = {goal:_plan(d,g,goal,lang) for goal in STRATEGY}
        return [item]

    raw, cases = [], {}
    if demo:
        for name, d in optimizer.demo_cases().items():
            g = ids.game(d["system"], _CASES[name])
            g["game_key"] = ids.hashkey("coach-demo", name)
            raw.append(g)
            cases[g["game_key"]] = (d, "demo")
        raw.append(ids.game("wiiu","Mario Kart 8 [000500001010ED00].wua"))
        history = {}
    else:
        raw = collection_rp6.load(r, out)
        history = conseils.records(out)
        for g in raw:
            key = g["game_key"]
            latest = history.get(key, [])
            if latest:
                stamp, kind, d = latest[0]
                if (kind == "usb" and _matches(d,g["system"]) and
                        (len(latest)==1 or latest[1][0]!=stamp)):
                    cases[key] = (d, "usb")
                elif any(k=="usb" for _,k,_ in latest):
                    cases[key] = ({}, "stale")
        # Legacy symptoms have different confidence rules. Keep manual ID
        # corrections, but let the planner alone interpret the selected USB data.
        history = {key:[row for row in rows if row[1]=="manuel"] for key,rows in history.items()}
    items = {}
    # No local history, imported databases or parental notes enter a simulation.
    with tempfile.TemporaryDirectory() as temp:
        for goal, mode in STRATEGY.items():
            check_stop(stop)
            games, _ = conseils.advise(r, raw, Path(temp) if demo else out, mode,
                                       say=lambda _:None, stop=stop, lang=lang, history=history)
            for game in i18n.localized(games,lang):
                check_stop(stop)
                key = game["game_key"]
                d,state = cases.get(key,({}, "guide"))
                if game["kind"]:
                    d,state = {}, "blocked"
                if key not in items:
                    items[key] = _item(game, d, state, lang)
                item = items[key]
                item["plans"][goal] = _plan(d,game,goal,lang)
                item["tips"][goal] = [dict(setting=a["setting"],value=a["value"],reason=a["reason"],
                                            confidence=a["confidence"],source=a["source"])
                                      for a in game["recommendations"]]
    return list(items.values())


def export(r, out, *, lang="en", goal="balanced", demo=False, diagnostic=None, system=None, stop=lambda:False):
    if goal not in STRATEGY:
        raise ValueError("Unknown goal")
    out = Path(out).expanduser().resolve()
    items = prepare(r,out,lang=lang,demo=demo,diagnostic=diagnostic,system=system,stop=stop)
    page = coach_page.render(items,lang,goal,firmware_demo(lang) if demo else "")
    check_stop(stop)
    out.mkdir(parents=True,exist_ok=True)
    name = ("demo-" if demo else "") + f"optimizer-{lang}-{uuid.uuid4().hex[:12]}.html"
    path = out / name
    r.safe_output(out,path)
    with path.open("x", encoding="utf-8") as f:
        f.write(page)
    return path
