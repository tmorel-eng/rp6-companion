"""Public Switch table fixtures with synthetic data. No keys or actual games."""
import hashlib
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

import eden_check as eden

BASE = "0100123400002000"
UPDATE = "0100123400002800"
DLC = "0100123400003001"
PAYLOAD = b"fixture!" * 8192
NCA = hashlib.sha256(PAYLOAD).hexdigest()[:32] + ".nca"
META = "a" * 32 + ".cnmt.nca"
CORE = "[   0.470451] Core <Info> core/core.cpp:327:Load: Loading Test ({}) ..."
DEBUG = "[   0.470326] Loader <Debug> core/loader/loader.cpp:336:GetLoader: Loading file {} as {}..."
FAILURE = "[   0.470451] Core <Critical> core/core.cpp:308:Load: Failed to load ROM (Error {})!"


def table(entries, magic=b"PFS0"):
    names, data, records = bytearray(), bytearray(), bytearray()
    for name, blob in entries:
        records += struct.pack("<QQII", len(data), len(blob), len(names), 0)
        if magic == b"HFS0":
            records += bytes(40)
        names += name.encode() + b"\0"
        data += blob
    return struct.pack("<4sIII", magic, len(entries), len(names), 0) + records + names + data


def card(data, partition="secure"):
    result = bytearray(0xF000)
    result[0x100:0x104] = b"HEAD"
    struct.pack_into("<Q", result, 0x130, len(result))
    return result + table([(partition, data)], b"HFS0")


def files(tid=BASE):
    items = [(META, bytes(0x1000)), (NCA, PAYLOAD)]
    if tid:
        items.append((tid + "0" * 16 + ".tik", bytes(0x2C0)))
    return items


class TestEden(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def image(self, data, name="Sample.nsp"):
        path = self.root / name
        path.write_bytes(data)
        return path

    def test_hash_streams_and_excludes_metadata(self):
        data = table(files())
        path = self.image(data, "Jeu original.NSP")
        with patch.object(eden, "_CHUNK", 1000):
            result = eden.examine(path, lang="en")
        self.assertEqual(result["status"], "ok")
        self.assertIn("excluding metadata", result["note"])
        self.assertTrue(result["launchable"])
        self.assertEqual(path.read_bytes(), data)
        self.assertEqual(list(self.root.iterdir()), [path])
        path.write_bytes(data.replace(PAYLOAD, b"!" + PAYLOAD[1:]))
        result = eden.examine(path)
        self.assertEqual(result["status"], "review")
        self.assertIn("diffère", result["note"])
        self.assertFalse(result["launchable"])

    def test_secure_partition(self):
        path = self.image(card(table(files(None), b"HFS0")), f"Cartridge [{BASE}].xci")
        self.assertTrue(eden.examine(path)["launchable"])
        path.write_bytes(card(table(files(None), b"HFS0"), "normal"))
        self.assertEqual(eden.examine(path)["status"], "error")

    def test_ambiguous_addons_and_mixed_packages_stay_offline(self):
        for entries, label in [
            (files(UPDATE), ""), (files(DLC), ""), (files(None), BASE),
            (files(BASE), f"Switch/{UPDATE}/Image.nsp"),
            (files(BASE), "Switch/DLC/p.nsp"), (files(BASE), "Switch 2/P.nsp"),
            (files(BASE), "extras/UPDATE_v2/P.nsp"), (files(BASE), "Patch/P.nsp"),
            (files(BASE), "DLC1/P.nsp"), (files(BASE), "Updatev2.nsp"),
            (files(BASE) + [("b" * 32 + ".cnmt.nca", bytes(16384))], ""),
            (files(BASE) + [("other.nca", PAYLOAD)], ""),
        ]:
            with self.subTest(label=label, name=entries[-1][0]):
                result = eden.examine(self.image(table(entries)), original_name=label)
                self.assertEqual(result["status"], "review")
                self.assertFalse(result["launchable"])
        result = eden.examine(self.image(card(table(files(None), b"HFS0")), "No ID.xci"))
        self.assertEqual(result["status"], "review")
        self.assertIn("SHA-256", result["detail"])

    def test_compressed_volumes_are_never_launched(self):
        items = [(META, bytes(0x4000)), ("f" * 32 + ".ncz", bytes(0x4000) + b"NCZSECTN" + bytes(512))]
        for blob, ext in [(table(items), ".nsz"), (card(table(items, b"HFS0")), ".xcz"),
                          (table(items), ".xcz"), (table(items), ".nsp")]:
            result = eden.examine(self.image(blob, "file" + ext))
            self.assertEqual(result["status"], "review")
            self.assertIn("compressé", result["note"])
            self.assertFalse(result["launchable"])
        self.assertEqual(eden.examine(self.image(b"", "x.nro"))["status"], "skip")

    def test_invalid_directories(self):
        data = table(files())
        overlap = bytearray(data)
        struct.pack_into("<Q", overlap, 16 + 24, 4)
        for blob in (data[:-1], data[:10], b"bad!" + data[4:], overlap, table(files() * 2),
                     struct.pack("<4sIII", b"PFS0", 0xFFFFFFFF, 1, 0),
                     table(files() + [("../evil", b"xx")])):
            self.assertEqual(eden.examine(self.image(blob))["status"], "error")

    def test_stop_and_changed_source(self):
        p = self.image(table(files()))
        with patch.object(eden, "_CHUNK", 512):
            calls = iter([False, False, False, True])
            with self.assertRaises(InterruptedError):
                eden.examine(p, stop=lambda: next(calls))
        with patch("eden_check.os.path.samestat", return_value=False):
            self.assertEqual(eden.examine(p)["status"], "review")

    def test_command_does_not_install(self):
        game = self.image(table(files()), "L’été de Mario.nsp")
        tool = self.root / "eden.exe"
        self.assertEqual(eden.command(tool, game, self.root),
                         [str(tool.resolve()), "-g", str(game.resolve())])
        for name in ("update.nsp", "sample.xcz", "game.nsz", "setup.exe"):
            with self.assertRaises(ValueError):
                eden.command(tool, Path(name), self.root)

    def test_log_correlation(self):
        game = self.image(table(files()))
        good = CORE.format(BASE)
        debug = DEBUG.format(game.name, "NSP")
        self.assertEqual(eden.evidence(good, game), "loaded")
        self.assertEqual(eden.evidence(debug + "\n" + good, game), "loaded")
        for text in ("Eden starting...", "Loading Test (" + BASE + ") ...", debug,
                     CORE.format(DLC), CORE.format("0100123400004000"), good + "\n" + good,
                     good.replace("core/core.cpp", "whatever.cpp"),
                     DEBUG.format("another.nsp", "NSP") + "\n" + good):
            self.assertEqual(eden.evidence(text, game), "")
        game = self.image(card(table(files(None), b"HFS0")), "disc.xci")
        self.assertEqual(eden.evidence(good, game), "")
        self.assertEqual(eden.evidence(DEBUG.format(game.name, "XCI") + "\n" + good, game), "loaded")

    def test_actual_eden_021_failure_shape_and_setup_errors(self):
        game = self.image(table(files()))
        for code in (13, 14, 18, 19, 21):
            self.assertEqual(eden.evidence(FAILURE.format(code), game), "setup")
        gui = ("[   0.123456] Frontend <Critical> yuzu/main_window.cpp:1979:LoadROM: "
               "Failed to load ROM! (0007-000D)")
        self.assertEqual(eden.evidence(gui, game), "setup")
        self.assertEqual(eden.evidence(FAILURE.format(52), game), "failed")
        self.assertEqual(eden.evidence(CORE.format(BASE) + "\n" + FAILURE.format(15), game), "failed")


if __name__ == "__main__":
    unittest.main()
