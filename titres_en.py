"""English UI text for the built-in recommendations in titres.py.

Translate literal recommendation strings only. Keep game names, IDs, source
URLs, configuration keys and user input separate from this dictionary.
"""

TEXT: dict[str, str] = {
    "Cemu · résolution TV du jeu": "Cemu · TV output resolution",
    "1280 × 720 · 16/9": "1280 × 720 · 16:9",
    "Référence du pack Cemu · essai Android": "Cemu graphics pack · test on Android",
    "Conserver": "Keep",
    "Cemu · 60FPS Splitscreen": "Cemu · 60FPS Splitscreen",
    "Laisser désactivé au premier essai": "Leave off for the first test",
    "À trois ou quatre joueurs, la modification force le dessin de chaque vue à chaque image. Mesurer "
    "la stabilité en mode normal avant de l’essayer, si elle existe dans ce port.":
        "In three- or four-player mode this mod redraws every view on each frame. Check stability in "
        "the original mode before trying it, if your port supports it.",
    "Description du pack Cemu": "Cemu graphics pack description",
    "Cemu · FPS++": "Cemu · FPS++",
    "Référence initiale sans FPS++": "Start with FPS++ off",
    "Le pack modifie la cadence et la vitesse de certaines actions. Si des anomalies physiques "
    "apparaissent à haute fréquence, refaire la scène sans cette modification.":
        "This pack changes the frame rate and the speed of some actions. If physics behave oddly at a "
        "higher frame rate, replay the scene with the mod off.",
    "Avertissement du pack Cemu": "Cemu graphics pack warning",
    "Vérifier": "Check",
    "1920 × 1080 · 16/9": "1920 × 1080 · 16:9",
    "Le pack ne propose pas de palier 720p au format 16/9. À contrôler en jeu — une zone extérieure et "
    "une transition vers un donjon.":
        "The pack has no 16:9 preset at 720p. Test an outdoor area and the transition into a dungeon.",
    "Cemu · 60 FPS World Map": "Cemu · 60 FPS World Map",
    "Désactivé pour mesurer les performances du jeu d’origine":
        "Leave off to measure performance at the original frame rate",
    "Le monde de sélection peut fonctionner à 30 images/s. Vérifier la vitesse pendant un niveau avant "
    "de conclure à un ralentissement.":
        "The map can run at 30 fps. Check the speed during a level before treating this as a slowdown.",
    "Dolphin · contours de Donkey et Diddy": "Dolphin · Donkey and Diddy outlines",
    "Filtrage des textures par défaut · cache moyen":
        "Default texture filtering · medium texture cache accuracy",
    "Si un liseré entoure les personnages, retirer le filtre forcé du profil personnel et rejouer le "
    "même passage. Garder la priorité au profil de la version installée.":
        "If the characters have an outline, remove the forced filter from the custom profile and "
        "replay the scene. Use the profile from your installed version if it differs.",
    "Profil Dolphin de référence · essai en jeu": "Dolphin reference profile · test in game",
    "Dolphin · animation": "Dolphin · animation",
    "Arrondi des sommets désactivé": "Vertex rounding off",
    "Observer les personnages en course et en saut. Le profil signale des défauts d’animation avec cet "
    "arrondi. Garder la priorité au profil de la version installée.":
        "Watch the characters run and jump. The profile flags animation problems when rounding is "
        "enabled. Use the profile from your installed version if it differs.",
    "Dolphin · accès du CPU à l’EFB": "Dolphin · CPU access to the EFB",
    "Accès autorisés · case « Ignorer » décochée": "Allow access · leave “Skip” unchecked",
    "Contrôler la collecte de fragments d’étoile avec le pointeur. Si le curseur ne bouge pas, "
    "vérifier d’abord son affectation. Garder la priorité au profil de la version installée.":
        "Collect Star Bits with the pointer. If the cursor stays still, check the pointer mapping "
        "first. Use the profile from your installed version if it differs.",
    "Accès autorisés · invalidation du cache différée": "Allow access · defer cache invalidation",
    "Comparer le ciblage de deux objets avec la langue de Yoshi et la collecte au pointeur. Garder la "
    "priorité au profil de la version installée.":
        "Target two objects with Yoshi’s tongue and compare that with collecting items using the "
        "pointer. Use the profile from your installed version if it differs.",
    "Dolphin · passages 2D et 3D": "Dolphin · 2D and 3D transitions",
    "Boîte englobante active · copies EFB vers la RAM sans délai":
        "Bounding box on · copy EFB to RAM without delay",
    "Basculer plusieurs fois entre les perspectives et vérifier la présence des plateformes. Garder la "
    "priorité au profil de la version installée.":
        "Switch between perspectives several times and check that platforms remain visible. Use the "
        "profile from your installed version if it differs.",
    "Dolphin · effets de papier": "Dolphin · paper effects",
    "Contrôler la silhouette de Mario lors d’un pliage puis le changement de décor en combat. Garder "
    "la priorité au profil de la version installée.":
        "Check Mario’s outline when he folds up, then look for scenery changes in battle. Use the "
        "profile from your installed version if it differs.",
    "Dolphin · nettoyage des surfaces": "Dolphin · cleaning surfaces",
    "Accès CPU à l’EFB autorisés · copies EFB vers la RAM": "Allow CPU access to EFB · copy EFB to RAM",
    "Arroser une zone de boue et revenir dessus pour contrôler l’apparition des surfaces nettoyées. "
    "Garder la priorité au profil de la version installée.":
        "Spray a patch of goop and return to it to see if the surface looks clean. Use the profile "
        "from your installed version if it differs.",
    "Dolphin · boîtes de dialogue et mini-jeux": "Dolphin · dialog boxes and minigames",
    "Filtrage par défaut · copies EFB vers la RAM": "Default filtering · copy EFB to RAM",
    "Vérifier la lisibilité des messages. Dans Pushy Penguins, les pingouins doivent rester visibles "
    "sans rectangles noirs. Garder la priorité au profil de la version installée.":
        "Check that messages are readable. In Pushy Penguins, look for black rectangles obscuring the "
        "penguins. Use the profile from your installed version if it differs.",
    "Dolphin · appareil photo": "Dolphin · Picto Box",
    "Copies EFB vers la RAM · accès CPU à l’EFB autorisés": "Copy EFB to RAM · allow CPU access to EFB",
    "Sauvegarder avant une photo. Le profil lie les copies uniquement en texture à un risque de "
    "plantage. Vérifier aussi que le soleil ne traverse pas les murs. Garder la priorité au profil de "
    "la version installée.":
        "Save before taking a picture. The profile links texture-only copies to a possible crash. Also "
        "check for sunlight leaking through walls. Use the profile from your installed version if it "
        "differs.",
    "Dolphin · carte et cadence": "Dolphin · map and timing",
    "CPUCull actif · saut des interruptions vidéo désactivé": "CPUCull on · VBI Skip off",
    "Comparer la plaine d’Hyrule et la forêt de Firone, carte affichée. La géométrie de la carte peut "
    "peser sur le rendu. Le profil signale une incompatibilité avec VISkip. Garder la priorité au "
    "profil de la version installée.":
        "Compare Hyrule Field and Faron Woods with the map visible. Map geometry can strain rendering. "
        "The profile flags an incompatibility with VISkip. Use the profile from your installed version "
        "if it differs.",
    "Dolphin · synchronisation": "Dolphin · synchronization",
    "Double cœur désactivé dans le profil Wii Sports": "Dual Core off in the Wii Sports profile",
    "Tester le service au tennis et un lancer au bowling avant de comparer la vitesse de deux versions "
    "du jeu. Garder la priorité au profil de la version installée.":
        "Serve in tennis and bowl a ball before comparing the speed of two game versions. Use the "
        "profile from your installed version if it differs.",
    "Double cœur désactivé dans le profil Wii Play": "Dual Core off in the Wii Play profile",
    "Vérifier le suivi du viseur et la réponse de la gâchette au stand de tir. Garder la priorité au "
    "profil de la version installée.":
        "Check pointer tracking and trigger response at the shooting range. Use the profile from your "
        "installed version if it differs.",
    "Dolphin · commandes": "Dolphin · controls",
    "Manette GameCube ou manette classique": "GameCube controller or Classic Controller",
    "Pour diriger au stick, sélectionner une de ces manettes au lancement. Vérifier le braquage et le "
    "dérapage dès la première course.":
        "Select one of these controllers at startup for stick steering. Check steering and drifting in "
        "the first race.",
    "Nintendo · commandes d’origine, essai Dolphin": "Nintendo · original controls, test in Dolphin",
    "Tester": "Test",
    "Choisir un seul type de manette par joueur. Tester attaque, saut et protection avant un combat "
    "local à deux.":
        "Choose one controller type per player. Test attacks, jumps and shielding before a two-player "
        "local match.",
    "Télécommande Wii avec MotionPlus": "Wii Remote with MotionPlus",
    "Vérifier l’étalonnage puis la distinction entre coup horizontal et vertical. Un profil de manette "
    "classique seul est insuffisant.":
        "Check calibration and try both horizontal and vertical sword swings. A Classic Controller "
        "profile alone cannot provide these controls.",
    "MotionPlus requis pour les gestes": "MotionPlus required for motion controls",
    "Tester la rotation du poignet au lancer de disque avec une manette à mouvements reconnue. Garder "
    "la console posée.":
        "Try a wrist turn in Frisbee with a supported motion controller. Keep the handheld on a stable "
        "surface.",
    "Manette GameCube · premier port": "GameCube controller · first port",
    "Comparer un service, un échange et un coup spécial avant d’affecter une deuxième manette. Cette "
    "édition se joue aux boutons.":
        "Check a serve, a rally and a Power Shot before assigning a second controller. This edition "
        "uses buttons.",
    "Une manette GameCube par joueur": "One GameCube controller per player",
    "Vérifier les gâchettes avec une esquive en l’air et une protection au sol, puis vérifier que "
    "chaque joueur dirige son personnage.":
        "Test the triggers with a midair dodge and a shield on the ground. Make sure each player "
        "controls a separate character.",
    "Affecter Z et les deux gâchettes L et R": "Map Z and both triggers, L and R",
    "En solo, utiliser Z pour échanger les deux personnages du kart. Vérifier les dérapages avec L et "
    "R.":
        "In solo mode, use Z to swap the two characters in the kart. Test drifting with L and R.",
    "Accélération automatique · vérifier le stick et le bouton A":
        "Automatic acceleration · test the stick and A button",
    "Laisser Kirby avancer, puis tester le freinage et la charge. L’absence de bouton d’accélération "
    "est normale.":
        "Let Kirby move forward, then test braking and charging. There is no separate accelerator "
        "button.",
    "Eden · clignotements en course": "Eden · flickering during races",
    "Vérifier la présence du correctif #3953": "Check for fix #3953",
    "Le correctif vise notamment le pilote Qualcomm d’origine sur Android. Si ce pilote est utilisé, "
    "tester une course entière avant d’essayer un autre pilote.":
        "This fix specifically addresses the stock Qualcomm driver on Android. If you use it, complete "
        "a race before trying a different driver.",
    "Eden · Android cité": "Eden · Android mentioned",
    "Manettes · même écran": "Controllers · shared screen",
    "1 à 4 joueurs sur Switch": "1–4 players on Switch",
    "Attribuer une manette par joueur. Tester la même course en écran partagé à deux puis à quatre. "
    "Vérifier les entrées dans Eden.":
        "Assign one controller per player. Test the same split-screen race with two players, then "
        "four. Check inputs in Eden.",
    "Nintendo · jeu d’origine": "Nintendo · original game",
    "Eden · GPU Fence Behavior": "Eden · GPU Fence Behavior",
    "Réglage par défaut si #4477 est intégré": "Keep the default if your build includes #4477",
    "Les anomalies de géométrie du monde 4 avaient motivé le mode Strict dans #4182. Eden a ensuite "
    "ciblé la synchronisation nécessaire. Ne pas forcer Strict globalement.":
        "World 4 geometry issues led to the Strict setting in #4182. Eden later addressed the "
        "necessary synchronization directly. Avoid forcing Strict globally.",
    "Évolution documentée dans Eden": "Change documented by Eden",
    "Attribuer une manette par joueur. Tester le premier stage en coopération à deux puis à quatre. "
    "Vérifier les entrées dans Eden.":
        "Assign one controller per player. Test the first stage in co-op with two players, then four. "
        "Check inputs in Eden.",
    "Eden · GPU Buffer Readback": "Eden · GPU Buffer Readback",
    "Ne pas chercher cette option après #4477": "This option was removed in #4477",
    "Le réglage indiqué par #4182 pour les particules figées a ensuite été supprimé. S’il est absent, "
    "tester les effets de particules dans la version installée avant tout changement.":
        "The setting suggested in #4182 for frozen particles was later removed. If it is missing, test "
        "particle effects in your installed build before making changes.",
    "Accurate uniquement si les sanctuaires scintillent": "Only try Accurate if shrines flicker",
    "Essai issu de #4182, uniquement si ce choix existe dans le profil du jeu. Refaire le même "
    "sanctuaire, puis restaurer la valeur précédente si le scintillement persiste ou si le jeu "
    "ralentit.":
        "Try the suggestion from #4182 only if your game profile offers it. Revisit the same shrine. "
        "Restore the previous value if flickering persists or the game slows down.",
    "Ancienne option Eden · essai conditionnel": "Legacy Eden option · conditional test",
    "Eden · couleurs ou géométrie anormales": "Eden · abnormal colors or geometry",
    "Vérifier la présence du correctif #3511": "Check for fix #3511",
    "Si des artefacts apparaissent juste après le chargement, reproduire la même transition. Eden a "
    "corrigé une cause dans Vulkan. Vérifier la version avant de changer de pilote.":
        "If artifacts appear just after loading, repeat the same transition. Eden fixed one cause in "
        "Vulkan. Check your version before switching drivers.",
    "Eden · à confirmer sur Android": "Eden · confirm on Android",
    "Eden · écran noir en XCZ": "Eden · black screen with XCZ",
    "Comparer avec le XCI d’origine, même mise à jour":
        "Compare with the original XCI using the same game update",
    "Un écran noir en XCZ a été signalé sous Android. Le correctif #4924 vise le bureau. Éviter "
    "d’indexer les deux copies en même temps et vérifier la version du jeu réellement chargée.":
        "A black screen with XCZ was reported on Android. Fix #4924 targets desktop builds. Index one "
        "copy at a time and verify which game version loads.",
    "Incident signalé sur Android": "Issue reported on Android",
    "Eden · yeux des personnages mal rendus": "Eden · incorrectly rendered eyes",
    "Vérifier la présence du correctif #3637": "Check for fix #3637",
    "Ce défaut de rendu Vulkan a fait l’objet d’un correctif testé sur Android. Vérifier les visages "
    "dans une cinématique avant de modifier la précision GPU.":
        "The fix for this Vulkan rendering issue was tested on Android. Check faces in a cutscene "
        "before changing GPU accuracy.",
    "Manettes · épée": "Controllers · sword",
    "Commandes par boutons · stick droit": "Button controls · right stick",
    "Sur l’édition HD, tester les coups verticaux et horizontaux au stick droit sans activer les "
    "gestes. Vérifier les entrées dans Eden.":
        "In the HD edition, try vertical and horizontal strikes using the right stick with motion "
        "controls off. Check inputs in Eden.",
    "Eden · baisse de vitesse après une mise à jour": "Eden · slowdown after an update",
    "Vérifier la présence du correctif #4548": "Check for fix #4548",
    "Le projet signale une régression liée au multithreading, corrigée après la modification #4254. "
    "Rejouer la même scène sans changer le nombre de cœurs.":
        "The project reported a multithreading regression that was fixed after change #4254. Replay "
        "the scene without changing the core count.",
    "Eden · ralentissement isolé": "Eden · slowdown in one area",
    "Vérifier la présence du correctif #3333": "Check for fix #3333",
    "Un ralentissement entre les mondes 6 et 7 de 3D World a provoqué l’annulation du changement "
    "#3263. Comparer ce passage à un niveau normal avant de réduire la résolution.":
        "A slowdown between worlds 6 and 7 in 3D World led to change #3263 being reverted. Compare "
        "this area with a regular level before reducing resolution.",
    "Attribuer une manette par joueur. Tester Super Mario 3D World, hors Bowser’s Fury, à deux puis à "
    "quatre. Vérifier les entrées dans Eden.":
        "Assign one controller per player. Test Super Mario 3D World with two players, then four. "
        "Bowser’s Fury is a separate mode. Check inputs in Eden.",
    "Manettes · coopération": "Controllers · co-op",
    "2 manettes pour le mode duo": "2 controllers for co-op",
    "Le deuxième joueur dirige Bandana Waddle Dee. Vérifier que les deux personnages se déplacent "
    "indépendamment. Vérifier les entrées dans Eden.":
        "Player two controls Bandana Waddle Dee. Make sure both characters move independently. Check "
        "inputs in Eden.",
    "1 ou 2 joueurs · mode Funky facultatif": "1 or 2 players · optional Funky Mode",
    "Prévoir une manette par joueur. Le mode Funky facilite le jeu grâce aux cœurs supplémentaires. "
    "Vérifier les entrées dans Eden.":
        "Assign one controller per player. Funky Mode gives players extra hearts for an easier game. "
        "Check inputs in Eden.",
    "Manettes · partie à quatre": "Controllers · four-player game",
    "1 à 4 manettes · profil manette Pro à essayer": "1–4 controllers · try the Pro Controller profile",
    "Le jeu accepte la manette Pro. Pour des manettes classiques, tester les commandes par boutons "
    "dans un double avant d’essayer les gestes. Vérifier les entrées dans Eden.":
        "The game supports the Pro Controller. With conventional controllers, try button controls in "
        "doubles before testing motion controls. Check inputs in Eden.",
    "1 à 8 joueurs sur Switch": "1–8 players on Switch",
    "Attribuer une manette par joueur. Tester un combat local à deux puis à quatre. Vérifier les "
    "entrées dans Eden.":
        "Assign one controller per player. Try a local battle with two players, then four. Check "
        "inputs in Eden.",
    "Attribuer une manette par joueur. Tester un match sur une seule console à deux puis à quatre. "
    "Vérifier les entrées dans Eden.":
        "Assign one controller per player. Play on a single console with two players, then four. Check "
        "inputs in Eden.",
    "Manettes · mode solo": "Controllers · single player",
    "1 joueur sur cette console": "1 player on this console",
    "Le multijoueur local exige une console et un jeu par participant. Des manettes supplémentaires ne "
    "débloquent pas d’écran partagé. Vérifier les entrées dans Eden.":
        "Local multiplayer requires a console and a copy of the game for each participant. Adding "
        "controllers will not unlock split screen. Check inputs in Eden.",
    "Le jeu requiert plusieurs consoles pour une partie à plusieurs. Tester la campagne locale. "
    "Vérifier les entrées dans Eden.":
        "Multiplayer requires several consoles. Try the single-player campaign. Check inputs in Eden.",
    "Manettes · mouvements": "Controllers · motion",
    "Essayer un Joy-Con émulé par joueur": "Try one emulated Joy-Con per player",
    "Le jeu inclut des mini-jeux à mouvements. Vérifier leur fonctionnement avec chaque manette avant "
    "de retenir ce titre pour une partie familiale. Vérifier les entrées dans Eden.":
        "The game includes motion-controlled minigames. Test them with each controller before planning "
        "a family game. Check inputs in Eden.",
    "Manettes · commandes par boutons": "Controllers · button controls",
    "Profil manette Pro à essayer": "Try the Pro Controller profile",
    "Tous les mini-jeux acceptent les boutons. Bon candidat pour les manettes dépourvues de gyroscope. "
    "Vérifier les entrées dans Eden.":
        "All minigames support buttons. A good fit for controllers without a gyroscope. Check inputs "
        "in Eden.",
    "Manettes · règles du plateau": "Controllers · board rules",
    "Désactiver les mini-jeux à mouvements si nécessaire":
        "Turn off motion-controlled minigames if needed",
    "Ce choix du jeu est utile avec des manettes sans gyroscope. Les autres modes reposant sur les "
    "gestes restent à vérifier séparément. Vérifier les entrées dans Eden.":
        "This option helps when controllers lack a gyroscope. Test other modes that require motion "
        "separately. Check inputs in Eden.",
    "Difficulté du jeu": "Game difficulty",
    "Version moderne pour débuter": "Start with Modern mode",
    "Cette option ajoute des cœurs et des objets. Vérifier la précision des sauts dans un passage en "
    "chariot.":
        "This mode adds hearts and items. Check jump timing in a mine cart section.",
    "Nintendo · jeu d’origine, essai sous Eden": "Nintendo · original game, test in Eden",
    "Coopération sur une console": "Co-op on one console",
    "Deux manettes · Mario et Toad": "Two controllers · Mario and Toad",
    "Tester le déplacement indépendant de Toad et de Mario dans une même énigme avant de continuer la "
    "partie.":
        "Check that Toad and Mario move independently in the same puzzle before continuing.",
    "Arrivée des autres joueurs": "Adding players",
    "Recruter d’abord un allié avec un cœur-ami": "Recruit an ally with a Friend Heart first",
    "Affecter la deuxième manette à cet allié, puis tester une combinaison de pouvoirs. Le jeu accepte "
    "jusqu’à quatre joueurs.":
        "Assign the second controller to that ally and try combining powers. The game supports up to "
        "four players.",
    "Aide dans le jeu": "In-game assistance",
    "Activer Assistant Magolor si nécessaire": "Turn on Helper Magolor if needed",
    "Cette option aide lors des chutes et peut augmenter la santé. En duo, vérifier l’arrivée du "
    "second joueur dans l’aventure.":
        "This option helps with falls and can boost health. In co-op, check that the second player can "
        "join the adventure.",
    "Partie sur un seul écran": "Shared-screen play",
    "Deux joueurs au maximum sur cette console": "Up to two players on this console",
    "Commencer par une course en duel. Le mode à quatre sur plusieurs consoles ne se débloque pas en "
    "ajoutant deux manettes.":
        "Start with a two-player race. Adding controllers will not unlock the four-player mode that "
        "requires multiple consoles.",
    "Activer le mode relax pour les sauts difficiles": "Enable Mellow Mode for difficult jumps",
    "Les ailes permettent à Yoshi de planer. Tester le maintien du bouton de saut puis la visée avec "
    "un œuf.":
        "The wings let Yoshi glide. Try holding the jump button and then aiming an egg.",
    "Choix du personnage": "Character selection",
    "Carottin pour débuter": "Start with Nabbit",
    "Le contact avec un ennemi ne blesse pas Carottin. Comparer les sauts à deux avec un second "
    "personnage avant un essai à quatre.":
        "Nabbit takes no damage from touching enemies. Compare jumps with a second character in "
        "two-player mode before testing four players.",
    "Commandes de golf": "Golf controls",
    "Choisir les boutons pour l’Aventure golfique": "Use buttons for Golf Adventure",
    "Ce mode exclut les gestes. Tester le dosage du coup sur un même trou avant d’ajuster la "
    "sensibilité de la manette.":
        "This mode does not support motion controls. Check shot power on the same hole before "
        "adjusting controller sensitivity.",
    "Coopération dans l’histoire": "Story co-op",
    "Débloquer Gluigi avant de tester la deuxième manette":
        "Unlock Gooigi before trying the second controller",
    "Vérifier ensuite que chaque joueur dirige son personnage. La Tour hantée utilise un autre mode "
    "multijoueur.":
        "Then check that each player controls a separate character. The ScareScraper uses a different "
        "multiplayer mode.",
    "Aventure à deux": "Two-player adventure",
    "Vérifier la version 1.1.0 ou ultérieure": "Check for version 1.1.0 or later",
    "Cette mise à jour ajoute l’aventure en duo. Si elle manque dans le menu, comparer d’abord la "
    "version chargée pour les deux fichiers.":
        "This update added the two-player adventure. If it is missing from the menu, first compare the "
        "versions loaded for both files.",
    "Histoire en coopération": "Co-op story",
    "Deux manettes sur la même console": "Two controllers on one console",
    "Lancer une mission de l’histoire et vérifier que chaque joueur dirige son groupe et son viseur "
    "indépendamment.":
        "Start a story mission and check that each player controls their own squad and aiming cursor.",
    "Rôle du deuxième joueur": "Player two’s role",
    "Mode Histoire · lanceur de cailloux": "Story mode · Pebble Pitcher",
    "Vérifier le viseur et le lancer avec la deuxième manette. Ce joueur apporte son aide à "
    "l’explorateur principal.":
        "Test aiming and throwing with the second controller. This player assists the main explorer.",
    "Création hors ligne": "Offline creation",
    "Essayer deux manettes dans l’éditeur": "Try two controllers in the editor",
    "Placer un bloc avec chaque joueur et tester le stage. La création à deux sur un écran est "
    "distincte du jeu sans fil local.":
        "Place a block with each player and test the stage. Building together on one screen is "
        "separate from local wireless play.",
    "Caméra des trois aventures": "Camera in all three games",
    "Inversion dans le jeu à partir de la version 1.1.0": "In-game camera inversion from version 1.1.0",
    "Vérifier le sens de la caméra dans chacun des trois jeux avant d’inverser un axe dans "
    "l’émulateur.":
        "Check camera direction in each of the three games before inverting an axis in the emulator.",
    "Commandes du sceptre de Tri": "Tri Rod controls",
    "Vérifier la sélection et la création des échos": "Test selecting and creating echoes",
    "Reproduire un objet, changer d’écho et en placer un deuxième. Vérifier la visibilité des objets "
    "et la réponse des commandes.":
        "Copy an object, switch echoes and place another one. Check object visibility and control "
        "response.",
    "Sauvegarde de l’île": "Island save data",
    "Conserver le même profil et vérifier l’île existante":
        "Keep the same profile and check the existing island",
    "Le jeu d’origine partage une île sur la console. Sauvegarder la progression séparément avant de "
    "comparer deux formats. Si la copie propose de créer une île à la place de l’ancienne, quitter "
    "sans confirmer.":
        "In the original game players share an island on one console. Back up your save separately "
        "before comparing formats. If the copy prompts you to create an island in place of your "
        "existing one, exit without confirming.",
    "Mode et mouvements": "Play mode and motion controls",
    "Mode TV et Joy-Con à mouvements si pris en charge":
        "TV mode and a motion-enabled Joy-Con if supported",
    "Le jeu exclut la manette Pro et le mode portable. Poser la console et contrôler la détection des "
    "gestes au bowling avec une manette adaptée.":
        "The game does not support the Pro Controller or handheld mode. Set the handheld down and "
        "check motion detection in bowling with a suitable controller.",
    "Capture en mode TV": "Catching Pokémon in TV mode",
    "Un Joy-Con par joueur si ce mode est utilisé": "One Joy-Con per player in this mode",
    "Tester d’abord le lancer d’une Poké Ball en solo. Vérifier ensuite la fonction Soutien avec un "
    "deuxième Joy-Con.":
        "Try throwing a Poké Ball in solo play first. Then test Support Play with a second Joy-Con.",
    "aPS3e · Threads max de compilation LLVM": "aPS3e · Max LLVM Compile Threads",
    "Essai de 4 à 2 si la mémoire manque en compilation":
        "Try reducing 4 to 2 if memory runs low during compilation",
    "Si Android signale un manque de mémoire pendant la compilation et que Max LLVM Compile Threads "
    "vaut 4, essayer 2 dans le profil de ce jeu uniquement. Laisser PPU Threads inchangé. La "
    "compilation peut être plus longue. Revenir à 4 si le problème persiste.":
        "If Android reports low memory during compilation and Max LLVM Compile Threads is 4, try 2 for "
        "this game only. Leave PPU Threads unchanged. Compilation may take longer. Restore 4 if the "
        "issue persists.",
    "Hypothèse à tester · seul le libellé est documenté":
        "Hypothesis to test · only the setting name is documented",
    "aPS3e · profil par jeu": "aPS3e · per-game profile",
    "Vérifier le chargement de NPEB02461.yml": "Confirm that NPEB02461.yml loads",
    "Ouvrir la configuration personnalisée par appui long. Dans le journal, contrôler que le profil du "
    "jeu est appliqué et que la ligne Max LLVM Compile Threads reflète le test demandé.":
        "Long-press the game to open its custom configuration. In the log, check that the game profile "
        "is applied and Max LLVM Compile Threads shows the test value.",
    "FAQ aPS3e · vérification locale": "aPS3e FAQ · local check",
}


# A single Cemu template keeps the conditional test and its visual cost
# consistent across all TV resolution presets.
_CEMU_SCENES = (
    ("960 × 540",
     "un départ en écran partagé avec les manettes prévues.",
     "the race start in split screen with the intended controllers."),
    ("960 × 540",
     "une promenade à l’extérieur puis un sanctuaire.",
     "walking outdoors and entering a shrine."),
    ("1280 × 720", "la navigation en mer et le rendu des lumières.", "sailing and lighting at sea."),
    ("1280 × 720",
     "un combat à quatre avec effets et objets.",
     "a four-player battle with effects and items."),
    ("960 × 540",
     "la visée et l’accès à l’écran du GamePad pendant le tutoriel.",
     "aiming and switching to the GamePad screen during the tutorial."),
    ("960 × 540",
     "une section demandant l’écran tactile du GamePad.",
     "a section that uses the GamePad touch screen."),
    ("960 × 540",
     "les échanges rapides en double et l’affectation des quatre manettes.",
     "fast doubles rallies and all four controller assignments."),
    ("960 × 540",
     "le défilement dans un niveau rapide et le mode à deux.",
     "scrolling in a fast-paced level and two-player mode."),
    ("960 × 540",
     "les interactions tactiles et la rotation de la caméra.",
     "touch controls and camera rotation."),
    ("960 × 540",
     "le premier niveau puis le retour sur la carte.",
     "the first level and the return to the map."),
    ("960 × 540",
     "la détection des manettes et un mini-jeu à mouvements.",
     "controller detection and a motion-controlled minigame."),
    ("960 × 540",
     "le passage de l’écran titre au premier niveau puis un saut à plusieurs.",
     "going from the title screen to the first level and jumping with multiple players."),
    ("960 × 540",
     "le premier niveau et la précision des sauts.",
     "the first level and the timing of jumps."),
    ("960 × 540", "le lancement des deux aventures du disque.", "starting both adventures on the disc."),
    ("960 × 540", "la sélection d’un groupe et la visée.", "selecting a group and aiming."),
    ("1280 × 720",
     "la synchronisation du son dans un niveau musical.",
     "audio sync during a musical level."),
    ("960 × 540",
     "la vue cockpit et la visée en alternant les affichages.",
     "the cockpit view and aiming when switching screens."),
    ("960 × 540",
     "le tracé tactile d’une ligne sur le GamePad.",
     "drawing a line on the GamePad touch screen."),
    ("960 × 540",
     "la distance d’affichage dans une partie chargée puis le retour à la sauvegarde.",
     "draw distance in a busy area and resuming a saved game."),
    ("960 × 540",
     "la vitesse du défilement et le son pendant une accélération.",
     "scrolling and sound during a speed boost."),
    ("960 × 540", "la traversée de la ville à bord d’un véhicule.", "driving across the city."),
    ("960 × 540",
     "un départ de course et une épreuve à commandes différentes.",
     "starting a race and playing an event with different controls."),
    ("960 × 540",
     "la réponse des commandes de mouvement pendant une descente.",
     "motion controls during a downhill run."),
    ("960 × 540",
     "un passage entre deux zones et un combat en équipe.",
     "moving between areas and fighting as a team."),
    ("960 × 540",
     "la position du stylet dans l’éditeur du GamePad, puis la lecture du stage créé.",
     "stylus alignment in the GamePad editor and playing the new stage."),
    ("960 × 540",
     "la sélection des cartes sur le GamePad puis les effets de peinture en combat.",
     "card selection on the GamePad and paint effects in battle."),
    ("960 × 540",
     "l’alternance entre TV et GamePad avant de tester une attraction à plusieurs.",
     "switching between TV and GamePad before trying a multiplayer attraction."),
    ("960 × 540",
     "la séparation de l’écran en coopération puis le retour des personnages côte à côte.",
     "the split screen as the characters move apart and come back together in co-op."),
    ("1280 × 720",
     "les contours des sprites et la régularité des rebonds de Picsou.",
     "sprite outlines and the timing of Scrooge’s pogo jumps."),
    ("1280 × 720",
     "la netteté du texte et du décor pendant le défilement horizontal.",
     "text and scenery sharpness while scrolling sideways."),
    ("960 × 540",
     "la lisibilité d’un dialogue chronométré et la reprise de l’épisode.",
     "the readability of timed dialogue and resuming the episode."),
    ("960 × 540",
     "la sélection tactile d’une caméra puis le passage à une autre pendant une attaque.",
     "selecting a camera by touch and switching to another during an attack."),
    ("960 × 540",
     "le tracé d’une formation et le cadrage d’un groupe en mouvement.",
     "drawing a formation and keeping a moving group in frame."),
)
for _resolution, _fr, _en in _CEMU_SCENES:
    TEXT[(
        "Garder la définition du jeu si la partie est fluide. "
        f"Si le rendu ralentit et que Cemu Android propose le pack, comparer {_resolution} "
        "sur la même scène. Ce test réduit la netteté. "
        f"À contrôler en jeu — {_fr}"
    )] = (
        "Keep the original resolution if gameplay is smooth. "
        f"If rendering slows down and Cemu on Android offers the pack, try {_resolution} "
        f"in the same scene. This reduces sharpness. Check {_en}"
    )
