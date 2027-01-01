# Companion Kiosk Edition · Windows x64

## Préparer le catalogue

1. Extrais toute l’archive. Lance `Start_Windows.bat`. La version portable inclut Python et fonctionne hors ligne.
2. Sur la page PC, lance **Vérifier tous mes jeux**. Un rapport terminé du lot à sept émulateurs convient aussi.
3. Clique sur **Kiosk…** et ouvre le fichier `report.json` du lot. Indique un alias court pour ton serveur RomM, par exemple `maison`. Utilise le même serveur dans Argosy.
4. Sélectionne une image puis **Associer**. Saisis son titre, l’identifiant de l’édition et l’identifiant numérique RomM de cette édition précise. Pour Dolphin, précise GameCube ou Wii. Vérifie le paquet Android, l’âge minimum et l’autorisation. Le nom du fichier ne suffit jamais à établir une correspondance.
5. **Enregistrer les liens** conserve les associations sur le PC. **Charger** les reprend avec un rapport contenant les mêmes empreintes. **Dissocier** retire une ligne de la sélection sans modifier les fichiers.
6. **Exporter Android** crée `companion-kiosk.json`. Choisis un nouveau nom à chaque export. Garde le rapport et les associations privés. Seul le catalogue est destiné à Companion Kiosk sur Android.

Le lot doit contenir au moins une image complète au statut `ok`. Les copies identiques comptent une seule fois. Pour une archive, sélectionne ensuite sur Android l’image extraite. Les empreintes de dossiers limitées à un RPX ou à EBOOT.BIN, les installateurs et les contrôles incomplets sont exclus. Un jeu sans âge, sans autorisation ou sans validation locale reste masqué. L’export ne transfère aucun jeu, ne contacte aucun serveur et ne valide aucune partie.

## Prepare the catalog

1. Extract the entire archive and run `Start_Windows.bat`. The portable version includes Python for offline use.
2. On the PC page, run **Verify all my games** or reuse a completed seven-emulator batch.
3. Open **Kiosk…**, select the batch’s `report.json` and enter a short RomM server alias such as `home`. Use the same server in Argosy.
4. Choose an image and click **Map**. Enter a display title, edition ID and numeric RomM ID for the exact edition. For Dolphin, specify GameCube or Wii. Check the Android package, minimum age and permission. A filename alone cannot identify the correct edition.
5. **Save mappings** keeps your choices on the PC. **Load** reuses them with a report containing matching hashes. **Unmap** only changes your selection.
6. **Export Android** creates `companion-kiosk.json`. Use a fresh filename for each export. Keep the report and mappings private. Only the catalog goes to Companion Kiosk on Android.

At least one complete image with status `ok` is required. Identical copies count once. For an archive, select the extracted image on Android. Folder hashes covering only an RPX or EBOOT.BIN, installers and incomplete checks are excluded. Games stay hidden until age, permission and on-device qualification are available. Exporting transfers no games, contacts no server and never certifies playability.

## CLI · Python 3.12

```sh
python kiosk_export.py template report.json mapping.json --server maison
python kiosk_export.py export report.json mapping.json companion-kiosk.json
```

Entre ces commandes, remplis dans `mapping.json` uniquement les lignes voulues. Conserve les empreintes exactes. Laisse les autres lignes intactes ou retire-les. Les titres ne doivent contenir ni chemin ni URL.

Between commands, fill in only the desired entries in `mapping.json`. Preserve the exact hashes. Leave other rows untouched or remove them. Keep paths and URLs out of titles.
