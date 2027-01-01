"""Language checks on synthetic emulator profiles and USB reports."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import diagnostic_usb as usb
import dolphin_data as dolphin
import ppsspp_data as psp
from translate_data import translate


class DataTranslationTests(unittest.TestCase):
    def test_dolphin_all_fields_and_inverted_checkbox(self):
        for section, options in dolphin._OPTIONS.items():
            for key, (label, choices, note) in options.items():
                with self.subTest(section=section, key=key):
                    self.assertNotEqual(translate(label), label)
                    self.assertNotEqual(translate(note), note)
                    for raw, value in choices.items():
                        if value not in {"2×", "4×", "8×", "16:9", "4:3"}:
                            self.assertNotEqual(translate(value), value)
                        file = "ABCD01r0.ini"
                        profile = {file: f"[{section}]\n{key} = {raw}\n"}
                        row, = dolphin._parse(profile, (file,))
                        reason = translate(row["reason"])
                        self.assertEqual(reason, f"{file} · {key} = {raw}. " + translate(note))
                        self.assertEqual(translate(row["source"]), row["source"])
                        self.assertEqual(translate(row["action"]), "Keep")
                        self.assertEqual(translate(row["confidence"]), "Supplied Dolphin profile")
                        if key == "EFBAccessEnable" and raw == "true":
                            self.assertEqual(translate(row["value"]), "Disabled")
                            self.assertEqual(translate(row["setting"]), "Skip EFB Access from CPU")

    def test_ppsspp_all_checks_and_recommendations(self):
        for key, (setting,value,note) in {**psp._CHECKS,**psp._AUTO}.items():
            with self.subTest(key=key):
                profile = ("v2.0.2",{"ABCD12345":{key:80}})
                with patch.object(psp, "_profiles", return_value=profile):
                    row, = psp.lookup("ABCD12345","file.ini")
                for field in (setting,value,note,row["action"]):
                    self.assertNotEqual(translate(field),field)
                self.assertEqual(translate(row["confidence"]), "Official PPSSPP profile v2.0.2")
                self.assertEqual(translate(row["reason"]), f"ABCD12345 · {key}. "+translate(note))
                self.assertEqual(translate(row["source"]), row["source"])

    def test_ppsspp_multiple_practical_checks_and_unknown_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp)/"compat.ini"
            file.write_text("[VertexDepthRounding]\nABCD12345 = true\n[SnapVertexXY]\nABCD12345 = true\n"
                            "[ClearToRAM]\nABCD11111 = true\n", encoding="utf-8")
            row, = psp.lookup("ABCD12345",str(file))
            reason=translate(row["reason"])
            self.assertTrue(reason.startswith("ABCD12345 · SnapVertexXY. Keep the fixes"))
            self.assertIn("moving objects",reason)
            self.assertIn("2D elements",reason)
            self.assertIn("Other profile flags — VertexDepthRounding.",reason)
            self.assertIn("unverified release",translate(row["confidence"]))
            simple, = psp.lookup("ABCD11111",str(file))
            self.assertIn("No equivalent manual setting", translate(simple["reason"]))
        for _, advice in psp._PRACTICAL:
            self.assertNotEqual(translate(advice),advice)

    def test_status_assembly_and_report_paths(self):
        path=r"C:\Résultats\diagnostic-test.json"
        status=usb.classify([], [3,4,5,6,9],False,True,0)
        rendered=translate(status+"  ·  "+path)
        self.assertIn("low memory",rendered)
        self.assertIn("native crash",rendered)
        self.assertIn("observation interrupted",rendered)
        self.assertTrue(rendered.endswith(path))
        image=usb.classify([dict(actif=True,visible=True,noir=True)]*4,[],True,False,4)
        self.assertIn("black screen",translate(image))
        ok=usb.classify([dict(actif=True,visible=True,noir=None)]*4,[],True,False,0)
        self.assertIn("Verify the game manually",translate(ok))
        compound="retour possible au menu aPS3e pendant l’essai · observation trop courte · Essai non concluant."
        self.assertIn("Inconclusive test",translate(compound))

    def test_usb_parameterized_lines(self):
        message="12.4 s  ·  RAM disponible 841.2 Mio  ·  PSS aenu.aps3e:emu 2000.0 Mio  ·  premier plan True"
        self.assertEqual(translate(message),
                         "12.4 s  ·  Available RAM 841.2 MiB  ·  PSS aenu.aps3e:emu 2000.0 MiB  ·  foreground yes")
        self.assertIn("up to 60 s", translate("Ouvre le jeu sur la console maintenant. Attente du premier plan pendant 60 s au maximum."))
        self.assertIn("USB authorization",translate("ADB —  Vérifier le câble et l'autorisation USB."))

    def test_unknown_text_preserved(self):
        for text in ("", "Not a record", "Conserver telle quelle la note", "/home/Activé/Fichier.ini",
                     "ABCD12345 · X. Une nouvelle option", "Ma note · plantage natif",
                     "Profil officiel PPSSPP inconnu", "moi · son", "Série n° 1", "123", "16:9"):
            self.assertEqual(translate(text),text)


if __name__=="__main__":
    unittest.main()
