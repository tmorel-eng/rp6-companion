"""Translation checks based on emitted advice, not a second set of templates."""
import unittest

import conseils
from translate_advice import translate


class AdviceTranslation(unittest.TestCase):
    def assert_translated(self, recommendations):
        kept = {"Optimal / Safe", "1× native", "PGXP", "Multitap"}
        self.assertTrue(recommendations)
        for row in recommendations:
            for field in ("setting", "value", "reason", "confidence", "action"):
                original = row[field]
                translated = translate(original)
                if original not in kept:
                    self.assertNotEqual(translated, original, (field, row))
                self.assertEqual(translate(translated), translated)
            self.assertEqual(translate(row["source"]), row["source"])

    def test_defaults_and_formats(self):
        for system in (*conseils.EMULATORS, "?", "xbox", "xbox360"):
            for mode in conseils.STRATEGIES:
                self.assert_translated(conseils.defaults({"system": system}, mode, set()))
                self.assertEqual(translate("Pocket 6 · " + mode), "Pocket 6 · " + translate(mode))
        for fmt in ("NSZ", "XCZ", "WUA", "WUX", "RVZ", "CSO", "CHD"):
            self.assert_translated(conseils.format_tips({"format": fmt}))

    def test_sony_profiles_keep_rule_names(self):
        for rule in conseils.PS1_RULES:
            rows = conseils.sony_rows("ps1", dict(flags={rule}, players=4, tap=True))
            self.assert_translated(rows)
            self.assertIn(rule, translate(rows[0]["reason"]))
        data = dict(flags={"SoftwareRendererFMVHack", "halfPixelOffset", "roundSprite",
                           "minimumBlendingLevel", "VUSyncHack", "GIFFIFOHack"})
        rows = conseils.sony_rows("ps2", data)
        self.assertEqual(len(rows), 4)
        self.assert_translated(rows)
        self.assertIn("GIFFIFOHack, VUSyncHack", translate(rows[-1]["reason"]))

    def test_diagnostics(self):
        for data in (dict(codes_sortie_android=[3]), dict(codes_sortie_android=[3], codes_sortie_rendu=[]),
                     dict(codes_sortie_android=[5]), dict(processus_rendu_perdu=True),
                     dict(etat_observation="non_concluant"), dict(etat_observation="interrompu", lancement_accepte=False)):
            self.assert_translated(conseils.symptoms(data, "ps3"))

    def test_unknown_text_paths_and_user_settings(self):
        for text in ("", "Grand Prix à l’écran", "My game · À tester", "GameCube/Réglages.iso",
                     "C:/Roms/Autonomie", "Pocket 6 · inconnu", "Version 1 · Profil DuckStation"):
            self.assertEqual(text, translate(text))
        copy = "Copie contrôlée de Wii/Été & Hiver.iso. Validation en jeu distincte de celle de l’original."
        self.assertIn("Wii/Été & Hiver.iso", translate(copy))
        self.assertNotIn("Validation en jeu", translate(copy))
        details = "Driver = Système. Comparaison par nom exact normalisé, système et émulateur. Édition et version à vérifier."
        self.assertTrue(translate(details).startswith("Driver = Système. Matched"))
        self.assertIn("8 GB", translate("Autre Pocket 6 · 8 Go"))

    def test_source_messages(self):
        self.assertEqual(translate("Références 1/5 • abc.ini"), "References 1/5 • abc.ini")
        self.assertIn("Dolphin INI", translate("abc.ini • INI Dolphin sans rubrique. Ancienne copie éventuelle conservée."))
        self.assertIn("404", translate("abc.ini • HTTP 404, conservation du cache précédent."))
        self.assertIn("8 updated", translate("8 bases ou profils mis à jour • 2 sans fichier publié • 0 erreurs."))


if __name__ == "__main__":
    unittest.main()
