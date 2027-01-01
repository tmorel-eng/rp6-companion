"""Tiny public-format PSP fixtures with an original MIPS loop."""
import binascii
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

import ppsspp_check as check
from test_sony_disc import sfo, volume, record, cso


def elf():
    # MIPS32 user code, one branch to itself with an empty delay slot.
    payload = bytearray(512)
    addr = 0x08804000
    ident = b"\x7fELF\1\1\1"
    struct.pack_into("<16sHHIIIIIHHHHHH", payload, 0, ident, 2, 8, 1, addr, 52, 0, 0, 52, 32, 1, 40, 0, 0)
    struct.pack_into("<8I", payload, 52, 1, 256, addr, 320, 256, 256, 5, 256)
    struct.pack_into("<I",payload,256,0x1000ffff)
    struct.pack_into("<HH28s",payload,320,0,1,b"RP6TEST")
    return payload


def make_iso():
    params = sfo(("DISC_ID","UCES99001"),("TITLE","RP6 Test"),("CATEGORY","UG"))
    data = bytearray(volume(b"PSP_GAME",params))
    def put(block, blob):
        data[2048*block:2048*block+len(blob)]=blob
    struct.pack_into("<I",data,16*2048+80,32)
    struct.pack_into(">I",data,16*2048+84,32)
    struct.pack_into(">H",data,16*2048+130,2048)
    put(17, b"\xffCD001\1")
    put(24,record(b"PARAM.SFO",25,len(params))+record(b"SYSDIR",26,2048,True))
    put(26,record(b"EBOOT.BIN",27,len(elf())))
    put(27,elf())
    return bytes(data)


class PspChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.game = self.root / "Jeu été [USA].iso"
        self.game.write_bytes(make_iso())

    def test_synthetic_umd_and_all_cso_frames(self):
        for suffix, data in [("iso",make_iso()),("cso",cso(make_iso())),
                             ("cso",cso(make_iso(),block=8192,shift=4,plain=True))]:
            image = self.game.with_suffix("."+suffix)
            image.write_bytes(data)
            row = check.examine(image,lang="en")
            self.assertTrue(row["launchable"],row)
            self.assertIn("UCES99001",row["detail"])
            self.assertEqual(image.read_bytes(),data)
        data = bytearray(cso(make_iso()))
        # Damage the last (unused) block, leaving all startup data intact.
        data[struct.unpack_from("<I",data,24+4*31)[0]] = 0xff
        image.write_bytes(data)
        failed = check.examine(image)
        self.assertEqual(failed["status"],"error")
        self.assertFalse({"disc_id","logical_size","logical_crc32","logical_sha1"} & failed.keys())

    def test_logical_disc_metadata(self):
        iso = make_iso()[:-4] + b"tail"
        self.game.write_bytes(iso)
        row = check.examine(self.game)
        self.assertEqual((row["disc_id"],row["logical_size"]),("UCES99001",len(iso)))
        self.assertNotIn("logical_crc32",row)
        self.assertNotIn("logical_sha1",row)
        image = self.game.with_suffix(".cso")
        for block,plain in [(2048,False),(8192,False),(16384,True),(65536,False)]:
            with self.subTest(block=block,plain=plain):
                image.write_bytes(cso(iso,block=block,shift=4,plain=plain))
                row = check.examine(image)
                self.assertEqual((row["disc_id"],row["logical_size"]),("UCES99001",len(iso)))
                self.assertEqual(row["logical_sha1"],hashlib.sha1(iso,usedforsecurity=False).hexdigest())
                self.assertEqual(row["logical_crc32"],f"{binascii.crc32(iso):08x}")

    def test_failed_umd_and_other_formats(self):
        image = bytearray(make_iso())
        image[27*2048:27*2048+4] = b"NONE"
        for data in [bytes(image),make_iso()[:-2048],volume(b"SYSTEM.CNF",b"BOOT2=cdrom0:\\SCES_123.45;1"),b""]:
            self.game.write_bytes(data)
            self.assertFalse(check.examine(self.game)["launchable"])
        self.assertEqual(check.examine(self.game.with_suffix(".zso"))["status"],"review")
        self.assertEqual(check.examine(self.game.with_suffix(".exe"))["status"],"skip")

    def test_package_never_launched(self):
        game = self.game.with_suffix(".pbp")
        params = sfo(("DISC_ID","UCES99002"),("TITLE","Demo"))
        end = 40+len(params)
        header = struct.pack("<4s9I",b"\0PBP",0x10000,40,*([end]*6),end+len(elf()))
        game.write_bytes(header+params+elf())
        self.assertEqual(check.examine(game)["status"],"review")
        self.assertFalse(check.examine(game)["launchable"])
        with self.assertRaises(ValueError):
            check.command(self.root/"emu",game,self.root)
        game.write_bytes(header+params)
        self.assertEqual(check.examine(game)["status"],"error")

    def test_exact_boot_evidence(self):
        expected = self.game.resolve().as_posix()
        boot = f"03:13:163 root         N[Boot]: UI/EmuScreen.cpp:485 Booted {expected}..."
        self.assertEqual(check.evidence(boot,self.game),"started")
        self.assertEqual(check.evidence(boot.replace("/",chr(92)),self.game),"started")
        for unproved in [boot.replace("Booted","Loading"),boot[:-1],boot+"\n"+boot,
                         boot.replace(expected,"other.iso"),boot.replace("N[Boot]","E[Boot]")]:
            self.assertEqual(check.evidence(unproved,self.game),"")
        failure = "03:13:175 UI/EmuScreen.cpp:276 E[Boot]: Boot failed: Invalid game"
        self.assertEqual(check.evidence(boot+"\n"+failure,self.game),"failed")

    def test_private_stage(self):
        src = self.root/"app"
        (src/"assets").mkdir(parents=True)
        for file in ("PPSSPPWindows64.exe","installed.txt","assets/test.ini","assets/untrusted.exe"):
            (src/file).write_bytes(b"fixture")
        work = self.root/"trial"
        work.mkdir()
        tool = src/"PPSSPPWindows64.exe"
        if os.name!="nt":
            check._stage(tool,work)
        cwd,env,log = check.prepare(tool,work)
        self.assertEqual(cwd,work)
        self.assertTrue((work/"assets/test.ini").is_file())
        self.assertFalse((work/"assets/untrusted.exe").exists())
        self.assertFalse((work/"installed.txt").exists())
        args = check.command(tool,self.game,work)
        self.assertEqual(args[-1],str(self.game))
        self.assertIn("--log="+str(log),args)
        self.assertIn("--memstick="+str(work/"memstick"),args)
        self.assertIn("--no-save-config",args)

    def test_cancel_during_cso_validation(self):
        image = self.game.with_suffix(".cso")
        image.write_bytes(cso(make_iso()))
        with self.assertRaises(InterruptedError):
            check.examine(image,stop=iter([False]*10+[True]).__next__)

    @unittest.skipUnless(os.environ.get("MAXCSO_TEST"),"Optional maxcso test")
    def test_native_cso(self):
        game = self.root/"Demo.iso"
        game.write_bytes(make_iso())
        cso_path = self.root/"Demo.cso"
        subprocess.run([os.environ["MAXCSO_TEST"],"--quiet","--format=cso1","--block=2048",
                        game,"-o",cso_path],cwd=self.root,timeout=45,check=True)
        self.assertTrue(check.examine(cso_path)["launchable"])
