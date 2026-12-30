# Atelier de jeux 3.1 en développement pour Retroid Pocket 6 • 8 Go

## Premier essai hors ligne

1. Décompresser l’archive sur un ordinateur. Installer [Python 3.10 ou plus récent](https://www.python.org/downloads/) avec Tcl/Tk. Aucun module Python supplémentaire n’est requis pour l’interface.
2. Sous Windows, ouvrir `Lancer_Retroid.bat`. Sous Linux ou macOS, lancer `python3 retroid_audit.py` dans le dossier décompressé.
3. Choisir un dossier de résultats privé, en dehors des jeux. Dans **Conseils**, sélectionner **Démonstration** puis **Ouvrir le rapport** pour découvrir les fiches avec des données fictives.
4. Pour une première analyse réelle, choisir un petit dossier de jeux dans **Audit PC** et cliquer sur **Auditer**. L’audit fonctionne hors ligne, sans convertir les fichiers.

Utiliser ses propres copies autorisées et conserver les originaux, leurs annexes et une sauvegarde séparée des progressions. L’atelier propose des réglages à appliquer dans l’émulateur. **Seule une partie sur la console permet de juger la jouabilité.**

## Constituer la bibliothèque

- **Sur PC** ou sur une microSD dans un lecteur, choisir deux dossiers distincts, sans imbrication, par exemple `E:\ROMs` et `D:\Retroid`. Organiser les jeux par console. Le mode **Repérer les doublons** compare les empreintes des fichiers isolés de même taille sans rien supprimer. Le détail figure dans `audit-*.json` et `audit-*.csv`.
- **Par USB**, installer les [Platform-Tools Android](https://developer.android.com/tools/releases/platform-tools) et sélectionner ADB dans **Utilitaires**. Activer le débogage USB sur une seule Retroid et autoriser uniquement un ordinateur de confiance. Dans **Bibliothèque USB**, saisir par exemple `/sdcard/ROMs;/storage/ABCD-1234/ROMs`, en adaptant les chemins, puis **Lire par USB**. L’inventaire `bibliotheque-*.csv` s’appuie sur les noms et chemins partagés, sans copier les jeux. Les installations privées peuvent manquer et plusieurs disques peuvent compter séparément.
- **Sans les jeux**, utiliser **Conseils → Importer un rapport** avec un `audit-*.json` de la version 2 ou 3 ou un `bibliotheque-*.csv` de 64 Mio maximum. Les fichiers d’origine ne sont pas relus. L’identification peut être moins précise.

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

Choisir les outils tiers nécessaires dans **Utilitaires**. Ils ne sont pas inclus. Activer les options souhaitées avant l’audit, notamment pour la Wii U, la Switch ou la PS2.

| Entrée reconnue | Sortie et outil |
|---|---|
| GameCube ou Wii, ISO/GCM | RVZ avec [DolphinTool](https://dolphin-emu.org/download/) |
| PSP, ISO | CSO v1 avec [maxcso](https://github.com/unknownbrackets/maxcso/releases) |
| CD en CUE binaire compatible, Dreamcast GDI ou DVD PS2 admissible | CHD avec [chdman](https://www.mamedev.org/release.html) |
| Wii U, dossiers complets ou disque WUD | WUA avec [ZArchive](https://github.com/Exzap/ZArchive/releases) ou WUX intégré |
| Switch de première génération, NSP ou XCI | NSZ ou XCZ par blocs avec [NSZ](https://github.com/nicoboss/nsz/releases), expérimental |

Pour la Wii U, vérifier les associations entre jeu, mises à jour et DLC avec les dossiers `code`, `content` et `meta`. Pour la Switch, isoler les jeux de base, exclure toute Switch 2 et vérifier le support du format dans la version d’Eden utilisée. La détection des compléments est partielle. PS3, Switch 2, Vita et Xbox restent dans leur format d’origine.

Commencer par **Convertir la ligne**. Prévoir jusqu’à deux fois la taille du jeu plus 512 Mio libres. La restauration de contrôle compare les données selon le format, par disque, piste ou fichier. Seules les sorties vérifiées et plus petites sont publiées dans `convertis`. Une sortie existante est laissée en place sans nouvelle vérification. Examiner `conversion-*.csv`, tester la copie sur la Retroid puis, si concluant, utiliser **Convertir le lot filtré**.

## Comparer une copie à l’original

Dans le rapport HTML, ouvrir **Voir la copie convertie** ou **Voir l’original**. Le lien indique le format et l’état du fichier de destination. Quand un filtre masque la fiche demandée, il est réinitialisé. Essayer les deux versions sur la même scène, avec les mêmes réglages. Noter le résultat de chaque essai séparément. La réussite de la conversion ne valide pas le jeu.

Après un nouvel audit PC, le rapport recherche aussi la copie dans le sous-dossier `convertis` des mêmes résultats. Il faut une trace locale de conversion, des identifiants concordants et la même révision. Deux jeux portant le même nom ne sont jamais associés sur ce seul indice. L’import d’un inventaire et la lecture USB ne cherchent aucun fichier sur le PC.

Ces liens servent à naviguer. La recherche utilise le chemin, la taille et la date de modification des fichiers suivis. Elle ne relit pas toutes les pistes d’un CD ou tous les fichiers d’un dossier Wii U. Après une modification de ces données, refaire la conversion dans un nouveau dossier de résultats.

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
python3 retroid_audit.py conseils --help
python3 retroid_audit.py audit --source ./ROMs --sortie ./resultats --doublons
python3 -m unittest -v
```

Les tests automatisés emploient des données synthétiques et des simulations. Certains contrôles externes sont facultatifs. L’installation sous Windows et le fonctionnement réel des jeux sur la console restent à vérifier.
