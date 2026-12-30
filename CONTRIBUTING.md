# Contribuer aux réglages de jeux

Un résultat sur un seul appareil est utile, même en cas d’échec. Ouvrez une discussion dans **Issues → New issue → Retour de réglage** ou complétez un signalement existant pour la même édition. Utilisez une fiche par jeu et par réglage.

## Comparer deux essais

1. Relevez l’identifiant public du jeu de base, sa région, sa version, le format et les éventuels correctifs. Précisez le modèle de console, la RAM, Android, le mode de performance, l’émulateur et le pilote avec leurs versions.
2. Notez le réglage initial A. Décrivez une scène reproductible, par exemple un tour du même circuit avec le même nombre de joueurs. Distinguez le premier lancement avec compilation et les lancements suivants.
3. Changez une seule option dans le profil du jeu pour l’essai B. Rejouez la scène dans les mêmes conditions. Si possible, revenez à A pour vérifier que l’effet se répète. Pour tester une conversion, gardez les réglages identiques et changez uniquement le fichier utilisé.
4. Indiquez la durée, le nombre d’essais, les défauts et ce qui a réellement été testé. Séparez mesures et impressions. Un écran titre affiché ne suffit pas à confirmer qu’une partie fonctionne.

## Protéger les données

Les tickets sont publics. Résumez les observations en texte. Écartez les journaux bruts, les captures personnelles, les chemins locaux, les identifiants de compte ou d’appareil et les rapports d’inventaire. Ne joignez aucun fichier de jeu, BIOS, micrologiciel, sauvegarde, clé, licence, jeton ou lien de téléchargement de ces contenus.

## Proposer du code ou des données

Décrivez la modification, sa source et ses limites. Vérifiez séparément les droits sur le code et sur les données. Une page publique ne suffit pas à autoriser la redistribution. Pour chaque élément tiers, fournissez le lien d’origine, la version, les conditions de réutilisation et l’attribution applicable. En cas de doute, limitez-vous à un lien et à vos observations originales. Ne supposez aucune licence en l’absence de mention explicite.

Ajoutez un test avec des données synthétiques, dont un cas voisin qui doit rester exclu. Depuis la racine du dépôt, lancez `python -m unittest discover -v` avec Python 3.10 ou plus récent. Indiquez les échecs et les tests ignorés. Distinguez les simulations des essais sur une console réelle.
