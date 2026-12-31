"""Offline next-step advice for one diagnostic_usb observation.

Only the caller selects a system and goal. Never execute instructions, follow
links or echo free-form fields from the report. See SOURCES-OPTIMIZER.md.
"""
from __future__ import annotations

import re

from lanceurs_usb import packages


GOALS = ("balanced", "battery", "quality")
SYSTEMS = ("ps1", "ps2", "ps3", "psp", "gc", "wii", "wiiu", "switch", "switch2",
           "3ds", "nds", "n64", "dc", "vita", "xbox", "xbox360", "?")
EXIT = "https://developer.android.com/reference/android/app/ApplicationExitInfo"
HEAT = "https://source.android.com/docs/core/power/thermal-mitigation"
BATTERY = "https://developer.android.com/reference/android/os/BatteryManager"
RAM = "https://www.kernel.org/doc/html/latest/filesystems/proc.html"
PSS = "https://developer.android.com/tools/dumpsys"
FRAMES = "https://developer.android.com/topic/performance/issues/render"
ADB = "https://developer.android.com/tools/adb"
PS3 = "https://github.com/aenu1/aps3e/wiki/FAQ-for-aPS3e_EN"
RPCS3 = "https://github.com/RPCS3/rpcs3/blob/master/rpcs3/Emu/system_config.h"
DOLPHIN = "https://dolphin-emu.org/docs/guides/performance-guide/"
NX2 = "https://github.com/JaviiDeveloper/eden-nx2-android"

# Use labels and controls specific to the installed package family. A project
# source documents an option, never the benefit of our proposed experiment.
_PROFILES = {
    # product, source, English setting, French setting, reference value
    "ps1": ("DuckStation", "https://github.com/stenzek/duckstation", "resolution scale", "échelle de résolution", "1×"),
    "ps2": ("AetherSX2 / NetherSX2", "https://github.com/Trixarian/NetherSX2-patch",
            "upscale multiplier", "multiplicateur de résolution", "1×"),
    "ps3": ("aPS3e", PS3, "resolution scale", "échelle de résolution", "100 %"),
    "psp": ("PPSSPP", "https://www.ppsspp.org/docs/settings/recommended/",
            "rendering resolution", "résolution de rendu", "1× PSP"),
    "gc": ("Dolphin · GameCube", DOLPHIN, "internal resolution", "résolution interne", "1×"),
    "wii": ("Dolphin · Wii", DOLPHIN, "internal resolution", "résolution interne", "1×"),
    "switch": ("Eden · Switch", "https://git.eden-emu.dev/eden-emu/eden/pulls/3361",
               "resolution scale", "échelle de résolution", "1×"),
    "wiiu": ("Cemu · Wii U", "https://github.com/cemu-project/cemu_graphic_packs",
             "resolution preset in this game’s graphics pack", "résolution du pack graphique du jeu", "native"),
    "3ds": ("Azahar", "https://github.com/azahar-emu/azahar/blob/master/src/android/app/src/main/jni/default_ini.h",
            "resolution factor", "facteur de résolution", "1×"),
    "nds": ("melonDS", "https://github.com/rafaelvcaetano/melonDS-android/blob/master/app/src/main/res/values/strings.xml",
            "internal resolution", "résolution interne", "1×"),
    "dc": ("Flycast", "https://github.com/flyinghead/flycast/blob/master/core/cfg/option.cpp",
           "render resolution", "résolution de rendu", "480p"),
}
_CHECKS = {
    "ps1": ("Respect automatic fixes, including any ban on upscaling.", "Respecter les correctifs, dont toute interdiction de mise à l’échelle."),
    "ps2": ("Keep game fixes. Check shadows and sprites.", "Garder les correctifs du jeu. Contrôler ombres et sprites."),
    "ps3": ("Time gameplay separately from LLVM compilation.", "Chronométrer la partie séparément de la compilation LLVM."),
    "psp": ("Keep frame skipping unchanged. Check small text.", "Conserver le saut d’images actuel. Vérifier les petits caractères."),
    "gc": ("Keep EFB fixes. Check effects and text.", "Garder les correctifs EFB. Vérifier effets et textes."),
    "wii": ("Keep EFB fixes. Check the pointer and motion controls.", "Garder les correctifs EFB. Vérifier pointeur et mouvements."),
    "switch": ("Keep the same docked or handheld mode and driver.", "Garder le même mode portable ou docké et le même pilote."),
    "wiiu": ("Use an existing pack for this exact revision. Check the GamePad.", "Utiliser un pack existant pour cette révision. Vérifier le GamePad."),
    "3ds": ("Use a fixed scale. Check both screens and touch.", "Utiliser une échelle fixe. Vérifier les deux écrans et le tactile."),
    "nds": ("Keep the same renderer. Check both screens.", "Conserver le moteur de rendu. Vérifier les deux écrans."),
    "dc": ("Keep the video mode. Check aspect ratio.", "Garder le mode vidéo. Vérifier les proportions."),
}
_EXTRA_PACKAGES = {"dc": ("com.flycast.emulator",), "vita": ("org.vita3k.emulator",)}


def supported_packages(system: str) -> tuple[str, ...]:
    """Recognized packages for advice, including manual-only launchers."""
    if not isinstance(system, str):
        return ()
    return packages(system) + _EXTRA_PACKAGES.get(system, ())


def _number(value, low=0, high=10**6):
    return type(value) in (float, int) and low <= value <= high


def _codes(value):
    if isinstance(value, list) and all(type(v) is int and 0 <= v <= 255 for v in value):
        return sorted(set(value))
    return None


def _metrics(d, fr):
    """Use focused samples, never device-wide minima from menus or background."""
    heat = {}
    evidence = []
    for key, name in (("thermique", "Android"), ("thermique_cpu", "CPU"), ("thermique_gpu", "GPU")):
        level = d.get(key + "_max")
        if type(level) is int and 0 <= level <= 6:
            heat[name] = level
            evidence.append(f"{name} · " + ("niveau thermique max." if fr else "peak thermal level") + f" {level}/6")
    power_evidence = []
    temp = d.get("batterie_max_c")
    if _number(temp, -50, 100):
        power_evidence.append(("Batterie max." if fr else "Peak battery temperature") + f" {temp:g} °C")
    start, end = d.get("batterie_debut_pct"), d.get("batterie_fin_pct")
    if _number(start, 0, 100) and _number(end, 0, 100):
        power_evidence.append(("Batterie" if fr else "Battery") + f" {start:g} % → {end:g} %")
    powered = d.get("alimentation_externe")
    charging = d.get("batterie_en_charge")
    if powered is True or charging is True:
        power_evidence.append("Alimentation externe ou charge détectée." if fr else "External power or charging detected.")
    elif powered is False and charging is False:
        power_evidence.append("Sur batterie aux relevés." if fr else "On battery at sampled times.")
    else:
        power_evidence.append("Alimentation non confirmée." if fr else "Power source unconfirmed.")

    evidence.extend(power_evidence)

    total = d.get("ram_totale_mio")
    rows = d.get("mesures")
    active = [r for r in rows if isinstance(r, dict) and r.get("visible") is True
              and r.get("actif") is True and (d.get("rendu_observe") is None
              or r.get("rendu_visible") is True)] if isinstance(rows, list) else []
    memory = []
    if _number(total, 1):
        memory = [r["MemAvailable_Mio"] for r in active if _number(r.get("MemAvailable_Mio"), 0, total)]
    unit = "Mio" if fr else "MiB"
    if memory:
        evidence.append(f"MemAvailable min. {min(memory):g} / {total:g} {unit}")
    peak = d.get("pss_premier_plan_max_mio")
    if _number(peak, .01):
        evidence.append(("Pic PSS au premier plan" if fr else "Peak foreground PSS") + f" {peak:g} {unit}")
    low_count = sum(m <= total / 10 for m in memory)

    # Same coverage floor as benchmarks.trial. The ratio is a screening
    # heuristic only. The game may target any frame rate.
    seconds, source = d.get("duree_demandee_s"), d.get("cadence_source")
    span, count, p95 = (d.get(k) for k in ("cadence_duree_s", "cadence_intervalles", "cadence_p95_ms"))
    enough = (source in ("SurfaceFlinger", "gfxinfo") and _number(seconds, 15, 1800)
              and _number(span, seconds / 5, seconds + 10) and type(count) is int
              and 60 <= count <= 500 * span and _number(p95, .01, 60000))
    uneven = False
    if enough:
        mean = span * 1000 / count
        uneven = p95 >= 2 * mean
        evidence.append(f"{source} · {count} " + ("intervalles" if fr else "intervals")
                        + f" / {span:g} s · " + ("moyenne" if fr else "mean")
                        + f" {mean:.2f} ms · p95 {p95:g} ms")
    return evidence, heat, power_evidence, len(active), len(memory), low_count, enough, uneven


def _profile_test(system, goal, fr):
    name, source, en, french, native = _PROFILES[system]
    setting = french if fr else en
    origin = [source, RPCS3] if system == "ps3" else [source]
    if goal == "quality":
        test = (f"Si la partie est déjà fluide à {native}, augmenter d’un seul palier le réglage « {setting} »."
                if fr else f"If play is already smooth at {native}, raise {setting} by one step.")
    else:
        test = (f"Si le réglage « {setting} » dépasse la valeur native ({native}), le baisser d’un palier."
                if fr else f"If {setting} is above native ({native}), lower it by one step.")
    return name, test + " " + _CHECKS[system][int(fr)], origin


def optimize(diagnostic: dict, system: str, goal: str = "balanced", lang: str = "en") -> dict:
    """Return a JSON-ready manual plan. A recovery check precedes performance tuning."""
    fr = lang == "fr"
    if lang not in ("en", "fr") or goal not in GOALS:
        raise ValueError("Langue ou objectif inconnu." if fr else "Unknown language or goal.")
    d = diagnostic if isinstance(diagnostic, dict) else {}
    system = system if system in SYSTEMS else "?"
    pkg = d.get("paquet")
    supported = pkg in supported_packages(system)
    actions = []
    evidence, heat, power_evidence, active, read_count, lows, timing, uneven = _metrics(d, fr)
    if not d:
        evidence = []
    limits = [
        ("Confirmer le jeu, sa version, le son, les commandes et la reprise de sauvegarde sur la console."
         if fr else "Check the game, revision, sound, controls and save reload on the console."),
        ("Les intervalles Android ne mesurent pas les FPS du jeu. La température de la batterie ne mesure pas celle du processeur."
         if fr else "Android frame intervals cannot establish game FPS. Battery temperature cannot establish chip temperature."),
        ("Comparer la décharge uniquement sur batterie. Aucune autonomie déduite."
         if fr else "Charging or unknown power prevents a drain comparison. No runtime estimate."),
    ]
    if d and not heat:
        limits.append("État thermique inconnu." if fr else "Thermal status unavailable.")
    if d and not timing:
        limits.append("Cadence absente ou trop peu échantillonnée." if fr else "Missing or sparse Android timing samples.")
    if d and d.get("rp6") is not True:
        limits.append("Modèle RP6 non confirmé." if fr else "RP6 model unconfirmed.")

    def add(key, title, observed, test, success, revert, *sources):
        actions.append(dict(id=key, priority=len(actions)+1, title=title, evidence=observed,
                            test=test, success=success, revert=revert, sources=list(sources)))

    reset = ("Rétablir la valeur notée au départ si le gain ne se répète pas ou si un défaut apparaît."
             if fr else "Restore the recorded starting value if the gain does not repeat or any defect appears.")
    unchanged = ("Garder le profil initial. Arrêter l’essai si le problème revient."
                 if fr else "Keep the original profile. Stop the test if the issue returns.")
    highest = max(heat.values(), default=-1)
    if highest >= 2:
        add("thermal", ("Suspendre le test et laisser refroidir" if fr else "Pause the test and let the device cool"),
            [line for line, level in zip(evidence, heat.values()) if level >= 2],
            ("Suivre les alertes Android. Après retour à la normale seulement, répéter la scène avec le profil initial, à froid."
             if fr else "Follow Android warnings. Only after conditions return to normal, replay the scene from a cool start with the original profile."),
            ("Niveaux relevés inférieurs à 2, sans alerte ni dégradation du son." if fr else
             "Recorded levels stay below 2 without warnings or audio breakup."),
            ("Arrêter si l’alerte revient. Conserver les protections thermiques." if fr else
             "Stop if warnings return. Keep thermal protections enabled."), HEAT)
    if system == "switch2":
        add("switch2", "Vérifier les prérequis Switch 2" if fr else "Check Switch 2 requirements",
            ["Eden NX2 · 16 Go conseillés, 12 Go envisagés pour de petits jeux. Cible RP6 de 8 Go." if fr else
             "Eden NX2 suggests 16 GB, possibly 12 GB for small titles. The target RP6 has 8 GB."],
            ("Contrôler la compatibilité dans le bilan NX2 sans lancer de jeu." if fr else
             "Check NX2 readiness without launching a game."),
            ("Identifier les limites matérielles avant tout nouvel essai." if fr else
             "Identify hardware limits before any further trial."),
            ("Garder ce jeu hors des séries Switch." if fr else "Keep this title out of Switch batches."), NX2)

    codes = _codes(d.get("codes_sortie_android"))
    render = _codes(d.get("codes_sortie_rendu", []))
    history = d.get("historique_accessible") is True and codes is not None and render is not None and set(render) <= set(codes)
    interrupted = d.get("interrompu") is True or d.get("etat_observation") == "interrompu" or bool(d.get("erreur"))
    rejected = d.get("lancement_accepte") is False
    matched = supported and system != "switch2"
    if history and not interrupted and not rejected and system != "switch2":
        if 3 in codes:
            llvm = matched and system == "ps3" and 3 in render
            if llvm:
                add("llvm", "aPS3e · isoler la compilation LLVM" if fr else "aPS3e · isolate LLVM compilation",
                    ["Android 3 · :emu · fermeture pour manque de mémoire" if fr else "Android 3 · :emu · low-memory kill"],
                    ("Seulement si l’arrêt survient à la compilation et si la limite vaut 4, essayer 2 tâches de compilation LLVM pour ce jeu. Garder PPU Threads."
                     if fr else "Only for a stop during compilation with a current limit of 4, try 2 Max LLVM Compile Threads for this game. Keep PPU Threads unchanged."),
                    ("Compilation terminée et partie accessible sans nouveau code 3." if fr else
                     "Compilation finishes and gameplay starts without another code 3."),
                    ("Remettre la limite LLVM à 4 si l’essai échoue." if fr else
                     "Restore the LLVM limit to 4 if the test fails."), EXIT, PS3, RPCS3)
            add("memory", "Isoler la pression mémoire" if fr else "Isolate memory pressure",
                ["Android 3 · processus fermé faute de mémoire" if fr else "Android 3 · process killed under memory pressure"],
                ("Après sauvegarde, fermer normalement une seule application lourde en arrière-plan et répéter la scène."
                 if fr else "Save work, close one large background app normally and repeat the scene."),
                ("Aucun nouveau code 3 sur le même passage." if fr else "No further code 3 in the same section."),
                ("Rouvrir cette application après le test." if fr else "Reopen that app after the test."), EXIT, PSS)
        labels = {4: ("Java crash", "Plantage Java"), 5: ("Native crash", "Plantage natif"),
                  6: ("App unresponsive", "Application sans réponse"), 17: ("Process memory limit", "Limite mémoire du processus")}
        for code in codes:
            if code not in labels:
                continue
            add(f"exit_{code}", labels[code][int(fr)], [f"Android · ApplicationExitInfo {code}"],
                ("Rejouer le même passage sans modifier le profil. Noter le moment de l’arrêt dans le journal local."
                 if fr else "Replay the same section with the profile unchanged. Note when the stop occurs in the local log."),
                (f"Le passage se termine sans code {code} ni blocage." if fr else
                 f"The section completes without code {code} or a hang."), unchanged, EXIT)
        other = [str(c) for c in codes if c != 3 and c not in labels]
        if other:
            add("exit_other", "Vérifier la fin de processus" if fr else "Check why the process ended",
                ["Android · ApplicationExitInfo " + ", ".join(other)],
                ("Refaire le passage sans quitter l’application avant la fin de la mesure." if fr else
                 "Repeat without leaving the app before sampling ends."),
                ("Le processus reste visible jusqu’à la fin." if fr else "The process stays visible throughout."), unchanged, EXIT)

    # An activity alone cannot distinguish loading, compilation and a hang.
    visual = d["bilan"] if isinstance(d.get("bilan"), str) else ""
    if not actions and (d.get("processus_rendu_perdu") or d.get("retour_menu_possible")
                        or re.search("image noire possible|image fixe possible|processus disparu", visual, re.I)):
        add("render", "Vérifier le rendu à l’écran" if fr else "Inspect the game screen",
            ["Image ambiguë, retour au menu ou processus perdu." if fr else "Ambiguous image, menu return or lost process."],
            ("Reprendre manuellement la même scène après chargement et compilation, sans modifier le rendu."
             if fr else "Replay manually after loading and compilation with rendering settings unchanged."),
            ("L’image répond aux commandes et le jeu reste affiché." if fr else
             "The picture responds to input and play stays on screen."), unchanged, FRAMES)

    guided = d.get("lancement_demande")
    seconds = d.get("duree_demandee_s")
    complete = (type(seconds) is int and 15 <= seconds <= 1800
                and _number(d.get("duree_observee_s"), seconds, 2200))
    clean = (history and not codes and not interrupted and not rejected and d.get("etat_observation") == "observe"
             and complete and d.get("interrompu") is False and d.get("premier_plan_observe") is True and active >= 3
             and (d.get("rendu_observe") is None or d.get("rendu_observe") is True)
             and ((guided is False and d.get("lancement_accepte") is None) or
                  (guided is True and d.get("lancement_accepte") is True and d.get("rendu_observe") is True
                   and d.get("deja_au_premier_plan") is False))
             and (system != "ps3" or (d.get("rendu_observe") is True and d.get("processus_rendu_observe") is True)))
    if not actions and not d:
        title = "Établir la référence" if fr else "Record a baseline"
        test = ("Ouvrir la même scène dans le profil actuel et relever la vitesse après compilation."
                if fr else "Open the same scene with the current profile and record speed after compilation.")
        sources = [ADB]
        if system in _PROFILES:
            name, source, english, french, native = _PROFILES[system]
            title += " · " + name
            test += (f" Noter « {french} » (référence {native}) si disponible. " if fr else
                     f" Record {english} (reference {native}) if available. ") + _CHECKS[system][int(fr)]
            sources.append(source)
            if system == "ps3":
                sources.append(RPCS3)
        elif system in ("n64", "vita"):
            title += " · " + ("Vita3K" if system == "vita" else "Mupen64Plus AE")
            sources.append("https://github.com/Vita3K/Vita3K" if system == "vita" else
                           "https://github.com/mupen64plus-ae/mupen64plus-ae")
        else:
            test = ("Identifier le système et vérifier la compatibilité dans l’émulateur." if fr else
                    "Identify the system and check compatibility in the emulator.")
        if goal == "battery":
            test += (" Comparer séparément sur batterie, sans USB." if fr else
                     " Compare separately on battery without USB.")
            sources.append(BATTERY)
        add("baseline", title, ["Aucun diagnostic fourni." if fr else "No diagnostic supplied."], test,
            ("Obtenir une scène reproductible sans incident avant tout changement." if fr else
             "Establish a repeatable scene without incidents before changing settings."), unchanged, *sources)
    if not actions and (not clean or not matched):
        if not matched:
            reason = "Association appareil émulé et paquet non reconnue." if fr else "Unrecognized system and package pairing."
        elif rejected:
            reason = "Demande de lancement non confirmée." if fr else "Launch request unconfirmed."
        elif interrupted:
            reason = "Observation interrompue." if fr else "Observation interrupted."
        elif not history:
            reason = "Historique des sorties non vérifiable." if fr else "Exit history could not be verified."
        else:
            reason = "Premier plan ou durée non confirmés." if fr else "Foreground or duration unconfirmed."
        add("observe", "Refaire un essai manuel" if fr else "Repeat a manual observation", [reason],
            ("Vérifier le paquet et ouvrir le bon jeu depuis la bibliothèque de l’émulateur sans toucher au profil."
             if fr else "Verify the package and open the correct game from the emulator library with the profile unchanged."),
            ("Au moins trois relevés en partie, historique lisible et aucun incident." if fr else
             "At least three samples during play, readable exit history and no incident."), unchanged, ADB, EXIT)

    if not actions and read_count >= 3 and lows >= 2:
        add("headroom", "Vérifier la marge mémoire" if fr else "Check memory headroom",
            [f"MemAvailable ≤ 10 % · {lows}/{read_count} " + ("relevés. Seuil indicatif, aucune fermeture prouvée." if fr else
             "samples. Screening threshold only, no proven kill.")],
            ("Après sauvegarde, fermer normalement une application lourde puis rejouer la scène." if fr else
             "Save work, close one large app normally and replay the scene."),
            ("Minimum disponible plus élevé sur trois essais par profil, à fluidité égale." if fr else
             "Look for a higher minimum available on three runs per profile with equal smoothness."),
            ("Rouvrir l’application après le test." if fr else "Reopen the app after the test."), RAM, PSS, EXIT)
    if not actions and d.get("low_power") is True and goal != "battery":
        add("saver","Vérifier l’économiseur Android" if fr else "Check Android battery saver",
            ["Économiseur actif au premier relevé." if fr else "Battery saver on at the first reading."],
            ("Si la batterie le permet, comparer la même scène avec l’économiseur désactivé. Garder le même profil Retroid."
             if fr else "With sufficient charge, repeat the scene with Android battery saver off. Keep the same Retroid profile."),
            ("Vérifier les saccades et le son sur trois passages." if fr else "Check stutter and audio over three repeats."),
            ("Réactiver l’économiseur après le test." if fr else "Restore battery saver after testing."),
            "https://developer.android.com/reference/android/os/PowerManager")
    if not actions and system in _PROFILES:
        target = "balanced" if uneven else goal
        name, test, sources = _profile_test(system, target, fr)
        if uneven:
            observed = [evidence[-1], "Le p95 vaut au moins deux fois la moyenne. Confirmer les saccades en partie." if fr else
                        "The p95 is at least twice the mean. Check for stutter during play."]
            key = "pacing"
            test = ("Uniquement si les saccades se répètent. " if fr else "Only for repeated stutter. ") + test
        else:
            observed = [("Au premier plan" if fr else "Foreground samples") + f" · {active}"]
            key = target
        if target == "battery":
            observed.extend(power_evidence)
            test = (("Une fois la session USB terminée, comparer manuellement sur batterie à luminosité et durée identiques. " if fr else
                    "After the USB session ends, compare manually on battery at equal brightness and duration. ") + test)
            success = ("Perte de charge moindre sur plusieurs essais longs sans gêne en jeu." if fr else
                       "Less charge lost over repeated long trials without impairing play.")
            sources.append(BATTERY)
        elif target == "quality":
            success = ("Image plus nette sans perte de vitesse, défaut graphique ni alerte thermique." if fr else
                       "Sharper image at full speed with no graphical errors or thermal warnings.")
        else:
            success = ("Moins de saccades à vitesse normale dans l’émulateur, son intact et image lisible." if fr else
                       "Less stutter at normal emulator speed, clear sound and readable graphics.")
        titles = {
            "balanced": ("Compare rendering load", "Comparer la charge de rendu"),
            "battery": ("Compare battery drain", "Comparer la décharge"),
            "quality": ("Check image clarity", "Vérifier la netteté"),
            "pacing": ("Check for stutter", "Vérifier les saccades"),
        }
        add(key, name + " · " + titles[key][int(fr)], observed, test, success, reset, *sources, FRAMES)
        limits.append("Utiliser seulement une option disponible et autorisée par le profil du jeu. Sinon, passer au second essai."
                      if fr else "Use only an option available in this build and allowed by the game profile. Otherwise skip to the second test.")
    if actions and actions[0]["id"]=="battery":
        import device_rp6
        mode = device_rp6._checked_mode(d.get("display_mode"))
        if mode and 115 <= mode["hz"] <= 125:
            add("panel","Comparer le mode 60 Hz" if fr else "Compare 60 Hz mode",
                [f'{mode["hz"]:g} Hz · '+("écran interne au premier relevé" if fr else "initial internal panel reading")],
                ("Lors d’un essai séparé sans USB, si le jeu vise 30 ou 60 FPS et que le menu le permet, essayer 60 Hz. Conserver luminosité et profil."
                 if fr else "In a separate unplugged test, for a 30 or 60 FPS game, try 60 Hz if offered. Keep brightness and game settings fixed."),
                ("Décharge moindre sans perte de fluidité ni de réactivité." if fr else "Lower drain without compromising smoothness or input response."),
                ("Rétablir le mode d’écran initial." if fr else "Restore the original display mode."),
                "https://developer.android.com/games/sdk/frame-pacing")
    if not actions or actions[0]["id"] in (*GOALS, "pacing"):
        # Fallback if the control is absent, locked, already at its limit or
        # unsupported by this emulator. No cache deletion or forced restarts.
        add("repeat", "Isoler le premier passage" if fr else "Isolate first-run effects",
            ["Un seul essai disponible pour cette analyse." if fr else "One run available for this analysis."],
            ("Rejouer une seconde fois la même scène sans changer le profil ni effacer le cache." if fr else
             "Play the same scene a second time without changing the profile or clearing caches."),
            ("Noter si les saccades se limitent au premier passage." if fr else
             "Record whether stutter is confined to the first pass."), unchanged, FRAMES)
    if actions[0]["id"] not in ("switch2", "thermal"):
        limits.append("Un seul changement par essai. Noter la valeur initiale. Garder la même scène, les mêmes versions et la même durée. Alterner A/B trois fois."
                      if fr else "Change one thing per trial. Record the initial value. Match scene, versions and duration. Alternate A/B three times.")
    demo = d.get("demo") is True
    summary = (("DÉMO · " if fr else "DEMO · ") if demo else "") + actions[0]["title"]
    return dict(schema=1, lang=lang, system=system, goal=goal, demo=demo, gameplay_tested=False,
                summary=summary, evidence=evidence, actions=actions, next_test=actions[0], limitations=limits)


def format_result(result):
    """Render without inspecting the original diagnostic or fetching sources."""
    fr = result["lang"] == "fr"
    labels = ("Essai", "Réussite", "Retour") if fr else ("Test", "Success", "Revert")
    lines = [result["summary"]]
    if result["evidence"]:
        lines.append(" · ".join(result["evidence"]))
    for action in result["actions"]:
        lines += ["", f'{action["priority"]}. {action["title"]}', *action["evidence"]]
        lines.extend(f"{label} · {action[key]}" for label, key in zip(labels, ("test", "success", "revert")))
        lines.extend(action["sources"])
    return "\n".join([*lines, "", *result["limitations"]])


def demo_cases():
    """Fictitious, unlinked observations. Never admitted to real history."""
    def sample(system, goal="balanced", codes=(), **changes):
        pkg = packages(system)[0]
        renderer = system == "ps3"
        target = pkg + ":emu" if renderer else pkg
        rows = [dict(s=t, visible=True, actif=True, rendu_visible=True, pss_cible=target,
                     MemAvailable_Mio=2100-t, PSS_Mio=1200+t) for t in range(0, 60, 4)]
        run = dict(demo=True, system=system, goal=goal, jeu_valide=False, paquet=pkg, rp6=True,
                   modele_android="Retroid Pocket 6", firmware="DEMO", version="DEMO",
                   display_mode=dict(width=1920,height=1080,hz=120),low_power=False,
                   etat_observation="incident" if codes else "observe", interrompu=False,
                   lancement_demande=False, historique_accessible=True, premier_plan_observe=True,
                   codes_sortie_android=list(codes), codes_sortie_rendu=list(codes) if renderer else [],
                   rendu_observe=True, processus_rendu_observe=renderer, mesures=rows,
                   mesures_premier_plan=len(rows), ram_totale_mio=7200, pss_premier_plan_max_mio=1256,
                   ram_disponible_premier_plan_min_mio=2044,
                   thermique_max=0, thermique_echantillons=6, alimentation_externe=True, batterie_en_charge=True,
                   duree_demandee_s=60, duree_observee_s=60, cadence_source="SurfaceFlinger",
                   cadence_duree_s=15, cadence_intervalles=450, cadence_ips=30, cadence_p95_ms=34)
        run.update(changes)
        return run

    return {
        "thermal": sample("switch", thermique_max=2, thermique_gpu_max=3, thermique_gpu_echantillons=6,
                          batterie_max_c=39, batterie_debut_c=38, batterie_fin_c=39, batterie_echantillons=6),
        "memory": sample("ps3", codes=(3,)),
        "crash": sample("gc", codes=(5,)),
        "battery": sample("psp", "battery", batterie_debut_pct=62, batterie_fin_pct=63,
                          batterie_max_c=33, batterie_debut_c=32, batterie_fin_c=33, batterie_echantillons=6),
        "pacing": sample("switch", cadence_p95_ms=81),
        "quality": sample("wii", "quality"),
        "incomplete": sample("ps2", etat_observation="interrompu", interrompu=True),
    }
