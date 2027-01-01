"""Public PS3 container fields and fresh, synthetic RPCS3 log records."""
import os
from pathlib import Path
import struct
import tempfile
import unittest

import rpcs3_check as rpc
from test_sony_disc import sfo, record, volume

ID = "BLUS12345"
EXE = struct.pack(">4sIHHIQQ", b"SCE\0", 2, 0, 1, 0, 512, 512) + bytes(992)
SFO = sfo(("TITLE_ID", ID), ("TITLE", "Test"), ("CATEGORY", "DG"))
SFB = b".SFB" + bytes(60)


def package():
    header = struct.pack(">4sHHIIIIQQQ48s", b"\x7fPKG", 0x8000, 1, 192, 1, 32, 1,
                         512, 256, 224, b"EP0000-NPEB12345_00-1234567890123456")
    result = bytearray(header)+bytearray(512-len(header))
    struct.pack_into(">III", result, 192, 2, 4, 1)
    return result


def disc_iso(extra=False):
    data = bytearray(volume(b"PS3_GAME", SFO))

    def put(block, blob):
        data[block*2048:block*2048+len(blob)] = blob
    put(23, record(b"PS3_GAME", 24, 2048, True)+record(b"PS3_DISC.SFB", 26, len(SFB)))
    put(24, record(b"PARAM.SFO", 25, len(SFO))+record(b"USRDIR", 27, 2048, True)
        + (record(b"PKGDIR", 29, 2048, True) if extra else b""))
    put(26, SFB)
    put(27, record(b"EBOOT.BIN", 28, len(EXE)))
    put(28, EXE)
    return data


def log(path):
    prefix = "·! 0:00:00.025300 SYS: "
    return (prefix + "Booting application from command line: " + path.as_posix() + "\n"
            + prefix + "Path: " + path.as_posix() + "\n"
            + prefix + "Serial: " + ID + "\n"
            + "·W 0:00:00.030020 ppu_loader: PPU executable hash: PPU-" + "0"*40 + "\n"
            + "·! 0:00:00.042333 {PPU[0x1000000]} PPU: Entering ppu_initialize(const ppu_module&..)\n")


class RPCS3Checks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.path = self.root/"Disc & game/PS3_GAME/USRDIR/EBOOT.BIN"
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(EXE)
        self.sfo, self.sfb = self.path.parents[1]/"PARAM.SFO", self.path.parents[2]/"PS3_DISC.SFB"
        self.sfo.write_bytes(SFO)
        self.sfb.write_bytes(SFB)

    def test_disc_anchor_incomplete_and_metadata_mismatch(self):
        self.assertTrue(rpc.examine(self.path)["launchable"])
        self.sfo.write_bytes(sfo(("TITLE_ID",ID),("CATEGORY","HG")))
        self.assertFalse(rpc.examine(self.path)["launchable"])
        self.sfo.write_bytes(SFO)
        self.sfb.unlink()
        self.assertFalse(rpc.examine(self.path)["launchable"])
        self.sfb.write_bytes(SFB)
        self.path.write_bytes(b"invalid")
        self.assertFalse(rpc.examine(self.path)["launchable"])
        other = self.root/"Test.bin"
        other.write_bytes(EXE)
        self.assertEqual(rpc.examine(other)["status"], "skip")

    def test_no_disc_with_automatic_embedded_installation(self):
        for folder in (self.sfo.parent/"INSDIR", self.sfo.parent/"PKGDIR", self.sfb.parent/"PS3_EXTRA"):
            folder.mkdir()
            check = rpc.examine(self.path, lang="en")
            self.assertEqual(check["status"], "review")
            self.assertIn("extra package",check["note"])
            folder.rmdir()

    def test_iso_index_and_bounds(self):
        p = self.root/"Game.iso"
        p.write_bytes(disc_iso())
        self.assertEqual(rpc.examine(p)["status"], "ok")
        self.assertEqual(rpc.evidence(log(p),p), "loaded")
        p.write_bytes(disc_iso(True))
        self.assertFalse(rpc.examine(p)["launchable"])
        p.write_bytes(disc_iso()[:28*2048])
        self.assertEqual(rpc.examine(p)["status"], "error")
        p.write_bytes(volume(b"PSP_GAME",SFO))
        self.assertEqual(rpc.examine(p)["status"], "skip")

    def test_pkg_header_only_and_reject_invalid_bounds(self):
        p = self.root/"demo.pkg"
        data = package()
        p.write_bytes(data)
        result = rpc.examine(p,lang="en")
        self.assertFalse(result["launchable"])
        self.assertIn("NPEB12345",result["detail"])
        self.assertIn("Manual installation",result["note"])
        self.assertEqual(data,p.read_bytes())
        with self.assertRaises(ValueError):
            rpc.command(self.root/"rpcs3.exe",p,self.root)
        for offset in (24,40,196):
            data = package()
            data[offset] = 0xff
            p.write_bytes(data)
            self.assertEqual(rpc.examine(p)["status"],"error")
        data = package()
        data[7] = 2
        p.write_bytes(data)
        self.assertEqual(rpc.examine(p)["status"],"skip")
        with self.assertRaises(InterruptedError):
            rpc.examine(p,lambda:True)

    def test_portable_or_no_launch(self):
        tool = self.root/"rpcs3.exe"
        self.assertEqual(rpc.prepare(tool,self.root), "portable")
        self.assertFalse((self.root/"portable").exists())
        (self.root/"portable").mkdir()
        self.assertEqual(rpc.prepare(tool,self.root), "setup")
        marker = self.root/"portable/dev_flash/sys/external/liblv2.sprx"
        marker.parent.mkdir(parents=True)
        marker.write_bytes(b"synthetic")
        cwd, env, target = rpc.prepare(tool,self.root)
        self.assertEqual(cwd,self.root)
        self.assertNotIn("RPCS3_CONFIG_DIR",env)
        self.assertEqual(target.name,"RPCS3.log")
        self.assertTrue(target.is_relative_to(self.root))
        (self.root/"portable/vfs.yml").touch()
        self.assertEqual(rpc.prepare(tool,self.root), "setup")
        self.assertEqual(rpc.command(tool,self.path,self.root), [str(tool),"--no-gui",str(self.path)])

    def test_exact_load_and_fresh_failure(self):
        data = log(self.path)
        self.assertEqual(rpc.evidence(data,self.path), "loaded")
        for bad in (data+data, data.replace(ID,"BLUS67890"), data.replace("EBOOT.BIN","other"),
                    data.replace("Serial:", "Title:"), data.rsplit("\n",2)[0],
                    data.replace("PPU executable hash:", "different")):
            self.assertEqual(rpc.evidence(bad, self.path), "")
        failed = "·E 0:00:00.042999 SYS: Booting '" + self.path.as_posix() + "' with cli argument failed: reason: "
        self.assertEqual(rpc.evidence(data + failed + "Firmware is missing",self.path),"setup")
        self.assertEqual(rpc.evidence(data + failed + "Invalid file or folder",self.path),"failed")

    @unittest.skipIf(os.name=="nt","No symlink privileges assumed on Windows")
    def test_linked_metadata(self):
        other = self.root/"alt"
        self.sfo.rename(other)
        self.sfo.symlink_to(other)
        self.assertFalse(rpc.examine(self.path)["launchable"])
