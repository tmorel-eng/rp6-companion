"""Conseils hors ligne par ID de jeu exact pour aPS3e, Cemu, Dolphin et Eden.

Audit documentaire du 30 décembre 2026. Aucune valeur n'est appliquée.
Les identifiants Wii U et les résolutions sont relevés dans les règles des
packs Cemu cités sur chaque fiche. Les ID Switch ont été recoupés avec le
tableau de titres Switch 1 du dépôt github.com/3decker/3decker-NX (README).
Les performances annoncées par cet autre projet ne sont jamais transposées.
Les capacités multijoueurs Nintendo concernent le jeu original et ne prouvent
pas que le même nombre de manettes fonctionnera sous Android.
Les ID de disque proviennent des en-têtes GameSettings de Dolphin.
Voir SOURCES-TITRES.md pour les références, les éditions et les limites.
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
_wii("Super Mario Maker", "1018DB00 1018DC00 1018DD00", "SuperMarioMaker",
     "la position du stylet dans l’éditeur du GamePad, puis la lecture du stage créé")
_wii("Paper Mario: Color Splash", "1F600900 1F600A00 1F600B00", "ColorSplash",
     "la sélection des cartes sur le GamePad puis les effets de peinture en combat")
_wii("Nintendo Land", "10101F00 10102000 10102100", "NintendoLand",
     "l’alternance entre TV et GamePad avant de tester une attraction à plusieurs")
_wii("LEGO Star Wars: Le Réveil de la Force", "101DAA00 101DAB00 101EA000", "LegoStarWars",
     "la séparation de l’écran en coopération puis le retour des personnages côte à côte")
_wii("DuckTales: Remastered", "10129000 10129200", "DucktalesRemastered",
     "les contours des sprites et la régularité des rebonds de Picsou", hd=True)
_wii("Shovel Knight", "1016E100 10178F00 101D9300", "ShovelKnight",
     "la netteté du texte et du décor pendant le défilement horizontal", hd=True)
_wii("Minecraft: Story Mode", "101E0100 1020A200 1020A300", "MinecraftStoryMode",
     "la lisibilité d’un dialogue chronométré et la reprise de l’épisode")
_wii("Star Fox Guard", "101BEC00 101BED00", "StarFoxGuard",
     "la sélection tactile d’une caméra puis le passage à une autre pendant une attaque")
_wii("The Wonderful 101", "10116300 1012DC00 10135300", "Wonderful101",
     "le tracé d’une formation et le cadrage d’un groupe en mouvement")


_GAMESETTINGS = "https://github.com/dolphin-emu/dolphin/blob/master/Data/Sys/GameSettings/"


def _disc(name: str, codes: str, profile: str, reference: str, scene: str) -> None:
    """Un repère de diagnostic hors ligne. Le profil de la version installée prime."""
    for code in codes.split():
        system = "gc" if code.startswith("G") else "wii"
        row = _rule("Dolphin · " + profile, reference,
                    scene + " Garder la priorité au profil de la version installée.",
                    _GAMESETTINGS + code[:3] + ".ini", "Profil Dolphin de référence · essai en jeu")
        _add(system, code, name, row)


def _controls(name: str, codes: str, page: str, value: str, test: str) -> None:
    """Les commandes appartiennent au jeu. Leur affectation est à tester sous Dolphin."""
    for code in codes.split():
        system = "gc" if code.startswith("G") else "wii"
        platform = "Nintendo-GameCube" if system == "gc" else "Wii"
        row = _rule("Dolphin · commandes", value, test,
                    f"https://www.nintendo.com/fr-fr/Jeux/{platform}/{page}.html",
                    "Nintendo · commandes d’origine, essai Dolphin", "Tester")
        _add(system, code, name, row)


_disc("Donkey Kong Country Returns", "SF8E01 SF8J01 SF8P01", "contours de Donkey et Diddy",
      "Filtrage des textures par défaut · cache moyen",
      "Si un liseré entoure les personnages, retirer le filtre forcé du profil personnel et rejouer le même passage.")
_disc("New Super Mario Bros. Wii", "SMNE01 SMNJ01 SMNK01 SMNP01 SMNW01", "animation",
      "Arrondi des sommets désactivé",
      "Observer les personnages en course et en saut. Le profil signale des défauts d’animation avec cet arrondi.")
_disc("Super Mario Galaxy", "RMGE01 RMGJ01 RMGK01 RMGP01", "accès du CPU à l’EFB",
      "Accès autorisés · case « Ignorer » décochée",
      "Contrôler la collecte de fragments d’étoile avec le pointeur. Si le curseur ne bouge pas, vérifier d’abord son affectation.")
_disc("Super Mario Galaxy 2", "SB4E01 SB4J01 SB4P01", "accès du CPU à l’EFB",
      "Accès autorisés · invalidation du cache différée",
      "Comparer le ciblage de deux objets avec la langue de Yoshi et la collecte au pointeur.")
_disc("Super Paper Mario", "R8PE01 R8PJ01 R8PK01 R8PP01", "passages 2D et 3D",
      "Boîte englobante active · copies EFB vers la RAM sans délai",
      "Basculer plusieurs fois entre les perspectives et vérifier la présence des plateformes.")
_disc("Paper Mario: La Porte Millénaire", "G8ME01 G8MJ01 G8MP01", "effets de papier",
      "Boîte englobante active · copies EFB vers la RAM sans délai",
      "Contrôler la silhouette de Mario lors d’un pliage puis le changement de décor en combat.")
_disc("Super Mario Sunshine", "GMSE01 GMSJ01 GMSP01", "nettoyage des surfaces",
      "Accès CPU à l’EFB autorisés · copies EFB vers la RAM",
      "Arroser une zone de boue et revenir dessus pour contrôler l’apparition des surfaces nettoyées.")
_disc("Mario Party 5", "GP5E01 GP5J01 GP5P01", "boîtes de dialogue et mini-jeux",
      "Filtrage par défaut · copies EFB vers la RAM",
      "Vérifier la lisibilité des messages. Dans Pushy Penguins, les pingouins doivent rester visibles sans rectangles noirs.")
_disc("The Legend of Zelda: The Wind Waker", "GZLE01 GZLJ01 GZLP01", "appareil photo",
      "Copies EFB vers la RAM · accès CPU à l’EFB autorisés",
      "Sauvegarder avant une photo. Le profil lie les copies uniquement en texture à un risque de plantage. "
      "Vérifier aussi que le soleil ne traverse pas les murs.")
for _codes in ("GZ2E01 GZ2J01 GZ2P01", "RZDE01 RZDJ01 RZDK01 RZDP01"):
    _disc("The Legend of Zelda: Twilight Princess", _codes, "carte et cadence",
          "CPUCull actif · saut des interruptions vidéo désactivé",
          "Comparer la plaine d’Hyrule et la forêt de Firone, carte affichée. La géométrie de la carte peut peser sur le rendu. "
          "Le profil signale une incompatibilité avec VISkip.")
_disc("Wii Sports", "RSPE01 RSPJ01 RSPP01", "synchronisation",
      "Double cœur désactivé dans le profil Wii Sports",
      "Tester le service au tennis et un lancer au bowling avant de comparer la vitesse de deux versions du jeu.")
_disc("Wii Play", "RHAW01 RHAJ01 RHAE01 RHAK01 RHAP01", "synchronisation",
      "Double cœur désactivé dans le profil Wii Play",
      "Vérifier le suivi du viseur et la réponse de la gâchette au stand de tir.")
_controls("Mario Kart Wii", "RMCE01 RMCJ01 RMCK01 RMCP01", "Mario-Kart-Wii-281848",
          "Manette GameCube ou manette classique",
          "Pour diriger au stick, sélectionner une de ces manettes au lancement. Vérifier le braquage et le dérapage dès la première course.")
_controls("Super Smash Bros. Brawl", "RSBE01 RSBJ01 RSBK01 RSBP01", "Super-Smash-Bros-Brawl-283366",
          "Manette GameCube ou manette classique",
          "Choisir un seul type de manette par joueur. Tester attaque, saut et protection avant un combat local à deux.")
_controls("The Legend of Zelda: Skyward Sword", "SOUE01 SOUJ01 SOUK01 SOUP01",
          "The-Legend-of-Zelda-Skyward-Sword-283531", "Télécommande Wii avec MotionPlus",
          "Vérifier l’étalonnage puis la distinction entre coup horizontal et vertical. Un profil de manette classique seul est insuffisant.")
_controls("Wii Sports Resort", "RZTE01 RZTJ01 RZTK01 RZTP01 RZTW01", "Wii-Sports-Resort-283982",
          "MotionPlus requis pour les gestes",
          "Tester la rotation du poignet au lancer de disque avec une manette à mouvements reconnue. Garder la console posée.")
_controls("Mario Power Tennis", "GOME01 GOMJ01 GOMP01", "Mario-Power-Tennis-268324",
          "Manette GameCube · premier port",
          "Comparer un service, un échange et un coup spécial avant d’affecter une deuxième manette. Cette édition se joue aux boutons.")
_controls("Super Smash Bros. Melee", "GALE01 GALJ01 GALP01", "Super-Smash-Bros-Melee-268951",
          "Une manette GameCube par joueur",
          "Vérifier les gâchettes avec une esquive en l’air et une protection au sol, puis vérifier que chaque joueur dirige son personnage.")
_controls("Mario Kart: Double Dash!!", "GM4E01 GM4J01 GM4P01", "Mario-Kart-Double-Dash--268269",
          "Affecter Z et les deux gâchettes L et R",
          "En solo, utiliser Z pour échanger les deux personnages du kart. Vérifier les dérapages avec L et R.")
_controls("Kirby Air Ride", "GKYE01 GKYJ01 GKYP01", "Kirby-Air-Ride-268214",
          "Accélération automatique · vérifier le stick et le bouton A",
          "Laisser Kirby avancer, puis tester le freinage et la charge. L’absence de bouton d’accélération est normale.")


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
           "dans une cinématique avant de modifier la précision GPU.", True),
     _local("épée", "Commandes par boutons · stick droit",
            "Sur l’édition HD, tester les coups verticaux et horizontaux au stick droit sans activer les gestes.",
            "The-Legend-of-Zelda-Skyward-Sword-HD-1923575"))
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


def _switch(code: str, name: str, page: str, option: str, value: str, check: str) -> None:
    """Comportement du jeu original, avec un essai à mener sur l’émulateur."""
    url = page if page.startswith("https://") else _NINTENDO + page + ".html"
    _add("switch", code, name, _rule(
        option, value, check, url, "Nintendo · jeu d’origine, essai sous Eden", "Tester"))


_switch("01009D901BC56000", "Donkey Kong Country Returns HD", "Donkey-Kong-Country-Returns-HD-2590475",
        "Difficulté du jeu", "Version moderne pour débuter",
        "Cette option ajoute des cœurs et des objets. Vérifier la précision des sauts dans un passage en chariot.")
_switch("0100B99019412000", "Mario vs. Donkey Kong", "Mario-vs-Donkey-Kong-2445644",
        "Coopération sur une console", "Deux manettes · Mario et Toad",
        "Tester le déplacement indépendant de Toad et de Mario dans une même énigme avant de continuer la partie.")
_switch("01007E3006DDA000", "Kirby Star Allies", "Kirby-Star-Allies-1233956",
        "Arrivée des autres joueurs", "Recruter d’abord un allié avec un cœur-ami",
        "Affecter la deuxième manette à cet allié, puis tester une combinaison de pouvoirs. Le jeu accepte jusqu’à quatre joueurs.")
_switch("01006B601380E000", "Kirby’s Return to Dream Land Deluxe", "Kirby-s-Return-to-Dream-Land-Deluxe-2267334",
        "Aide dans le jeu", "Activer Assistant Magolor si nécessaire",
        "Cette option aide lors des chutes et peut augmenter la santé. En duo, vérifier l’arrivée du second joueur dans l’aventure.")
_switch("0100A8E016236000", "Kirby’s Dream Buffet",
        "https://www.nintendo.com/fr-fr/Jeux/Jeux-a-telecharger-sur-Nintendo-Switch/Kirby-s-Dream-Buffet-2238462.html",
        "Partie sur un seul écran", "Deux joueurs au maximum sur cette console",
        "Commencer par une course en duel. Le mode à quatre sur plusieurs consoles ne se débloque pas en ajoutant deux manettes.")
_switch("01006000040C2000", "Yoshi’s Crafted World", "Yoshi-s-Crafted-World-1233953",
        "Difficulté du jeu", "Activer le mode relax pour les sauts difficiles",
        "Les ailes permettent à Yoshi de planer. Tester le maintien du bouton de saut puis la visée avec un œuf.")
_switch("0100EA80032EA000", "New Super Mario Bros. U Deluxe", "New-Super-Mario-Bros-U-Deluxe-1438640",
        "Choix du personnage", "Carottin pour débuter",
        "Le contact avec un ennemi ne blesse pas Carottin. Comparer les sauts à deux avec un second personnage avant un essai à quatre.")
_switch("0100C9C00E25C000", "Mario Golf: Super Rush", "Mario-Golf-Super-Rush-1923515",
        "Commandes de golf", "Choisir les boutons pour l’Aventure golfique",
        "Ce mode exclut les gestes. Tester le dosage du coup sur un même trou avant d’ajuster la sensibilité de la manette.")
_switch("0100DCA0064A6000", "Luigi’s Mansion 3", "Luigi-s-Mansion-3-1437312",
        "Coopération dans l’histoire", "Débloquer Gluigi avant de tester la deuxième manette",
        "Vérifier ensuite que chaque joueur dirige son personnage. La Tour hantée utilise un autre mode multijoueur.")
_switch("01009BF0072D4000", "Captain Toad: Treasure Tracker",
        "https://www.nintendo.com/fr-fr/Assistance/Achats-et-abonnements/Jeux/Comment-mettre-a-jour-Captain-Toad-Treasure-Tracker-1514930.html",
        "Aventure à deux", "Vérifier la version 1.1.0 ou ultérieure",
        "Cette mise à jour ajoute l’aventure en duo. Si elle manque dans le menu, comparer d’abord la version chargée pour les deux fichiers.")
_switch("0100F4C009322000", "Pikmin 3 Deluxe", "Pikmin-3-Deluxe-1821101",
        "Histoire en coopération", "Deux manettes sur la même console",
        "Lancer une mission de l’histoire et vérifier que chaque joueur dirige son groupe et son viseur indépendamment.")
_switch("0100B7C00933A000", "Pikmin 4",
        "https://fr-americas-support.nintendo.com/app/answers/detail/a_id/62789/p/989",
        "Rôle du deuxième joueur", "Mode Histoire · lanceur de cailloux",
        "Vérifier le viseur et le lancer avec la deuxième manette. Ce joueur apporte son aide à l’explorateur principal.")
_switch("01009B90006DC000", "Super Mario Maker 2", "Super-Mario-Maker-2-1514009",
        "Création hors ligne", "Essayer deux manettes dans l’éditeur",
        "Placer un bloc avec chaque joueur et tester le stage. La création à deux sur un écran est distincte du jeu sans fil local.")
_switch("010049900F546000", "Super Mario 3D All-Stars",
        "https://www.nintendo.com/fr-fr/Assistance/Nintendo-Switch/Mises-a-jour-des-logiciels/Comment-mettre-a-jour-Super-Mario-3D-All-Stars-1844226.html",
        "Caméra des trois aventures", "Inversion dans le jeu à partir de la version 1.1.0",
        "Vérifier le sens de la caméra dans chacun des trois jeux avant d’inverser un axe dans l’émulateur.")
_switch("01008CF01BAAC000", "The Legend of Zelda: Echoes of Wisdom", "The-Legend-of-Zelda-Echoes-of-Wisdom-2590490",
        "Commandes du sceptre de Tri", "Vérifier la sélection et la création des échos",
        "Reproduire un objet, changer d’écho et en placer un deuxième. Vérifier la visibilité des objets et la réponse des commandes.")
_switch("01006F8002326000", "Animal Crossing: New Horizons",
        "https://www.nintendo.com/fr-fr/Assistance/Achats-et-abonnements/Jeux/FAQ-aide-relative-aux-donnees-de-sauvegarde-et-au-mode-multijoueur-Animal-Crossing-New-Horizons--1747790.html",
        "Sauvegarde de l’île", "Conserver le même profil et vérifier l’île existante",
        "Le jeu d’origine partage une île sur la console. Sauvegarder la progression séparément avant de comparer deux formats. "
        "Si la copie propose de créer une île à la place de l’ancienne, quitter sans confirmer.")
_switch("0100D2F00D5C0000", "Nintendo Switch Sports",
        "https://www.nintendo.com/fr-fr/Assistance/Achats-et-abonnements/Jeux/FAQ-de-Nintendo-Switch-Sports-2213194.html",
        "Mode et mouvements", "Mode TV et Joy-Con à mouvements si pris en charge",
        "Le jeu exclut la manette Pro et le mode portable. Poser la console et contrôler la détection des gestes au bowling avec une manette adaptée.")
for _id, _partner, _page in (("010003F003A34000", "Pikachu", "Pokemon-Let-s-Go-Pikachu-1382836"),
                             ("0100187003A36000", "Évoli", "Pokemon-Let-s-Go-Evoli-1382835")):
    _switch(_id, "Pokémon: Let’s Go, " + _partner + "!", _page,
            "Capture en mode TV", "Un Joy-Con par joueur si ce mode est utilisé",
            "Tester d’abord le lancer d’une Poké Ball en solo. Vérifier ensuite la fonction Soutien avec un deuxième Joy-Con.")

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
    ("switch", _title_key("Pokémon: Let’s Go, Eevee!")): _title_key("Pokémon: Let’s Go, Évoli!"),
    ("gc", _title_key("Paper Mario: The Thousand-Year Door")): _title_key("Paper Mario: La Porte Millénaire"),
    ("wiiu", _title_key("LEGO Star Wars: The Force Awakens")): _title_key("LEGO Star Wars: Le Réveil de la Force"),
}


def candidates(system: str, title: str) -> list[str]:
    """ID possibles à confirmer, toutes régions confondues, même en cas de réponse unique."""
    if not isinstance(system, str) or not system.isascii() or not isinstance(title, str) or len(title) > 512:
        return []
    system = system.strip().lower()
    key = _title_key(title)
    key = _ALIASES.get((system, key), key)
    return sorted(_BY_TITLE.get((system, key), ()))
