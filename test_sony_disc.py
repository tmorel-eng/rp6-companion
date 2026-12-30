"""Petits volumes synthétiques sans fichier commercial ni exécutable."""
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

import sony_disc as disc


def sfo(*pairs):
    keys = data = table = b""
    for name,value in pairs:
        raw = value.encode("utf8")+b"\0"
        table += struct.pack("<HHIII", len(keys), 0x0204, len(raw), len(raw), len(data))
        keys += name.encode("ascii")+b"\0"
        data += raw
    start = 20 + len(table)
    return struct.pack("<4sIIII", b"\0PSF", 0x101, start, start+len(keys), len(pairs))+table+keys+data


def record(name, block, size, folder=False):
    data = bytearray((34 + len(name)) // 2 * 2)
    data[0] = len(data)
    struct.pack_into("<I4xI", data, 2, block, size)
    struct.pack_into(">I", data, 6, block)
    struct.pack_into(">I", data, 14, size)
    data[25] = 2 if folder else 0
    data[32] = len(name)
    data[33:33+len(name)] = name
    return bytes(data)


def volume(name, blob):
    content = bytearray(32 * 2048)
    def put(block, data):
        content[block*2048:block*2048+len(data)] = data
    pvd = bytearray(2048)
    pvd[:7] = b"\x01CD001\x01"
    struct.pack_into("<H", pvd, 128, 2048)
    pvd[156:190] = record(b"\0", 22, 4096, True)
    put(16, pvd)
    put(22, record(b"\0", 22, 4096, True) + record(b"\x01", 22, 4096, True))
    if name in (b"PS3_GAME", b"PSP_GAME"):
        put(23, record(name, 24, 2048, True))
        put(24, record(b"PARAM.SFO;1", 25, len(blob)))
    else:
        put(23, record(name, 25, len(blob)))
    put(25, blob)
    return bytes(content)


def raw(iso, mode):
    head = (b"\0" + b"\xff"*10 + b"\0"*4 + bytes([mode])).ljust(16 if mode == 1 else 24, b"\0")
    return b"".join((head + iso[i:i+2048]).ljust(2352, b"\0") for i in range(0,len(iso),2048))


def cso(iso, block=2048, shift=0, plain=False):
    header = struct.pack("<4sIQIBB2x",b"CISO",0,len(iso),block,1,shift)
    start = 24 + 4*(1+len(iso)//block)
    align = 1 << shift
    data, table = bytes(-start % align), b""
    for pos in range(0, len(iso), block):
        table += struct.pack("<I", ((start + len(data)) >> shift) | (0x80000000 if plain else 0))
        part = iso[pos:pos+block]
        if plain:
            data += part
        else:
            encoder = zlib.compressobj(5, zlib.DEFLATED, -15)
            data += encoder.compress(part) + encoder.flush()
        data += bytes(-(start+len(data)) % align)
    table += struct.pack("<I", (start+len(data)) >> shift)
    return header+table+data


class SonyMetadata(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.psp = sfo(("DISC_ID","UCES00842"),("TITLE","Exemple"))
        self.image = volume(b"PSP_GAME",self.psp)
        self.expected = ("psp","UCES00842","Exemple")

    def check(self, data, name="jeu.iso"):
        path = self.root/name
        path.write_bytes(data)
        result = disc.identify(path)
        self.assertEqual(path.read_bytes(),data)
        return result

    def test_sfo(self):
        ps3 = sfo(("TITLE","Sample"),("TITLE_ID","NPEB02461"),("TITLE_02","Démo\nfrançaise"))
        self.assertEqual(disc.read_sfo(bytearray(ps3)),disc.read_sfo(ps3))
        self.assertEqual(disc.read_sfo(ps3),("NPEB02461","Démo française"))
        self.assertEqual(self.check(ps3, "PARAM.SFO"),("ps3","NPEB02461","Démo française"))
        self.assertEqual(self.check(volume(b"PS3_GAME",ps3)),("ps3","NPEB02461","Démo française"))
        self.assertEqual(self.check(volume(b"PSP_GAME",ps3)),("","",""))

    def test_sfo_reject(self):
        for data in (b"",self.psp[:-8],sfo(("DISC_ID","bad")),sfo(("DISC_ID","UCES12345"),("TITLE_ID","NPEB02461")),
                     sfo(("DISC_ID","UCES12345"),("DISC_ID","UCES12345")),self.psp[:16]+b"\xff"*4+self.psp[20:]):
            self.assertEqual(disc.read_sfo(data),("",""))

    def test_boot_ps1_ps2(self):
        one = volume(b"SYSTEM.CNF;1", b"BOOT = cdrom:SCES_132.99;1\r\n")
        two = volume(b"SYSTEM.CNF", b"VER = 1.00\nBOOT2=cdrom0:\\US\\slus_123.45;1\n")
        for img, ref in [(one, ("ps1","SCES-13299","")), (two,("ps2","SLUS-12345",""))]:
            self.assertEqual(self.check(img),ref)
            for mode in (1,2):
                self.assertEqual(self.check(raw(img,mode),"test.bin"), ref)
                self.assertEqual(self.check(bytes(150*2352) + raw(img,mode),"pregap.bin"),ref)

    def test_ambiguous_and_unknown(self):
        self.assertEqual(self.check(volume(b"SYSTEM.CNF", b"BOOT2 = cdrom0:\\START.EXE;1")),("","",""))
        self.assertEqual(self.check(volume(b"SYSTEM.CNF", b"BOOT2=cdrom0:\\SLUS_123.45;1\nBOOT=cdrom:\\SCES_132.99;1")),("","",""))
        self.assertEqual(self.check(b"BOOT2=cdrom0:\\SLUS_123.45;1"),("","",""))
        self.assertEqual(disc.identify(self.root/"missing.iso"),("","",""))
        self.assertEqual(self.check(self.image[:25*2048]),("","",""))

    def test_psp_iso_cso(self):
        self.assertEqual(self.check(self.image), self.expected)
        for block, shift in [(2048,0),(4096,3),(65536,0)]:
            for plain in (False,True):
                self.assertEqual(self.check(cso(self.image,block,shift,plain),"test.cso"),self.expected)

    def test_malformed_cso(self):
        compressed = cso(self.image)
        for off, value in [(20,b"\x02"), (21,b"\xff"), (16,b"\0"*4), (8,b"\xff"*8), (24+4*16,b"\0"*4)]:
            altered = bytearray(compressed)
            altered[off:off+len(value)] = value
            self.assertEqual(self.check(altered,"test.cso"),("","",""))
        self.assertEqual(self.check(compressed[:-1],"test.cso"),("","",""))

    def test_pbp(self):
        header = struct.pack("<4sI8I",b"\0PBP",0x10000,40,*([40+len(self.psp)]*7))
        self.assertEqual(self.check(header+self.psp,"EBOOT.PBP"),self.expected)
        self.assertEqual(self.check(header+self.psp[:-2],"EBOOT.PBP"),("","",""))


if __name__ == "__main__":
    unittest.main()
