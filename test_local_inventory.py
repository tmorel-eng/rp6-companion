"""Integration boundaries between local scans, receipts and the combined catalogue."""
import json
from pathlib import Path
import tempfile
import unittest

import atelier
import collection_rp6 as snapshots
import conseils
import identification as ids
import retroid_audit as r
from test_identification import legacy_receipt, managed_receipt
from test_v2 import wud


class InventoryTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home=Path(temp.name).resolve()
        self.out=home/"output"
        self.root=home/"source"
        self.root.mkdir()
        self.out.mkdir()

    def file(self,name,blob):
        p=self.root/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(blob)
        return p

    def scan(self,**flags):
        es,_=r.scan(self.root,**flags)
        return es,ids.entries(r,es,self.root,self.out,lambda:False)

    def test_unidentified_conversion_survives_without_assuming_identity(self):
        self.file("WiiU/Unmarked.wud",wud())
        es,raw=self.scan(wiiu=True)
        result=r.execute(self.root,self.out,es,{},say=lambda _:None)
        self.assertEqual(result[0][2],"converti")
        atelier.export_after(r,self.out,raw,result)
        src,copy=self.scan()[1]
        self.assertEqual((src["format"],copy["format"]),("WUD","WUX"))
        self.assertFalse(copy["gid"])
        self.assertNotIn("source_game_key",copy)
        self.assertNotEqual(src["game_key"],copy["game_key"])

    def test_wua_receipt_without_conversion_flags_and_changed_updates(self):
        def title(folder,kind):
            gid="0005000"+kind+"1010ed00"
            self.file(folder+"/code/app.xml",f"<a><title_id>{gid}</title_id><title_version>0001</title_version></a>".encode())
            self.file(folder+"/meta/meta.xml",f"<a><title_id>{gid}</title_id></a>".encode())
            self.file(folder+"/code/cos.xml",b"<a/>")
            self.file(folder+"/code/title.rpx",b"fixture")
            self.file(folder+"/content/Game.bin",b"fixture")
        title("WiiU/Sample","0")
        entries,raw=self.scan(wiiu=True)
        entry,=(e for e in entries if e.method=="wua")
        src,=raw
        target=self.out/"convertis"/src["proposed"]
        target.parent.mkdir(parents=True)
        target.write_bytes(b"fixture")
        receipt=managed_receipt(self.out,target,self.root,entry)
        self.assertEqual(receipt["source_sha256"],r.source_digest(self.root,entry.path,"wua",entry.titles,lambda:False))
        self.assertEqual(receipt["output_sha256"],r.sha([target]))
        conseils.observation(self.out,src,"Validé à la main","OK",version="1")
        _,both=self.scan()
        self.assertEqual([x["format"] for x in both],["DOSSIER","WUA"])
        _,cards,html=atelier.build(r,both,self.out,say=lambda _:None,lang="en")
        self.assertEqual([x["status"] for x in cards],["Validé à la main","À tester"])
        self.assertIn("View original · FOLDER",html.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(html.with_suffix(".json").read_bytes())["games"][0]["format"],"FOLDER")
        title("WiiU/Additional","e")
        updated,=self.scan()[1]
        self.assertNotEqual(src["game_key"],updated["game_key"])
        self.assertEqual(conseils.advise(r,[updated],self.out)[0][0]["status"],"À tester")

    def test_audio_tracks_are_part_of_the_identity(self):
        self.file("PS1/Disc.cue",b'FILE "main.bin" BINARY\n TRACK 01 MODE2/2352\n INDEX 01 00:00:00\nFILE "cd.bin" BINARY\n TRACK 02 AUDIO\n INDEX 01 00:00:00\n')
        self.file("PS1/main.bin",bytes(2352))
        audio=self.file("PS1/cd.bin",bytes(2352))
        original,=self.scan()[1]
        audio.write_bytes(bytes(2352*2))
        modified,=self.scan()[1]
        self.assertNotEqual(original["game_key"],modified["game_key"])

    def test_platform_mismatch_disables_profiles(self):
        self.file("PS2/Example [SLES-12345].nsp",b"fixture")
        row,=self.scan()[1]
        self.assertEqual(row["kind"],"conflit")
        self.assertFalse(row["gid"])
        self.assertFalse(ids.game("switch2","Test.xci")["kind"])

    def test_snapshot_does_not_inherit_game_history_or_links(self):
        x=ids.game("gc","Game [GMAP01].iso")
        y=dict(ids.game("gc","Game [GMAP01].rvz"),source_game_key=x["game_key"])
        snapshots.save(r,self.out,"PC",[x])
        saved,=snapshots.save(r,self.out,"USB",[y])
        self.assertNotIn("source_game_key",saved)
        self.assertFalse(list(ids.comparisons(snapshots.load(r,self.out))))
        with self.assertRaises(ValueError):
            snapshots.save(r,self.out,"PC",[x,x])
        self.assertEqual(len(snapshots.load(r,self.out)),2)
        doc=self.out/"collection"/"USB.json"
        data=json.loads(doc.read_bytes())
        data["games"][0]["game_key"]=x["game_key"]
        doc.write_text(json.dumps(data),encoding="utf-8")
        with self.assertRaises(ValueError):
            snapshots.load(r,self.out)

    def test_overridden_id_clears_comparison_in_json_too(self):
        x=ids.game("wii","Game [RMCP01].iso")
        y=dict(ids.game("wii","Game [RMCP01].rvz"),source_game_key=x["game_key"])
        conseils.observation(self.out,x,"À tester","","RMCE01")
        _,cards,html=atelier.build(r,[x,y],self.out,say=lambda _:None)
        self.assertNotIn("source_game_key",cards[1])
        self.assertNotIn("source_game_key",html.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertNotIn('class="version"',html.read_text(encoding="utf-8"))

    def test_corrupt_receipt_cannot_assign_identity(self):
        target=self.file("ps2/Unidentified.chd",b"fixture")
        src=ids.game("ps2","ps2/Test [SLES-12345].iso")
        legacy_receipt(self.out,target,dict(src,game_key="broken"))
        record,=self.scan()[1]
        self.assertFalse(record["gid"])

    def test_imported_history_is_scoped_to_its_report(self):
        files=[self.out/name for name in ("first.json","second.json")]
        for path in files:
            path.write_text(json.dumps({"entries":[{"path":"ps2/Game [SLES-12345].chd","system":"ps2"}]}),encoding="utf-8")
        src,=atelier.from_report(r,files[0])
        conseils.observation(self.out,src,"Validé à la main","OK",version="1")
        cards,_=conseils.advise(r,[atelier.from_report(r,p)[0] for p in files],self.out)
        self.assertEqual([x["status"] for x in cards],["Validé à la main","À tester"])

    def test_incomplete_or_conflicting_feedback_cannot_grant_approval(self):
        item=dict(ids.game("ps2","Game [SLES-12345].iso"),identity="Métadonnées")
        note={"version":"1","notes":"OK","status":"Validé à la main"}
        for invalid in ({"version":None},{"notes":" "},{"override":"SLES-00001"},{"override":"invalid"}):
            g=dict(item)
            conseils.personalise(g,[(1,"manuel",dict(note,**invalid))])
            self.assertEqual(g["status"],"À revoir")


if __name__=="__main__":
    unittest.main()
