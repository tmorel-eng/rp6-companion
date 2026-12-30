# RP6 Companion

Un utilitaire en français pour préparer sur ordinateur une bibliothèque de jeux destinée à la **Retroid Pocket 6, 8 Go**. Il crée une fiche par fichier avec des réglages à privilégier, les raisons de chaque conseil et les vérifications à faire sur la console. L’audit fonctionne hors ligne.

**[Guide complet](LISEZ-MOI.md) · [Sources et méthode](SOURCES.md) · [Signaler un réglage](CONTRIBUTING.md)**

## Essayer la version 3.1 en développement

Cette branche ajoute des liens entre l’original et la copie convertie. L’état des essais, les notes et les incidents restent propres à chaque fichier. La version 3.0 reste disponible sur la branche principale.

1. Télécharger le ZIP du projet et le décompresser sur un ordinateur équipé de [Python 3.10 ou plus récent](https://www.python.org/downloads/) avec Tcl/Tk.
2. Sous Windows, ouvrir **Lancer_Retroid.bat**. Sous Linux ou macOS, exécuter `python3 retroid_audit.py`.
3. Dans **Conseils**, cliquer sur **Démonstration** puis **Ouvrir le rapport**. Sélectionner la fiche XCZ de Mario Kart 8 Deluxe, puis **Voir l’original**. Les huit fiches sont fictives. Aucun jeu ou appareil n’est nécessaire.
4. Dans **Audit PC**, sélectionner un dossier de jeux et un dossier de résultats séparé, puis **Auditer**. Dans **Conseils**, double-cliquer sur un jeu pour consulter sa fiche.

Pour démarrer sans interface graphique, utiliser la commande ci-dessous. Sous Windows, remplacer `python3` par `py -3` si nécessaire.

```sh
python3 retroid_audit.py conseils --exemple --sortie ./resultats
python3 retroid_audit.py conseils --source ./ROMs --sortie ./resultats --objectif equilibre
python3 retroid_audit.py conseils --help
```

## Que recommande l’outil ?

| Situation | Résultat |
|---|---|
| Jeu original ou déjà converti | Même recherche de réglages par console et identifiant, avec des vérifications propres au format. |
| Identifiant absent | Réglages initiaux et, si possible, éditions à confirmer dans l’émulateur. |
| Profil disponible | Conseils par titre, provenance et limites de leur transposition sur Android. |
| Problème en jeu | Historique local des essais, diagnostic Android facultatif par USB. |
| Conversion effectuée par l’outil | Contrôle des données restaurées, nouvelle fiche et validation en jeu indépendante. |

Les objectifs **Équilibre**, **Autonomie** et **Qualité** guident les essais. Les réglages restent sous le contrôle du joueur. Aucun profil de l’émulateur n’est modifié en place. Conserver les originaux et des sauvegardes séparées. La bonne lecture d’un fichier ne garantit ni la fluidité ni la compatibilité en jeu.

## Données et contributions

Les mises à jour des sources sont facultatives. La recherche ciblée de profils Dolphin communique les identifiants concernés à GitHub. Les rapports peuvent contenir des chemins et des notes privées. Conserver ces fichiers en dehors du dépôt.

Aucun jeu, BIOS, micrologiciel, fichier de licence, pilote ou exécutable tiers n’est fourni. Projet indépendant des fabricants et des équipes d’émulation. Aucune licence de redistribution du code n’a encore été choisie.

Les tests emploient des données synthétiques. Exécuter `python3 -m unittest discover -v` depuis la racine. Deux tests d’intégration supplémentaires s’activent si les utilitaires de contrôle sont disponibles, comme indiqué dans [SOURCES.md](SOURCES.md).
