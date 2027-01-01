"""Small offline fixtures and an optional test with the real ZArchive writer."""
import hashlib
import os
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory
import unittest

import cemu_check as c
import nintendo as wii


TID = "00050000abcdbb00"


def wua_fixture(title=TID, bad_tree=False):
    # One uncompressed ZArchive block. Declared file entries are intentionally
    # not runnable: the archive checks must never claim inner title validity.
    names, tree = bytearray(), bytearray()

    def node(name, start, n, file=False):
        pos = len(names)
        if name:
            names.extend(bytes([len(name)]) + name.encode())
        else:
            pos = 0x7fffffff
        tree.extend(struct.pack(">4I", pos | int(file) << 31, start, n, 0))

    node("", 1, 1)
    node(title+"_v0", 2, 3)
    node("code", 2 if bad_tree else 5, 3)
    node("content", 8, 1)
    node("meta", 9, 1)
    for i, name in enumerate(("app.xml", "cos.xml", "game.rpx", "a.txt", "meta.xml")):
        node(name, 100*i, 100, True)
    source, sections = bytearray(), []
    for section in (bytes(65536), struct.pack(">Q16H", 0, 65535, *([0]*15)), names, tree, b"", b""):
        sections.extend((len(source), len(section)))
        source.extend(section)
    source.extend(struct.pack(">12Q32sQII", *sections, bytes(32), len(source)+144,
                              0x61bf3a01, 0x169f52d6))
    source[-48:-16] = hashlib.sha256(source).digest()
    return source


class CemuTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.wua = self.root / "Game [USA].wua"

    def rpx(self, tid=TID):
        root = self.root / "pack" / (tid+"_v0")
        for piece in wii.WII_DIRS:
            (root/piece).mkdir(parents=True)
        (root/"code/app.xml").write_text(f"<app><title_id>{tid}</title_id><title_version>0000</title_version></app>")
        (root/"code/cos.xml").write_text("<app><argstr>demo.rpx</argstr></app>")
        (root/"meta/meta.xml").write_text(f"<menu><title_id>{tid}</title_id></menu>")
        (root/"content/a.bin").write_bytes(b"sample")
        image = root/"code/demo.rpx"
        data = bytearray(180)
        data[:9] = b"\x7fELF\x01\x02\x01\xca\xfe"
        struct.pack_into(">I", data, 32, 52)
        struct.pack_into(">HHH", data, 46, 40, 3, 0)
        struct.pack_into(">5I", data, 96, 1, 4, 0, 172, 4)
        struct.pack_into(">5I", data, 136, 0x80000004, 0, 0, 176, 4)
        image.write_bytes(data)
        return image

    def test_wua_index_checksum_and_rejection(self):
        data = wua_fixture()
        self.wua.write_bytes(data)
        result = c.examine(self.wua, lang="en")
        self.assertEqual(result["status"], "ok", result)
        self.assertIn("not tested", result["note"])
        self.assertEqual(self.wua.read_bytes(), data)
        data[8] ^= 1
        self.wua.write_bytes(data)
        self.assertIn("SHA-256", c.examine(self.wua)["detail"])
        for bad in (data, data[:-6], b"fake", wua_fixture(bad_tree=True)):
            self.wua.write_bytes(bad)
            self.assertEqual(c.examine(self.wua)["status"], "error")

    def test_update_only(self):
        update = "0005000eabcdbb00"
        self.wua.write_bytes(wua_fixture(update))
        for path in (self.wua, self.rpx(update)):
            result = c.examine(path)
            self.assertFalse(result["launchable"])
            self.assertEqual(result["status"], "skip")

    def test_cancel(self):
        self.wua.write_bytes(wua_fixture())
        it = iter([False, False, True])
        with self.assertRaises(InterruptedError):
            c.examine(self.wua, lambda: next(it))

    @unittest.skipUnless(os.getenv("ZARCHIVE_TEST"), "optional ZArchive tool")
    def test_real_writer(self):
        self.rpx()
        self.rpx("0005000eabcdbb00")
        self.rpx("0005000cabcdbb00")
        subprocess.run([os.environ["ZARCHIVE_TEST"], "pack", self.wua.name], cwd=self.root,
                       stdout=subprocess.DEVNULL, check=True, timeout=30)
        result = c.examine(self.wua)
        self.assertEqual(result["status"], "ok", result)

    def test_rpx_layout_and_ambiguity(self):
        p = self.rpx()
        self.assertTrue(c.examine(p)["launchable"])
        other = p.with_name("second.rpx")
        other.write_bytes(b"other")
        self.assertFalse(c.examine(p)["launchable"])
        other.unlink()
        (p.parent/"cos.xml").write_text("<bogus/>")
        self.assertFalse(c.examine(p)["launchable"])
        (p.parent/"cos.xml").write_text("<app/>")
        p.write_bytes(p.read_bytes()[:-1])
        self.assertEqual(c.examine(p)["status"], "error")
        alone = self.root / "alone.rpx"
        alone.write_bytes(p.read_bytes())
        self.assertEqual(c.examine(alone)["status"], "review")

    def test_link_or_partial_sibling(self):
        p = self.rpx()
        other = p.parent.parent/"content/missing.part"
        other.write_bytes(b"x")
        self.assertFalse(c.examine(p)["launchable"])
        other.unlink()
        try:
            other.with_suffix(".bin").symlink_to(p)
        except OSError:
            self.skipTest("symlinks unavailable")
        self.assertFalse(c.examine(p)["launchable"])

    def test_disc_bounds(self):
        p = self.root/"disc.wud"
        payload = bytearray(3*wii.SECTOR)
        payload[:4] = b"WUP-"
        payload[65536:65540] = bytes.fromhex("cc549eb9")
        p.write_bytes(payload)
        self.assertEqual(c.examine(p)["status"], "review")
        p = p.with_suffix(".wux")
        count = c._DISC // wii.SECTOR
        with p.open("wb") as stream:
            stream.write(wii.WUX_HEAD.pack(wii.WUX_ID, wii.SECTOR, c._DISC, 0))
            stream.write(struct.pack("<III", 0, 1, 2))
            stream.seek(wii.payload_offset(count))
            stream.write(payload)
        self.assertEqual(c.examine(p)["status"], "ok")
        with p.open("r+b") as stream:
            stream.seek(wii.WUX_HEAD.size + 4*(count-1))
            stream.write(struct.pack("<I", 3))
        self.assertEqual(c.examine(p)["status"], "error")
        p.write_bytes(b"WUX")
        self.assertFalse(c.examine(p)["launchable"])

    def test_exact_fresh_log(self):
        loaded = "[12:33:44.567] ------- Loaded title -------\n[12:33:44.568] TitleId: 00050000-abcdbb00\n"
        running = "------- Run title -------"
        for p, label in ((self.wua, f"{self.wua} [WUA] [{TID}_v0]"),
                         (self.wua.with_suffix(".wux"), f"{self.wua.with_suffix('.wux')} [WUD]")):
            prefix = "[12:33:44.123] Base: "+label+"\n"
            self.assertEqual(c.evidence(prefix+loaded, p), "loaded")
            self.assertEqual(c.evidence(prefix+loaded+running, p), "started")
            self.assertEqual(c.evidence(prefix+loaded+"Mounting failed", p), "failed")
            self.assertEqual(c.evidence(prefix+loaded, self.root/p.suffix), "")
            self.assertEqual(c.evidence(loaded+running, p), "")
            self.assertEqual(c.evidence(prefix+running, p), "")
            self.assertEqual(c.evidence(prefix+prefix+loaded, p), "")
        p = self.rpx()
        prefix = f"Base: {p.parent.parent} [Folder]\n"
        self.assertEqual(c.evidence(prefix+loaded+running, p), "started")
        self.assertEqual(c.evidence(prefix+loaded, self.root/"another/code/demo.rpx"), "")
        exe = self.root/"Cemu.exe"
        self.assertEqual(c.command(exe, p, self.root),
                         [str(exe), "--game", str(p), "--mlc", str(self.root/"mlc01")])


if __name__ == "__main__":
    unittest.main()
