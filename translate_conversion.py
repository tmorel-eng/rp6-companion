"""Render audit and conversion messages in English at the presentation boundary.

JSON, CSV, paths, command arguments, title IDs, checksums and status codes on
disk keep their original representation. Unknown inputs pass through unchanged.
"""
from __future__ import annotations

import re


_STATUS = {
    "auto": "automatic",
    "manuel": "manual",
    "interne": "internal",
    "piste": "track",
    "conserver": "keep",
    "optimise": "already compressed",
    "pilote": "trial",
    "annexe": "other file",
    "converti": "converted",
    "existe": "already exists",
    "outil absent": "missing tool",
    "espace insuffisant": "insufficient space",
    "sans gain": "no space saved",
    "annule": "cancelled",
    "interrompu": "interrupted",
    "erreur": "error",
}

_AUDIT = {
    "Inconnue": "Unknown",
    "Le dossier source n'existe pas.": "The source folder does not exist.",
    "Choisir deux dossiers séparés, sans inclusion de l'un dans l'autre.": "Choose two separate folders. Neither folder may contain the other.",
    "Destination hors dossier de sortie.": "The destination is outside the output folder.",
    "Lien symbolique / jonction dans la destination.": "The destination contains a symbolic link or junction.",
    "Descripteur trop volumineux": "The disc descriptor is too large.",
    "Référence absolue non autorisée": "Absolute file references are not allowed.",
    "Ligne FILE non reconnue": "Unrecognized FILE line.",
    "Piste non BINARY : conversion manuelle": "Track type is not BINARY. Convert it manually.",
    "Format piste non reconnu": "Unrecognized track format.",
    "CUE sans piste": "No tracks in the CUE file.",
    "Nombre de pistes GDI incohérent": "The GDI track count does not match.",
    "Ligne GDI non reconnue": "Unrecognized GDI line.",
    "Piste déclarée plusieurs fois": "The same track is listed more than once.",
    "Audit annulé": "Audit cancelled",
    "Composant Wii U": "Wii U component",
    "Switch 2 hors conversion, diagnostic USB possible": "Switch 2 has no conversion option. USB observation is available.",
    "Extension et dossier contradictoires": "The file extension conflicts with the console folder.",
    "Fichier interne d'un jeu ou de l'émulateur ; ne pas convertir isolément.": "Internal game or emulator file. Keep it with the other files.",
    "Playlist multi-disques : conserver et traiter les références ensemble.": "Keep the multi-disc playlist and process all its references together.",
    "Référencé dans une playlist : conversion manuelle pour conserver l'organisation.": "This file appears in a playlist. Convert it manually to preserve the layout.",
    "Déjà compressé ; compatibilité de la variante à confirmer avec l'émulateur.": "Already compressed. Check whether the emulator supports this variant.",
    "Pilote PS2 : CHD DVD zlib, test NetherSX2 obligatoire.": "PS2 trial with zlib-compressed DVD CHD. A NetherSX2 test is required.",
    "PS2 : mode pilote DVD uniquement (>900 Mio) ; vérifier NetherSX2.": "PS2 trial mode supports DVD images over 900 MiB only. Check in NetherSX2.",
    "ISO non identifié de manière sûre ou conversion non prise en charge.": "The ISO could not be reliably identified or conversion is unsupported.",
    "NKit détecté. Garder l’image et la tester dans Dolphin. Une conversion RVZ ne restaure pas le disque d’origine.": "NKit detected. Keep the image and test it in Dolphin. RVZ conversion cannot restore the original disc.",
    "Pistes partagées ou référencées dans une playlist.": "Tracks are shared or referenced by a playlist.",
    "CD PS2 ou Dreamcast CUE : traiter manuellement selon la compatibilité.": "Handle PS2 CDs and Dreamcast CUE files manually after checking compatibility.",
    "Console CD non identifiée ; placer le jeu dans un dossier explicite.": "Unknown CD system. Place the game in a folder named for the console.",
    "Format potentiellement complexe ou déjà réduit ; conservation prudente sans conversion.": "The format may be complex or already compressed. Keep the original file.",
    "WUA via Cemu Title Manager, vérifier Cemu Android et DLC/mises à jour.": "Use Cemu Title Manager for WUA. Check Cemu for Android, DLC and updates.",
    "Conserver NSP/XCI ; NSZ/XCZ dépend de la version Eden et de la compression bloc.": "Keep NSP/XCI. NSZ/XCZ support depends on the Eden version and block compression.",
    "Conserver le format pour la compatibilité.": "Keep the original format for compatibility.",
    "Dossier PS3 à vérifier avec RPCS3.": "Check the PS3 folder with RPCS3.",
    "Archive à une seule image possible. Utiliser « Vérifier tous mes jeux ».": "Possible single-image archive. Use “Verify all my games”.",
    "Archive : ne pas recomprimer ni extraire automatiquement (arcade/ROMs multiples).": "Avoid automatic extraction or recompression. This archive may contain an arcade set or multiple ROMs.",
    "Autre fichier (sauvegarde, BIOS, image, documentation, etc.).": "Other file, such as a save, BIOS, picture or documentation.",
    "Collision de nom de sortie": "Output filename conflict",
    "Les gains seront mesurés après contrôle. Aucune estimation Wii U ou Switch.": "Space savings are measured after verification. Estimates exclude Wii U and Switch.",
}

_CONVERSION = {
    "Sortie différente du SHA-256 enregistré.": "Output differs from the recorded SHA-256 hash.",
    "Fichier temporaire ou chemin non sûr.": "Temporary file or unsafe path.",
    "Preuve de conversion absente ou non concordante.": "Missing or mismatched conversion receipt.",
    "RP6_CONVERTER_TIMEOUT_SECONDS doit être un nombre positif et fini.": "RP6_CONVERTER_TIMEOUT_SECONDS must be a finite positive number.",
    "Annulé": "Cancelled",
    "Annulé.": "Cancelled.",
    "\nAnnulé.": "\nCancelled.",
    "Conversion annulée": "Conversion cancelled",
    "Sortie existante vérifiée avec les sources.": "Existing output verified against the sources.",
    "Sortie modifiée pendant la vérification.": "Output changed during verification.",
    "En-tête CSO v1 incompatible avec cet ISO.": "The CSO v1 header does not match this ISO.",
    "Table CSO tronquée.": "Truncated CSO index.",
    "WUA différent de la copie vérifiée.": "WUA differs from the verified copy.",
    "Source modifiée depuis l'audit.": "The source has changed since the audit.",
    "Descripteur ou pistes modifiés depuis l'audit.": "The descriptor or tracks have changed since the audit.",
    "Prévoir jusqu'à deux fois la taille du jeu + 256 Mio.": "Allow up to twice the game size plus 256 MiB.",
    "ISO restaurée différente (SHA-256)": "The restored ISO has a different SHA-256 hash.",
    "SHA-256 ISO identique": "ISO SHA-256 matches",
    "CHD verify + SHA-256 ISO identique ; essai NetherSX2 requis": "CHD verification passed and the ISO SHA-256 matches. Test in NetherSX2.",
    "Structure des pistes restaurées différente ; conversion manuelle.": "The restored track layout differs. Convert manually.",
    "Pistes restaurées différentes ; traitement manuel requis.": "The restored tracks differ. Manual processing is required.",
    "CHD verify + SHA-256 de chaque piste + géométrie CUE/GDI identiques (noms de fichiers exclus)": "CHD verification passed. All track SHA-256 hashes and the CUE/GDI layout match, excluding filenames.",
    "Sortie manquante ou vide.": "The output file is missing or empty.",
    "Sources modifiées pendant conversion.": "Source files changed during conversion.",
    "Aucun composant Wii U": "No Wii U components found.",
    "Résultat vide": "The output is empty.",
    "Fichier converti non conservé : aucune économie.": "The converted file saved no space and was discarded.",
    "Destination créée entre-temps.": "The destination was created by another operation.",
    "Destination créée entre-temps": "The destination was created by another operation.",
    "Copie de sortie différente": "The output copy differs from the verified file.",
    "Annulation : original intact.": "Cancelled. The original is unchanged.",
    "Aucun nouveau fichier éligible. Voir le filtre et les sorties déjà présentes.": "No new eligible files. Check the filter and existing outputs.",
    "Retroid Pocket 6 - audit local et conversion prudente. Python 3.10+.": "Retroid Pocket 6 local audit and verified conversion. Python 3.10+.",
    "Recommandations par jeu : retroid_audit.py conseils --help": "For per-game advice, run retroid_audit.py advice --help",
    "Limiter les conversions à une console": "Limit conversions to one console",
    "Autoriser WUA et WUX": "Allow WUA and WUX",
    "Conversion NSZ/XCZ suspendue en attente de tests réels. Audit disponible.": "NSZ/XCZ conversion is paused pending real tests. Auditing is available.",
    "Autoriser plusieurs essais Nintendo après validation sur console": "Allow multiple Nintendo trials after testing on the device",
    "Limiter la conversion à un format Nintendo": "Limit conversions to a single Nintendo format",
    "--limite doit être positive ou nulle": "--limite must be zero or a positive integer",
    "Rapports :": "Reports",
    "Audit uniquement : ajouter --oui pour autoriser la conversion.": "Audit only. Add --oui to allow conversion.",
    "Pour Nintendo, utiliser --limite 1 ou --lot-teste après essai sur console.": "For Nintendo, use --limite 1 or specify --lot-teste after testing on the device.",
    "Erreur :": "Error",
}

_NINTENDO = {
    "mise à jour": "update",
    "Opération annulée": "Operation cancelled",
    "Chemin hors de la source": "Path outside the source folder.",
    "XML trop grand": "XML file too large.",
    "Structure XML non prise en charge": "Unsupported XML structure.",
    "Identifiant Wii U inconnu, titre système ou démo": "Unknown Wii U ID, system title or demo.",
    "Version Wii U invalide": "Invalid Wii U title version.",
    "Identifiants app.xml et meta.xml incompatibles": "The IDs in app.xml and meta.xml are incompatible.",
    "Exécutable RPX absent pour la base": "The base game has no RPX executable.",
    "Titre Wii U imbriqué": "Nested Wii U title.",
    "Métadonnées d'un composant associé invalides": "A related component has invalid metadata.",
    "Mise à jour ou DLC sans jeu de base dans la source": "The source contains an update or DLC without the base game.",
    "Plusieurs exemplaires ou versions du même composant": "Multiple copies or versions of the same component.",
    "Métadonnées modifiées depuis l'audit": "Metadata changed since the audit.",
    "Taille des dossiers modifiée depuis l'audit": "Folder sizes changed since the audit.",
    "Fichier ou dossier absent après extraction WUA": "A file or folder is missing after WUA extraction.",
    "Contenu Wii U modifié pendant le traitement": "Wii U content changed during processing.",
    "En-tête WUX invalide": "Invalid WUX header.",
    "Table WUX tronquée": "Truncated WUX table.",
    "Secteur WUX manquant": "Missing WUX sector.",
    "En-tête WUD absent ou taille invalide": "Missing WUD header or invalid size.",
    "WUD incomplet": "Incomplete WUD image.",
    "La relecture du disque WUX diffère de la source WUD": "The reconstructed WUX image differs from the WUD source.",
    "Adresse hors du conteneur Switch": "Offset outside the Switch container.",
    "Fichier Switch incomplet": "Incomplete Switch file.",
    "Table Switch invalide ou non prise en charge": "Invalid or unsupported Switch table.",
    "Entrée Switch tronquée ou non standard": "Truncated or nonstandard Switch entry.",
    "Nom d'entrée Switch hors limites": "Switch entry name outside the allowed range.",
    "Nom d'entrée Switch non reconnu ou répété": "Unrecognized or duplicate Switch entry name.",
    "Structure NCZ inconnue": "Unknown NCZ structure.",
    "Compression solide ou format non lisible par blocs": "Solid compression or a format that cannot be read in blocks.",
    "Table de blocs NCZ incohérente": "Inconsistent NCZ block table.",
    "Taille des blocs NCZ incohérente": "Inconsistent NCZ block size.",
    "En-tête XCI non standard ou incomplet": "Nonstandard or incomplete XCI header.",
    "Partition de jeu introuvable": "Game partition not found.",
    "Format Switch inconnu": "Unknown Switch format.",
    "Aucune piste NCZ compressée par blocs": "No block-compressed NCZ track.",
    "Aucun contenu Switch de jeu identifié": "No Switch game content identified.",
    "Indice de mise à jour, DLC ou paquet combiné": "Possible update, DLC or combined package.",
    "Switch 2 hors conversion": "Switch 2 conversion is unsupported.",
    "DLC ou mise à jour probable, paquet conservé": "Likely DLC or update. Package kept.",
    "Format différent de l'audit": "The format differs from the audit.",
    "Conteneur restauré non identique à l'original, conversion rejetée": "The restored container differs from the original. Conversion rejected.",
    "Source modifiée pendant la conversion": "The source changed during conversion.",
}

_LIBRARY = {
    "Nom de jeu incompatible avec un fichier Windows": "This game name cannot be used as a Windows filename.",
    "Identifiant attendu, par exemple NPEB02461": "Enter a game ID such as NPEB02461.",
    "Le profil doit contenir exactement une valeur 4 pour Max LLVM Compile Threads dans Core.": "The Core section must contain exactly one Max LLVM Compile Threads entry set to 4.",
    "Préciser le nom de l'émulateur.": "Enter the emulator name.",
    "Identifiant de jeu non valide": "Invalid game ID.",
    "Retroid Pocket 6 • 8 Go": "Retroid Pocket 6 • 8 GB",
    "Fichier de réglages texte requis, 2 Mio maximum.": "Choose a text settings file up to 2 MiB.",
    "Fichier vide ou binaire": "Empty or binary file.",
    "Choisir aPS3e et le fichier YML portant l'identifiant exact du jeu.": "Choose aPS3e and the YML file named after the exact game ID.",
    "Max LLVM Compile Threads 4 → 2. Essai local à appliquer manuellement, sans garantie.": "Max LLVM Compile Threads 4 → 2. Apply this local trial manually. Results may vary.",
    "Sélectionner le profil aPS3e d'origine exporté.": "Select the original exported aPS3e profile.",
    "Exemple de chemin attendu /sdcard/ROMs ou /storage/ABCD-1234/ROMs": "Enter a path such as /sdcard/ROMs or /storage/ABCD-1234/ROMs.",
    "Indiquer un dossier de jeux partagé, hors données des applications.": "Choose a shared games folder outside app data.",
    "Indiquer le dossier de jeux sur la Retroid.": "Enter the games folder on the Retroid.",
    "Lecture annulée": "Scan cancelled",
    "Titre présumé": "Inferred title",
    "Chemin Android": "Android path",
    "à vérifier": "check manually",
    "raccourci": "shortcut",
    "fichier": "file",
    "Format non pris en charge ou métadonnées incomplètes": "Unsupported format or incomplete metadata.",
    "Descripteur principal ISO absent": "Missing ISO primary volume descriptor.",
}

_FIXED = {**_STATUS, **_AUDIT, **_CONVERSION, **_NINTENDO, **_LIBRARY}

# These templates only append data. The suffix may be a path in any language.
_PREFIX = {
    "Piste absente ou hors source : ": "Missing track or track outside the source folder — ",
    "Lien interdit : ": "Link not allowed — ",
    "Piste référencée par ": "Track referenced by ",
    "WUA proposé — ": "Suggested WUA — ",
    "Lien ou jonction dans ": "Link or junction in ",
    "Chemin absent ou non ordinaire ": "Missing or nonregular path — ",
    "XML invalide ": "Invalid XML file — ",
    "Champ XML absent ou ambigu ": "Missing or ambiguous XML field — ",
    "Entrée non ordinaire dans ": "Nonregular entry in ",
    "Nom ambigu ou incompatible avec Windows ": "Ambiguous or Windows-incompatible name — ",
    "Associé à ": "Linked to ",
    "Écart après extraction WUA — ": "Mismatch after WUA extraction — ",
    "Recensement des fichiers dans ": "Scanning files in ",
    "Formats activés — ": "Enabled formats — ",
    "WUX — SHA-256 du disque reconstruit en flux conforme au WUD ": "WUX — Reconstructed image SHA-256 matches the WUD source ",
}

_PATTERN = (
    (r"Vérification interrompue — délai dépassé \(([+\de.-]+) s\)\.",r"Verification interrupted — timed out (\1 s)."),
    (r"(.+) — empreinte inconnue\. Utiliser la version vérifiée du guide\.", r"\1 — unknown build. Use the verified build linked in the guide."),
    (r"(.+) — version trop ancienne\. Minimum requis ([\d.]+)\.", r"\1 — too old. Minimum required version is \2."),
    (r"(.+) — version non reconnue\. Minimum requis ([\d.]+)\.", r"\1 — unrecognized version. Minimum required version is \2."),
    (r"(\d+) fichiers trouvés\. Analyse des descripteurs…", r"Files found — \1. Checking disc descriptors…"),
    (r"(\d+) entrée\(s\) NCZ par blocs, fonctionnement à tester sous Eden", r"Block-compressed NCZ entries — \1. Test in Eden."),
    (r"((?:Wii U|Switch) · [A-Z]{3}) — essai sur la console conseillé", r"\1 — Test on the device."),
    (r"En-tête ([\w ]+) différent du dossier ([\w ]+)", r"The \1 header conflicts with the \2 folder."),
    (r"NSZ \(code (-?\d+)\)\. Vérifier la configuration locale, le format et la version de NSZ\. Sortie détaillée non enregistrée\.",
     r"NSZ (exit code \1). Check local settings, format and NSZ version. Detailed output was not logged."),
    (r"Outil externe : code (-?\d+)", r"External tool exit code \1"),
    (r"Espace libre requis ([\d.]+) Gio", r"Free space required — \1 GiB"),
    (r"Résultats dans (.+)\. Gain des sorties vérifiées ([\d.]+) Gio\.", r"Results in \1. Verified outputs saved \2 GiB."),
    (r"(\d+) fichiers physiques – ([\d.]+) Gio \(([\d.]+) Go\)", r"Files on disk — \1, totaling \2 GiB (\3 GB)"),
    (r"(\d+) conversions proposées, ([\d.]+) Gio de sources\.", r"Suggested conversions — \1, covering \2 GiB of source files."),
    (r"WUA — (\d+) composant\(s\), (\d+) fichiers, chemins, dossiers et SHA-256 conformes",
     r"WUA — \1 component(s), \2 files. Paths, folders and SHA-256 hashes match."),
    (r"(\d+) fichier\(s\) NCZ par blocs, SHA-256 du conteneur complet identique ([0-9a-f]{64})",
     r"Block-compressed NCZ files — \1. Full container SHA-256 matches \2"),
    (r"(\d+) entrées possibles, sans validation du lancement\. (.+)", r"Possible entries — \1. Launches unverified. \2"),
    (r"(-?[\d.]+) Gio",r"\1 GiB"),
)


def _message(text: str) -> str:
    if text in _FIXED:
        return _FIXED[text]
    if text.startswith("Réutilisation refusée — "):
        return "Reuse refused — " + _message(text.removeprefix("Réutilisation refusée — "))
    if text.startswith("Résidu temporaire ignoré — "):
        return "Skipped temporary file or folder — " + text.removeprefix("Résidu temporaire ignoré — ")
    for prefix, english in _PREFIX.items():
        if text.startswith(prefix):
            return english + text[len(prefix):]
    for pattern, english in _PATTERN:
        match = re.fullmatch(pattern, text)
        if match:
            return match.expand(english)
    return text


def translate(text: str) -> str:
    """Translate a known status, audit note, error or progress message."""
    if not isinstance(text, str) or not text:
        return text
    if text in _FIXED:
        return _FIXED[text]
    if match := re.fullmatch(r"(\s*)([^—\r\n]+?) — (-?[\d.]+) Gio — (.*)", text):
        spaces, status, gain, note = match.groups()
        if status in _STATUS:
            return f"{spaces}{_STATUS[status]} — {gain} GiB — {_message(note)}"
    if match := re.fullmatch(r"(\s*)([\w ]+) : ([\d.]+) Gio", text):
        spaces, name, size = match.groups()
        return f"{spaces}{_AUDIT.get(name,name)} — {size} GiB"
    if text.startswith("Statuts : "):
        counts = []
        for term in text[len("Statuts : "):].split(", "):
            name, sep, count = term.partition("=")
            if not sep or not count.isdigit():
                return text
            counts.append(_STATUS.get(name,name) + "=" + count)
        return "Status counts — " + ", ".join(counts)
    note, sep, others = text.partition(" | Doublon exact : ")
    if sep:
        return (_message(note) + " | " if note else "") + "Exact duplicate — " + others
    if text.endswith(". Playlist non modifiée."):
        path, sep, cause = text[:-len(". Playlist non modifiée.")].partition(" : ")
        if sep:
            return f"{path} — {_message(cause).rstrip('.')}. Playlist unchanged."
    direct = _message(text)
    if direct != text:
        return direct
    # Some warnings start with a folder name or a Wii U title ID.
    name, sep, reason = text.partition(" — ")
    if sep and (reason in _NINTENDO or reason.startswith(tuple(_PREFIX))):
        return name + sep + _message(reason)
    return text
