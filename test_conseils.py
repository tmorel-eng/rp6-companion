"""Parcours intégrés sur des fichiers fabriqués pour les tests."""
import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import atelier
import conseils
import identification as ids
import retroid_audit as r
from test_v2 import wud


class Parcours(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home=Path(temp.name).resolve()
        self.out=home/"analyses"
        self.root=home/"roms"
        self.root.mkdir()
        self.out.mkdir()
        self.game=ids.game("switch","switch/Mario Kart 8 Deluxe (Europe).nsp")
        self.base="0100152000022000"

    def fiches(self,*games,mode="Équilibre"):
        return conseils.advise(r,list(games),self.out,mode)[0]

    def test_sans_reseau(self):
        with patch("urllib.request.build_opener",side_effect=AssertionError("Réseau")), \
                patch("socket.getaddrinfo",side_effect=AssertionError("DNS")):
            _,games,html=atelier.build(r,atelier.example(),self.out,lambda s:None,demo=True)
            data=json.loads(html.with_suffix(".json").read_bytes())
            self.assertEqual(data["games"],games)
            self.assertEqual(len(games),7)
            self.assertTrue(all(g["recommendations"] for g in games))
            self.assertIn("DÉMONSTRATION",html.read_text(encoding="utf-8"))
            with html.with_suffix(".csv").open(encoding="utf-8-sig",newline="") as file:
                rows=list(csv.reader(file,delimiter=";"))
            self.assertEqual(len(rows),1+sum(len(g["recommendations"]) for g in games))
            self.assertTrue(all(len(row)==len(rows[0]) for row in rows))

    def test_edition_confirmee(self):
        g,=self.fiches(self.game)
        self.assertIn(self.base,g["recommendations"][0]["value"])
        self.assertFalse(g["gid"] or g["specific"])
        conseils.observation(self.out,g,"À tester","",self.base)
        new,=self.fiches(self.game)
        self.assertTrue(new["specific"])
        self.assertEqual(new["identity"],"Saisie manuelle")
        self.assertEqual(new["status"],"À tester")
        self.assertFalse(self.game["gid"])

    def test_pas_de_validation_automatique(self):
        for note,version,gid in (("OK","",self.base),("","v2",self.base),("OK","v2",""),("OK","v2",self.base[:-3]+"800")):
            with self.assertRaises(ValueError):
                conseils.observation(self.out,self.game,"Validé à la main",note,gid,version)
        self.assertFalse((self.out/"suivi").exists())

    def test_conflit_et_complement(self):
        other=ids.game("switch",f"X [{self.base}] [0100C2500FC20000].nsp")
        update=ids.game("switch",f"Update [{self.base}].nsp")
        a,b=self.fiches(other,update)
        self.assertEqual((a["status"],b["status"]),("À identifier","Complément"))
        for g in (a,b):
            self.assertEqual(len(g["recommendations"]),1)
            self.assertFalse(g["specific"])
            with self.assertRaises(ValueError):
                conseils.observation(self.out,g,"Validé à la main","OK",self.base,"v2")

    def test_generique_et_but(self):
        raw=ids.game("psp","Test.cso")
        low,=self.fiches(raw,mode="Autonomie")
        high,=self.fiches(raw,mode="Qualité")
        self.assertNotEqual(low["recommendations"],high["recommendations"])
        self.assertFalse(low["specific"])
        self.assertEqual(low["status"],"À identifier")

    def test_observation_usb_ciblee(self):
        g=atelier.example()[0]
        other=ids.game("ps3","Autre [NPEB02461].ps3")
        p=self.out/"diagnostic-test.json"
        data=dict(game_key=g["game_key"],codes_sortie_android=[3],codes_sortie_rendu=[3],version="test")
        p.write_text(json.dumps(data),encoding="utf-8")
        a,b=self.fiches(g,other)
        self.assertEqual((a["status"],b["status"]),("Incident","À tester"))
        self.assertIn("LLVM",a["recommendations"][0]["reason"])
        self.assertFalse(b["history"])
        data["codes_sortie_rendu"]=[]
        self.assertNotIn("LLVM",conseils.symptoms(data,"ps3")[0]["reason"])
        self.assertFalse(conseils.symptoms({"ram_disponible_min_mio":50},"ps3"))

    def test_v2_et_usb_sans_lecture_du_jeu(self):
        p=self.out/"audit-ancien.json"
        p.write_text(json.dumps({"version":"2.0","entries":[{"path":"ps3/X [NPEB02461].pkg","system":"ps3"}]}))
        q=self.out/"bibliotheque-t.csv"
        q.write_text("Titre;Console;Format;Type;Chemin Android\nTest;PS3;ps3;fichier;/sdcard/ps3/Test [NPEB02461].ps3\n")
        with patch("identification.nt.checked",side_effect=AssertionError("Lecture de la source")):
            a,b=(atelier.from_report(r,file)[0] for file in (p,q))
        self.assertEqual(a["gid"],b["gid"])
        self.assertNotEqual(a["game_key"],b["game_key"])

    def test_catalogue_sony_sans_id(self):
        folder=self.out/"bases"
        folder.mkdir()
        (folder/"GameIndex.yaml").write_text('ABCD-12345:\n  name: "Essai"\n  gameFixes:\n    - EETimingHack\nABCD-12346:\n  name: "Essai"\n')
        unknown=ids.game("ps2","Essai (Europe).chd")
        known=ids.game("ps2","Essai [ABCD-12345].chd")
        u,k=self.fiches(unknown,known)
        self.assertFalse(u["gid"] or u["specific"])
        self.assertEqual(u["recommendations"][0]["value"],"ABCD-12345, ABCD-12346")
        self.assertTrue(k["specific"])
        self.assertIn("EETimingHack",k["recommendations"][0]["reason"])

    def test_conversion_reelle_wux_et_suivi(self):
        src=self.root/"WiiU"/"Test.wud"
        src.parent.mkdir()
        src.write_bytes(wud())
        entries,_=r.scan(self.root,wiiu=True)
        raw=ids.entries(r,entries,self.root,self.out,lambda:False)
        conseils.observation(self.out,raw[0],"Validé à la main","Son et sauvegarde OK","000500001010ED00","v1")
        result=r.execute(self.root,self.out,entries,{},say=lambda s:None)
        before,after=self.fiches(*atelier.export_after(r,self.out,raw,result))
        self.assertEqual(before["gid"],after["gid"])
        self.assertEqual(after["identity"],"Correspondance de conversion")
        self.assertEqual((before["status"],after["status"]),("Validé à la main","À tester"))
        self.assertEqual(after["format"],"WUX")
        self.assertEqual(src.read_bytes(),wud())

    def test_csv_formules(self):
        raw=[ids.game("ps2","=12+45.chd")]
        _,_,html=atelier.build(r,raw,self.out,lambda s:None)
        text=html.with_suffix(".csv").read_text(encoding="utf-8-sig")
        self.assertIn("'=12+45",text)

    def test_annulation(self):
        with self.assertRaises(InterruptedError):
            atelier.build(r,[self.game],self.out,stop=lambda:True)
        self.assertEqual(list(self.out.iterdir()),[])
