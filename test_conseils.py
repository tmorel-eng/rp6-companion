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

    def test_previous_incident_needs_a_new_manual_approval(self):
        game=ids.game("switch","switch/test [0100152000022000].nsp")
        approved={"version":"1.0","status":"Validé à la main","notes":"ok"}
        history=[(1,"manuel",approved)]
        for run in (dict(version="1.0",etat_observation="incident",codes_sortie_android=[5]),
                    dict(version="1.0",etat_observation="observe")):
            history.insert(0,(len(history)+1,"usb",run))
        conseils.personalise(game,history)
        self.assertEqual(game["status"],"À revoir")
        conseils.personalise(game,[(4,"manuel",approved)]+history)
        self.assertEqual(game["status"],"Validé à la main")

    def test_all_public_ids_in_both_languages(self):
        import titres, i18n
        formats=dict(gc="rvz",wii="rvz",wiiu="wua",ps3="ps3",switch="xci")
        files=[ids.game(s,f"{s}/Example [{gid}].{formats[s]}") for s,gid in titres.TITLES]
        for mode in conseils.STRATEGIES:
            fr=self.fiches(*files,mode=mode)
            en=i18n.localized(fr,"en")
            self.assertEqual(len(en),len(titres.TITLES))
            for (system,gid),a,b in zip(titres.TITLES,fr,en):
                self.assertEqual((b["system"],b["gid"]),(system,gid))
                self.assertTrue(b["specific"],gid)
                self.assertEqual(b["title"],a["title"])
                self.assertEqual([x["source"] for x in a["recommendations"]],
                                 [x["source"] for x in b["recommendations"]])
                for one,two in zip(a["recommendations"],b["recommendations"]):
                    self.assertNotEqual(one["reason"],two["reason"],(gid,two["reason"]))

    def test_sans_reseau(self):
        with patch("urllib.request.build_opener",side_effect=AssertionError("Réseau")), \
                patch("socket.getaddrinfo",side_effect=AssertionError("DNS")):
            _,games,html=atelier.build(r,atelier.example(),self.out,lambda s:None,demo=True)
            data=json.loads(html.with_suffix(".json").read_bytes())
            self.assertEqual(data["games"],games)
            self.assertEqual(len(games),8)
            self.assertEqual(html.read_text(encoding="utf-8").count('class="version"'),2)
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
        p.write_text(json.dumps({"version":"2.0","entries":[{"path":"ps3/X [NPEB02461].pkg","system":"ps3"}]}),encoding="utf-8")
        q=self.out/"bibliotheque-t.csv"
        q.write_text("Titre;Console;Format;Type;Chemin Android\nTest;PS3;ps3;fichier;/sdcard/ps3/Test [NPEB02461].ps3\n",encoding="utf-8")
        with patch("identification.nt.checked",side_effect=AssertionError("Lecture de la source")):
            a,b=(atelier.from_report(r,file)[0] for file in (p,q))
        self.assertEqual(a["gid"],b["gid"])
        self.assertNotEqual(a["game_key"],b["game_key"])

    def test_catalogue_sony_sans_id(self):
        folder=self.out/"bases"
        folder.mkdir()
        (folder/"GameIndex.yaml").write_text('ABCD-12345:\n  name: "Essai"\n  gameFixes:\n    - EETimingHack\nABCD-12346:\n  name: "Essai"\n',encoding="utf-8")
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
        self.assertEqual(after["source_game_key"],before["game_key"])
        self.assertEqual(src.read_bytes(),wud())

    def test_comparaison_apres_nouvel_audit_sans_conversion(self):
        src=self.root/"WiiU"/"Test.wud"
        src.parent.mkdir()
        src.write_bytes(wud())
        def scan(enabled=False):
            entries,_=r.scan(self.root,wiiu=enabled)
            return entries,ids.entries(r,entries,self.root,self.out,lambda:False)
        entries,raw=scan(True)
        conseils.observation(self.out,raw[0],"Validé à la main","Essai A","000500001010ED00","v1")
        result=r.execute(self.root,self.out,entries,{},say=lambda s:None)
        atelier.export_after(r,self.out,raw,result)
        # Après redémarrage, même si les conversions ne sont pas activées.
        _,raw=scan()
        _,games,path=atelier.build(r,raw,self.out,lambda s:None)
        before,after=games
        self.assertEqual(before["game_key"],after["source_game_key"])
        self.assertEqual(after["status"],"À tester")
        self.assertIn("Voir la copie convertie · WUX",path.read_text(encoding="utf-8"))
        self.assertIn("Voir l’original · WUD",path.read_text(encoding="utf-8"))
        # Une autre carte ou un jeu homonyme ne récupère pas l'association.
        other=self.root.parent/"Autre"
        (other/"WiiU").mkdir(parents=True)
        (other/"WiiU"/src.name).write_bytes(wud())
        self.assertEqual(len(ids.entries(r,r.scan(other)[0],other,self.out,lambda:False)),1)
        # Une sortie remplacée cesse d'être proposée.
        (self.out/"convertis"/result[0][1]).write_bytes(b"remplacement")
        self.assertEqual(len(scan()[1]),1)

    def test_pas_de_lien_si_ecriture_du_recu_echoue(self):
        (self.root/"Test [000500001010ED00].wud").write_bytes(wud())
        entries,_=r.scan(self.root,wiiu=True)
        raw=ids.entries(r,entries,self.root,self.out,lambda:False)
        success=r.execute(self.root,self.out,entries,{},say=lambda s:None)
        linked=atelier.export_after(r,self.out,raw,success)
        self.assertEqual(linked[1]["source_game_key"],raw[0]["game_key"])
        other=[dict(raw[0],game_key="1"*32)]
        self.assertEqual(atelier.export_after(r,self.out,other,success),other)
        with patch.object(ids,"record_verified",side_effect=OSError("Écriture refusée")) as publish:
            failed=r.execute(self.root,self.out,entries,{},say=lambda s:None)
        publish.assert_called_once()
        self.assertEqual(failed[0][2],"erreur")
        self.assertEqual(atelier.export_after(r,self.out,linked,failed),raw)
        # A stale success report cannot restore a card without an active receipt.
        self.assertEqual(atelier.export_after(r,self.out,linked,success),raw)
        dest=self.out/"convertis"/success[0][1]
        self.assertTrue(dest.is_file())
        self.assertFalse(ids._record(self.out,dest).exists())
        ids._record(self.out,dest).with_suffix(".revoked").unlink()
        self.assertEqual(atelier.export_after(r,self.out,linked,success),raw)

    def test_aucun_acces_aux_copies_depuis_import(self):
        path=self.out/"audit.json"
        path.write_text(json.dumps({"entries":[{"path":"Test.wud","target":"Test.wux","system":"wiiu"}]}),encoding="utf-8")
        with patch("identification.previous_copy",side_effect=AssertionError("Accès disque")):
            self.assertEqual(len(atelier.from_report(r,path)),1)

    def test_csv_formules(self):
        raw=[ids.game("ps2","=12+45.chd")]
        _,_,html=atelier.build(r,raw,self.out,lambda s:None)
        text=html.with_suffix(".csv").read_text(encoding="utf-8-sig")
        self.assertIn("'=12+45",text)

    def test_annulation(self):
        with self.assertRaises(InterruptedError):
            atelier.build(r,[self.game],self.out,stop=lambda:True)
        self.assertEqual(list(self.out.iterdir()),[])
