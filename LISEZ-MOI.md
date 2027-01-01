# Atelier de jeux 3.5 en développement pour Retroid Pocket 6 • 8 Go

[English guide](GUIDE.md) · [Sources](SOURCES.md)

## Vérifier tous mes jeux sur PC

Extrais tout le ZIP Windows hors ligne dans un nouveau dossier et lance **Start_Windows.bat**. La console peut rester débranchée.

1. Dans **Audit PC**, choisis les téléchargements terminés et un dossier de résultats séparé. Clique sur **Vérifier tous mes jeux**. Le premier clic lance automatiquement l’audit. Le lot suit le filtre affiché. Pour toute la bibliothèque, vide **Recherche** et choisis **Tous**.
2. Vérifie les chemins proposés. La détection explore les emplacements habituels de Windows sans lancer de programme. Utilise **Parcourir** en cas de doute ou si plusieurs installations existent. Indique **7z.exe** pour les archives et **DolphinTool.exe** pour la GameCube et la Wii. Le contrôle des autres fichiers fonctionne même sans les émulateurs.
3. **Mémoriser** enregistre les chemins dans `%LOCALAPPDATA%\RP6-Companion\emulators.json`. Démarrer le lot les enregistre aussi. Un champ enregistré vide le reste jusqu’à **Détecter** ou **Parcourir**. **OK** indique que le chemin a été trouvé. Vérifie la provenance des programmes.
4. Si tu veux aussi lancer les jeux, coche **Essayer aussi le chargement sur PC**. Décoche les cases **Essai PC** des émulateurs à écarter. Le chargement est désactivé à chaque ouverture. Clique sur **Vérifier le lot**. Dans le rapport HTML, CSV ou JSON local, lis séparément le contrôle du fichier et le résultat du chargement.

| Programme | Contrôle des fichiers |
| --- | --- |
| DolphinTool · GameCube et Wii | Vérification du disque et avertissements NKit, sans lancer le jeu. |
| Eden · Switch | Tables NSP et XCI et certaines empreintes NCA comparées aux noms des fichiers. Extensions, jeux de base ambigus, NSZ et XCZ à examiner. Switch 2 exclue. |
| Azahar · 3DS | Structure des 3DS, CCI et CXI pris en charge et empreintes de certaines parties exécutables. Aucun CIA installé. |
| Cemu · Wii U | Index et somme de contrôle WUA, signatures et taille WUD, références des secteurs WUX ou dossier de base avec code, content, meta et un seul RPX. |
| PCSX2 · PS2 | Structure des ISO, BIN, IMG et CSO pris en charge, cible BOOT2 et exécutable. CHD, ZSO et jeux multipistes à examiner. |
| PPSSPP · PSP | Structure du disque ISO ou CSO pris en charge, métadonnées et en-tête de démarrage. Lecture de tous les blocs CSO pris en charge. PBP et ZSO à examiner. |
| RPCS3 · PS3 | ISO de disque compatible ou dossier avec `PS3_DISC.SFB`, `PS3_GAME/PARAM.SFO` et `PS3_GAME/USRDIR/EBOOT.BIN`. Pour les PKG, contrôle de l’en-tête et des limites du paquet sans installation. |

**Référence locale** apparaît séparément dans le rapport. Même si tu décoches les essais de lancement, le lot peut lire les bases déjà présentes à côté des exécutables que tu as sélectionnés. Il ne télécharge aucune base et ne pilote pas les menus.

- PCSX2 fournit `resources/RedumpDatabase.yaml`. Le lot compare la taille et le MD5 des ISO PS2 à piste unique. Pour vérifier manuellement un disque, ouvre ses propriétés dans PCSX2 puis **Résumé → Vérifier**.
- PPSSPP fournit `assets/redump.csv`. Le lot compare l’identifiant, la taille, le CRC32 et le SHA-1 du disque logique PSP en ISO ou CSO. La fiche du jeu propose aussi le calcul du CRC.
- RPCS3 peut disposer de `redump.dat` et de catalogues `psn_*.dat` sous `portable/config` ou `config`. Le lot compare taille et MD5 des ISO et PKG admissibles. Pour les dossiers de disques PS3, RPCS3 peut comparer les fichiers à une référence IRD correspondante dans son interface.

Une correspondance identifie une copie connue de la base locale. Une autre révision, un jeu modifié ou une base incomplète peuvent expliquer une absence de correspondance. Aucun de ces résultats ne change les critères de lancement ou de conservation. Pour aller plus loin sur Wii U, ouvre le gestionnaire de titres de Cemu et choisis le contrôle d’intégrité par clic droit. Eden propose aussi un contrôle d’intégrité dans la liste des jeux. Ces deux contrôles manuels restent indépendants du lot.

**Avant les essais**, ferme les émulateurs et choisis uniquement des jeux de confiance. Garde chaque distribution complète. Azahar, Cemu et PPSSPP utilisent des profils temporaires. Prévois des copies portables de test déjà configurées pour Eden (`user`), PCSX2 (`portable.txt`, `inis/PCSX2.ini` et copie distincte du BIOS) et RPCS3 (`portable` avec firmware et chemins par défaut). Elles peuvent modifier leur profil et accéder au réseau. Si Eden réclame des clés, passe cet essai. Ne partage jamais tes clés. Un problème de configuration reconnu suspend les essais de cet émulateur pour le reste du lot. Les contrôles de fichiers continuent.

Le lot observe chaque titre admissible pendant 35 secondes au maximum. Il peut forcer la fermeture de son processus de test. Si le journal manque, date d’un ancien essai ou si le délai expire, le résultat peut rester indéterminé. Un chargement détecté ne garantit ni la jouabilité ni la fluidité sur la Pocket 6. Pour les dossiers, l’empreinte SHA-256 couvre uniquement le RPX ou EBOOT.BIN. Ces contrôles ne prouvent ni l’authenticité ni l’intégrité complète du jeu.

**Extraction** limitée à une image par archive 7z ou ZIP, sans lien, mot de passe, volumes fractionnés ni archive imbriquée. Prévois la taille de la plus grande image plus 512 Mio libres et une marge pour les essais et les copies conservées. La limite est de 64 Gio par image et de 9 Gio pour Dolphin. Les originaux restent en place. **Garder les copies après contrôle** place les extractions acceptées dans `images`. Seul Dolphin peut conserver certains avertissements dans `review`. Aucun jeu n’est converti ni transféré.

## Contrôle par lot des jeux GameCube et Wii

Si votre ZIP contient **Start_Windows.bat** et **runtime**, extrayez tout dans un nouveau dossier et lancez **Start_Windows.bat**. Ce paquet hors ligne contient Python. Vous utiliserez les copies de Dolphin et de 7-Zip que vous avez déjà installées.

1. Dans **Audit PC**, choisissez le dossier de jeux puis un dossier de résultats séparé, en dehors du premier. Cliquez sur **Auditer**. Limitez le premier essai à un titre avec **Recherche**.
2. Cliquez sur **Lot Dolphin**. Vérifiez le nombre de candidats du filtre. Indiquez **DolphinTool.exe** dans le dossier complet de [Dolphin](https://fr.dolphin-emu.org/download/) et **7z.exe** dans le dossier de [7-Zip](https://www.7-zip.org/) si des archives sont présentes. Utilisez des logiciels de confiance à jour. Vous pouvez aussi sélectionner Dolphin.exe ou 7zFM.exe pour désigner leur dossier.
3. Cliquez sur **Vérifier le lot**. Le rapport HTML s’ouvre à la fin. Les versions CSV et JSON restent dans le même dossier. Le bouton **Arrêter** conserve le bilan partiel. Pour lancer ensuite le lot complet, effacez la recherche et choisissez **Tous**.

Seules les images ISO, GCM, RVZ, WBFS, GCZ, WIA, CISO ou NKit et les archives 7z ou ZIP à un seul fichier candidat sont examinées. Les ISO sans en-tête GameCube ou Wii sont ignorées. Pour certains autres systèmes, le rapport propose un émulateur PC selon l’extension du fichier unique ou l’en-tête de l’ISO. La ligne reste ignorée et le jeu reste à tester. Les WBFS fractionnés, les archives protégées, les liens, les chemins ambigus, les lots multifichiers et les images de plus de 9 Gio sont écartés ou signalés. L’image est décompressée sans reprendre le chemin interne de l’archive. Comptez sa taille annoncée plus 512 Mio libres sur le disque des résultats. L’application lit aussi les empreintes des fichiers, ce qui peut prendre plusieurs minutes par jeu.

Les originaux restent à leur place. Par défaut, la copie temporaire est supprimée après chaque contrôle. Cochez **Garder les images extraites après vérification** pour conserver, dans le nouveau dossier du lot, les copies sans problème signalé dans `images` et celles accompagnées d’un avertissement reconnu dans `review`. Un nouvel essai peut créer une autre copie. Les échecs et les contrôles interrompus ne publient aucune image. Aucun reçu de conversion ni transfert automatique n’est créé.

Ne sélectionnez que des téléchargements terminés. Le lot écarte notamment `EN COURS`, `Torrent-Migration-Test`, les fichiers temporaires et ceux modifiés il y a moins d’une minute. Ces précautions et la comparaison des empreintes ne remplacent pas le contrôle du client de téléchargement. RP6 Companion n’interroge pas qBittorrent.

**À examiner** peut indiquer une image NKit jouable, des octets supplémentaires en fin d’archive, un manque de place ou un diagnostic incomplet. Consultez les détails. La conversion automatique d’une source NKit reconnue reste bloquée, même si le jeu démarre. Convertir cette image en RVZ ne restaure pas le disque original. **Aucun problème signalé** décrit le contrôle de DolphinTool. Seul un essai dans l’émulateur permet de juger la jouabilité. Il faudra encore mesurer les performances sur la Pocket 6.

## Démarrer avec l’application Windows prête à l’emploi

1. Si vous avez déjà **RP6-Companion-3.5-dev-Windows-x64.zip**, passez directement à l’étape 2. Sinon, connectez-vous à GitHub, ouvrez une [compilation Windows réussie](https://github.com/tmorel-eng/rp6-companion/actions/workflows/windows.yml) et téléchargez ce ZIP dans **Artifacts**.
2. Faites **Extraire tout**, ouvrez le dossier **RP6-Companion** et lancez **RP6-Companion.exe**. Conservez le sous-dossier **_internal** à côté de l’exécutable. Python est inclus. Cette préversion est non signée.
3. Sélectionnez **Français** puis **Utilitaires → Tester le programme**. La console peut rester débranchée pour ce test. Pour connecter la Retroid, passez à [Constituer la bibliothèque](#constituer-la-bibliothèque).

## Essayer la 3.5 sans console

- **Accueil → Autotest hors ligne** vérifie sur des données fictives la détection, les métadonnées OTA, la conversion, le comparatif, la galerie, le filtre enfant et la sauvegarde SD. Les résultats restent sur le PC.
- **Accueil → Essayer la démo** ouvre huit fiches. Sélectionnez une jaquette pour lire les conseils. Depuis l’application, **Accueil → Mode enfant** montre deux jeux fictivement autorisés. **Charger mes jeux** permet de retrouver les derniers inventaires non vides après un vrai audit.
- **Accueil → Comparer les réglages → Démo** présente six essais fictifs. Vous pouvez aussi tester la copie dans deux dossiers temporaires avec un petit fichier.

## Utiliser le guide sur Android ou dans le navigateur

1. Choisissez **Accueil → Guide Pocket** sur le PC. Sans console, recherchez un titre comme « Mario Kart 8 », puis choisissez la console et l’identifiant exact. **Émulateurs** propose aussi des conseils pour la PSP et la 3DS. Chaque fiche présente un essai à faire.
2. Pour filtrer les 94 fiches, lancez d’abord un audit ou choisissez **Charger mes jeux**. Le nouveau dossier contient `index.html` et, si des éditions correspondent, `rp6-games.json`. Les jeux hors catalogue restent dans la bibliothèque du PC. Gardez le JSON privé. Il indique les consoles, les identifiants reconnus et leur niveau de confirmation.
3. Transférez uniquement ce JSON sur Android. Dans RP6 Companion ou dans la page HTML, touchez **Importer la liste** pour ouvrir **Mes jeux**. Vérifiez dans l’émulateur les identifiants déduits des noms de fichiers. La liste est à recharger après fermeture.
4. L’APK de test est dans le ZIP Android du projet. Il utilise une signature temporaire. Une autre compilation peut nécessiter la désinstallation de cette seule préversion de Companion. La page HTML fonctionne sans installation. Dans l’application, **Mes applis** indique la mémoire visible par Android et ouvre les émulateurs reconnus. Sélectionnez ensuite le jeu dans l’émulateur.

## Préparer des réglages par jeu

Dans **Accueil → Profils émulateurs**, commencez par **Simulation**. Pour un essai réel, faites une sauvegarde, vérifiez l’aperçu puis choisissez **Exporter les copies**. Lisez le fichier README.txt du nouveau dossier. Aucune configuration de la console n’est modifiée automatiquement.

| Émulateur | Marche à suivre |
|---|---|
| Dolphin | Après un audit PC, choisissez **Dolphin par jeu**. Les profils proposés visent les identifiants uniques lus sur disque ou confirmés. Un doublon ou un incident exclut la fiche. Conservez les fichiers existants. |
| PPSSPP | **Ouvrir une copie INI** accepte le fichier global et les profils existants du type `ULUS01234_ppsspp.ini` avec leurs commandes. Seule la résolution de rendu peut changer. |
| Azahar | Utilisez le fichier global `config/config.ini` de la version Android officielle 2127.1.1. N’utilisez pas cet export avec Azahar RF ou Citra. |
| Cemu | Une copie du profil personnel existant permet de vérifier `accurateShaderMul` pour [huit éditions précises](SOURCES-SWITCH-WIIU.md). Conservez le nom en minuscules. |
| Eden | Choisissez le jeu Switch dans le guide et vérifiez les options dans votre version. Les conseils restent manuels. |

## Comparer Android 13 et 17

Dans **Accueil → Android 13 et 17**, ouvrez **Simulation** pour voir six relevés PPSSPP fictifs ou **Ouvrir la fiche** pour partir d’une page vierge. La fiche HTML fonctionne hors ligne. Les onglets Préparation, Matériel, Mesures et Sources restent disponibles sans console. **Enregistrer mes réponses** conserve les cases, les résultats manuels et vos notes dans un JSON. Gardez aussi le HTML. Rechargez vos réponses dans le même type de fiche et vérifiez la session. Rien n’est conservé automatiquement à la fermeture.

1. **État initial.** Confirmez la variante 8 Go sur la facture. Sous Android 13 d’origine, lancez **Accueil → Console et émulateurs**, puis **Préparer → Utiliser l’inventaire Android 13**. Regardez dans Mesures la version installée des émulateurs. Une application signalée en 32 bits mérite une vérification de sa variante ARM64. Un tiret ou une ABI inconnue indique une information indisponible.
2. **Sauvegardes.** Exportez les sauvegardes classiques, les cartes mémoire, les réglages et les profils. Dans **Vérifier les copies**, sélectionnez deux dossiers locaux distincts et au repos. Le programme compare les chemins et le contenu des fichiers par SHA-256. Il refuse les liens et certains dossiers synchronisés. Il ne compare ni les droits, ni les répertoires vides, ni les données absentes des deux exports. Conservez deux supports séparés et testez réellement le chargement d’une copie.
3. **Essais de départ.** Notez à part la première compilation et les échecs. Après échauffement, capturez depuis la bibliothèque USB au moins trois diagnostics liés à une même scène de 60 à 120 secondes. Conservez les mêmes PC, console, copie, chemin, versions, pilote, réglages, luminosité, alimentation, ventilation et fréquence d’écran. Notez les FPS de l’émulateur et remplissez les dix contrôles matériels et d’usage.
4. **Si vous disposez déjà des deux séries**, ouvrez **Comparer les essais**. Ajoutez un inventaire et 3 à 12 diagnostics JSON par système. Renseignez la révision du jeu, le parcours et les réglages. Confirmez les conditions. La comparaison refuse les identifiants de console ou de jeu différents, ce qui peut arriver après un effacement. Conservez alors les deux séries séparées.
5. **Lecture.** Chaque graphique utilise sa propre échelle, du minimum au maximum observé. Le trait vertical indique la médiane. Les valeurs identiques se superposent. Le P95 mesure le délai sous lequel se situent 95 % des intervalles d’affichage Android. Le pic PSS estime le maximum de mémoire imputé au processus. Une cadence inexploitable laisse les seules mesures mémoire. Notez les plantages même si les essais réussis paraissent fluides.

**Restez sous Android 13 tant que le retour au système Retroid reste incertain.** L’installation de LineageOS efface les données internes. Aucun gain mesuré sur console n’est revendiqué. La fiche propose un texte pour contacter Retroid et n’envoie rien. Voir [l’analyse des sources](SOURCES-LINEAGE.md) et [la restauration](SOURCES-RESTORE.md).

## Régler les émulateurs une fois

1. Ouvrez **Accueil → Profils émulateurs**. Les guides présentent les émulateurs courants. **Inventaire USB** limite la liste aux applications reconnues dans un fichier device-*.json. **Simulation** présente cinq fichiers fictifs.
2. Choisissez Équilibre, Qualité ou Autonomie. Ouvrez une copie exportée de **ppsspp.ini** ou de **GFX.ini** provenant de votre version. Vérifiez l’aperçu. **Exporter les copies** crée un dossier privé avec l’original, la proposition et la procédure de retour dans README.txt.
3. Sauvegardez vos réglages et vos parties. Reportez les valeurs proposées une fois dans les réglages globaux de l’émulateur ou utilisez sa méthode d’accès autorisée. Le logiciel laisse les applications Android intactes. Les correctifs intégrés et les profils individuels existants peuvent rester prioritaires.

Pour Dolphin, le mode Équilibre plafonne à 2× et conserve 1× si cette valeur est déjà en place. Auto passe à 1×. L’anticrénelage supplémentaire est désactivé si les clés sont présentes. Pour PPSSPP, les essais proposés sont 2× pour Autonomie, 3× pour Équilibre et 4× pour Qualité. Comparer avec vos valeurs de départ. Monter la résolution peut augmenter la consommation.

## Choisir le prochain essai

**Accueil → Optimisation 8 Go → Voir la simulation** ouvre un rapport interactif hors ligne. Sept observations sont fictives. Un exemple Wii U montre le cas sans mesure. Les exemples de firmware utilisent tous les mêmes deux inventaires fictifs.

**Ma bibliothèque** reprend les derniers inventaires non vides du dossier de résultats. Chaque copie garde sa fiche. Le diagnostic USB doit être la dernière entrée locale par date de modification et correspondre au paquet de la console émulée. Une note plus récente ou une date ambiguë peut nécessiter un nouvel essai. Après changement de pilote, de firmware ou d’émulateur, refaites les mesures. Pour un seul fichier, sélectionnez la plateforme puis **Ouvrir un diagnostic**.

Le rapport indique la priorité, le test, le critère de réussite et la marche arrière. Vérifiez les correctifs du jeu avant tout changement. Les mesures absentes restent inconnues. Le niveau thermique Android va de 0 à 6. Les degrés affichés concernent la batterie. Vérifiez les FPS dans l’émulateur et l’autonomie lors d’essais séparés sans USB. Conservez ces rapports privés.

## Galerie et choix des parents

1. Après un audit PC ou USB, ouvrez **Conseils → Favori et accès** sur un jeu de base. Ajoutez une étoile ou une jaquette personnelle JPEG ou PNG de 2 Mio maximum. Rouvrez **Accueil → Galerie**. Les flèches, la recherche et les tris facilitent la sélection. Gardez cette page privée avec le rapport associé. Les images y conservent leurs métadonnées, dans une limite cumulée de 48 Mio avant encodage. Au-delà, les initiales prennent le relais.
2. Testez la copie exacte, les commandes, le son, la sauvegarde et le rechargement. Dans **Conseils → Noter un essai**, indiquez la version de l’émulateur, le résultat et l’identifiant si nécessaire. Choisissez **Validé à la main**. Revenez dans **Favori et accès** pour autoriser explicitement ce jeu.
3. **Accueil → Mode enfant** produit une page HTML autonome limitée aux jeux validés et autorisés. Elle utilise des initiales et omet les photos, les chemins et les notes privées. Elle permet de choisir le jeu. Le lancement reste dans l’émulateur ou le lanceur. Elle ne verrouille ni Android ni les autres applications.
4. Les audits, essais liés et modifications d’autorisation vident la page enfant locale. Régénérez-la, fermez les anciens onglets et remplacez les copies déjà distribuées. Un audit vide conserve l’historique pour les parents et suspend cette source dans la sélection enfant. Refaites l’audit après toute modification des fichiers. Une conversion ou une nouvelle validation demande un nouvel accord.

## Identifier le système et comparer les réglages

Après configuration d’ADB, **Accueil → Console et émulateurs** lit le modèle, le firmware, le correctif Android, la mémoire utilisable, les volumes visibles et les versions des émulateurs reconnus. Une variante ou un paquet privé peut manquer. Conservez les rapports sur votre PC. Les diagnostics comportent une empreinte persistante dérivée du numéro de série USB pour distinguer les appareils. Le numéro brut est omis.

**Lire une mise à jour** accepte une archive OTA Android ou son fichier texte de métadonnées. Cette lecture indique les versions déclarées de départ et d’arrivée. Elle ne prouve ni l’authenticité, ni la compatibilité avec la version 8 Go, ni un gain de performances. Aucune installation. Après une mise à jour officielle, contrôlez les sticks, le vibreur, l’orientation et la sortie TV puis refaites les mesures de référence.

La détection enregistre aussi un fichier **device-*.json**. Dans **Optimisation 8 Go**, choisissez **Comparer deux inventaires** ou **Lire les prérequis OTA**. Les métadonnées ne certifient ni la signature ni la compatibilité avec la variante 8 Go. La fréquence de l’écran et l’économiseur Android sont des observations ponctuelles.

Pour comparer deux versions du firmware, ouvrez **Comparer les réglages → Avant / après mise à jour**. Gardez réglages, émulateur, jeu, scène et durée identiques. Utilisez **Ajouter avant** puis **Ajouter après** pour trois diagnostics liés de chaque version. Les écarts ne prouvent pas à eux seuls l’effet du firmware.

Pour comparer des réglages sur une même version du firmware, suivez ces étapes.

1. Modifiez une seule option dans l’émulateur. Après compilation, rejouez la même scène avec un diagnostic lié ou une série guidée. Conservez la durée, le refroidissement, le mode de performance et les options de capture.
2. Dans **Accueil → Comparer les réglages**, indiquez la scène, la version du jeu et le réglage. Confirmez puis ajoutez les fichiers `diagnostic-*.json` de la 3.5 correspondant au réglage. Répétez pour le suivant. Alternez au moins trois essais par réglage. Le programme ne peut pas vérifier les options réellement appliquées.
3. Les doublons, les versions différentes et les essais non concluants ou avec incident sont refusés. Examinez ces incidents séparément avant de retenir un réglage. Le classement privilégie les intervalles Android quand ils sont comparables, avec la médiane des 95es centiles. À défaut, il compare seulement la médiane des pics de mémoire PSS au premier plan. La cadence Android peut refléter un menu. Les FPS du jeu restent à confirmer. Enregistrez le comparatif JSON pour un nouvel essai. Aucun profil n’est appliqué automatiquement.

## Synchronisation de la microSD

Utilisez **Accueil → Synchroniser la microSD** avec un lecteur de carte, hors MTP et ADB. Sélectionnez deux dossiers distincts dédiés aux jeux. Fermez les autres applications qui y écrivent. Pour les conversions, sélectionnez `convertis` ou l’un de ses sous-dossiers. Le dossier parent inclurait les rapports privés et les reçus. Les fichiers cachés et annexes sont inclus. L’outil ignore les fichiers de travail temporaires et les téléchargements partiels reconnus (`.part`, `.crdownload`, `.!qB`). Gardez les téléchargements en cours à part, certains portent déjà leur nom définitif. Un reçu absent ou non concordant sous `convertis` bloque le transfert. Revérifiez la conversion avec ses sources avant de réessayer. **Simuler** lit les fichiers sans les modifier. La vérification complète de plusieurs centaines de Go peut prendre du temps.

Les fichiers identiques ou présents uniquement sur la carte sont conservés. Par défaut, les conflits sont ignorés. Pour les remplacer, sélectionnez un troisième dossier distinct, de préférence sur un autre disque. Gardez de la marge pour le système de fichiers. FAT32 limite chaque fichier à moins de 4 Gio. Après **Appliquer**, le programme revérifie le plan et les sauvegardes SHA-256 des originaux dans un nouveau sous-dossier RP6 avant les remplacements.

Une interruption laisse les copies terminées en place. Conservez les sauvegardes. Contrôlez les fichiers partiels, relancez la simulation et restaurez les originaux si nécessaire. Éjectez proprement. Les suppressions et les sauvegardes privées des émulateurs restent hors synchronisation.

Les [exemples en ligne de commande](GUIDE.md#command-line-examples-for-33) acceptent `--lang fr`.


## Créer le logiciel Windows sans attendre GitHub Actions

Cette section concerne uniquement les personnes qui souhaitent compiler le logiciel à partir des sources.

1. Sur un PC Windows 10 ou 11 x64 à jour, [télécharger les sources 3.5](https://github.com/tmorel-eng/rp6-companion/archive/refs/heads/develop/3.5.zip). Extraire le ZIP entier dans un dossier court et accessible en écriture, par exemple `C:\RP6`. Ne pas ouvrir les scripts directement dans le ZIP.
2. Ouvrir **Construire_Windows.bat** puis saisir **O** et valider. La compilation nécessite Internet pour télécharger une copie privée de Python depuis Astral et les outils depuis PyPI. Le programme contrôle les empreintes des fichiers. Aucun droit administrateur ni Python préinstallé ne sont requis.
3. Après les tests, le dossier **RP6-Companion** s’ouvre. Lancer **RP6-Companion.exe** et garder tout le contenu du dossier avec lui. Pour un autre PC, copier l’archive **RP6-Companion-3.5-dev-Windows-x64.zip** créée à côté du script, puis l’extraire sur ce PC. L’application fonctionne hors ligne. ADB et les convertisseurs restent facultatifs et séparés.
4. Si le constructeur indique que le ZIP est vérifié mais que la création du dossier a échoué, extrayez le ZIP dans un nouveau dossier et lancez l’exécutable depuis celui-ci. Si le dossier de sortie ou le ZIP existe déjà, déplacer la copie précédente dans un autre dossier avant de recommencer. En cas d’échec, lire les dernières lignes de la fenêtre. Si PyPI est inaccessible, **Start_Windows.bat** permet d’essayer l’interface avec la seule copie privée de Python. **Create_Portable.bat** prépare une autre archive hors ligne qui se lance par script.

L’exécutable local est non signé. En cas de blocage par Windows, conserver les protections actives et vérifier la source avant de poursuivre.

## Premier essai

1. Décompresser entièrement l’archive de la **version 3.5** sur le PC. Choisir le mode de démarrage dans le tableau ci-dessous.
2. Sélectionner **Français** ou **English** en haut à droite. L’interface démarre en français sur un système francophone, en anglais sinon. Le changement de langue régénère le rapport actif. Les noms de jeux, les notes personnelles, les chemins et les clés techniques restent intacts.
3. Choisir un dossier de résultats privé, en dehors des jeux. Dans **Conseils**, cliquer sur **Démonstration** puis **Ouvrir le rapport**. Rechercher XCZ et choisir **Voir l’original**. Les huit fiches sont fictives.
4. Pour une première analyse réelle, choisir un petit dossier de jeux dans **Audit PC** et cliquer sur **Auditer**. L’audit fonctionne hors ligne, sans convertir les fichiers.

| Situation | Démarrage |
|---|---|
| Windows x64, archive des sources | Ouvrir **Start_Windows.bat**. Au premier lancement, taper **O** pour télécharger une copie privée de Python avec Tk depuis Astral. Le script vérifie l’empreinte SHA-256 avant chaque extraction. L’archive reste sous `%LOCALAPPDATA%\RP6Companion` pour les prochains lancements hors ligne. Windows PowerShell 5.1 et tar.exe sont nécessaires. |
| Windows x64, application autonome | Utiliser **Construire_Windows.bat** comme indiqué ci-dessus, ou récupérer **RP6-Companion-3.5-dev-Windows-x64.zip** après une [compilation GitHub](https://github.com/tmorel-eng/rp6-companion/actions/workflows/windows.yml) réussie. Se connecter à GitHub pour télécharger l’archive. Extraire le ZIP puis ouvrir **RP6-Companion.exe**. |
| Python 3.10+ avec Tcl/Tk déjà installé | Sous Windows, ouvrir **Lancer_Retroid.bat**. Sous Linux ou macOS, lancer `python3 retroid_audit.py` dans le dossier décompressé. |

Utiliser ses propres copies autorisées et conserver les originaux, leurs annexes et une sauvegarde séparée des progressions. L’atelier propose des réglages à appliquer dans l’émulateur. **Seule une partie sur la console permet de juger la jouabilité.**

## Vérifier l’installation

1. Dans **Utilitaires**, cliquer sur **Tester le programme**. L’outil analyse un jeu fictif, le convertit de WUD en WUX, compare les données restaurées et vérifie que l’original est intact. Il crée ensuite une bibliothèque de démonstration et des rapports dans les deux langues. Le test fonctionne hors ligne, sans console ni accès à vos jeux.
2. Après avoir configuré ADB comme indiqué ci-dessous, saisir les vrais dossiers de jeux dans **Bibliothèque USB** puis cliquer sur **Vérifier la connexion**. L’outil contrôle la connexion, la visibilité des dossiers et la présence d’émulateurs connus, sans lancer de jeu. Vérifier séparément les droits d’accès dans chaque émulateur.
3. Consulter le fichier `check-*.json` dans le dossier des résultats. Ce bilan exclut les chemins, le numéro de série, les noms de jeux et les captures d’écran. Un test réussi ne garantit pas la jouabilité.

Pour préparer un autre PC sans Internet, décompresser les sources sur un PC Windows x64 connecté et ouvrir **Create_Portable.bat**. Accepter le premier téléchargement avec **O** si nécessaire. Copier l’archive dont le nom finit par **Offline-Windows-x64.zip** sur l’autre PC, la décompresser et ouvrir **Start_Windows.bat**. ADB et les convertisseurs externes restent à ajouter séparément. [Détails en anglais](WINDOWS.md).

En ligne de commande, lancer `python3 retroid_audit.py check --out ./checks --lang fr`. Ajouter `--folder /sdcard/ROMs` pour inclure la vérification USB.

## Constituer la bibliothèque

- **Sur PC** ou sur une microSD dans un lecteur, choisir deux dossiers distincts, sans imbrication, par exemple `E:\ROMs` et `D:\Retroid`. Organiser les jeux par console. Le mode **Repérer les doublons** compare les empreintes des fichiers isolés de même taille sans rien supprimer. Le détail figure dans `audit-*.json` et `audit-*.csv`.
- **Par USB**, installer les [Platform-Tools Android](https://developer.android.com/tools/releases/platform-tools) et sélectionner ADB dans **Utilitaires**. Activer le débogage USB sur une seule Retroid et autoriser uniquement un ordinateur de confiance. Dans **Bibliothèque USB**, saisir par exemple `/sdcard/ROMs;/storage/ABCD-1234/ROMs`, en adaptant les chemins, puis **Lire par USB**. L’inventaire `bibliotheque-*.csv` recense les chemins partagés. La lecture en direct ajoute la taille, la date et, pour certains formats, un bref en-tête, sans copier les jeux complets. Les installations privées peuvent manquer et plusieurs disques peuvent compter séparément.
- **Sans les jeux**, utiliser **Conseils → Importer un rapport** avec un `audit-*.json` de la version 2 ou 3 ou un `bibliotheque-*.csv` de 64 Mio maximum. Les fichiers d’origine ne sont pas relus. L’identification peut être moins précise.

### Réunir les jeux du PC et de la Retroid

Choisir **Bibliothèque USB → Réunir PC + USB** puis **Conseils → Ouvrir le rapport**. Les deux derniers inventaires non vides, un par source, restent dans le sous-dossier `collection` des résultats. Utiliser le même dossier de résultats pour les deux lectures. Filtrer par source pour distinguer les fichiers présents sur le PC et ceux de la console. L’historique de chaque copie reste indépendant. Les anciens inventaires USB fondés sur le seul chemin peuvent avoir des fiches séparées. Cette bibliothèque se consulte sur le PC. Pour lancer les jeux sur Android, voir ES-DE plus bas.

Après une mise à jour, les anciens rapports importés et les jeux à plusieurs fichiers peuvent nécessiter une nouvelle validation. Une piste modifiée ou un changement de version Wii U peut créer une nouvelle fiche. La détection repose sur les métadonnées des fichiers.

## Lire les recommandations

Chaque audit PC ou inventaire USB génère des fiches pour les originaux et les formats déjà convertis. **Ouvrir le rapport** affiche le HTML local et filtrable. Les fichiers `conseils-*.csv` et `conseils-*.json` contiennent les options détaillées. Choisir **Équilibre**, **Autonomie** ou **Qualité**, puis **Recalculer** après un changement d’objectif ou de sources.

1. Vérifier la console, l’édition et l’origine de l’identifiant. Confirmer dans l’émulateur tout identifiant déduit du nom. Pour un titre sans identifiant, saisir la référence vérifiée dans **Noter un essai**. Une correspondance par titre seul ne déclenche aucun correctif. Un conflit suspend les conseils spécifiques. Les mises à jour et DLC reconnus sont signalés séparément.
2. Lire la source et la portée de chaque option. Un correctif intégré à l’émulateur peut déjà être actif. Les règles PCSX2 servent de référence pour NetherSX2. Une piste PC, un retour communautaire ou un réglage général reste à tester sur Android. La couverture dépend du jeu et des sources disponibles.
3. Comparer **un seul changement à la fois**, sur la même scène après compilation. Avec **Noter un essai**, indiquer la version de l’émulateur, le pilote, les réglages et le résultat. Réserver **Validé à la main** aux parties effectivement testées, y compris le son, les commandes, la sauvegarde et le rechargement.

Réutiliser le même dossier de résultats pour retrouver les essais. L’original et sa conversion ont des suivis distincts. Un déplacement du jeu ou un changement de méthode d’inventaire peut créer une nouvelle fiche.

## Sources facultatives et confidentialité

Dans **Sources**, choisir un APK de confiance de la version utilisée, sans l’installer, ou sélectionner le dossier `GameSettings` de Dolphin ou le fichier `compat.ini` de PPSSPP. Ces choix priment sur les données téléchargées pour la session. Cliquer sur **Recalculer** après modification.

Trois mises à jour réseau indépendantes sont disponibles sur demande, avec confirmation dans l’interface.

| Choix | Requête effectuée |
|---|---|
| **PS1 · PS2 · PSP** | Télécharge depuis GitHub les catalogues DuckStation et PCSX2 et les règles PPSSPP, sans transmettre de liste de jeux. |
| **Profils Dolphin** | Après l’audit, demande à GitHub les fichiers de réglages GameCube et Wii ciblés. Leurs noms révèlent des identifiants de jeux et parfois la révision. |
| **Retours Pocket 6** | Interroge EmuReady par modèle de console. La correspondance avec le titre, le système et l’émulateur se fait sur le PC. Vérifier la RAM quand elle manque. |

Les services contactés voient l’adresse IP. Les références téléchargées sont conservées sous `bases`. Le rapport se consulte hors ligne. Ouvrir un lien externe contacte le site correspondant. Les rapports, profils et diagnostics locaux peuvent contenir chemins, titres ou notes personnelles. Les relire et les anonymiser avant tout partage. Ne jamais joindre de jeu, clé, licence, sauvegarde ou journal brut à un signalement public.

## Convertir une copie

Choisir les outils tiers nécessaires dans **Utilitaires**. Ils ne sont pas inclus. Activer les options souhaitées avant l’audit, notamment pour la Wii U ou la PS2.

Chaque conversion vérifie son outil avant d’écrire le résultat. Utiliser chdman 0.265 ou plus récent et maxcso 1.13.0 ou plus récent. Pour les outils sans commande de version, utiliser les éditions vérifiées de [Dolphin 2612 x64](https://dl.dolphin-emu.org/releases/2612/dolphin-2612-x64.7z) et [ZArchive 0.1.2](https://github.com/Exzap/ZArchive/releases/tag/v0.1.2). Conserver les autres fichiers de l’archive avec DolphinTool. Les autres éditions, même plus récentes, peuvent être refusées. L’audit fonctionne sans ces outils.

| Entrée reconnue | Sortie et outil |
|---|---|
| GameCube ou Wii, ISO/GCM | RVZ avec [DolphinTool](https://dolphin-emu.org/download/) |
| PSP, ISO | CSO v1 avec [maxcso](https://github.com/unknownbrackets/maxcso/releases) |
| CD en CUE binaire compatible, Dreamcast GDI ou DVD PS2 admissible | CHD avec [chdman](https://www.mamedev.org/release.html) |
| Wii U, dossiers complets ou disque WUD | WUA avec [ZArchive](https://github.com/Exzap/ZArchive/releases) ou WUX intégré |
| Switch de première génération, NSP ou XCI | Audit uniquement. Conversion NSZ/XCZ suspendue en attente de tests réels. |

Pour la Wii U, vérifier les associations entre jeu, mises à jour et DLC avec les dossiers `code`, `content` et `meta`. PS3, Switch, Switch 2, Vita et Xbox restent dans leur format d’origine.

Commencer par **Convertir la ligne**. Prévoir jusqu’à deux fois la taille du jeu plus 512 Mio libres. La restauration de contrôle compare les données selon le format, par disque, piste ou fichier. Seules les sorties vérifiées et plus petites sont publiées dans `convertis`. Une sortie existante est revérifiée, y compris dans un lot limité. Un écart bloque sa réutilisation et préserve les deux fichiers. Pour le WUA, une archive temporaire reconstruite doit être identique octet par octet. Un autre encodage valide peut donc être refusé. Examiner `conversion-*.csv`, tester la copie sur la Retroid puis, si concluant, utiliser **Convertir le lot filtré**.

## Comparer une copie à l’original

Dans le rapport HTML, ouvrir **Voir la copie convertie** ou **Voir l’original**. Le lien indique le format et l’état du fichier de destination. Quand un filtre masque la fiche demandée, il est réinitialisé. Essayer les deux versions sur la même scène, avec les mêmes réglages. Noter le résultat de chaque essai séparément. La réussite de la conversion ne valide pas le jeu.

Chaque résultat contrôlé reçoit immédiatement un reçu dans `correspondances`. Ce fichier privé enregistre la méthode, la version de l’outil et les SHA-256 des données sources et de la sortie exacte. Garder les originaux accessibles. L’audit, la préparation de la microSD, la copie et le diagnostic USB revérifient ces empreintes pour les fichiers de `convertis`, y compris dans ses sous-dossiers. Le contrôle inclut les pistes du CD et les composants Wii U. Hors de ce dossier, l’origine des fichiers doit être contrôlée séparément.

Une nouvelle vérification suspend l’autorisation précédente. Si l’empreinte de sortie connue diffère, aucun convertisseur ne démarre. Les anciens reçus exigent une vérification complète. Après un changement des sources, utiliser un nouveau dossier de résultats.

Un dépassement de délai indique une **vérification interrompue**. Relancer le contrôle complet avant le transfert. Le délai de vérification et d’extraction CHD dépend de la taille. Pour un essai technique, `RP6_CONVERTER_TIMEOUT_SECONDS` fixe le délai de chaque commande de conversion en secondes. Le contrôle de version dispose de dix secondes distinctes.

Ces liens servent à naviguer. Deux titres de même nom ne suffisent pas à établir une correspondance. Les rapports déjà ouverts sont des instantanés. Relancer l’audit après une modification. L’import d’un inventaire et la lecture USB ne cherchent aucun fichier sur le PC.

## Tester plusieurs jeux par USB

1. Dans chaque émulateur, autoriser le dossier des jeux et lancer manuellement un premier jeu. Sauvegarder et quitter. Dans **Bibliothèque USB**, reprendre le dossier exact autorisé, puis **Lire par USB**. Utiliser des dossiers sans chevauchement.
2. Commencer par un jeu de base. Ensuite, sélectionner plusieurs lignes avec Ctrl ou Maj. Si plusieurs émulateurs correspondent, indiquer le paquet préféré dans **Diagnostic USB**. L’analyse d’images est facultative.
3. Choisir **Préparer les essais**. Vérifier les jeux, les dossiers, les paquets et les exclusions. Seule la commande **Lancer la série** demande les lancements sur la console. Les [11 systèmes et leurs limites](SOURCES-LANCEURS.md) dépendent des versions installées. Pour aPS3e, il faut un raccourci .ps3 vérifié vers un jeu déjà installé.
4. Vérifier le jeu affiché. Après chaque mesure, sauvegarder, quitter normalement le jeu, fermer au besoin la tâche récente de l’émulateur puis revenir à l’accueil Android. La série attend jusqu’à deux minutes avant de s’arrêter, sans forcer la fermeture. **Reprendre la série** écarte les observations terminées du même fichier avec la même version. Décocher cette case après changement de réglages ou de pilote.
5. Lire le bilan dans `serie-*.csv`, les diagnostics et les fiches. Le simple lancement ne valide jamais le jeu. Une vérification manuelle est requise après un incident.

## Examiner un lancement

Dans **Conseils**, sélectionner le jeu puis **Diagnostic lié**. Dans **Diagnostic USB**, vérifier le paquet de l’émulateur avec **Détecter**, démarrer la mesure et ouvrir le jeu sur la console. L’analyse facultative des images se fait en mémoire. Éviter d’afficher des données privées durant le test.

Le rapport `diagnostic-*.json` relève la mémoire et les motifs de fermeture disponibles. Une image fixe, une faible mémoire disponible ou un menu au premier plan ne suffisent pas à établir la cause d’un problème. Reproduire sur l’original à réglages identiques.

Pour la copie USB facultative, cliquer sur **Créer RP6_Test** et autoriser `/sdcard/RP6_Test` dans l’émulateur. Le transfert compare les empreintes SHA-256. Pour PS3 et Switch 2, lancer manuellement. Après le test, fermer le jeu puis choisir **Retirer la dernière copie USB**. En cas d’interruption, vérifier les fichiers `RP6auto_*` restants. Désactiver le débogage USB à la fin.

## Profils et lanceur

**Profils et ES-DE** archive les notes et les profils exportés. L’essai aPS3e nécessite un profil `.yml` exporté portant l’identifiant du jeu. Il modifie uniquement une copie. En cas de fermeture pendant la compilation et de suspicion de manque de mémoire, comparer 4 puis 2 tâches de compilation LLVM sans changer les autres paramètres. Restaurer la valeur précédente en l’absence de bénéfice.

Pour regrouper les jeux, configurer [ES-DE sur Android](https://docs.es-de.org/) avec les dossiers et émulateurs installés. Pour un titre PS3 déjà installé dans aPS3e, saisir son titre et son identifiant puis **Créer le raccourci PS3**. Copier le fichier généré sous `ES-DE/ROMs/ps3` vers le dossier `ps3` d’ES-DE et sélectionner **aPS3e Game Serial (Standalone)** si disponible.

## Ligne de commande et tests

Depuis le dossier du programme, remplacer `python3` par `py -3` sous Windows si nécessaire.

```sh
python3 retroid_audit.py conseils --exemple --sortie ./resultats
python3 retroid_audit.py conseils --bibliotheque --sortie ./resultats
python3 retroid_audit.py usb --lang fr --dossier /sdcard/ROMs --sortie ./resultats --filtre "Exemple"
python3 retroid_audit.py usb --lang fr --help
python3 retroid_audit.py audit --source ./ROMs --sortie ./resultats --doublons
python3 -m unittest -v
```

La commande USB ci-dessus affiche un aperçu. Ajouter explicitement `--run --limit 1` pour demander un lancement. Ajouter `--lang fr` ou `--lang en` aux commandes pour choisir la langue.

Les tests automatisés emploient des données synthétiques et des simulations. Certains contrôles externes sont facultatifs. L’installation sous Windows et le fonctionnement réel des jeux sur la console restent à vérifier.
