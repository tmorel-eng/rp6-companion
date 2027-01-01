"""Small synthetic PS2 layouts and PCSX2 2.8.2 log events, no firmware."""
from pathlib import Path
import struct
import tempfile
import unittest

import pcsx2_check as pc
from test_sony_disc import record, volume, raw, cso, sfo

def make_iso():
    boot = b"BOOT2 = cdrom0:\\SLUS_999.99;1\r\n"
    blob = bytearray(volume(b"SYSTEM.CNF;1", boot))
    pvd = 16*2048
    struct.pack_into("<I", blob, pvd+80, 32)
    struct.pack_into(">I", blob, pvd+84, 32)
    struct.pack_into(">H", blob, pvd+130, 2048)
    elf = bytearray(256)
    elf[:7] = b"\x7fELF\1\1\1"
    struct.pack_into("<HHIIIIIHHHHHH", elf, 16, 2, 8, 1, 0x100000, 52, 0, 0, 52, 32, 1, 40, 0, 0)
    struct.pack_into("<8I", elf, 52, 1, 128, 0x100000, 0x100000, 128, 128, 5, 16)
    rec = record(b"SLUS_999.99;1", 26, len(elf))
    off = 23*2048+blob[23*2048]
    blob[off:off+len(rec)] = rec
    blob[26*2048:26*2048+len(elf)] = elf
    return blob


class Pcsx2Checks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.iso = self.root/"Mélange et test.iso"
        self.iso.write_bytes(make_iso())

    def test_disc_types(self):
        for leaf, image in (("x.iso", make_iso()), ("x.bin", raw(make_iso(), 2)), ("x.cso", cso(make_iso()))):
            p = self.root/leaf
            p.write_bytes(image)
            self.assertTrue(pc.recognizes(p))
            result = pc.examine(p, lang="en")
            self.assertTrue(result["launchable"], result)
            self.assertIn("SLUS-99999", result["detail"])
            self.assertIn("BOOT2", result["note"])
            self.assertEqual(p.read_bytes(), image)

    def test_other_titles_and_bare_names(self):
        for data in (volume(b"SYSTEM.CNF;1",b"BOOT = cdrom:\\SLUS_999.99;1"),
                     volume(b"PSP_GAME",sfo(("DISC_ID","UCES00842"))),
                     volume(b"PS3_GAME",sfo(("TITLE_ID","NPEB02461"))),
                     b"PLAYSTATION BOOT2", b""):
            self.iso.write_bytes(data)
            self.assertFalse(pc.recognizes(self.iso))
            self.assertFalse(pc.examine(self.iso)["launchable"])
        self.assertEqual(pc.examine(self.iso.with_suffix(".cue"))["status"],"skip")

    def test_missing_or_damaged_executable(self):
        for offset in (16*2048+80, 26*2048, 26*2048+24, 26*2048+52+16):
            data = make_iso()
            data[offset:offset+4] = bytes(4)
            self.iso.write_bytes(data)
            self.assertFalse(pc.examine(self.iso)["launchable"])
        self.iso.write_bytes(make_iso()[:-2048])
        self.assertEqual(pc.examine(self.iso)["status"], "error")
        self.iso.write_bytes(volume(b"SYSTEM.CNF;1", b"BOOT2=cdrom0:\\SLUS_999.99;1"))
        self.assertFalse(pc.examine(self.iso)["launchable"])

    def test_cancel_and_sidecar(self):
        with self.assertRaises(InterruptedError):
            pc.examine(self.iso, stop=iter([False, True]).__next__)
        self.iso.with_suffix(".cue").touch()
        self.assertEqual(pc.examine(self.iso)["status"], "review")

    def test_unsupported_containers(self):
        p = self.iso.with_suffix(".chd")
        header = bytearray(256)
        struct.pack_into(">8sII", header, 0, b"MComprHD",124,5)
        struct.pack_into(">QQQII",header,32,65536,200,124,4096,2048)
        p.write_bytes(header)
        self.assertEqual(pc.examine(p)["status"], "review")
        header[110] = 4
        p.write_bytes(header)
        self.assertIn("parent",pc.examine(p)["detail"])
        p.write_bytes(header[:130])
        self.assertEqual(pc.examine(p)["status"], "error")
        p = p.with_suffix(".zso")
        p.write_bytes(struct.pack("<4sIQIBB2x",b"ZISO",24,65536,2048,1,0)+bytes(256))
        self.assertEqual(pc.examine(p)["status"], "review")
        with self.assertRaises(ValueError):
            pc.command(self.root/"pcsx2-qt.exe",p,self.root)

    def test_dedicated_portable_only(self):
        tool = self.root/"pcsx2-qt.exe"
        work = self.root/"probe"
        work.mkdir()
        self.assertEqual(pc.prepare(tool,work),"portable")
        marker=self.root/"portable.txt"
        marker.touch()
        ini=self.root/"inis/PCSX2.ini"
        ini.parent.mkdir()
        ini.write_text("[UI]\nSettingsVersion = 1\nSetupWizardIncomplete = true")
        self.assertEqual(pc.prepare(tool,work),"setup")
        ini.write_text("[UI]\nSettingsVersion = 1\n")
        before = ini.read_bytes()
        cwd,env,log = pc.prepare(tool,work)
        self.assertEqual(cwd,work)
        self.assertNotIn("APPIMAGE",env)
        self.assertEqual(pc.command(tool,self.iso,work),
                         [str(tool),"-batch","-nogui","-portable","-logfile",str(log),
                          "-fastboot","-nofullscreen","--",str(self.iso)])
        self.assertFalse(list(work.iterdir()))
        self.assertEqual(before,ini.read_bytes())
        marker.write_text("../shared")
        self.assertEqual(pc.prepare(tool,work),"portable")

    def test_log_correlation(self):
        start=f"[    0.2220] isoFile open ok: {self.iso}\n"
        run="[    1.2345] ELF cdrom0:\\SLUS_999.99;1 with entry point at 0x00100000 is executing.\n"
        self.assertEqual(pc.evidence(start+run,self.iso),"started")
        for text in (start,run,run+start,start.replace("test.iso","demo.iso")+run,
                     start+run.replace("SLUS","SCES"),start+run.replace("SLUS","OTHER\\SLUS"),
                     start+run.replace("00100000","00100001")):
            self.assertEqual(pc.evidence(text,self.iso),"",text)
        self.assertEqual(pc.evidence(start+"Failed to get ELF name: none",self.iso),"failed")
        log = ("[    0.2218] Loading BIOS...\n"
               "[    0.2343] ReportErrorAsync: Startup Error: PCSX2 requires a PlayStation 2 BIOS in order to run.")
        self.assertEqual(pc.evidence(log,self.iso),"setup")
