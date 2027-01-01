"""Contrôles reproductibles sur des données synthétiques, sans jeux."""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import bibliotheque as lib
import diagnostic_usb as u
import nintendo as nt
import retroid_audit as r

def container(files,magic=b"PFS0"):
    names,table,content=b"",b"",b""
    for name,value in files.items():
        table+=struct.pack("<QQI",len(content),len(value),len(names)).ljust(24 if magic==b"PFS0" else 64,b"\0")
        names+=name.encode()+b"\0"
        content+=value
    return struct.pack("<4sIII",magic,len(files),len(names),0)+table+names+content

def cart(files):
    header=bytearray(0xf000)
    header[256:260]=b"HEAD"
    struct.pack_into("<Q",header,0x130,len(header))
    return bytes(header)+container({"secure":container(files,b"HFS0")},b"HFS0")

def block():
    return b"\0"*0x4000+struct.pack("<8sQ",b"NCZSECTN",1)+b"\0"*64+struct.pack("<8sBBBBIQI",b"NCZBLOCK",2,1,0,20,1,4096,3)+b"abc"

def wud():
    buf=bytearray(nt.SECTOR*56)
    buf[:4]=b"WUP-"
    buf[65536:65540]=bytes.fromhex("cc549eb9")
    buf[-4:]=b"test"
    return bytes(buf)

class Cases(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name).resolve()/"ROMs"
        self.root.mkdir()
        self.out=self.root.parent/"Sorties"
    def tearDown(self):
        self.tmp.cleanup()
    def file(self,name,blob):
        p=self.root/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(blob)
        return p
    def wii(self,name="Base",typ="00050000"):
        tid=typ+"10123456"
        self.file(name+"/code/app.xml",f"<app><title_id>{tid}</title_id><title_version>0010</title_version></app>".encode())
        self.file(name+"/meta/meta.xml",f"<menu><title_id>{tid}</title_id></menu>".encode())
        self.file(name+"/code/cos.xml",b"<a/>")
        self.file(name+"/code/title.rpx",b"test"*20480)
        self.file(name+"/content/Test.bin",b"repetitions"*6000)
    def jobs(self):
        return [e for e in r.scan(self.root,wiiu=True,switch=True)[0] if e.method]
    def runjobs(self,**kwargs):
        return r.execute(self.root,self.out,self.jobs(),kwargs,say=lambda s:None)
    def test_group(self):
        self.wii()
        self.wii("Correctif","0005000e")
        self.wii("Bonus","0005000c")
        self.assertFalse(any(e.method for e in r.scan(self.root)[0]))
        job,=self.jobs()
        self.assertEqual(len(job.titles),3)
        self.assertEqual(job.titles["Base"],"0005000010123456_v16")
        self.assertEqual(job.effective(),sum(p.stat().st_size for p in self.root.rglob("*") if p.is_file()))
    def test_refuse_orphan_and_duplicate(self):
        self.wii("Bonus","0005000c")
        self.assertFalse(self.jobs())
        self.wii()
        self.wii("Second")
        self.assertFalse(self.jobs())
    def test_refuse_bad_component(self):
        self.wii()
        self.wii("Bonus","0005000c")
        self.file("Bonus/meta/meta.xml",b"invalid")
        self.assertFalse(self.jobs())
    def test_source_metadata_changed(self):
        self.wii()
        job,=self.jobs()
        self.wii(typ="0005000e")
        with self.assertRaises(ValueError): nt.manifest(self.root,job.titles,lambda:False)
    @unittest.skipUnless(os.getenv("ZARCHIVE_TEST"),"ZArchive externe non configuré")
    def test_zarchive(self):
        self.wii()
        self.wii("Correctif","0005000e")
        self.wii("Bonus","0005000c")
        row,=self.runjobs(zarchive=os.environ["ZARCHIVE_TEST"])
        self.assertEqual(row[2],"converti",row)
        self.assertIn("15 fichiers",row[4])
        for log in self.out.glob("conversion-*.log"):
            print(log.read_text(encoding="utf-8", errors="replace"))
        print(row[4], "WUA SHA-256", r.sha([self.out / "convertis" / row[1]]))
        target=self.out/"convertis"/row[1]
        again,=self.runjobs(zarchive=os.environ["ZARCHIVE_TEST"])
        self.assertEqual(again[2],"existe",again)
        self.assertEqual(r.transfer_digest(target),r.sha([target]))
        bonus=self.root/"Bonus"/"content"/"Test.bin"
        stamp=bonus.stat()
        original=bonus.read_bytes()
        bonus.write_bytes(original[:-1]+b"!")
        os.utime(bonus,ns=(stamp.st_atime_ns,stamp.st_mtime_ns))
        with self.assertRaises(ValueError): r.transfer_digest(target)
        bonus.write_bytes(original)
        target.write_bytes(b"invalid")
        bad,=self.runjobs(zarchive=os.environ["ZARCHIVE_TEST"])
        self.assertEqual(bad[2],"erreur",bad)
        self.assertEqual(target.read_bytes(),b"invalid")
        self.assertFalse(list(self.out.rglob(".rp6-work-*")))

    def test_wux(self):
        src=self.file("WiiU/Game.wud",wud())
        row,=self.runjobs()
        self.assertEqual(row[2],"converti",row)
        packed=self.out/"convertis"/row[1]
        self.assertEqual(nt.verify_wux(packed,len(wud()),lambda:False),hashlib.sha256(wud()).hexdigest())
        self.assertEqual(src.read_bytes(),wud())
        self.assertEqual(self.runjobs()[0][2],"existe")
        packed.write_bytes(packed.read_bytes()[:-5])
        with self.assertRaises(ValueError): nt.verify_wux(packed,len(wud()),lambda:False)
        self.assertEqual(self.runjobs()[0][2],"erreur")
    @unittest.skipUnless(os.getenv("WUX_READER"),"Lecteur de contrôle externe absent")
    def test_reference_wux(self):
        src=self.file("WiiU/Game.wud",wud())
        row,=self.runjobs()
        subprocess.run([os.environ["WUX_READER"],self.out/"convertis"/row[1],src],check=True)
    def test_wux_cancel(self):
        p=self.file("A.wud",wud())
        with self.assertRaises(InterruptedError): nt.make_wux(p,self.root.parent/"a.wux",lambda:True)
        self.assertEqual(p.read_bytes(),wud())
    def test_switch_skip(self):
        for name in ["Switch 2/Switch/A.nsp","Switch/B [UPDATE].nsp","Switch/E [0100000012345800].nsp","Switch 2/C.xci","Switch/DLC/Game.nsp","Switch/Test Switch 2.nsp"]:
            self.file(name,container({"a.nca":b"a"*65536}))
        self.assertFalse(self.jobs())
    def test_switch_truncated(self):
        p=self.file("A.nsz",container({"foo.ncz":block()[:-1]}))
        with self.assertRaises(ValueError): nt.inspect_switch(p)
        p.write_bytes(container({"foo.ncz":block().replace(b"NCZBLOCK",b"NCZ_XXXX")}))
        with self.assertRaises(ValueError): nt.inspect_switch(p)
    def test_switch_audit_only(self):
        for fmt, wrap in (("xci", cart), ("nsp", container)):
            data=wrap({"title.nca":b"\0"*99999})
            src=self.file("Switch/Base."+fmt,data)
            entries = r.scan(self.root,switch=True)[0]
            entry = next(e for e in entries if Path(e.path).suffix == "."+fmt)
            self.assertFalse(entry.method)
            self.assertIn("suspendue",entry.note)
            self.assertEqual(src.read_bytes(),data)
            # Old job descriptions must not reactivate the converter.
            entry.method = "nsz" if fmt == "nsp" else "xcz"
            entry.target = "Switch/Base." + entry.method
            entry.status = "auto"
            with patch.object(r, "run") as process:
                row, = r.execute(self.root,self.out,[entry],{"nsz":"stale"},say=lambda _:None)
                self.assertEqual(row[2],"erreur")
                self.assertIn("suspendue",row[4])
                process.assert_not_called()
            self.assertFalse((self.out/"convertis").exists())

    def test_shortcut(self):
        p=lib.shortcut(r,self.out,"Exemple","NPUB12344")
        self.assertEqual(p.read_bytes(),b"NPUB12344")
        self.assertEqual(p.suffix, ".ps3")
        with self.assertRaises(FileExistsError): lib.shortcut(r,self.out,"Exemple","NPUB12345")
        with self.assertRaises(ValueError): lib.shortcut(r,self.out,"../bad","NPUB12344")
    def test_profile(self):
        data=b"Core:\r\n  PPU Threads: 4\r\n  Max LLVM Compile Threads: 4\r\nVideo:\r\n  Resolution: 720\r\n"
        src=self.file("NPUB12344.yml",data)
        path=lib.profile(r,self.out,"Exemple","NPUB12344","aPS3e","Test",native=src,trial=True)
        self.assertEqual((path/"essai"/src.name).read_bytes(),data.replace(b"Compile Threads: 4",b"Compile Threads: 2"))
        self.assertEqual((path/"original"/src.name).read_bytes(),data)
        self.assertEqual(src.read_bytes(),data)
        with self.assertRaises(ValueError): lib.llvm_test(data*2)
        with self.assertRaises(ValueError): lib.profile(r,self.out,"Exemple","NPUB12345","aPS3e","Test",native=src,trial=True)
    def test_catalog(self):
        paths="/sdcard/ROMs/ps3/Exemple.ps3\0/sdcard/ROMs/Switch/z.xci\0/sdcard/ROMs/Switch/DLC/z.nsp\0/sdcard/ROMs/BIOS/x.zip\0"
        data=lib.listed(r,paths,"/sdcard/ROMs")
        self.assertEqual(len(data),2)
        self.assertEqual(list(data.values())[0][:4],("Exemple","PS3","PS3","raccourci"))
        self.assertEqual(lib.remote_folder("/storage/ABCD-0123/Jeux enfants/"),"/storage/ABCD-0123/Jeux enfants")
        for value in ("/sdcard/Android/data","/sdcard/x/../y","/sdcard/x;ls","/sdcard/","/sdcard/$(abc)"):
            with self.assertRaises(ValueError): lib.remote_folder(value)
    def test_usb_screen(self):
        raw=struct.pack("<IIII",128,100,1,0)+bytes(128*100*4)
        self.assertTrue(u.frame(raw)[0])
        self.assertFalse(u.frame(raw[:16]+b"\xff"*(128*100*4))[0])
        self.assertIsNone(u.frame(raw[:24]))
        self.assertTrue(u.foreground("topResumedActivity=ActivityRecord{abc u0 aenu.aps3e/.Main}","aenu.aps3e"))
        self.assertFalse(u.foreground("mCurrentFocus=Window{u0 aenu.aps3e.other/.Main}","aenu.aps3e"))
    def test_usb_metrics(self):
        sample=u.memory("MemAvailable: 524288 kB\nMemTotal: 1048576 kB"," TOTAL PSS:   2048")
        self.assertEqual(sample["MemAvailable_Mio"],512)
        self.assertEqual(sample["PSS_Mio"],2)
        raw="ApplicationExitInfo #0:\n timestamp=2026-03-26 10:11:12.123 pid=143 uid=123 process=aenu.aps3e reason=3 (LOW MEMORY)"
        self.assertEqual(next(iter(u.exits(raw,"aenu.aps3e")))[2],3)
        self.assertFalse(u.exits(raw,"app.other"))
        self.assertIn("mémoire",u.classify([],[3],False,False,0))
        self.assertIn("noire",u.classify([dict(actif=True,visible=True,noir=True)]*4,[],True,False,4))
    def test_usb_restricted(self):
        with self.assertRaises(ValueError): u.package("bad;cmd")
        with self.assertRaises(ValueError): u.Device("unused").cleanup(("../file.xci","0"))
        with self.assertRaises(ValueError): u.Device("unused").transfer(self.file("A.pkg",b"data"),lambda:False,print)
    def test_usb_flow(self):
        class MockDevice(u.Device):
            def call(self,*args,**opt):
                s=" ".join(args)
                if "pm path" in s: return "package:abc"
                if "dumpsys package" in s: return "versionName=1.5"
                if "activity activities" in s: return "mResumedActivity: ActivityRecord{u0 aenu.aps3e/.Main}"
                if "/proc/meminfo" in s: return "MemAvailable: 1048576 kB"
                if "dumpsys meminfo" in s: return "TOTAL PSS: 2048"
                return "400"
        clock=[0]
        def tick(value): clock[0]+=value
        with patch.object(u.time,"monotonic",side_effect=lambda:clock[0]),patch.object(u.time,"sleep",side_effect=tick):
            result=MockDevice("unused").observe("aenu.aps3e",self.out,20,"Essai",False,lambda:False,lambda s:None)
        self.assertIn("Aucun incident",result["bilan"])
        self.assertEqual(result["ram_disponible_min_mio"],1024)
        self.assertEqual(result,json.loads(next(self.out.glob("diagnostic*.json")).read_text("utf8")))
    def test_usb_roundtrip(self):
        p=self.file("A.wua",b"example")
        h=hashlib.sha256(p.read_bytes()).hexdigest()
        calls=[]
        def fake(*args,**kwargs):
            calls.append(args)
            if args[1]=="readlink": return u.FOLDER
            if args[1]=="sha256sum": return h+"  source"
            if args[1]=="df": return "fs 3000000 0 3000000 0% pt"
            return ""
        d=u.Device("unused")
        with patch.object(d,"call",side_effect=fake):
            item=d.transfer(p,lambda:False,lambda s:None)
            with self.assertRaises(ValueError): d.cleanup((item[0],"0"*64))
            d.cleanup(item)
        self.assertEqual([x for x in calls if x[1]=="rm"],[("shell","rm",u.FOLDER+"/"+item[0])])
if __name__=="__main__": unittest.main(verbosity=2)
