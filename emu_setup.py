"""Offline setup checklist. A detected package never grants access to its settings.

The choices below are starting points for testing. See SOURCES-SETUP.md for
upstream capabilities and the distinction between global and title settings.
"""
from __future__ import annotations

import device_rp6
import psp_profile


_COMMON = ("Dolphin", "PPSSPP", "AetherSX2 / NetherSX2", "Azahar / Citra",
           "Eden", "Cemu", "aPS3e", "Vita3K")


def _tips(name, goal, fr):
    def tr(en, french):
        return french if fr else en

    def scale(balanced, quality, battery):
        return {"balanced": balanced, "quality": quality, "battery": battery}[goal]

    if name == "Dolphin":
        target = scale(tr("cap at 2×, keep 1× and use 1× for Auto",
                          "plafonner à 2×, garder 1× et remplacer Auto par 1×"), "2×", "1×")
        return [
            tr(f"Official Dolphin · Graphics → Enhancements → Internal Resolution · {target}.",
               f"Dolphin officiel · Graphismes → Améliorations → Résolution interne · {target}."),
            tr("Local preset from an exported GFX.ini · Turn off anti-aliasing (MSAA 1, SSAA off) where present.",
               "Préréglage local à partir du fichier GFX.ini exporté · Désactiver l’anticrénelage (MSAA 1, SSAA désactivé) si présent."),
            tr("Dolphin loads bundled GameINI fixes by game. Check Wii motion and the pointer separately.",
               "Dolphin charge les correctifs GameINI intégrés selon le jeu. Vérifier séparément les mouvements et le pointeur Wii."),
        ]
    if name in ("PPSSPP", "PPSSPP Gold"):
        target = f"{psp_profile.TARGETS[goal]}×"
        return [
            tr(f"Settings → Graphics → Rendering resolution · {target} PSP.",
               f"Paramètres → Graphismes → Résolution de rendu · {target} PSP."),
            tr("Local preset from an exported ppsspp.ini · Only the global rendering resolution changes.",
               "Préréglage local à partir du fichier ppsspp.ini exporté · Seule la résolution de rendu globale change."),
            tr("PPSSPP loads the built-in compat.ini rules by game ID. A gear on a game indicates a separate custom configuration.",
               "PPSSPP charge les règles intégrées de compat.ini selon l’identifiant du jeu. Une roue dentée sur un jeu signale une configuration particulière."),
        ]
    if name == "AetherSX2 / NetherSX2":
        target = scale("1×", "2×", "1×")
        return [
            tr(f"PS2 · App Settings → Graphics → Upscale multiplier · try {target}. Keep default EE timing.",
               f"PS2 · Paramètres de l’application → Graphismes → Multiplicateur de résolution · essayer {target}. Garder la cadence EE par défaut."),
            tr("Keep the bundled GameDB fixes. In NetherSX2, long-press a game → Game Properties for an exception. Verify the fork.",
               "Conserver les correctifs GameDB intégrés. Dans NetherSX2, appui long sur un jeu → Propriétés du jeu pour une exception. Vérifier la variante."),
        ]
    if name in ("Azahar / Citra", "Azahar", "Azahar / Lime3DS", "Citra"):
        target = scale("2×", "3×", "1×")
        return [
            tr(f"3DS · Try a fixed {target} internal resolution. Set one screen layout and test touch on the lower screen.",
               f"3DS · Essayer une résolution interne fixe de {target}. Choisir une disposition et vérifier le tactile sur l’écran du bas."),
            tr("Check your build for per-game options before making an exception." if name == "Citra" else
               "Azahar 2127.0 added Android per-game settings. Check availability in other builds.",
               "Vérifier si cette version accepte les réglages par jeu avant de créer une exception." if name == "Citra" else
               "Azahar 2127.0 a ajouté les réglages par jeu sur Android. Vérifier leur présence dans les autres versions."),
        ]
    if name == "Eden":
        return [
            tr("Switch · Start in handheld mode at 1×. Keep the current graphics driver and normal game speed.",
               "Switch · Commencer en mode portable à 1×. Garder le pilote graphique actuel et la vitesse normale du jeu."),
            tr("Check full-screen rendering and controls. Keep docked mode or a lower scale as a separate test for one game.",
               "Contrôler l’affichage plein écran et les commandes. Tester le mode docké ou une échelle réduite séparément sur un seul jeu."),
        ]
    if name == "Cemu":
        return [
            tr("Wii U · Cemu Android · Map a GamePad once. Check touch and TV switching at native resolution.",
               "Wii U · Cemu Android · Configurer le GamePad une fois. Vérifier le tactile et la bascule TV à la résolution native."),
            tr("Graphics packs depend on the game and build. Leave resolution and FPS packs off for the first test.",
               "Les packs graphiques dépendent du jeu et de la version. Laisser les packs de résolution et de FPS désactivés pour le premier essai."),
        ]
    if name == "aPS3e":
        return [
            tr("PS3 · Keep the default CPU and LLVM settings. Start at 100% resolution scale if available.",
               "PS3 · Garder les réglages CPU et LLVM par défaut. Commencer à 100 % de résolution si possible."),
            tr("Let compilation finish before judging gameplay. Long-press a game for a custom configuration only if needed.",
               "Attendre la fin de la compilation pour juger la fluidité. Un appui long permet de personnaliser un jeu si nécessaire."),
        ]
    if name == "Vita3K":
        return [
            tr("PS Vita · Keep the default driver and 1× resolution if available. Check the front/rear touch toggle if provided.",
               "PS Vita · Garder le pilote par défaut et la résolution 1× si disponible. Vérifier la bascule tactile avant/arrière si elle existe."),
            tr("Check the installed Android build before testing fractional scaling. Verify text and touch alignment.",
               "Vérifier la version Android installée avant de tester une échelle fractionnaire. Contrôler le texte et l’alignement tactile."),
        ]
    if name == "RetroArch":
        return [tr("Save a core override for shared settings. Use a game override only for a specific exception.",
                   "Enregistrer une surcharge par cœur pour les réglages communs. Réserver la surcharge par jeu aux exceptions.")]
    if name == "DuckStation":
        return [tr("PS1 · Keep automatic game fixes. Start at native resolution and check the controller type.",
                   "PS1 · Garder les correctifs automatiques. Commencer en résolution native et vérifier le type de manette.")]
    if name == "melonDS":
        return [tr("DS · Start at native internal resolution. Save one screen layout and test touch.",
                   "DS · Commencer en résolution interne native. Enregistrer une disposition des écrans et tester le tactile.")]
    if name == "Flycast":
        return [tr("Dreamcast · Start at 480p and verify the original aspect ratio.",
                   "Dreamcast · Commencer en 480p et vérifier le format d’image d’origine.")]
    return [tr("Keep this build’s defaults. Verify the controller layout and audio. No preset for this package.",
               "Garder les réglages par défaut de cette version. Tester les commandes et le son. Aucun préréglage pour ce paquet.")]


def overview(snapshot=None, goal="balanced", lang="en"):
    """Build a checklist for common emulators or one firmware.load_snapshot result."""
    fr = lang == "fr"

    def tr(en, french):
        return french if fr else en

    goals = {"balanced": tr("Balanced", "Équilibre"), "quality": tr("Image quality", "Qualité d’image"),
             "battery": tr("Battery life", "Autonomie")}
    if lang not in ("en", "fr") or not isinstance(goal, str) or goal not in goals:
        raise ValueError(tr("Unknown setup goal or language.", "Objectif de réglage ou langue inconnue."))
    lines = [tr("Set up each emulator once", "Configurer chaque émulateur une fois") + " · " + goals[goal]]
    if snapshot is None:
        apps = [dict(name=name) for name in _COMMON]
        lines.append(tr("Common emulators · No device inventory loaded.",
                        "Émulateurs courants · Aucun inventaire chargé."))
    else:
        try:
            inventory = device_rp6.snapshot(snapshot)
        except (KeyError, TypeError, AttributeError):
            raise ValueError(tr("Choose a USB device inventory.", "Choisir un inventaire USB.")) from None
        apps = inventory["emulators"]
        lines.append(tr("Recognized in this USB inventory", "Reconnus dans cet inventaire USB") + f" · {len(apps)}")
        if not inventory["rp6"]:
            lines.append(tr("Retroid Pocket 6 model unconfirmed.", "Modèle Retroid Pocket 6 non confirmé."))
        if not apps:
            lines.append(tr("No recognized apps were visible. Check the installed packages and repeat USB detection.",
                            "Aucune application reconnue visible. Vérifier les paquets installés puis relancer la détection USB."))
            return "\n".join(lines)
    lines += [
        tr("Suggested starting points. This checklist applies no changes. Menus and features vary by version.",
           "Points de départ proposés. Cette liste ne modifie aucun réglage. Les menus et options varient selon la version."),
        tr("1. Back up the current settings. Open global settings from the main menu with no game running.",
           "1. Sauvegarder les réglages actuels. Ouvrir les réglages globaux du menu principal sans jeu en cours."),
        tr("2. Map controls once. Keep any automatic compatibility fixes. Existing game profiles can override global values.",
           "2. Configurer les commandes une fois. Conserver les éventuels correctifs automatiques. Les profils par jeu peuvent primer sur les valeurs globales."),
    ]
    if any(app["name"] in ("Dolphin", "PPSSPP", "PPSSPP Gold") for app in apps):
        lines.append(tr("3. Prepare the local preset from an exported copy. Review it and apply it once in the same build. If import is unavailable, enter the values in the app.",
                        "3. Préparer le préréglage local à partir d’une copie exportée. Le vérifier et l’appliquer une fois dans la même version. Sans option d’import, saisir les valeurs dans l’application."))
    for app in apps:
        name = app["name"]
        heading = name
        if snapshot is not None:
            version = app["version"] or tr("version unknown", "version inconnue")
            if app["version_code"] is not None:
                version += f' ({app["version_code"]})'
            heading = f'{name} · {version} · {app["paquet"]}'
        lines.extend(["", heading])
        lines.extend("• " + tip for tip in _tips(name, goal, fr))

    lines.extend(["", tr("Check once before keeping the defaults", "Contrôle avant de conserver ces réglages")])
    lines.append({
        "balanced": tr("Try a typical game and a demanding one. Check full speed, audio and controls after warm-up.",
                       "Essayer un jeu courant et un jeu exigeant. Contrôler vitesse, son et commandes après échauffement."),
        "quality": tr("Compare text and edges in the same scene. Go down one step if motion or audio deteriorates.",
                      "Comparer le texte et les contours dans la même scène. Baisser d’un cran si la fluidité ou le son se dégrade."),
        "battery": tr("Compare unplugged runs at equal brightness and duration. Keep the lowest clear resolution.",
                      "Comparer des essais sans câble à luminosité et durée égales. Garder la résolution la plus basse qui reste lisible."),
    }[goal])
    lines.append(tr("For one problem game, test a single change in its profile if available. Restore the backup if multiple games regress.",
                    "Si un seul jeu pose problème, tester un seul changement dans son profil s’il existe. Restaurer la sauvegarde si plusieurs jeux régressent."))
    return "\n".join(lines)
