# D’où viennent les recommandations de la version 3.0 ?

L’objectif est d’obtenir un point de départ reproductible pour la [Retroid Pocket 6](https://www.goretroid.com/collections/frontpage/products/retroid-pocket-6-handheld) de 8 Go. Les essais privilégient d’abord les réglages d’origine, puis un changement à la fois. Une option suggérée reste à vérifier dans la version installée de l’émulateur.

## Identification et priorité

1. **Reconnaître le jeu.** Utiliser les métadonnées publiques lisibles ou une correspondance créée lors d’une conversion. Les traces de conversion sont locales et dépendent du chemin, de la taille et de la date de modification. Les identifiants présents dans le nom sont signalés. Des éléments contradictoires suspendent les conseils ciblés. Une suggestion par titre seul doit être confirmée.
2. **Tenir compte des essais locaux.** Un diagnostic USB rattaché à la fiche remonte les incidents observés. Le code de sortie Android 3 indique une fermeture sous pression mémoire lorsque le système fournit cette information. La RAM disponible à un instant donné ne suffit pas à ce diagnostic. [Référence Android](https://developer.android.com/reference/android/app/ApplicationExitInfo#REASON_LOW_MEMORY).
3. **Consulter les profils et les pistes propres au jeu.** Une option déjà prise en charge par l’émulateur est généralement à conserver. Les explications détaillent les cas où le nom d’une case est inversé ou dépend de la version.
4. **Comparer les formats et l’objectif choisi.** Appliquer la même configuration aux deux copies pour comparer les formats. Une validation manuelle reste associée à la fiche testée. Si une mise à jour ou un changement de pilote intervient, effectuer une nouvelle partie avant de confirmer.
5. **Comparer les retours communautaires.** Les mesures d’un autre appareil restent séparées des essais locaux.

## Couverture mesurée

Les valeurs ci-dessous proviennent des fichiers consultés pour la 3.0. Plusieurs identifiants peuvent désigner le même jeu dans des régions ou éditions différentes. Ces décomptes mesurent la couverture du lecteur de données. Aucune mesure de performances matérielles ne peut en être déduite.

| Source | Observation | Portée |
|---|---|---|
| Règles intégrées | 95 identifiants pour 45 couples titre et console | 74 identifiants Wii U, 20 Switch et 1 PS3, avec des sources sur chaque fiche |
| [DuckStation](https://github.com/stenzek/duckstation/blob/master/data/resources/gamedb.yaml) | 10 638 séries au format reconnu, dont 2 800 avec une piste | 1 242 comportent un réglage hors multijoueur. Les autres concernent les manettes. |
| [PCSX2](https://github.com/PCSX2/pcsx2/blob/master/bin/resources/GameIndex.yaml) | 12 909 séries lues, 3 849 avec une piste | Les [règles PC](https://github.com/PCSX2/pcsx2/blob/master/pcsx2/Docs/GameIndex.md) aident à choisir un test dans [NetherSX2](https://github.com/Trixarian/NetherSX2-patch). Les valeurs internes ne sont pas copiées. |
| [PPSSPP 2.0.2](https://github.com/hrydgard/ppsspp/blob/v2.0.2/assets/compat.ini) | 971 ID avec une règle interprétée | Préférer les données de l’APK installé et les [recommandations du projet](https://www.ppsspp.org/docs/settings/recommended/). |
| [Dolphin](https://github.com/dolphin-emu/dolphin/tree/master/Data/Sys/GameSettings) | Vérification sur [RMC.ini](https://github.com/dolphin-emu/dolphin/blob/master/Data/Sys/GameSettings/RMC.ini), 2 réglages retenus pour RMCP01 | Le lecteur tient compte de la révision si connue. La couverture globale dépend des profils disponibles. |
| [EmuReady](https://www.emuready.com/docs/api/reference) | Adaptateur expérimental. Contrat et pagination testés sur des réponses simulées. | Aucun volume réel de retours vérifié. Système, nom normalisé et émulateur doivent correspondre. Les rapports sans RAM indiquée sont marqués séparément. |

La base intégrée figure dans [titres.py](titres.py). Les résolutions Wii U sont issues des [packs Cemu](https://github.com/cemu-project/cemu_graphic_packs). Leur disponibilité sous Android dépend du port utilisé. Les fiches Switch combinent réglages initiaux, contraintes de commandes et tests de multijoueur. Les références à des capacités d’origine du jeu ne confirment pas leur prise en charge sur Android. La piste [aPS3e](https://github.com/aenu1/aps3e) sur les tâches LLVM est une hypothèse conditionnelle. Seul un test comparatif permet de la retenir.

## Reproduire les décomptes

Dans **Sources**, télécharger les catalogues PS1, PS2 et PSP. Exécuter ensuite `python3 verifier_bases.py ./resultats/bases` en adaptant le chemin. Les fichiers de référence suivent les versions en amont et peuvent changer. Le programme ne redistribue aucune base tierce.

Empreintes SHA-256 des fichiers utilisés pour le relevé initial du 30 décembre 2026.

```text
2448826bd230428820fd75d241081ca81ef16f5f3746ee5fee2709fae1dc7f3e  gamedb.yaml
49fd9f0d90e83f8ed9d173a2ddabceb2ab66376ca25aeff7a1c9c519b54d7e7f  GameIndex.yaml
4dd771e5c64904afff148c881b780719c47b76c04c3aebd3bbe57432275088c5  compat.ini
103b3063b3449be86fe95289b886a8c3c0bf29a2f553ac8db4d4002b8397851a  RMC.ini
```

## Essais techniques

Lancer `python3 -m unittest discover -v` sans console ni accès réseau. Deux tests facultatifs s’activent avec les variables d’environnement suivantes.

- `ZARCHIVE_TEST` indique l’exécutable [ZArchive](https://github.com/Exzap/ZArchive) pour un aller-retour WUA avec des fichiers synthétiques.
- `WUX_READER` indique un vérificateur indépendant prenant en arguments le WUX et le WUD d’origine. Il doit sortir avec le code zéro en cas d’égalité intégrale. Le contrôle initial utilisait un programme de comparaison basé sur le lecteur [WudCompress](https://github.com/cemu-project/WudCompress).

L’interface est contrôlée par simulation de widgets Tk, Android par simulation d’ADB et le parcours Switch par des conteneurs synthétiques avec outil simulé. Il reste à tester sur ordinateur Windows et sur la console, avec les versions utilisées des émulateurs et des outils tiers.
