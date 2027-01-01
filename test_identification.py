"""Métadonnées minimales fabriquées. Aucun jeu ni fichier utilisateur requis."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import identification as ids
import retroid_audit as r
from test_sony_disc import cso, raw, sfo, volume
from test_v2 import cart, container


def header(serial=b"GMAP01", rev=3, wii=False):
    data = bytearray(128)
    data[:6] = serial
    data[7] = rev
    if wii:
        data[24:28] = bytes.fromhex("5d1c9ea3")
    else:
        data[28:32] = bytes.fromhex("c2339f3d")
    return bytes(data)


def ticket(gid):
    return gid + "0000000000000000.tik"


def legacy_receipt(out, path, game):
    """Reproduce pre-v2 identity metadata for a file outside convertis."""
    data = {k: game[k] for k in ("system", "gid", "revision", "title", "path", "game_key", "identity")}
    data["output_sha256"] = r.sha([path])
    trace = out/"correspondances"/(ids.receipt_id(path)+".json")
    trace.parent.mkdir(parents=True, exist_ok=True)
    trace.write_text(json.dumps(data), encoding="utf-8")
    return trace


def managed_receipt(out, path, root, entry):
    """Provide the converter's two checksums for synthetic inventory fixtures."""
    def stop(): return False
    source = r.source_digest(root, entry.path, entry.method, entry.titles, stop)
    ids.record_verified(out, path, root, entry, "fixture", source, r.sha([path]), stop)
    return ids.receipt(out, path)


class IdentificationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()/"ROMs"
        self.root.mkdir()
        self.out = self.root.parent/"Résultats"

    def file(self, name, data):
        p = self.root/name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return p

    def game(self, system, name, data):
        self.file(name, data)
        return ids.game(system, name, self.root, out=self.out)

    def test_formats_and_no_invented_xbox_serial(self):
        self.assertEqual(ids.normalize("ps2", "slus_123.45"), "SLUS-12345")
        self.assertEqual(ids.normalize("ps3", "ABCD-12345"), "ABCD12345")
        self.assertEqual(ids.normalize("wiiu", "0005000eabcdef00"), "0005000EABCDEF00")
        self.assertFalse(ids.normalize("switch", "00FFFFFFFFFFFFFF"))
        for system in ("xbox", "xbox360"):
            item = self.game(system, "Jeu [ABCD12345].iso", b"\0"*2048)
            self.assertEqual(item["system"], system)
            self.assertFalse(item["gid"])

    def test_names_only_never_access_disk(self):
        with patch.object(Path, "open", side_effect=AssertionError("Lecture de fichier non autorisée")):
            item = ids.game("ps2", "Chemin/Série [SLUS_123.45].iso")
            self.assertEqual(item["gid"], "SLUS-12345")
            self.assertEqual(item["identity"], "Nom du fichier")
            self.assertFalse(ids.game("gc", "Un jeu (EUROPE).iso")["gid"])
            self.assertFalse(ids.game("nds", "Série (TEST).nds")["gid"])
            self.assertEqual(ids.game("ps2", "[SLUS-12345] [SLES-12345].chd")["kind"], "conflit")

    def test_rvz_wia_and_wbfs(self):
        # WIABlob.h — 0x48 octets de premier en-tête puis quatre champs de 4 octets.
        for magic, ext in ((b"RVZ\1", ".rvz"), (b"WIA\1", ".wia")):
            content = magic.ljust(0x58, b"\0")+header()
            item = self.game("?", "Démo"+ext, content)
            self.assertEqual((item["gid"], item["revision"]), ("GMAP01", 3))
            self.assertFalse(self.game("gc", "Court"+ext, content[:0x62])["gid"])
        wbfs = bytearray(512)
        wbfs[:4] = b"WBFS"
        wbfs[8] = 9
        wbfs[12] = 1
        item = self.game("wii", "Jeu.wbfs", wbfs+header(b"RMEJ01", 0, True))
        self.assertEqual((item["gid"], item["revision"]), ("RMEJ01", 0))

    def test_conflicts(self):
        for system,name in (("gc","Autre [GMAP02].iso"), ("wii","Jeu.iso")):
            item = self.game(system,name, header())
            self.assertFalse(item["gid"])
            self.assertIsNone(item["revision"])
            self.assertEqual(item["kind"], "conflit")

    def test_conflict_after_system_detection(self):
        matching = self.game("?", "Bon [GMAP01].iso",header())
        self.assertEqual((matching["system"],matching["gid"]), ("gc","GMAP01"))
        conflict = self.game("?", "Autre [GMAP02].iso",header())
        self.assertEqual((conflict["system"], conflict["kind"]),("gc","conflit"))
        self.assertFalse(conflict["gid"])
        self.assertIsNone(conflict["revision"])
        source = self.game("ps2","Jeu [SLES-12345].iso",b"test")
        dest = self.file("Copie [SLES-12346].chd",b"test")
        legacy_receipt(self.out,dest,source)
        converted = ids.game("?",dest.name,self.root,out=self.out)
        self.assertEqual((converted["system"], converted["kind"]),("ps2","conflit"))
        self.assertFalse(converted["gid"])

    def test_switch_exact_id_and_supplements(self):
        base, update = "01001234ABCD0000", "01001234ABCD0800"
        for ext,wrap in (("nsp",container),("nsz",container),("xci",cart),("xcz",cart)):
            item = self.game("switch", "Base."+ext, wrap({ticket(base.lower()):b"placeholder"}))
            self.assertEqual(item["gid"], base)
            self.assertFalse(item["kind"])
            extra = self.game("switch", "Patch."+ext, wrap({ticket(update):b""}))
            self.assertEqual(extra["kind"], "complément")
        combined = self.game("switch", "Combiné.nsp", container({ticket(base):b"",ticket(update):b""}))
        self.assertFalse(combined["gid"])
        self.assertEqual(combined["kind"], "conflit")
        missing = self.game("switch", "Inconnu.nsp", container({"track.nca":b"dummy"}))
        self.assertFalse(missing["gid"])
        self.assertFalse(self.game("switch2", "Essai.xci", cart({ticket(base):b""}))["gid"])

    def test_game_same_id_original_and_converted(self):
        iso = volume(b"PSP_GAME",sfo(("DISC_ID","UCES00011"),("TITLE","Exemple")))
        for ext,data in (("iso",iso),("cso",cso(iso))):
            item = self.game("psp","Copie."+ext,data)
            self.assertEqual(item["gid"], "UCES00011")
            self.assertEqual(item["identity"], "Métadonnées")
            self.assertEqual(item["title"], "Exemple")

    def test_unsupported_or_truncated_data(self):
        for fmt, data in (("xci",b"HEAD"), ("nsz",b"PFS0"), ("rvz",b"RVZ\1"),
                          ("nds",b"\x00"*12+b"\xff"*4), ("ps3",b"\xff")):
            item = self.game("?", "Court."+fmt, data)
            self.assertFalse(item["gid"])
            self.assertIsNone(item["revision"])

    def test_nintendo_handhelds_and_wiiu(self):
        for fmt, offset in (("gba",0xac), ("nds",12)):
            item = self.game("?", "Démo."+fmt, b"\x00"*offset+b"ABCE")
            self.assertEqual((item["system"],item["gid"]), (fmt,"ABCE"))
        for group,kind in (("00",""),("0E","complément"),("0C","complément")):
            serial = "000500"+group+"AABBCCDD"
            item = ids.game("?", "Démo ["+serial+"].wua")
            self.assertEqual((item["system"], item["gid"], item["kind"]),("wiiu",serial,kind))

    def test_trace_and_invalidation(self):
        original = self.game("ps2", "Démo.iso", volume(b"SYSTEM.CNF",b"BOOT2=cdrom0:\\SLES_123.45;1"))
        dest = self.file("Démo.chd",b"conteneur de test")
        trace = legacy_receipt(self.out,dest,original)
        previous = trace.read_bytes()
        item = ids.game("ps2",dest.name,self.root,out=self.out)
        self.assertEqual(item["gid"],"SLES-12345")
        self.assertEqual(item["source_game_key"],original["game_key"])
        self.assertEqual(item["identity"], "Correspondance de conversion")
        self.assertFalse(ids.game("ps1",dest.name,self.root,out=self.out)["gid"])
        self.assertEqual(trace.read_bytes(), previous)
        dest.write_bytes(b"remplacement")
        self.assertFalse(ids.receipt(self.out,dest))
        replacement = ids.game("ps2",dest.name,self.root,out=self.out)
        self.assertFalse(replacement["gid"])
        self.assertNotEqual(item["game_key"], replacement["game_key"])

    def test_previous_copy_checks_content_even_with_unchanged_size_and_time(self):
        import os
        source = self.game("ps2", "Demo [SLES-12345].iso", b"original")
        src = self.root/source["path"]
        dest = self.out/"convertis"/"Demo [SLES-12345].chd"
        dest.parent.mkdir(parents=True)
        dest.write_bytes(b"fixture")
        entry = r.Entry(src.name, "ps2", src.stat().st_size, "auto", "ps2dvd", target=dest.name)
        record = managed_receipt(self.out,dest,self.root,entry)
        key = ids.receipt_id(dest)
        trace = ids._record(self.out,dest)
        self.assertEqual(record["source_sha256"], r.sha([src]))
        self.assertEqual(record["output_sha256"], r.sha([dest]))
        with patch.object(ids.nt,"filehash",wraps=ids.nt.filehash) as digest:
            self.assertEqual(ids.previous_copy(source,self.out)["source_game_key"],source["game_key"])
            self.assertCountEqual([c.args[0] for c in digest.call_args_list], [src,dest])
        with self.assertRaises(InterruptedError):
            ids.previous_copy(source,self.out,stop=lambda:True)
        for path in (src,dest):
            with self.subTest(path=path):
                stamp, original = path.stat(), path.read_bytes()
                path.write_bytes(original.swapcase())
                os.utime(path,ns=(stamp.st_atime_ns,stamp.st_mtime_ns))
                self.assertEqual(key,ids.receipt_id(dest))
                self.assertIsNone(ids.previous_copy(source,self.out))
                self.assertNotIn("source_game_key",ids.game("ps2",dest.name,dest.parent,out=self.out))
                self.assertEqual(path.read_bytes(),original.swapcase())
                path.write_bytes(original)
                os.utime(path,ns=(stamp.st_atime_ns,stamp.st_mtime_ns))
                self.assertIsNotNone(ids.previous_copy(source,self.out))
        for field in ("source_sha256", "output_sha256"):
            incomplete = dict(record)
            incomplete.pop(field)
            trace.write_text(json.dumps(incomplete),encoding="utf-8")
            self.assertIsNone(ids.previous_copy(source,self.out))

    def test_trace_invalid_json_or_serial(self):
        dest = self.file("Démo.chd", b"test")
        trace = self.out/"correspondances"/(ids.receipt_id(dest)+".json")
        trace.parent.mkdir(parents=True)
        for body in ("{", "[]", '{"gid":"invalid","system":"ps1"}', " "*9000):
            trace.write_text(body,encoding="utf-8")
            self.assertEqual(ids.receipt(self.out,dest), {})

    def test_trace_not_authoritative_over_metadata(self):
        source = self.game("gc", "A.iso",header())
        dest = self.file("B.rvz", b"RVZ\1".ljust(0x58,b"\0")+header(b"GMAP02",4))
        legacy_receipt(self.out,dest,source)
        self.assertEqual(ids.game("gc",dest.name,self.root,out=self.out)["gid"], "GMAP02")
        self.assertNotIn("source_game_key",ids.game("gc",dest.name,self.root,out=self.out))

    def test_comparison_respects_revision_and_metadata(self):
        src=self.game("gc","jeu.iso",header(rev=0))
        for revision in (0,1):
            dest=self.file(f"jeu-{revision}.rvz", b"RVZ\1".ljust(0x58,b"\0")+header(rev=revision))
            legacy_receipt(self.out,dest,src)
            copy=ids.game("gc",dest.name,self.root,out=self.out)
            self.assertEqual(copy["identity"],"Métadonnées")
            self.assertEqual(copy.get("source_game_key"),None if revision else src["game_key"])

    def test_comparison_rejects_malformed_receipt(self):
        src=self.game("gc","jeu.iso",header(rev=1))
        dest=self.file("jeu.rvz", b"RVZ\1".ljust(0x58,b"\0")+header(rev=1))
        p=legacy_receipt(self.out,dest,src)
        metadata=json.loads(p.read_bytes())
        for patch in ({"game_key":"invalide"},{"game_key":[]},{"revision":True},{"system":"wii"}):
            p.write_text(json.dumps({**metadata,**patch}),encoding="utf-8")
            self.assertNotIn("source_game_key",ids.game("gc",dest.name,self.root,out=self.out))

    def test_first_track_and_filter(self):
        iso = volume(b"SYSTEM.CNF;1",b"BOOT = cdrom:\\SLUS_123.45;1")
        self.file("PS1/Disc.bin",raw(iso,2))
        self.file("PS1/Disc.cue",b'FILE "Disc.bin" BINARY\n TRACK 01 MODE2/2352\n INDEX 01 00:00:00\n')
        self.file("PS1/BIOS/Extra.chd", b"dummy")
        self.file("PS3/Extra.rap", b"dummy")
        self.file("PS3/Extra.rif", b"dummy")
        entries, _ = r.scan(self.root)
        items = ids.entries(r, entries, self.root, self.out, lambda:False)
        self.assertEqual([x["gid"] for x in items],["SLUS-12345"])
        with self.assertRaises(InterruptedError):
            ids.entries(r, entries, self.root, self.out, lambda:True)

    def test_console_folders_and_sfo(self):
        self.file("PS3/Example/PS3_GAME/PARAM.SFO", sfo(("TITLE_ID","ABCD12345"),("TITLE","Démo")))
        self.file("PS3/Example/PS3_GAME/USRDIR/data.bin", b"data")
        self.file("PS3/Other.ps3", b"BCES01234")
        self.file("PS3/home/00000001/savedata/ABCD12346/PARAM.SFO",
                  sfo(("TITLE_ID","ABCD12346"),("TITLE","Sauvegarde")))
        entries, _ = r.scan(self.root)
        items = ids.entries(r,entries,self.root,self.out,lambda:False)
        self.assertEqual({x["gid"] for x in items},{"ABCD12345","BCES01234"})
        self.assertIn("Démo", [x["title"] for x in items])

    def test_outside_root_not_scanned(self):
        outside = self.root.parent/"outside.ps3"
        outside.write_bytes(b"ABCD12345")
        self.assertFalse(ids.game("ps3","../outside.ps3",self.root)["gid"])

    def test_no_stat_after_path_rejected(self):
        with patch.object(ids.nt, "checked", side_effect=ValueError("Chemin refusé")), \
                patch.object(Path, "stat", side_effect=AssertionError("Accès après refus")):
            item = ids.game("ps3", "Refus.ps3", self.root)
        self.assertFalse(item["gid"])
        self.assertTrue(item["notes"])


if __name__ == "__main__":
    unittest.main()
