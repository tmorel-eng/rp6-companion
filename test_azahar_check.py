"""Small original ARM loop and synthetic 3DS structures. No ROMs, emulator or keys."""
import hashlib
from pathlib import Path
import struct
import tempfile
import unittest

import azahar_check as az


TITLE = 0x00040000FFCCBB00


def make_cxi():
    """An unencrypted CXI containing a single ARM branch to itself."""
    data = bytearray(0x3C00)

    def put(offset, fields, *values):
        struct.pack_into("<" + fields, data, offset, *values)

    put(0x100, "4sIQ", b"NCCH", len(data) // 512, TITLE)
    put(0x118, "Q", TITLE)
    put(0x180, "I", 1024)
    data[0x18C:0x190] = bytes([1, 2, 0, 6])
    put(0x1A0, "III", 5, 25, 1)
    put(0x200, "8s", b"RP6")
    for n in range(3):
        put(0x210 + n * 16, "III", 0x100000 + n * 0x1000, 1, 4096)
    put(0x21C, "I", 16384)
    put(0x3C8, "Q", TITLE)
    put(0x400, "QIBBBBH", TITLE, 2, 0, 0, 4, 0x30, 0x80)
    put(0x570, "28I", 0xFC000232, 0xFF000100, 0xFE000200, *([0xFFFFFFFF] * 25))
    put(0xA00, "8sII", b".code", 0, 0x3000)
    put(0xC00, "I", 0xEAFFFFFE)
    data[0xBE0:0xC00] = hashlib.sha256(data[0xC00:]).digest()
    data[0x160:0x180] = hashlib.sha256(data[0x200:0x600]).digest()
    data[0x1C0:0x1E0] = hashlib.sha256(data[0xA00:0xC00]).digest()
    return data


def make_cart():
    image = bytearray(0x4000) + make_cxi()
    struct.pack_into("<4sIQ", image, 0x100, b"NCSD", len(image) // 512, TITLE)
    struct.pack_into("<II", image, 0x120, 32, len(image) // 512 - 32)
    return image


class AzaharChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cart = self.root / "Mon jeu.3ds"
        self.cart.write_bytes(make_cart())

    def test_base_images_and_command(self):
        for suffix, data in [(".CXI", make_cxi()), (".cci", make_cart()), (".3ds", make_cart())]:
            with self.subTest(suffix=suffix):
                path = self.cart.with_suffix(suffix)
                path.write_bytes(data)
                result = az.examine(path)
                self.assertEqual(result["status"], "ok", result)
                self.assertTrue(result["launchable"])
                self.assertIn(f"{TITLE:016X}", result["detail"])
                self.assertEqual(path.read_bytes(), data)
        self.assertIn(".3ds", az.examine(self.cart, lang="en")["note"])
        tool = self.root / "Azahar Qt.exe"
        self.assertEqual(az.command(tool, self.cart, self.root),
                         [str(tool.resolve()), "-w", str(self.cart.resolve())])

    def test_layout_and_executable_corruption(self):
        path = self.cart.with_suffix(".cxi")
        for index in (0x100, 0x104, 0x1A0, 0x230, 0xA00, 0xA0A, 0xA0E, 0xBFF, 0xC00, 0x3BFF):
            with self.subTest(index=index):
                data = make_cxi()
                data[index] ^= 0x40
                path.write_bytes(data)
                result = az.examine(path)
                self.assertEqual(result["status"], "error", result)
                self.assertFalse(result["launchable"])
        path.write_bytes(make_cxi()[:-1])
        self.assertEqual(az.examine(path)["status"], "error")

    def test_review_only(self):
        path = self.cart.with_suffix(".cxi")
        for pos, byte in [(0x18F, 2), (0x11C, 0x0E), (0x11C, 0x8C), (0x18D, 18), (0x18E, 255)]:
            data = make_cxi()
            data[pos] = byte
            path.write_bytes(data)
            result = az.examine(path, lang="en")
            self.assertEqual(result["status"], "review", result)
            self.assertFalse(result["launchable"])
        for ext in (".3dsx", ".zcci", ".bcia", ".zcxi"):
            path = self.cart.with_suffix(ext)
            path.write_bytes(b"placeholder")
            self.assertEqual(az.examine(path)["status"], "review")
            with self.assertRaises(ValueError):
                az.command(path, path, self.root)
        self.assertEqual(az.examine("other.xci")["status"], "skip")

    def test_cia_bounds_and_no_install(self):
        data = bytearray(0x2340)
        struct.pack_into("<IHHIIIIQ", data, 0, 0x2020, 0, 0, 64, 64, 64, 64, 512)
        data[0x20] = 128
        path = self.cart.with_suffix(".cia")
        path.write_bytes(data)
        result = az.examine(path, lang="en")
        self.assertEqual(result["status"], "review")
        self.assertIn("installation", result["note"])
        self.assertFalse(result["launchable"])
        with self.assertRaises(ValueError):
            az.command(path, path, self.root)
        path.write_bytes(data[:-1])
        self.assertEqual(az.examine(path)["status"], "error")

    def test_external_overrides_prevent_automatic_launch(self):
        for suffix in (".exheader", ".exefs", ".exefsdir", ".romfs"):
            override = Path(str(self.cart) + suffix)
            override.touch()
            result = az.examine(self.cart)
            self.assertFalse(result["launchable"])
            self.assertEqual(result["status"], "review")
            self.assertIn(suffix, result["detail"])
            override.unlink()

    def test_trimmed_capacity_and_partition_bounds(self):
        data = make_cart()
        struct.pack_into("<I", data, 0x104, 4096)
        self.cart.write_bytes(data)
        self.assertTrue(az.examine(self.cart)["launchable"])
        for offset, length in [(32, 1), (8192, 1), (0, 1), (1, 0)]:
            struct.pack_into("<II", data, 0x128, offset, length)
            self.cart.write_bytes(data)
            self.assertEqual(az.examine(self.cart)["status"], "error")

    def test_cancel_mid_read_and_changed_file(self):
        calls = iter((False, False, True))
        with self.assertRaises(InterruptedError):
            az.examine(self.cart, lambda: next(calls))
        calls = iter((False, True, False, False))

        def change():
            if next(calls):
                with self.cart.open("ab") as file:
                    file.write(b".")
            return False

        self.assertEqual(az.examine(self.cart, change)["status"], "review")

    def test_real_log_shape_needs_order_identity_and_post_load(self):
        image = self.cart.resolve().as_posix()
        ident = f"{TITLE:016X}"
        first = (f"[   0.249817] Loader <Debug> core/loader/loader.cpp:GetLoader:181: "
                 f"Loading file {image} as NCSD...\n")
        second = f"[   0.783871] Loader <Info> core/loader/ncch.cpp:Load:345: Program ID: {ident}\n"
        third = ("[   0.843413] Core.Cheats <Info> core/cheats/cheats.cpp:LoadCheatFile:92: "
                 f"Attempting to load cheats file: /private/user/cheats/{ident}.txt\n")
        full = first + first + second + third
        self.assertEqual(az.evidence(full, self.cart), "loaded")
        self.assertEqual(az.evidence(full.replace("/", "\\"), self.cart), "loaded")
        failure = "[  1.80] Core <Critical> core/core.cpp:Load:501: Failed to load ROM (Error 1)!"
        self.assertEqual(az.evidence(full + failure, self.cart), "failed")
        for logs in ("", first, first + second, second + third, third + first + second,
                     full.replace(ident, "0004000000000000"), full.replace(image, image + ".bak"),
                     full.replace("Loader <Debug>", "Loader <Info>"),
                     full.replace("LoadCheatFile", "Save"), full + full):
            self.assertEqual(az.evidence(logs, self.cart), "")


if __name__ == "__main__":
    unittest.main()
