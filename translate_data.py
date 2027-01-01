"""Render recognized emulator advice and USB diagnostics in English.

The French records and their technical keys remain unchanged. Translate one
display field at a time. Never feed untrusted titles, notes or paths through
a generic word-replacement operation.
"""
from __future__ import annotations

import re


_WORDS = {
    "Activé": "Enabled",
    "Désactivé": "Disabled",
    "Sûr": "Safe",
    "Rapide": "Fast",
    "Moyen": "Medium",
    "2048 échantillons": "2048 samples",
    "Automatique": "Auto",
    "Par défaut": "Default",
    "Au plus proche": "Nearest",
    "Linéaire": "Linear",
    "Profil Dolphin fourni": "Supplied Dolphin profile",
    "Conserver": "Keep",
    "conserver": "Keep",
    "vérifier": "Check",
    "Profil PPSSPP local, édition non vérifiée": "Local PPSSPP profile, unverified release",
}

_DOLPHIN = {
    "Double cœur": "Dual Core",
    "La synchronisation du jeu peut dépendre de cette option.": "The game may rely on this setting for correct timing.",
    "Émulation de la MMU": "Emulate the MMU",
    "Conserver la gestion mémoire prévue pour ce jeu.": "Keep the memory management settings for this game.",
    "Émulation audio DSP HLE": "DSP HLE audio emulation",
    "Vérifier le son en jeu et dans les cinématiques.": "Check audio during gameplay and cutscenes.",
    "Synchronisation CPU et GPU": "Synchronize CPU and GPU",
    "Vérifier la stabilité des scènes chargées.": "Check stability in demanding scenes.",
    "Cache CPU précis": "Accurate CPU cache",
    "Ce réglage concerne la fidélité de l’émulation du processeur.": "This setting affects CPU emulation accuracy.",
    "Calcul de l’indicateur FPRF": "Calculate FPRF",
    "Conserver la précision des calculs prévue par le profil.": "Keep the calculation precision specified by the profile.",
    "Calcul précis des NaN": "Accurate NaNs",
    "Ce réglage influence certains calculs du jeu.": "This setting affects some in-game calculations.",
    "Synchronisation des boucles d’attente": "Sync on idle skip",
    "Respecter la synchronisation du titre.": "Keep the timing settings for this game.",
    "Ignorer les accès du CPU à l’EFB": "Skip EFB Access from CPU",
    "Case inversée sur Android. Vérifier les effets interactifs.": "Android reverses this checkbox. Check interactive effects.",
    "Ignorer les changements de format EFB": "Ignore EFB Format Changes",
    "Case inversée sur Android. Vérifier les effets de rendu.": "Android reverses this checkbox. Check rendering effects.",
    "Désactiver la boîte englobante": "Disable Bounding Box",
    "Case inversée sur Android. Certains jeux utilisent cette détection.": "Android reverses this checkbox. Some games rely on bounding box detection.",
    "Copier l’EFB uniquement vers une texture": "Store EFB Copies to Texture Only",
    "Cette option détermine si la copie passe par la RAM.": "This controls whether the copy goes through RAM.",
    "Copier le XFB uniquement vers une texture": "Store XFB Copies to Texture Only",
    "Vérifier les images et vidéos relues depuis la RAM.": "Check images and videos read back from RAM.",
    "Différer l’invalidation du cache EFB": "Defer EFB Cache Invalidation",
    "Vérifier les effets qui dépendent de la lecture du tampon vidéo.": "Check effects that read from the framebuffer.",
    "Différer les copies EFB vers la RAM": "Defer EFB Copies to RAM",
    "Vérifier les effets et les transitions.": "Check effects and transitions.",
    "Afficher immédiatement le XFB": "Immediately Present XFB",
    "Cette option influe sur le moment où l’image est affichée.": "This controls when the frame appears.",
    "Ignorer les images dupliquées": "Skip Duplicate Frames",
    "Vérifier la régularité des mouvements.": "Check that motion stays smooth.",
    "Mettre les copies EFB à l’échelle": "Scaled EFB Copy",
    "Vérifier les effets lors d’un changement de résolution.": "Check effects when changing resolution.",
    "Arrondir les coordonnées des sommets": "Vertex Rounding",
    "Vérifier les contours 2D à résolution supérieure à la résolution native.": "Check 2D edges above native resolution.",
    "Saut d’interruptions vidéo (VBI Skip)": "VBI Skip",
    "Éviter de forcer cette option globalement pour gagner en fluidité.": "Avoid forcing this setting globally to improve performance.",
    "Forcer le balayage progressif": "Force Progressive Scan",
    "Vérifier les vidéos entrelacées et les transitions.": "Check interlaced video and transitions.",
    "Précision du cache de textures": "Texture Cache Accuracy",
    "Vérifier que les textures changent au bon moment.": "Check that textures update at the right time.",
    "Éliminer les sommets invisibles sur le CPU": "CPU vertex culling",
    "Le moteur du jeu peut modifier la charge de rendu.": "The rendering workload depends on the game engine.",
    "Format d’image suggéré": "Suggested aspect ratio",
    "Laisser le profil guider le mode automatique.": "Let the profile guide automatic aspect ratio selection.",
    "Format d’image": "Aspect ratio",
    "Contrôler les proportions de l’image et des menus.": "Check the proportions of the image and menus.",
    "Calcul rapide de la profondeur": "Fast Depth Calculation",
    "Vérifier les objets qui se chevauchent.": "Check for problems with overlapping objects.",
    "Anticrénelage MSAA": "Multisample anti-aliasing (MSAA)",
    "Éviter de forcer un niveau global différent pour ce titre.": "Avoid overriding this game's setting with a global value.",
    "Décodage des textures par le GPU": "GPU Texture Decoding",
    "Vérifier les textures et les chargements.": "Check textures and loading times.",
    "Rendu graphique multithread": "Multithreaded graphics backend",
    "Comparer la stabilité des scènes complexes.": "Compare stability in complex scenes.",
    "Détecter les mipmaps arbitraires": "Arbitrary Mipmap Detection",
    "Vérifier les effets et textures à distance.": "Check distant effects and textures.",
    "Filtrage des textures": "Texture Filtering",
    "Un filtre forcé peut perturber certains effets.": "Forcing a filter can break some effects.",
    "Forcer les couleurs vraies": "Force True Color",
    "Contrôler les couleurs dans les dégradés.": "Check color gradients.",
    "Désactiver le filtre de copie": "Disable Copy Filter",
    "Comparer la netteté des effets avec les réglages natifs.": "Compare effect sharpness with native settings.",
    "Requêtes de performance émulées": "Emulate performance queries",
    "Réglage interne au profil, à laisser géré par Dolphin.": "Let Dolphin manage this internal profile setting.",
}

_PSP = {
    "Graphismes → Pas d’effets en mémoire tampon": "Graphics → Skip buffer effects",
    "En rendu matériel, le jeu exige les effets en mémoire tampon. Les ignorer peut masquer l’image.": "Hardware rendering requires buffer effects for this game. Skipping them may cause a blank screen.",
    "Graphismes → Ignorer les lectures du GPU": "Graphics → Skip GPU Readbacks",
    "Non": "No",
    "Le jeu dépend des lectures du processeur graphique. Les omettre peut altérer l’affichage.": "This game relies on GPU readbacks. Skipping them can cause display glitches.",
    "Système → Fréquence d’horloge du système PSP": "System → PSP system clock speed",
    "Par défaut (0)": "Default (0)",
    "Supprimer toute fréquence PSP forcée pour ce jeu. Ce réglage concerne le processeur émulé.": "Remove any PSP clock override for this game. This setting affects the emulated CPU.",
    "Progression": "Saving progress",
    "Utiliser les sauvegardes du jeu": "Use in-game saves",
    "PPSSPP déconseille les sauvegardes instantanées pour ce titre. Vérifier le chargement après relance.": "PPSSPP advises against save states for this game. Restart the game and check that your save loads.",
    "Moteur de rendu": "Renderer",
    "Rendu logiciel prévu par le profil": "Software rendering specified by the profile",
    "PPSSPP peut sélectionner le rendu logiciel à l’initialisation. Ne pas imposer Vulkan pour ce titre.": "PPSSPP may choose software rendering at startup. Avoid forcing Vulkan for this game.",
    "Non, imposé par le profil": "No, enforced by the profile",
    "Le correctif rétablit les lectures nécessaires au rendu.": "This fix restores the readbacks needed for rendering.",
    "Graphismes → Réduire la définition des effets": "Graphics → Lower resolution for effects",
    "Activé par le profil": "Enabled by the profile",
    "Seuls certains effets sont concernés. Il est inutile de diminuer d’emblée la résolution du jeu entier.": "Only certain effects are affected. Try this before lowering the resolution of the entire game.",
    "Désactivé par le profil": "Disabled by the profile",
    "Le jeu peut afficher des défauts quand certains effets sont calculés en basse définition.": "Rendering some effects at low resolution may cause visual glitches.",
    "Graphismes → Limiter à 30 images/s": "Graphics → Limit framerate to 30 fps",
    "Le profil adapte la cadence de ce titre. Vérifier le rythme du jeu avant de viser 60 images/s.": "The profile adjusts the frame rate for this game. Check game speed before targeting 60 fps.",
    "Automatique en multijoueur ad hoc": "Automatic in ad hoc multiplayer",
    "Ce comportement concerne les parties en groupe ad hoc. Ne pas imposer 30 images/s à toutes les parties solo.": "This applies to ad hoc multiplayer. Avoid forcing 30 fps in all single-player sessions.",
    "Cadence": "Frame rate",
    "Respecter le plafond interne à 60 images/s": "Keep the internal 60 fps cap",
    "Le plafond ne signifie pas que le jeu atteint 60 images/s. Conserver sa vitesse normale.": "A 60 fps cap does not guarantee 60 fps. Keep the game running at normal speed.",
    "Validation": "Confirm button",
    "Bouton cercle prévu par le profil": "Circle as specified by the profile",
    "Contrôler la validation des menus avant de changer le mappage général de la Retroid.": "Test menu confirmation before changing the Retroid's global controls.",
    "Langue PSP": "PSP language",
    "Anglais ou japonais selon le profil": "English or Japanese as specified by the profile",
    "Si le jeu reste en anglais ou en japonais, vérifier les langues prises en charge par cette édition.": "If the game stays in English or Japanese, check which languages this edition supports.",
    "Lecture du disque UMD": "UMD disc access",
    "Délais gérés par PPSSPP": "Delays managed by PPSSPP",
    "Des délais de lecture peuvent être nécessaires au démarrage. Comparer les chargements avant et après conversion.": "Startup may require read delays. Compare loading times before and after conversion.",
    "Vitesse gérée par PPSSPP": "Speed managed by PPSSPP",
    "Le jeu est sensible aux délais de lecture. Éviter les accélérations forcées.": "This game depends on read timing. Avoid forcing faster reads.",
    "Précision du stick analogique": "Analog stick accuracy",
    "Correction gérée par PPSSPP": "Correction managed by PPSSPP",
    "Vérifier les diagonales en jeu avant de remapper le stick au niveau d’Android.": "Check diagonal movement in the game before remapping the stick in Android.",
    "Correctifs internes PPSSPP": "Internal PPSSPP fixes",
    "Automatiques": "Automatic",
}

_PRACTICAL = {
    "Vérifier la lisibilité des textes et les superpositions d’objets en mouvement.": "Check that text is readable and moving objects overlap correctly.",
    "Vérifier les contours des éléments en 2D et les bords de l’image, surtout en haute résolution.": "Check the edges of 2D elements and the screen borders, especially at high resolution.",
    "Tester la vitesse des animations et le son à vitesse normale avant toute limitation de cadence.": "Check animations and audio at normal speed before limiting the frame rate.",
    "Vérifier que le jeu peut créer une sauvegarde et la recharger après un redémarrage.": "Confirm that the game can save and reload after a restart.",
    "Tester une cinématique et la reprise du jeu à la fin de la vidéo.": "Play a cutscene and check that gameplay resumes afterward.",
    "Écouter les transitions et les boucles audio, y compris au chargement d’une sauvegarde.": "Listen for problems with audio transitions and loops, including when loading a save.",
    "Si le multijoueur est utilisé, tester la création et la fermeture d’une session ad hoc.": "For multiplayer, test starting and closing an ad hoc session.",
    "Contrôler les couleurs et les effets de transparence en cours de partie.": "Check colors and transparency effects during gameplay.",
    "Contrôler les effets visuels après les transitions entre les menus et le jeu.": "Check visual effects after switching between menus and gameplay.",
    "Aucun réglage manuel équivalent n’est requis.": "No equivalent manual setting is required.",
}

_USB_SUMMARY = {
    "écran d’émulation non observé":"emulation screen not observed",
    "retour possible au menu pendant l’essai":"possible return to the menu during the test",
    "fermeture pour manque de mémoire": "process killed due to low memory",
    "plantage de l’application": "application crash",
    "plantage natif": "native crash",
    "application sans réponse": "application not responding",
    "fin de processus Android détectée, cause à vérifier": "Android process exited, cause to be checked",
    "observation interrompue": "observation interrupted",
    "processus disparu": "process disappeared",
    "jeu non observé au premier plan": "game not observed in the foreground",
    "application hors premier plan ou visibilité inconnue": "app in the background or visibility unknown",
    "image noire possible, chargement à vérifier": "possible black screen, check whether the game is loading",
    "image fixe possible, menu ou pause à vérifier": "possible still image, check for a menu or pause",
    "observation trop courte": "observation too short",
    "Aucun incident détecté pendant l'observation. Jeu à valider manuellement.": "No incident detected during observation. Verify the game manually.",
    "demande de lancement refusée ou non confirmée": "launch request rejected or unconfirmed",
    "même activité déjà au premier plan avant le lancement": "the same activity was already in the foreground before launch",
    "arrêt possible du processus d’émulation avant observation de l’écran du jeu": "the emulator process may have stopped before the game screen appeared",
    "menu aPS3e observé sans passage confirmé à l’écran d’émulation": "aPS3e menu observed without a confirmed switch to the emulation screen",
    "écran d’émulation aPS3e non observé": "aPS3e emulation screen not observed",
    "retour possible au menu aPS3e pendant l’essai": "possible return to the aPS3e menu during the test",
    "processus de rendu disparu, remplacé ou inaccessible": "renderer process missing, replaced or inaccessible",
    "sortie temporaire du premier plan": "app temporarily left the foreground",
    "historique des sorties non vérifiable sur cet intervalle": "unable to verify exit history for this interval",
    "trop peu de mesures de l’écran d’émulation": "too few samples from the emulation screen",
    "Aucun incident système confirmé.": "No system incident confirmed.",
    "Essai non concluant.": "Inconclusive test.",
}

_USB = {
    "Nom de paquet Android invalide. Utiliser Détecter.": "Invalid Android package name. Use Detect.",
    "ADB introuvable. Indiquer adb.exe dans Utilitaires.": "ADB not found. Set the path to adb.exe in Tools.",
    "Identifiant USB invalide.": "Invalid USB device identifier.",
    "ADB ne répond pas. Vérifier la connexion USB.": "ADB is not responding. Check the USB connection.",
    "Connecter une seule Retroid par USB et accepter l'autorisation.": "Connect one Retroid by USB and accept the authorization prompt.",
    "Emplacement du dossier de test non reconnu. Utiliser l'observation manuelle.": "Unrecognized test folder location. Use manual observation.",
    "SHA-256 indisponible sur la console.": "SHA-256 is unavailable on the device.",
    "Choisir un fichier de jeu pris en charge. PS3 et Switch 2 en mode observation uniquement.": "Choose a supported game file. PS3 and Switch 2 support observation only.",
    "Espace interne insuffisant ou indéterminé. Marge requise de 1 Gio.": "Internal storage is insufficient or unknown. Allow 1 GiB of extra space.",
    "Calcul SHA-256 sur le PC…": "Computing SHA-256 on the PC…",
    "Preuve de conversion absente ou non concordante.": "Missing or mismatched conversion proof.",
    "Fichier temporaire ou chemin non sûr.": "Temporary file or unsafe path.",
    "Copie USB non vérifiée. Aucune tentative de lancement.": "Could not verify the USB copy. No launch attempted.",
    "Nom non généré par cet outil": "The tool did not generate this name",
    "Copie modifiée, suppression refusée": "The copy has changed. Deletion refused.",
    "Nom USB invalide": "Invalid USB filename",
    "Choisir un lancement externe ou un fichier à transférer.": "Choose an external launch or a file to transfer.",
    "Attente du premier plan de 1 à 180 secondes.": "Set the foreground timeout to 1–180 seconds.",
    "Durée attendue de 15 à 1800 secondes.": "Set the duration to 15–1800 seconds.",
    "Émulateur absent ou accès Android refusé": "Emulator missing or Android access denied",
    "Pour PS3 et Switch 2, laisser la case de transfert décochée.": "Leave transfer unchecked for PS3 and Switch 2.",
    "Demande transmise. Vérifier le jeu à l'écran.": "Request sent. Check which game appears on screen.",
    "Lancement non confirmé. Aucune mesure associée.": "Launch unconfirmed. No measurements linked.",
    "Connexion USB perdue": "USB connection lost",
    "Connexion USB perdue.": "USB connection lost.",
    "Écran d’émulation aPS3e observé. Vérifier le lancement du jeu.": "aPS3e emulation screen detected. Check that the game starts.",
    "Observation interrompue. Vérifier la connexion USB et la demande de lancement.": "Observation interrupted. Check the USB connection and launch request.",
    "Connexion USB indisponible en fin d'essai.": "USB connection unavailable at the end of the test.",
    "Analyse visuelle indisponible.": "Visual analysis unavailable.",
    "Essai possible si fermeture à la compilation — limiter uniquement les tâches de compilation LLVM à 2.": "If the game closes during compilation, try limiting only the LLVM compilation threads to 2.",
    "bon jeu chargé": "correct game loaded",
    "menus": "menus",
    "son": "audio",
    "commandes": "controls",
    "partie": "gameplay",
    "sauvegarde et rechargement": "saving and reloading",
    "non_concluant": "inconclusive",
    "interrompu": "interrupted",
    "observe": "observed",
}

_TEXT = {**_WORDS, **_DOLPHIN, **_PSP, **_PRACTICAL, **_USB_SUMMARY, **_USB}
_PSP_PREFIX = re.compile(r"([A-Z]{4}\d{5} · [A-Za-z0-9_]+\. )(.+)")
_DOLPHIN_PREFIX = re.compile(r"([A-Z0-9]{1,6}(?:r\d{1,5})?\.ini · [A-Za-z0-9_]+ = [a-z0-9]+\. )(.+)")
_PSP_INTRO = "Conserver les correctifs de la version installée. "
_OTHER = " Autres indicateurs du profil — "
_SAMPLE = re.compile(
    r"([\d.]+) s  ·  RAM disponible ([\d.]+|None) Mio  ·  PSS ([\w.:]+) ([\d.]+|None) Mio  ·  premier plan (True|False|None)"
)


def _internal(text: str) -> str:
    """PPSSPP may append two practical checks and a list of internal flag names."""
    if not text.startswith(_PSP_INTRO):
        return text
    body, separator, flags = text[len(_PSP_INTRO):].partition(_OTHER)
    parts = ["Keep the fixes included in the installed version."]
    for _ in range(2):
        check = next((s for s in _PRACTICAL if body == s or body.startswith(s + " ")), None)
        if not check:
            break
        parts.append(_PRACTICAL[check])
        body = body[len(check):].lstrip()
    if body or len(parts) == 1:
        return text
    if separator:
        if not re.fullmatch(r"[a-zA-Z0-9_]+(?:, [a-zA-Z0-9_]+)*\.",flags):
            return text
        parts.append("Other profile flags — " + flags)
    return " ".join(parts)


def translate(text: str) -> str:
    """Translate a known output field, leaving unknown text and technical values intact."""
    if not isinstance(text, str) or not text:
        return text
    if text in _TEXT:
        return _TEXT[text]
    if match := _DOLPHIN_PREFIX.fullmatch(text):
        return match[1] + _DOLPHIN.get(match[2], match[2])
    if match := _PSP_PREFIX.fullmatch(text):
        reason = match[2]
        return match[1] + (_PSP.get(reason) or _internal(reason))
    if text.startswith(_PSP_INTRO):
        return _internal(text)
    if match := re.fullmatch(r"Profil officiel PPSSPP (v\d+(?:\.\d+){1,3})", text):
        return "Official PPSSPP profile " + match[1]
    if match := _SAMPLE.fullmatch(text):
        time, ram, process, pss, visible = match.groups()
        status = {"True":"yes", "False":"no", "None":"unknown"}[visible]
        return (f"{time} s  ·  Available RAM {ram if ram != 'None' else '—'} MiB  ·  "
                f"PSS {process} {pss if pss != 'None' else '—'} MiB  ·  foreground {status}")
    if match := re.fullmatch(r"Ouvre le jeu sur la console maintenant\. Attente du premier plan pendant (\d+) s au maximum\.", text):
        return f"Open the game on the device now. Waiting up to {match[1]} s for the app to enter the foreground."
    if match := re.fullmatch(r"Copie temporaire → (/sdcard/RP6_Test/RP6auto_[a-f0-9]{32}\.[a-z0-9]{3}) \. En cas d'interruption, contrôler cette copie dans Fichiers\.", text):
        return f"Temporary copy → {match[1]} . If interrupted, check this copy in Files."
    if match := re.fullmatch(r"ADB — (.{0,230}) Vérifier le câble et l'autorisation USB\.", text, re.S):
        return f"ADB — {match[1]} Check the cable and USB authorization."
    # A status can include several independently detected findings and an output path.
    summary, separator, report = text.partition("  ·  ")
    findings = summary.split(" · ")
    if all(part in _USB_SUMMARY for part in findings):
        return " · ".join(_USB_SUMMARY[part] for part in findings) + separator + report
    return text
