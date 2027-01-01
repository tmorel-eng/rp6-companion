# Essais sur console / Hardware checks

**À remplir sur le matériel. Aucune case validée par les tests PC.**

**Complete on hardware. Host tests do not qualify any title.**

## Préparation / Preparation

Garde l’accueil Retroid sélectionné pendant les essais initiaux, avec le profil enfant déjà restreint dans RomM. Prépare une sauvegarde indépendante et vérifiée. N’utilise que des copies de test pour simuler un fichier absent ou incorrect. Commence par un jeu GameCube sous Dolphin et un jeu PSP sous PPSSPP.

Keep the stock home selected for initial trials and use a restricted RomM account. Verify a separate backup. Use disposable copies for missing or incorrect file tests. Start with one GameCube edition in Dolphin and one PSP edition in PPSSPP.

Optional read-only USB diagnostic from a trusted PC with one authorized device. The script may start the local ADB server. It launches no app. An intent handler only shows that Android has a route to an activity.

```powershell
.\kiosk\Diagnostic-Kiosk-RP6.ps1
```

Conserve les observations en privé. Pour chaque série, note modèle et mémoire, version Android et firmware, pilote, version d’Argosy et de l’émulateur, identité de l’édition, support, alimentation, nombre de joueurs et date. Exclure les identifiants de compte, numéros de série et chemins privés.

Keep one private record per device and edition. Record model and RAM, Android build, driver, Argosy and emulator versions, edition, storage, power mode, players and date. Exclude account IDs, device serials and private paths.

| Contrôle / Check | Critère / Pass condition | Résultat / Result |
|---|---|---|
| Démarrage / Boot | 10 démarrages, dont 5 hors ligne. Accueil à la manette / Controller works on all 10 starts, 5 offline | — |
| Lancement / Launch | 20 cycles par émulateur, bonne édition, retour sans menu / 20 correct launches and clean returns per emulator | — |
| Sauvegarde / Save | Sauvegarde relue après redémarrage, aucun écrasement en conflit / Reload after reboot, no automatic overwrite on conflict | — |
| Hors ligne / Offline | 48 h sans serveur, titres locaux disponibles, aucun faux transfert / 48 h local play, no false installs | — |
| Fichier invalide / Invalid file | Carte absente, copie déplacée, tronquée ou substituée, aucun lancement / No launch after missing storage, move, truncation or replacement | — |
| Contrôle parental / Parent gate | Âge absent ou excessif, retrait, mauvais code, reprise de veille / Unrated, over-age or withdrawn games hidden, PIN required after resume | — |
| Incident / Failure | Panne réseau ou fermeture, pas de boucle ni de faux succès / No launch loop or false success after crash or network loss | — |
| Chauffe / Heat | Même scène pendant 30 min, noter son, saccades, température et vitesse / Compare the same 30 min scene, including audio, stutter, temperature and speed | — |
| TV et manettes / Dock | 10 branchements et retraits, puis 1, 2 et 4 manettes / Stable display, audio and player order after 10 dock cycles, with 1, 2 and 4 pads | — |
| Sorties / Escape routes | Home, Retour, gestes, volet Retroid, bibliothèque et menus des applications / Try Home, Back, gestures, Retroid panel, app libraries and settings | — |
| Récupération / Recovery | Retour volontaire à l’accueil Retroid depuis les réglages Android / Restore the Retroid launcher through Android settings | — |

Si un menu technique ou une bibliothèque non autorisée reste accessible, masque le jeu ou toute la sélection. Reprends les essais après une mise à jour. Un verrouillage administré se teste uniquement sur une autre unité prévue à cet effet. Ce prototype ne le met pas en place.

Hide any affected title or the entire shelf if a technical menu or an unauthorized library is reachable. Recheck after updates. Managed-device lockdown is outside this preview and would require a separate test unit.
