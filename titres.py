"""Conseils hors ligne par ID de jeu exact pour aPS3e, Cemu et Eden.

Audit documentaire du 30 décembre 2026. Aucune valeur n'est appliquée.
Les identifiants Wii U et les résolutions sont relevés dans les règles des
packs Cemu cités sur chaque fiche. Les ID Switch ont été recoupés avec le
tableau de titres Switch 1 du dépôt github.com/3decker/3decker-NX (README).
Les performances annoncées par cet autre projet ne sont jamais transposées.
Les capacités multijoueurs Nintendo concernent le jeu original et ne prouvent
pas que le même nombre de manettes fonctionnera sous Android.
"""
from __future__ import annotations

import re
import unicodedata
from urllib.parse import quote

TITLES: dict[tuple[str, str], str] = {}
_RULES: dict[tuple[str, str], list[dict[str, str]]] = {}
_CEMU = "https://github.com/cemu-project/cemu_graphic_packs/blob/master/"
_EDEN = "https://git.eden-emu.dev/eden-emu/eden/pulls/"
_NINTENDO = "https://www.nintendo.com/fr-fr/Jeux/Jeux-Nintendo-Switch/"
_PS3 = "https://github.com/aenu1/aps3e/"


def _rule(setting: str, value: str, reason: str, source: str, confidence: str,
          action: str = "Vérifier") -> dict[str, str]:
    return dict(setting=setting, value=value, reason=reason, source=source,
                confidence=confidence, action=action)


def _add(system: str, game_id: str, name: str, *rows: dict[str, str]) -> None:
    key = system, game_id
    if key in TITLES or not rows:
        raise ValueError(f"Titre en double ou sans recommandation, {key}")
    TITLES[key] = name
    _RULES[key] = list(rows)


def _pack(path: str) -> str:
    return _CEMU + quote(path, safe="/") + "/rules.txt"


def _wii(name: str, suffixes: str, pack: str, test: str, *extras: dict[str, str],
         hd: bool = False, lower: bool = True) -> None:
    """Uniquement les ID de jeux de base. Les packs peuvent aussi viser des démos."""
    url = _pack(pack if "/" in pack else "Resolutions/" + pack + "_Resolution")
    native = "1920 × 1080" if hd else "1280 × 720"
    fallback = "1280 × 720" if hd else "960 × 540"
    reason = (
        "Garder la définition du jeu si la partie est fluide. "
        if lower else "Le pack ne propose pas de palier 720p au format 16/9. "
    )
    if lower:
        reason += (f"Si le rendu ralentit et que Cemu Android propose le pack, comparer {fallback} "
                   "sur la même scène. Ce test réduit la netteté. ")
    reason += f"À contrôler en jeu — {test}."
    display = _rule("Cemu · résolution TV du jeu", native + " · 16/9", reason, url,
                    "Référence du pack Cemu · essai Android", "Conserver")
    for suffix in suffixes.split():
        _add("wiiu", "00050000" + suffix, name, display, *extras)


_wii("Mario Kart 8", "1010EB00 1010EC00 1010ED00", "src/MarioKart8/Graphics",
     "un départ en écran partagé avec les manettes prévues",
     _rule("Cemu · 60FPS Splitscreen", "Laisser désactivé au premier essai",
           "À trois ou quatre joueurs, la modification force le dessin de chaque vue à chaque image. "
           "Mesurer la stabilité en mode normal avant de l’essayer, si elle existe dans ce port.",
           _pack("src/MarioKart8/Mods/60FPSMultiplayer"), "Description du pack Cemu", "Conserver"))
_wii("The Legend of Zelda: Breath of the Wild", "101C9300 101C9400 101C9500",
     "src/BreathOfTheWild/Graphics", "une promenade à l’extérieur puis un sanctuaire",
     _rule("Cemu · FPS++", "Référence initiale sans FPS++",
           "Le pack modifie la cadence et la vitesse de certaines actions. Si des anomalies physiques "
           "apparaissent à haute fréquence, refaire la scène sans cette modification.",
           _pack("src/BreathOfTheWild/Mods/FPS++"), "Avertissement du pack Cemu"))
_wii("The Legend of Zelda: The Wind Waker HD", "10143400 10143500 10143600",
     "WindWakerHD", "la navigation en mer et le rendu des lumières", hd=True)
_wii("The Legend of Zelda: Twilight Princess HD", "1019C800 1019E500 1019E600",
     "TwilightPrincessHD", "une zone extérieure et une transition vers un donjon", hd=True, lower=False)
_wii("Super Smash Bros. for Wii U", "10110E00 10145000 10144F00", "src/SuperSmashBros/Graphics",
     "un combat à quatre avec effets et objets", hd=True)
_wii("Splatoon", "10176900 10176A00 10162B00", "src/Splatoon/Graphics",
     "la visée et l’accès à l’écran du GamePad pendant le tutoriel")
_wii("Super Mario 3D World", "10145D00 10145C00 10106100", "SuperMario3DWorld",
     "une section demandant l’écran tactile du GamePad")
_wii("Mario Tennis: Ultra Smash", "101A3500 101A3600 10199000", "MarioTennis",
     "les échanges rapides en double et l’affectation des quatre manettes")
_wii("Donkey Kong Country: Tropical Freeze", "10137F00 10138300 10144800", "DonkeyKongTropicalFreeze",
     "le défilement dans un niveau rapide et le mode à deux")
_wii("Captain Toad: Treasure Tracker", "10180600 10180700 10180500", "CaptainToad",
     "les interactions tactiles et la rotation de la caméra")
_wii("Yoshi’s Woolly World", "10131F00 10184E00 10184D00", "YoshisWoollyWorld",
     "le premier niveau puis le retour sur la carte",
     _rule("Cemu · 60 FPS World Map", "Désactivé pour mesurer les performances du jeu d’origine",
           "Le monde de sélection peut fonctionner à 30 images/s. Vérifier la vitesse pendant un niveau "
           "avant de conclure à un ralentissement.",
           _pack("Mods/YoshisWoollyWorld_60fpsMap"), "Description du pack Cemu", "Conserver"))
_wii("Mario Party 10", "10162D00 10162E00 10161F00", "MarioParty10",
     "la détection des manettes et un mini-jeu à mouvements")
_wii("New Super Mario Bros. U", "10101C00 10101D00 10101E00", "src/NewSuperMarioBrosU/Graphics",
     "le passage de l’écran titre au premier niveau puis un saut à plusieurs")
_wii("New Super Luigi U", "10142200 10142300 10142400", "src/NewSuperMarioBrosU/Graphics",
     "le premier niveau et la précision des sauts")
_wii("New Super Mario Bros. U + New Super Luigi U", "1014B700 1014B800", "src/NewSuperMarioBrosU/Graphics",
     "le lancement des deux aventures du disque")
_wii("Pikmin 3", "1012BC00 1012BD00 1012BE00", "Pikmin3", "la sélection d’un groupe et la visée")
_wii("Rayman Legends", "1010B100 10111400 10112600 10138E00 10139500", "RaymanLegends",
     "la synchronisation du son dans un niveau musical", hd=True)
_wii("Star Fox Zero", "101B0400 101B0500", "StarFoxZero",
     "la vue cockpit et la visée en alternant les affichages")
_wii("Kirby et le Pinceau arc-en-ciel", "101ABC00 101B5100", "KirbyRainbow",
     "le tracé tactile d’une ligne sur le GamePad")
_wii("Minecraft: Wii U Edition", "101D9D00 101D7500 101DBE00", "MinecraftWiiUEdition",
     "la distance d’affichage dans une partie chargée puis le retour à la sauvegarde")
_wii("Sonic Lost World", "10135700 1012B100 10128F00", "src/SonicLostWorld/Graphics",
     "la vitesse du défilement et le son pendant une accélération")
_wii("LEGO City Undercover", "10101A00 10101B00 10142F00", "src/LEGOCityUndercover/Graphics",
     "la traversée de la ville à bord d’un véhicule")
_wii("Mario & Sonic aux Jeux Olympiques de Rio 2016", "10190300 101E5300 101E5400",
     "src/M&SRio2016/Graphics", "un départ de course et une épreuve à commandes différentes")
_wii("Mario & Sonic aux Jeux Olympiques d’hiver de Sotchi 2014", "10106900 1010C700 1010C800",
     "src/M&SSochi2014/Graphics", "la réponse des commandes de mouvement pendant une descente")
_wii("Sonic Boom: L’Ascension de Lyric", "10175B00 10177800 10191F00",
     "src/SonicBoomRiseOfLyric/Graphics", "un passage entre deux zones et un combat en équipe")


def _eden(number: int, symptom: str, advice: str, android: bool = False) -> dict[str, str]:
    evidence = "Eden · Android cité" if android else "Eden · à confirmer sur Android"
    return _rule("Eden · " + symptom, "Vérifier la présence du correctif #" + str(number),
                 advice, _EDEN + str(number), evidence)


def _local(label: str, value: str, why: str, link: str) -> dict[str, str]:
    return _rule("Manettes · " + label, value, why + " Vérifier les entrées dans Eden.",
                 link if link.startswith("https://") else _NINTENDO + link + ".html",
                 "Nintendo · jeu d’origine", "Tester")


def _multi(url: str, scene: str, number: int = 4) -> dict[str, str]:
    return _local("même écran", f"1 à {number} joueurs sur Switch",
                  f"Attribuer une manette par joueur. Tester {scene} à deux puis à quatre.", url)


_ART = _eden(3511, "couleurs ou géométrie anormales",
             "Si des artefacts apparaissent juste après le chargement, reproduire la même transition. "
             "Eden a corrigé une cause dans Vulkan. Vérifier la version avant de changer de pilote.")
_THREADS = _eden(4548, "baisse de vitesse après une mise à jour",
                 "Le projet signale une régression liée au multithreading, corrigée après la modification "
                 "#4254. Rejouer la même scène sans changer le nombre de cœurs.", True)

_add("switch", "0100152000022000", "Mario Kart 8 Deluxe",
     _eden(3953, "clignotements en course",
           "Le correctif vise notamment le pilote Qualcomm d’origine sur Android. Si ce pilote est "
           "utilisé, tester une course entière avant d’essayer un autre pilote.", True),
     _multi("Mario-Kart-8-Deluxe-1173281", "la même course en écran partagé"))
_add("switch", "010015100B514000", "Super Mario Bros. Wonder",
     _rule("Eden · GPU Fence Behavior", "Réglage par défaut si #4477 est intégré",
           "Les anomalies de géométrie du monde 4 avaient motivé le mode Strict dans #4182. "
           "Eden a ensuite ciblé la synchronisation nécessaire. Ne pas forcer Strict globalement.",
           _EDEN + "4477", "Évolution documentée dans Eden", "Conserver"),
     _multi("https://www.nintendo.com/fr-fr/Assistance/Nintendo-Switch/Comment-lancer-une-partie-en-ligne-ou-en-multijoueur-local-Super-Mario-Bros-Wonder--2468067.html",
            "le premier stage en coopération"))
_add("switch", "0100000000010000", "Super Mario Odyssey",
     _rule("Eden · GPU Buffer Readback", "Ne pas chercher cette option après #4477",
           "Le réglage indiqué par #4182 pour les particules figées a ensuite été supprimé. "
           "S’il est absent, tester les effets de particules dans la version installée avant tout changement.",
           _EDEN + "4477", "Évolution documentée dans Eden", "Conserver"))
_add("switch", "0100F2C0115B6000", "The Legend of Zelda: Tears of the Kingdom",
     _rule("Eden · GPU Fence Behavior", "Accurate uniquement si les sanctuaires scintillent",
           "Essai issu de #4182, uniquement si ce choix existe dans le profil du jeu. Refaire le même "
           "sanctuaire, puis restaurer la valeur précédente si le scintillement persiste ou si le jeu ralentit.",
           _EDEN + "4182", "Ancienne option Eden · essai conditionnel", "Tester"), _ART)
_add("switch", "01007EF00011E000", "The Legend of Zelda: Breath of the Wild",
     _rule("Eden · écran noir en XCZ", "Comparer avec le XCI d’origine, même mise à jour",
           "Un écran noir en XCZ a été signalé sous Android. Le correctif #4924 vise le bureau. "
           "Éviter d’indexer les deux copies en même temps et vérifier la version du jeu réellement chargée.",
           _EDEN + "4924", "Incident signalé sur Android"), _ART)
_add("switch", "01002DA013484000", "The Legend of Zelda: Skyward Sword HD",
     _eden(3637, "yeux des personnages mal rendus",
           "Ce défaut de rendu Vulkan a fait l’objet d’un correctif testé sur Android. Vérifier les visages "
           "dans une cinématique avant de modifier la précision GPU.", True))
_add("switch", "01006BB00C6F0000", "The Legend of Zelda: Link’s Awakening", _THREADS)
_add("switch", "0100BC0018138000", "Super Mario RPG", _THREADS)
_add("switch", "010028600EBDA000", "Super Mario 3D World + Bowser’s Fury",
     _eden(3333, "ralentissement isolé",
           "Un ralentissement entre les mondes 6 et 7 de 3D World a provoqué l’annulation du changement "
           "#3263. Comparer ce passage à un niveau normal avant de réduire la résolution."),
     _multi("Super-Mario-3D-World-Bowser-s-Fury-1832228", "Super Mario 3D World, hors Bowser’s Fury,"))
_add("switch", "01004D300C5AE000", "Kirby et le monde oublié", _ART,
     _local("coopération", "2 manettes pour le mode duo",
            "Le deuxième joueur dirige Bandana Waddle Dee. Vérifier que les deux personnages se déplacent "
            "indépendamment.", "Kirby-et-le-monde-oublie-2045110"))
_add("switch", "0100C1F0051B6000", "Donkey Kong Country: Tropical Freeze",
     _local("coopération", "1 ou 2 joueurs · mode Funky facultatif",
            "Prévoir une manette par joueur. Le mode Funky facilite le jeu grâce aux cœurs supplémentaires.",
            "https://www.nintendo.com/fr-fr/games/oms/dkc-tf/on_switch.html"))
_add("switch", "0100BDE00862A000", "Mario Tennis Aces",
     _local("partie à quatre", "1 à 4 manettes · profil manette Pro à essayer",
            "Le jeu accepte la manette Pro. Pour des manettes classiques, tester les commandes par boutons "
            "dans un double avant d’essayer les gestes.", "Mario-Tennis-Aces-1325791"))
_add("switch", "01006A800016E000", "Super Smash Bros. Ultimate",
     _multi("Super-Smash-Bros-Ultimate-1395713", "un combat local", 8))
_add("switch", "010019401051C000", "Mario Strikers: Battle League Football",
     _multi("Mario-Strikers-Battle-League-Football-2169139", "un match sur une seule console", 8))
for _id in ("01003BC0000A0000", "0100F8F0000A2000"):
    _add("switch", _id, "Splatoon 2",
         _local("mode solo", "1 joueur sur cette console",
                "Le multijoueur local exige une console et un jeu par participant. Des manettes "
                "supplémentaires ne débloquent pas d’écran partagé.", "Splatoon-2-1173295"))
_add("switch", "0100C2500FC20000", "Splatoon 3",
     _local("mode solo", "1 joueur sur cette console",
            "Le jeu requiert plusieurs consoles pour une partie à plusieurs. Tester la campagne locale.",
            "https://www.nintendo.com/fr-fr/Assistance/Achats-et-abonnements/Jeux/Comment-lancer-une-partie-multijoueur-en-mode-local-ou-en-ligne-Splatoon-3--2266111.html"))
_add("switch", "010036B0034E4000", "Super Mario Party",
     _local("mouvements", "Essayer un Joy-Con émulé par joueur",
            "Le jeu inclut des mini-jeux à mouvements. Vérifier leur fonctionnement avec chaque manette avant "
            "de retenir ce titre pour une partie familiale.", "Super-Mario-Party-1388641"))
_add("switch", "01006FE013472000", "Mario Party Superstars",
     _local("commandes par boutons", "Profil manette Pro à essayer",
            "Tous les mini-jeux acceptent les boutons. Bon candidat pour les manettes dépourvues de gyroscope.",
            "Mario-Party-Superstars-1987416"))
_add("switch", "0100965017338000", "Super Mario Party Jamboree",
     _local("règles du plateau", "Désactiver les mini-jeux à mouvements si nécessaire",
            "Ce choix du jeu est utile avec des manettes sans gyroscope. Les autres modes reposant sur les "
            "gestes restent à vérifier séparément.", "Super-Mario-Party-Jamboree-2591147"))

_add("ps3", "NPEB02461", "FIFA 19",
     _rule("aPS3e · Threads max de compilation LLVM", "Essai de 4 à 2 si la mémoire manque en compilation",
           "Si Android signale un manque de mémoire pendant la compilation et que Max LLVM Compile Threads "
           "vaut 4, essayer 2 dans le profil de ce jeu uniquement. Laisser PPU Threads "
           "inchangé. La compilation peut être plus longue. Revenir à 4 si le problème persiste.",
           _PS3 + "blob/main/app/src/main/res/values-fr/strings.xml",
           "Hypothèse à tester · seul le libellé est documenté", "Tester"),
     _rule("aPS3e · profil par jeu", "Vérifier le chargement de NPEB02461.yml",
           "Ouvrir la configuration personnalisée par appui long. Dans le journal, contrôler que le profil "
           "du jeu est appliqué et que la ligne Max LLVM Compile Threads reflète le test demandé.",
           _PS3 + "wiki/FAQ-for-aPS3e_EN", "FAQ aPS3e · vérification locale"))


def lookup(system: str, game_id: str) -> list[dict[str, str]]:
    """Fiches indépendantes, sans approximation de région ou d’ID et sans accès réseau."""
    if not isinstance(system, str) or not isinstance(game_id, str):
        return []
    if not system.isascii() or not game_id.isascii():
        return []
    key = system.strip().lower(), game_id.strip().upper()
    return [dict(row) for row in _RULES.get(key, ())]


_TAGS = frozenset(
    "europe eur eu usa us japan jpn jp world australia asia france germany italy spain "
    "en fr de es it nl pt ru ja ko zh".split()
)
_SUFFIX = re.compile(r"(?:\(([^()\[\]]+)\)|\[([^()\[\]]+)\])$")


def _title_key(title: str) -> str:
    """Conserver les mots et numéros, y compris les mentions d’édition."""
    text = title.strip().casefold()
    while m := _SUFFIX.search(text):
        labels = (m[1] or m[2]).split(",")
        if not all(label.strip() in _TAGS for label in labels):
            break
        text = text[:m.start()].rstrip()
    text = unicodedata.normalize("NFD", text)
    text = "".join(c for c in text if not unicodedata.combining(c) and c not in "'’™®")
    text = re.sub(r"([+&])", r" \1 ", text)
    return re.sub(r"[\s_.:–—-]+", " ", text).strip()


_BY_TITLE: dict[tuple[str, str], list[str]] = {}
for (_platform, _serial), _name in TITLES.items():
    _BY_TITLE.setdefault((_platform, _title_key(_name)), []).append(_serial)

# Nintendo FR et UK, même fiche 2045110. Aucun alias de franchise ou d'abréviation.
_ALIASES = {
    ("switch", "kirby and the forgotten land"): _title_key("Kirby et le monde oublié"),
}


def candidates(system: str, title: str) -> list[str]:
    """ID possibles à confirmer, toutes régions confondues, même en cas de réponse unique."""
    if not isinstance(system, str) or not system.isascii() or not isinstance(title, str) or len(title) > 512:
        return []
    system = system.strip().lower()
    key = _title_key(title)
    key = _ALIASES.get((system, key), key)
    return sorted(_BY_TITLE.get((system, key), ()))
