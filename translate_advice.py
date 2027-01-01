"""English wording for RP6 starting points, Sony profiles and launch checks.

Only emitted application phrases are translated. Keep IDs, paths, third-party
settings and player notes out of the translation dictionary.
"""
from __future__ import annotations

import re

_EN = {
    # Shared labels and starting settings
    "Expérimental": "Experimental",
    "À tester": "Untested",
    "Validé à la main": "Manually verified",
    "À revoir": "Review needed",
    "Incident": "Incident",
    "Équilibre": "Balanced",
    "Autonomie": "Battery life",
    "Qualité": "Quality",
    "Point de départ RP6": "RP6 starting point",
    "Tester": "Test",
    "Matériel": "Hardware",
    "Écarter du lot pour 8 Go": "Exclude from the 8 GB test queue",
    "Le projet Android expérimental indique 16 Go préférables et 12 Go possibles pour les petits jeux. Une conversion ne libère pas la RAM nécessaire à l’émulation.":
        "The experimental Android project recommends 16 GB and suggests that smaller games may work with 12 GB. Converting files does not free up the RAM needed for emulation.",
    "Limite matérielle probable": "Likely hardware limit",
    "Conserver": "Keep",
    "Eden · mode de jeu": "Eden · console mode",
    "Portable, échelle native 1× si disponible": "Handheld, native 1× scale if available",
    "Comparer une scène jouable en mode portable avant le mode docké. Sur 8 Go, laisser les extensions mémoire et les textures HD désactivées pour le premier essai.":
        "Test a playable scene in handheld mode before trying docked mode. On an 8 GB device, leave extended memory and HD textures off for the first run.",
    "Pilote graphique": "Graphics driver",
    "Garder le pilote fonctionnel pour comparer les formats":
        "Keep the working driver when comparing formats",
    "En cas d’artefacts sur les deux versions, comparer le pilote système au pilote déjà installé sur la même scène. Une version de Turnip supérieure ne garantit aucun gain.":
        "If both versions show visual artifacts, compare the system driver with the installed custom driver in the same scene. A newer Turnip release may give no improvement.",
    "Cadence et précision": "Frame rate and accuracy",
    "Cadence d’origine et précision par défaut": "Original frame rate and default accuracy",
    "Désactiver les modifications de cadence pour le test. Les options de précision varient selon la version d’Eden.":
        "Turn off frame rate mods for this test. Accuracy settings vary by Eden version.",
    "Cemu · packs graphiques": "Cemu · graphics packs",
    "Désactiver les packs optionnels au premier lancement":
        "Turn off optional packs for the first launch",
    "Vérifier le rendu d’origine, les commandes GamePad et la mise à jour avant de comparer un pack. Les versions Android diffèrent de Cemu PC.":
        "Check the original graphics, GamePad controls and game update before trying a pack. Android builds differ from Cemu on PC.",
    "aPS3e · configuration personnalisée": "aPS3e · custom configuration",
    "Profil de ce jeu, résolution à 100 %": "Per-game profile, resolution at 100%",
    "Appui long sur le jeu. Conserver les décodeurs et la cadence d’origine, noter le pilote et isoler la compilation du test en partie. Une compression ne réduit pas la charge LLVM.":
        "Long-press the game. Keep the original decoders and frame rate, note the driver and measure compilation separately from gameplay. Compression does not reduce the LLVM workload.",
    "NetherSX2 · préréglage": "NetherSX2 · preset",
    "Conserver les correctifs automatiques. Si le jeu reste stable, comparer Vulkan au moteur actuel sans changer d’autre paramètre.":
        "Keep automatic game fixes enabled. If the game stays stable, compare Vulkan with the current renderer while keeping all other settings unchanged.",
    "FAQ NetherSX2": "NetherSX2 FAQ",
    "Privilégier": "Prefer",
    "Résolution interne": "Internal resolution",
    "1× d’abord": "Start at 1×",
    "2× puis 3× si stable": "2×, then 3× if stable",
    "1× puis 2× si stable": "1×, then 2× if stable",
    "Observer l’interface et les ombres. Si ces éléments se décalent, revenir à la résolution native avant de toucher aux correctifs.":
        "Watch the interface and shadows. If they shift out of place, return to native resolution before adjusting game fixes.",
    "PPSSPP · moteur graphique": "PPSSPP · graphics backend",
    "Vulkan si disponible": "Vulkan if available",
    "Conserver la vitesse normale et les effets en mémoire tampon, sauf correctif spécifique de la version utilisée.":
        "Keep normal speed and buffered effects unless the installed version applies a specific game fix.",
    "Guide PPSSPP": "PPSSPP guide",
    "Résolution PSP": "PSP resolution",
    "2×, puis comparer 3×": "2×, then compare with 3×",
    "4× pour l’écran 1080p si fluide": "4× on the 1080p screen if smooth",
    "Réduire d’un palier en cas de ralentissements en jeu. Garder la fréquence PSP automatique et mesurer sans saut d’images.":
        "Lower the scale one step if gameplay slows down. Leave the PSP clock on automatic and test with frame skipping off.",
    "Dolphin · résolution interne": "Dolphin · internal resolution",
    "Garder les réglages EFB du profil du jeu et l’anticrénelage d’origine. Si le jeu ralentit après la hausse, revenir au palier précédent.":
        "Keep the game profile’s EFB settings and the original anti-aliasing setting. If the game slows down at the higher resolution, go back one step.",
    "Dolphin · moteur graphique": "Dolphin · graphics backend",
    "Vulkan, puis OpenGL en cas de défaut persistant": "Vulkan, then OpenGL if the issue persists",
    "Vérifier les effets et la vitesse dans une scène reproductible. Écarter les premières saccades de compilation de la comparaison.":
        "Check effects and speed in a repeatable scene. Leave initial compilation stutters out of the comparison.",
    "DuckStation · compatibilité": "DuckStation · compatibility",
    "Réglages automatiques du jeu, format d’origine":
        "Automatic game settings, original aspect ratio",
    "Garder les améliorations facultatives désactivées pour le premier essai. Si le jeu est stable, essayer la mise à l’échelle uniquement si le profil l’autorise.":
        "Leave optional enhancements off for the first test. If the game runs reliably, try upscaling only if the profile allows it.",
    "Azahar · rendu": "Azahar · rendering",
    "Vulkan, échelle 1× au premier essai": "Vulkan, 1× scale on the first run",
    "Comparer 2× si stable et vérifier aussi le second écran, les cinématiques et le tactile.":
        "If stable, compare with 2×. Check the second screen, cutscenes and touch input too.",
    "Identification de la plateforme": "Platform identification",
    "Confirmer le système et le logiciel utilisé": "Confirm the system and software in use",
    "Aucune optimisation spécifique proposée pour cette entrée. Vérifier la compatibilité sur Android avant toute modification.":
        "No specific optimization is available for this entry. Check Android compatibility before making changes.",
    "Informations insuffisantes": "Insufficient information",
    "Vérifier": "Check",
    "Réglages initiaux": "Initial settings",
    "Vitesse 100 %, aspect d’origine, saut d’images désactivé":
        "Speed 100%, original aspect ratio, frame skipping off",
    "Vérifier le son, les commandes et la sauvegarde avant toute amélioration graphique. Conserver le profil actuel si la partie est stable.":
        "Check audio, controls and saves before enhancing the graphics. Keep the current profile if the game runs reliably.",
    "Conseil général": "General guidance",

    # Sony game profiles
    "Hacks écran large": "Widescreen hacks",
    "Désactivés": "Off",
    "Mode analogique automatique": "Automatic analog mode",
    "Désactivé au démarrage": "Off at startup",
    "Désactivé": "Off",
    "Filtrage des sprites": "Sprite filtering",
    "Mise à l’échelle": "Upscaling",
    "Résolution native 1×": "Native resolution 1×",
    "Couleurs 24 bits": "24-bit color",
    "Désactivées": "Off",
    "Mode CPU": "CPU mode",
    "Interpréteur selon le profil": "Interpreter as specified by the profile",
    "Rendu": "Renderer",
    "Logiciel selon le profil": "Software renderer as specified by the profile",
    "Accélération CD-ROM": "CD-ROM speedup",
    "Désactivée": "Off",
    "PGXP · mode CPU": "PGXP · CPU mode",
    "Respecter la sélection automatique si PGXP est actif":
        "Keep automatic selection when PGXP is enabled",
    "Cache d’instructions": "Instruction cache",
    "Conserver l’émulation ICache": "Keep ICache emulation enabled",
    "Accès à la carte mémoire": "Memory card access",
    "Vitesse normale": "Normal speed",
    "Vidéos MDEC": "MDEC videos",
    "Pas d’accélération de lecture CD": "No CD read speedup",
    "PGXP · élimination des faces": "PGXP · face culling",
    "Relectures graphiques": "Graphics readbacks",
    "Rendu logiciel pour les relectures": "Software rendering for readbacks",
    "Profil DuckStation": "DuckStation profile",
    "Manettes locales": "Local controllers",
    "Tester le Multitap si plus de deux manettes sont nécessaires.":
        "Test Multitap if more than two controllers are needed.",
    "Vérifier le mode multijoueur du jeu et les ports actifs. La fiche ne confirme pas le fonctionnement sur Android.":
        "Check the game’s multiplayer mode and active ports. The listing does not establish Android support.",
    "Métadonnées DuckStation": "DuckStation metadata",
    "Piste PC, à vérifier sur Android": "PC setting to check on Android",
    "Cinématiques": "Cutscenes",
    "Tester la première vidéo en entier": "Watch the entire first video",
    "En cas d’image noire, comparer un lancement en rendu logiciel si proposé.":
        "If the screen goes black, try launching with the software renderer if available.",
    "Décalage des sprites et textes": "Misaligned sprites and text",
    "Comparer avec 1× si défaut d’affichage": "Compare with 1× if graphics look wrong",
    "Ne pas recopier les valeurs numériques du moteur PC.":
        "Avoid copying numeric values from the PC renderer.",
    "Effets et transparences": "Effects and transparency",
    "Rétablir les paramètres matériels automatiques si artefacts":
        "Restore automatic hardware settings if artifacts appear",
    "Éviter de désactiver systématiquement les lectures graphiques.":
        "Avoid turning off graphics readbacks across the board.",
    "Cycles EE et synchronisation": "EE cycles and synchronization",
    "Valeurs par défaut": "Default values",
    "Éviter les raccourcis de synchronisation en cas de blocage ou de son décalé.":
        "Avoid synchronization shortcuts if the game freezes or the audio falls out of sync.",

    # Format comparisons, identification and device diagnostics
    "Lecture dans Eden": "Loading in Eden",
    "Comparer avec le NSP ou XCI d’origine": "Compare with the original NSP or XCI",
    "Même pilote, même version du jeu et mêmes réglages. Vérifier la mise à jour et les DLC. Si seule la copie compressée reste noire, revenir à la source. Éviter les deux exemplaires dans les dossiers indexés simultanément.":
        "Use the same driver, game version and settings. Check the update and DLC. If only the compressed copy shows a black screen, go back to the original. Avoid indexing both copies at once.",
    "Incident Android documenté": "Documented Android issue",
    "Version chargée dans Cemu": "Version loaded by Cemu",
    "Comparer base, mise à jour et DLC": "Compare base game, update and DLC",
    "Vérifier le numéro de version, la détection dans le lanceur et la sauvegarde. Un WUX ne regroupe pas les mises à jour séparées.":
        "Check the version number, launcher detection and saves. WUX files do not bundle separate updates.",
    "Contrôle après conversion": "Post-conversion check",
    "Comparaison avec la source": "Compare with the source",
    "Même réglage que l’original": "Use the same settings as the original",
    "Vérifier chargements, musique, transitions, sauvegarde et reprise. Si seule la copie échoue, vérifier le format pris en charge avant de modifier le rendu.":
        "Check loading, music, transitions, saving and resuming. If only the copy fails, check format support before changing the renderer.",
    "État non reconnu": "Unknown status",
    "Identifiant non conforme pour cette console.": "Invalid ID for this system.",
    "Identifier le jeu de base, hors mise à jour ou DLC.":
        "Identify the base game, excluding updates and DLC.",
    "Choisir un jeu de base sans conflit.": "Select a base game with no conflicts.",
    "Métadonnées": "Metadata",
    "Métadonnées Wii U": "Wii U metadata",
    "Correspondance de conversion": "Conversion record",
    "L’identifiant contredit des métadonnées internes. Vérifier le fichier.":
        "The ID conflicts with internal metadata. Check the file.",
    "Pour valider, indiquer version, réglages et résultats du test sur un jeu identifié sans conflit.":
        "To verify a game, resolve any conflicting IDs and enter the emulator version, settings and test results.",
    "Fermer les autres applications et refaire exactement le même essai. Comparer les relevés avant d’augmenter la résolution.":
        "Close other apps and repeat the same test. Compare the measurements before increasing resolution.",
    "Si la fermeture a lieu pendant la compilation et si la valeur actuelle est 4, essayer 2 pour les threads max de compilation LLVM sans modifier PPU Threads.":
        "If the emulator closes during compilation and the current value is 4, try setting Max LLVM Compile Threads to 2. Keep PPU Threads unchanged.",
    "Fermeture signalée par Android": "Android reported a process exit",
    "Manque de mémoire signalé pour le processus": "Low memory reported for this process",
    "Diagnostic de l’application · code 3": "App diagnostics · code 3",
    "Mesurer": "Measure",
    "Incident Android": "Android incident",
    "Revenir au profil de référence": "Return to the baseline profile",
    "L’application a signalé un plantage ou une absence de réponse. Reproduire sur la source à réglages identiques et conserver le journal de l’émulateur. La cause reste à établir.":
        "The app crashed or stopped responding. Repeat with the original file and identical settings. Keep the emulator log to investigate the cause.",
    "Diagnostic USB": "USB diagnostics",
    "Comportement à reproduire": "Behavior to reproduce",
    "Comparer avec un lancement manuel": "Compare with a manual launch",
    "Contrôler le retour éventuel au menu et distinguer écran de chargement, compilation et blocage. Une image fixe seule ne suffit pas.":
        "Check whether the app returns to its menu. Distinguish loading and compilation from a freeze. A still frame alone is inconclusive.",
    "Observation USB": "USB observation",
    "Non identifié": "Unidentified",
    "Nom du fichier": "Filename",
    "Saisie manuelle": "Manual entry",
    "complément": "add-on",
    "À identifier": "Identification needed",
    "Date inconnue": "Unknown date",
    "version inconnue": "unknown version",
    "Complément": "Add-on",
    "Objectif inconnu": "Unknown goal",
    "Inconnue": "Unknown",
    "À confirmer": "To be confirmed",
    "Lancer le jeu de base, vérifier ensuite l’installation du complément.":
        "Launch the base game, then check whether the add-on is installed.",
    "Vérifier l’édition et les fichiers associés dans l’émulateur.":
        "Verify the edition and related files in the emulator.",
    "Contenu à vérifier": "Check content",
    "Profil suspendu": "Profile on hold",
    "Identification": "Identification",
    "Identifiant à confirmer": "Confirm game ID",
    "Même titre et même console. Vérifier la référence affichée par l’émulateur puis la saisir dans « Noter un essai ». La région reste à confirmer.":
        "The title and platform match. Check the ID in the emulator, then enter it under “Record a test”. Confirm the region too.",
    "Indice par nom uniquement": "Filename hint only",
    "Monter d’un seul palier après une partie stable, puis comparer la netteté et les ralentissements.":
        "After a stable play session, increase the scale by one step and compare sharpness and slowdowns.",
    "Comparer le mode normal sur la même scène, sans surplus de résolution. Garder la cadence du jeu si le mode normal ralentit.":
        "Compare normal mode in the same scene without upscaling. Preserve the game’s original speed if normal mode slows it down.",
    "Commencer en mode normal. Si la vitesse baisse durablement, comparer le mode Performance sur la même scène avant de le conserver.":
        "Start in normal mode. If speed stays low, compare Performance mode in the same scene before keeping it.",
    "Comparer après la compilation": "Compare after compilation",
    "Essai sur 8 Go": "Test on 8 GB",
    "Aucune valeur de réglage exploitable dans ce retour.":
        "No usable settings were provided in this report.",
    "Communauté · non validé chez vous": "Community · unverified on this device",
    "Comparer": "Compare",
    "Aucun conseil spécifique confirmé dans les bases chargées. Points de départ à tester.":
        "No confirmed game-specific advice in the loaded databases. Test the suggested starting points.",
    "Titre": "Title",
    "Console": "Platform",
    "Identifiant": "Game ID",
    "Origine ID": "ID source",
    "Émulateur": "Emulator",
    "État": "Status",
    "Chemin": "Path",
    "Valeur": "Value",
    "Pourquoi": "Reason",
    "Portée": "Evidence",
    "Référence": "Reference",

    # File evidence
    "Métadonnées internes inaccessibles ou non reconnues.":
        "Internal metadata unavailable or unrecognized.",
    "Jeu Wii U": "Wii U game",
    "Conflit à vérifier": "Conflicting IDs",
    "Identifiants ou consoles contradictoires. Profil par titre suspendu.":
        "Conflicting IDs or platforms. Game-specific profile on hold.",
    "Confirmer l’identifiant dans l’émulateur avant tout essai.":
        "Confirm the ID in the emulator before testing.",
    "Fichier PKG de plateforme à confirmer.": "Confirm the platform for this PKG file.",
    "Paquet ou archive. Vérifier la nature du contenu et son installation.":
        "Package or archive. Check the contents and installation.",
    "DOSSIER": "FOLDER",
    "Copie retrouvée dans les résultats. Vérifier séparément son fonctionnement en jeu.":
        "Copy found in the results. Test it separately in the emulator.",

    # Reference databases
    "8 Go": "8 GB",
    "RAM non précisée": "RAM unspecified",
    "Source non autorisée": "Source not allowed",
    "Réponse vide, binaire ou trop volumineuse": "Response is empty, binary or too large",
    "RP6 absente du catalogue public ou nom différent.":
        "RP6 missing from the public catalog or listed under another name.",
    "Aucun rapport approuvé et pertinent pour ce modèle.":
        "No relevant approved reports for this model.",
    "Choisir une des trois sources": "Select one of the three sources",
    "Empreinte de la version PPSSPP inattendue": "Unexpected checksum for this PPSSPP version",
    "Base de titres incomplète ou inconnue": "Incomplete or unrecognized game database",
    "INI Dolphin sans rubrique": "Dolphin INI has no sections",
    "Cache EmuReady ignoré.": "Ignored the EmuReady cache.",

    # Launch contracts
    "Chemin de jeu Android ou dossier autorisé manquant ou trop long.":
        "The Android game path or authorized folder is missing or too long.",
    "Utiliser un chemin partagé sous /sdcard, /storage/emulated/0 ou /storage/XXXX-XXXX.":
        "Use a shared path under /sdcard, /storage/emulated/0 or /storage/XXXX-XXXX.",
    "Chemin ambigu ou dossier réservé. Utiliser un dossier de jeux partagé.":
        "Ambiguous path or reserved folder. Use a shared games folder.",
    "Jeu hors du dossier autorisé dans l’émulateur. Vérifier la casse et le volume.":
        "Game outside the folder authorized in the emulator. Check letter case and storage volume.",
    "Association console et paquet inconnue. Utiliser le lancement manuel.":
        "Unknown system and package combination. Launch manually.",
    "Format non pris en charge par ce lanceur. Essayer manuellement.":
        "Unsupported format for this launcher. Try a manual launch.",
    "Paramètre Android non reconnu.": "Unrecognized Android argument.",
    "aPS3e nécessite le numéro de série vérifié du raccourci .ps3.":
        "aPS3e requires the verified game serial from the .ps3 shortcut.",
    "Identifiant Switch invalide ou complément. Sélectionner le jeu de base.":
        "Invalid Switch ID or add-on. Select the base game.",
    # Linked diagnostics and example data
    "Lancement USB": "USB launch",
    "Vérifier le dossier autorisé": "Check folder access",
    "Ouvrir ce jeu dans l’émulateur puis vérifier son dossier et le paquet Android avant de relancer la série.":
        "Open the game in the emulator. Check folder access and the Android package before trying the batch again.",
    "Observation incomplète": "Incomplete observation",
    "Refaire un essai manuel": "Repeat the test manually",
    "Confirmer le jeu au premier plan, la connexion USB et la durée du test.":
        "Check the game in the foreground, the USB connection and the test duration.",
    "DÉMONSTRATION • Données fictives": "DEMO • Sample data",
    "Exemple fictif d’une conversion. Aucun lancement n’a été testé.":
        "Sample conversion. No launch test was performed.",
    "Exemple PSP": "PSP example",
    "Exemple PS2": "PS2 example",
    "Rapport absent ou supérieur à 64 Mio": "Report missing or larger than 64 MiB",
    "Choisir un fichier bibliotheque-*.csv ou audit-*.json": "Select a bibliotheque-*.csv or audit-*.json file",
    "Choisir un rapport d’audit JSON v2 ou v3.": "Select a v2 or v3 JSON audit report.",
    "conflit": "conflict",
    "RAM min. disponible": "Minimum available RAM",
    "PSS max.": "Peak PSS",
    "Mio": "MiB",
}

_COMMUNITY = " Comparaison par nom exact normalisé, système et émulateur. Édition et version à vérifier."
_COPY = ". Validation en jeu distincte de celle de l’original."


def translate(text: str) -> str:
    """Return a known phrase in English, preserving unknown text verbatim."""
    if text in _EN:
        return _EN[text]
    if text.startswith("Pocket 6 · "):
        goal = text.removeprefix("Pocket 6 · ")
        if goal in {"Équilibre", "Autonomie", "Qualité"}:
            return "Pocket 6 · " + _EN[goal]
    if text.startswith("Autre Pocket 6 · "):
        ram = text.removeprefix("Autre Pocket 6 · ")
        if ram in {"8 Go", "RAM non précisée"}:
            return "Another Pocket 6 · " + _EN[ram]
    if text.endswith(_COMMUNITY):
        details = text.removesuffix(_COMMUNITY)
        return (_EN.get(details, details) +
                " Matched by normalized title, platform and emulator. Check the edition and version.")
    if text.startswith("Copie contrôlée de ") and text.endswith(_COPY):
        path = text.removeprefix("Copie contrôlée de ").removesuffix(_COPY)
        return f"Verified copy of {path}. Test this copy in the emulator separately from the original."

    match = re.fullmatch(r"La base indique ([a-zA-Z0-9_]+)\. Vérifier que le correctif automatique n’est pas écrasé par un réglage manuel\.", text)
    if match:
        return f"The database lists {match[1]}. Check that a manual setting does not override the automatic fix."
    match = re.fullmatch(r"Jusqu’à ([0-9]+) joueurs selon la fiche", text)
    if match:
        return f"Up to {match[1]} players according to the listing"
    match = re.fullmatch(r"Indice PCSX2 \(([a-zA-Z0-9_, ]+)\)\. (.+) Vérifier la présence du correctif dans la version de NetherSX2 utilisée\.", text)
    if match and match[2] in _EN:
        return (f"PCSX2 hint ({match[1]}). {_EN[match[2]]} "
                "Check whether your NetherSX2 version includes this fix.")

    match = re.fullmatch(r"(\d+) fiches • (\d+) avec conseil spécifique • (.+)", text)
    if match:
        return f"{match[1]} entries • {match[2]} with game-specific advice • {match[3]}"
    match = re.fullmatch(r"Références (\d+/\d+) • (.+)", text)
    if match:
        return f"References {match[1]} • {match[2]}"
    match = re.fullmatch(r"EmuReady • (\d+) rapports RP6, appariement local par titre, système et émulateur\.", text)
    if match:
        return f"EmuReady • {match[1]} RP6 reports, matched locally by title, system and emulator."
    match = re.fullmatch(r"(\d+) bases ou profils mis à jour • (\d+) sans fichier publié • (\d+) erreurs\.", text)
    if match:
        return f"Updated databases or profiles • {match[1]} updated • {match[2]} unavailable • {match[3]} errors."
    match = re.fullmatch(r"(.+) • HTTP (\d+), conservation du cache précédent\.", text)
    if match:
        return f"{match[1]} • HTTP {match[2]}, keeping the previous cache."
    if text.endswith(". Ancienne copie éventuelle conservée.") and " • " in text:
        name, _, detail = text.removesuffix(". Ancienne copie éventuelle conservée.").partition(" • ")
        return f"{name} • {_EN.get(detail, detail)}. Kept any previously saved copy."
    for start, label in (("Base illisible — ", "Cannot read database — "),
                         ("Fiche de correspondance ignorée — ", "Ignored conversion record — ")):
        if text.startswith(start):
            return label + text.removeprefix(start)
    return text
