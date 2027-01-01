"""No game data or console required. Real tools are opt-in via environment."""
from pathlib import Path
import csv
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import dolphin_archive as arc
import dolphin_batch as batch
import retroid_audit as audit
from test_dolphin_verify import synthetic_disc

LISTING = """--
Path = Test.7z
Type = 7z
Physical Size = 50

----------
Path = Demo.iso
Size = 4096
CRC = 12345678
Encrypted = -
Attributes = A -rw-r--r--
"""


def old(file):
    os.utime(file, (1000000000, 1000000000))
    return file


def clean(*args):
    return dict(status="ok", detail="checked", nkit=False, severity="", sha1="a"*40, crc32="a"*8)


class BatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.root, self.out = base/"Jeux & tests", base/"Reports"
        self.root.mkdir()
        self.img = self.root / "Demo.iso"
        self.data = synthetic_disc(self.img)
        old(self.img)
        self.archive = self.root / "=Demo.7z"
        self.archive.write_bytes(b"fixture")
        old(self.archive)
        self.tool = Path(sys.executable)

    def verify(self, paths, **options):
        return batch.run(self.root, self.out, paths, self.tool, self.tool, **options)

    def test_listing_warnings_and_ambiguous_names(self):
        self.assertEqual(arc.parse_listing(LISTING, 50), ("Demo.iso",4096,"12345678",False))
        self.assertTrue(arc.parse_listing(LISTING+"\nWarnings: 1\n", 70)[3])
        self.assertTrue(arc.parse_listing(LISTING.replace("Physical Size", "WARNINGS:\nPhysical Size"),50)[3])
        for name in ("../d.iso",r"..\d.iso",r"C:\d.iso","/d.iso","d:stream.iso","z\nPath = f.iso"):
            with self.subTest(name=name), self.assertRaises(arc.Hold):
                arc.parse_listing(LISTING.replace("Demo.iso", name),50)
        for key, value in [("Encrypted = -","Encrypted = +"),("4096","99999999999"),
                           ("CRC = 12345678","CRC = "),("-rw-r--r--","lrwxrwxrwx")]:
            with self.assertRaises(arc.Hold):
                arc.parse_listing(LISTING.replace(key,value),50)
        for text in [LISTING.replace("Demo.iso","Demo.nsp"),LISTING+"\n"+LISTING.split("----------\n")[1]]:
            with self.assertRaises(arc.Skip):
                arc.parse_listing(text,50)

    def test_other_platform_is_a_hint_never_a_dolphin_check(self):
        def switch(*args):
            return arc.parse_listing(LISTING.replace("Demo.iso","Demo.nsp"),50)
        with patch.object(arc, "inspect", switch), patch.object(arc, "extract") as extract, \
                patch.object(audit, "iso_hint", return_value="psp"), \
                patch.object(batch.dolphin_verify, "verify") as verify:
            _, rows = self.verify([self.archive.name,self.img.name])
        self.assertEqual([r["status"] for r in rows],["skip","skip"])
        self.assertEqual(rows[0]["member"],"Demo.nsp")
        self.assertIn("Eden",rows[0]["note"])
        self.assertIn("PPSSPP",rows[1]["note"])
        verify.assert_not_called()
        extract.assert_not_called()

    def test_independent_roots_and_explicit_tools(self):
        with self.assertRaises(ValueError):
            batch.run(self.root,self.root/"out",[self.img.name],self.tool)
        with self.assertRaises(ValueError):
            batch.run(self.root,self.out,[self.img.name],self.root/"absent")
        self.assertFalse(self.out.exists())
        self.assertEqual(batch.find_tools("Dolphin.exe","7zFM.exe"),("DolphinTool.exe","7z.exe"))

    def test_deferred_and_unrelated_paths_never_start_tools(self):
        paths = ["EN COURS/inside.7z", "Torrent-Migration-Test/test.iso", "../bad.iso",
                 "partial.!qB/game.iso", "new.iso", "other.iso", "base.nsp"]
        (self.root/"new.iso").write_bytes(self.data)
        for name in ("other.iso", "base.nsp"):
            file = self.root/name
            file.write_bytes(b"not Nintendo")
            old(file)
        with patch.object(arc,"inspect") as inspect, patch.object(batch.dolphin_verify,"verify") as verify:
            _,rows=self.verify(paths)
        self.assertEqual([r["status"] for r in rows],["skip","skip","review","skip","skip","skip","skip"])
        inspect.assert_not_called()
        verify.assert_not_called()

    def test_source_modified_same_size_and_mtime(self):
        def modify(*args):
            self.img.write_bytes(b"x"+self.data[1:])
            old(self.img)
            return clean()
        with patch.object(batch.dolphin_verify,"verify",modify):
            page,rows=self.verify([self.img.name])
        self.assertEqual(rows[0]["status"],"review")
        self.assertIn("modifié",rows[0]["note"])
        self.assertEqual(list(page.parent.glob(".rp6-work-*")),[])

    def test_failed_member_then_next_and_csv_formula_guard(self):
        with patch.object(arc,"inspect",side_effect=arc.Hold("crc")), \
                patch.object(batch.dolphin_verify,"verify",clean):
            page,rows=self.verify([self.archive.name,self.img.name])
        self.assertEqual([r["status"] for r in rows],["review","ok"])
        self.assertNotIn(".rp6-work-",str(list(page.parent.iterdir())))
        with page.with_suffix(".csv").open(encoding="utf-8-sig",newline="") as stream:
            self.assertEqual(next(csv.DictReader(stream,delimiter=";"))["source"],"'=Demo.7z")
        self.assertEqual(rows[1]["source_sha256"],hashlib.sha256(self.data).hexdigest())
        self.assertFalse((self.out/"convertis").exists())

    def test_low_space_and_cancellation(self):
        with patch.object(arc,"inspect",return_value=("file.iso",100,"12345678",False)), \
                patch.object(batch.shutil,"disk_usage") as free, patch.object(arc,"extract") as extract:
            free.return_value.free=batch.RESERVE
            _,rows=self.verify([self.archive.name],keep=True)
        extract.assert_not_called()
        self.assertIn("insuffisant",rows[0]["note"])
        with patch.object(arc,"inspect",side_effect=InterruptedError):
            page,rows=self.verify([self.archive.name,self.img.name],keep=True)
        self.assertEqual(len(rows),1)
        self.assertTrue(json.loads(page.with_suffix(".json").read_bytes())["cancelled"])
        self.assertFalse(any(f.is_dir() for f in page.parent.iterdir()))

    def test_no_copy_by_default_and_no_false_clean_nkit(self):
        def extract(tool,src,dest,*args):
            dest.write_bytes(self.data)
            return hashlib.sha256(self.data).hexdigest()
        with patch.object(arc,"inspect",return_value=("test.nkit.iso",len(self.data),"ABCDEF00",True)), \
                patch.object(arc,"extract",extract),patch.object(batch.dolphin_verify,"verify",clean):
            page,rows=self.verify([self.archive.name])
        self.assertEqual(rows[0]["status"],"review")
        self.assertTrue(rows[0]["archive_warning"] and rows[0]["nkit"])
        self.assertFalse(any(f.is_dir() for f in page.parent.iterdir()))

    def test_split_wbfs_does_not_authorize_unchecked_parts(self):
        image = self.root/"Disc.wbfs"
        image.write_bytes(b"WBFS")
        old(image)
        image.with_suffix(".wbf1").touch()
        with patch.object(batch.dolphin_verify, "verify") as verify:
            _, rows = self.verify([image.name])
        verify.assert_not_called()
        self.assertEqual(rows[0]["status"], "review")
        self.assertIn("parties", rows[0]["note"])

    def test_retained_image_rechecked_and_no_clobber(self):
        target = self.out / "retained.iso"
        self.out.mkdir()
        target.write_bytes(b"previous")
        src = self.archive
        with self.assertRaises(FileExistsError):
            batch._retain(self.img, target, "wrong", src, src.stat(), lambda:False)
        self.assertEqual(target.read_bytes(), b"previous")
        target.unlink()
        with self.assertRaisesRegex(arc.Hold,"changed"):
            batch._retain(self.img, target, "wrong", src, src.stat(), lambda:False)
        self.assertFalse(target.exists())

    def test_equal_images_flagged_without_deletion(self):
        other = self.root / "other.iso"
        other.write_bytes(self.data)
        old(other)
        with patch.object(batch.dolphin_verify, "verify", clean):
            _, rows = self.verify([self.img.name, other.name])
        self.assertIn(self.img.name,rows[1]["note"])
        self.assertEqual(other.read_bytes(), self.img.read_bytes())

    def test_stream_limited_crc_and_timeout(self):
        start = subprocess.Popen
        def redirect(args,**kw):
            self.assertIn("-so",args)
            self.assertFalse(kw.get("shell"))
            return start([sys.executable,"-I","-c",program],**kw)
        dest=self.root/"file.iso"
        with patch.object(arc.subprocess,"Popen",redirect):
            program="import sys; sys.stdout.buffer.write(b'x'*400000)"
            with self.assertRaisesRegex(arc.Hold,"limit"):
                arc.extract(self.tool,self.archive,dest,4096,"ABCDABCD",lambda:False)
            self.assertLessEqual(dest.stat().st_size,4096)
            program="print('ok', end='')"
            with self.assertRaisesRegex(arc.Hold,"crc"):
                arc.extract(self.tool,self.archive,dest.with_suffix(".raw"),2,"00000000",lambda:False)
            program="import time; time.sleep(20)"
            with dest.open("wb") as target:
                with self.assertRaisesRegex(arc.Hold,"timeout"):
                    arc._stream(self.tool,self.archive,self.root,lambda:False,output=target,timeout=.1)
                with self.assertRaises(InterruptedError):
                    arc._stream(self.tool,self.archive,self.root,lambda:True,output=target)

    @unittest.skipUnless(os.environ.get("DOLPHIN_TEST") and os.environ.get("SEVENZIP_TEST"),
                         "Set DOLPHIN_TEST and SEVENZIP_TEST for end-to-end testing")
    def test_real_archives_and_dolphin(self):
        tool=Path(os.environ["DOLPHIN_TEST"]).resolve()
        seven=Path(os.environ["SEVENZIP_TEST"]).resolve()
        # Real archive, NKit marker, extra tail as observed in the field.
        img=self.root/"Petit & test [1].nkit.iso"
        nkit=synthetic_disc(img,nkit=True)
        sample=self.root/"NKit.7z"
        subprocess.run([seven,"a",sample,img.name],cwd=self.root,check=True,
                       stdout=subprocess.PIPE,timeout=60)
        with sample.open("ab") as stream:
            stream.write(b"extra bytes")
        mixed=self.root/"double.zip"
        with zipfile.ZipFile(mixed,"w") as archive:
            archive.write(self.img,self.img.name)
            archive.write(img,img.name)
        unsafe=self.root/"unsafe.zip"
        with zipfile.ZipFile(unsafe,"w") as archive:
            archive.writestr("../escaped.iso",self.data)
        broken=self.root/"bad.zip"
        with zipfile.ZipFile(broken,"w") as archive:
            archive.writestr("test.iso",self.data)
        broken.write_bytes(broken.read_bytes().replace(b"GHGE01",b"UHGE01"))
        high=self.root/"bad.iso"
        synthetic_disc(high,filesystem=False)
        items=[sample,mixed,unsafe,broken,high]
        if os.environ.get("DOLPHIN_FULL_TEST")=="1":
            synthetic_disc(self.img,full=True)
            plain=self.root/"full.zip"
            with zipfile.ZipFile(plain,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=1) as archive:
                archive.write(self.img,"disc.iso")
            items.append(plain)
        before=[audit.sha([old(p)]) for p in items]
        page,rows=batch.run(self.root,self.out,[p.name for p in items],tool,seven,keep=True)
        self.assertEqual(before,[audit.sha([p]) for p in items])
        self.assertTrue(rows[0]["nkit"] and rows[0]["archive_warning"],rows[0])
        self.assertEqual(rows[0]["status"],"review",rows[0])
        self.assertEqual((page.parent/rows[0]["kept"]).read_bytes(),nkit)
        self.assertEqual(rows[1]["status"],"skip")
        self.assertIn(rows[2]["status"],{"review","error"})
        self.assertEqual(rows[3]["status"],"review")
        self.assertFalse((self.out/"escaped.iso").exists())
        self.assertEqual(rows[4]["status"],"error",rows[4])
        self.assertFalse(any(r["kept"] for r in rows[1:5]))
        self.assertFalse(list(page.parent.glob(".rp6-work-*")))
        if len(rows)==6:
            self.assertEqual(rows[5]["status"],"ok",rows[5])
            self.assertEqual(audit.sha([page.parent/rows[5]["kept"]]),audit.sha([self.img]))
