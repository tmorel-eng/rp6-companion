"""Audit and conversion text tests with temporary synthetic data only."""
from pathlib import Path
import tempfile
import unittest

import bibliotheque
import nintendo
import retroid_audit as r
from translate_conversion import translate


class ConversionTranslationTests(unittest.TestCase):
    def test_statuses_and_literal_data(self):
        for status in ("auto","manuel","interne","piste","conserver","optimise","pilote",
                       "annexe","converti","existe","outil absent","espace insuffisant",
                       "sans gain","annule","erreur","raccourci","fichier","à vérifier"):
            self.assertNotEqual(translate(status),status)
        for text in ("", "Un texte libre", "Série — Essai", "Découverte.iso", "Test · manuel",
                     "0110002000", "Sudachi", r"C:\jeu\Manuel\Fichier.chd", "application/vnd.android"):
            self.assertEqual(translate(text),text)

    def test_summary_from_engine(self):
        entries = [
            r.Entry("PSP/Essai.iso","psp",1024**3,"auto",method="cso"),
            r.Entry("Jeu.zip","?",512,"manuel"),
        ]
        rows=[]
        r.print_summary(r.summarize(entries),say=rows.append)
        english=[translate(line) for line in rows]
        self.assertIn("1.00 GiB",english[0])
        self.assertIn("1.07 GB",english[0])
        self.assertTrue(any("Unknown" in line for line in english))
        self.assertTrue(any("automatic=1, manual=1" in line for line in english))
        for source,target in zip(rows,english):
            self.assertNotEqual(source,target)
            self.assertEqual(translate(target),target)

    def test_duplicate_note_and_playlist_warning_preserve_filenames(self):
        duplicate=r"Wii\L'été du jeu (Europe).rvz"
        note="Déjà compressé ; compatibilité de la variante à confirmer avec l'émulateur."
        self.assertEqual(translate(note+" | Doublon exact : "+duplicate),
                         translate(note)+" | Exact duplicate — "+duplicate)
        self.assertEqual(translate(" | Doublon exact : "+duplicate),"Exact duplicate — "+duplicate)
        self.assertEqual(translate("Piste référencée par "+duplicate),"Track referenced by "+duplicate)
        warning="L'été.m3u : Piste absente ou hors source : "+duplicate+". Playlist non modifiée."
        self.assertIn("L'été.m3u",translate(warning))
        self.assertIn(duplicate,translate(warning))
        self.assertTrue(translate(warning).endswith("Playlist unchanged."))

    def test_dynamic_results_and_space(self):
        row="  converti — 0.41 Gio — SHA-256 ISO identique"
        self.assertEqual(translate(row),"  converted — 0.41 GiB — ISO SHA-256 matches")
        self.assertEqual(translate("  outil absent — 0.00 Gio — chdman"),"  missing tool — 0.00 GiB — chdman")
        self.assertIn("1.12 GiB",translate("  espace insuffisant — 0.00 Gio — Espace libre requis 1.12 Gio"))
        path=r"C:\Résultats français\conversion-0123.csv"
        message=f"Résultats dans {path}. Gain des sorties vérifiées 1.72 Gio."
        self.assertEqual(translate(message),f"Results in {path}. Verified outputs saved 1.72 GiB.")
        self.assertIn("discarded",translate("Fichier converti non conservé : aucune économie."))

    def test_nintendo_labels_and_checksum(self):
        digest="a0"*32
        notes=[
            "WUA — 3 composant(s), 10 fichiers, chemins, dossiers et SHA-256 conformes",
            "WUX — SHA-256 du disque reconstruit en flux conforme au WUD "+digest,
            "1 fichier(s) NCZ par blocs, SHA-256 du conteneur complet identique "+digest,
            "3 entrée(s) NCZ par blocs, fonctionnement à tester sous Eden",
            "NSZ (code -5). Vérifier la configuration locale, le format et la version de NSZ. Sortie détaillée non enregistrée.",
            "Wii U 00aabbcc — Mise à jour ou DLC sans jeu de base dans la source",
            "Jeu — XML invalide app.xml",
            "En-tête Wii U différent du dossier GameCube",
        ]
        for note in notes:
            translated=translate(note)
            self.assertNotEqual(translated,note)
            if digest in note:
                self.assertIn(digest,translated)
        for label in nintendo.PROFILES.values():
            self.assertEqual(translate(label+" — essai sur la console conseillé"), label+" — Test on the device.")

    def test_real_validation_errors(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp).resolve()
            for validation,args in (
                (r.check_roots,(path,path/"out")),
                (bibliotheque.clean_name,("CON",)),
                (bibliotheque.remote_folder,("/sdcard/Android/data",)),
                (bibliotheque.llvm_test,(b"Core:\n",)),
                (nintendo.checked,(path/"../outside",path)),
            ):
                with self.assertRaises(ValueError) as error:
                    validation(*args)
                self.assertNotEqual(translate(str(error.exception)),str(error.exception))
        self.assertIn("ISO",translate("Descripteur principal ISO absent"))
        self.assertIn("2 MiB",translate("Fichier de réglages texte requis, 2 Mio maximum."))
        self.assertIn("/sdcard/Jeux",translate("Recensement des fichiers dans /sdcard/Jeux"))
        self.assertIn("Données.csv",translate("32 entrées possibles, sans validation du lancement. Données.csv"))


if __name__=="__main__":
    unittest.main()
