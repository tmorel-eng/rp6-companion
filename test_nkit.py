"""NKit handling uses small synthetic disc headers, never game data."""
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import identification as ids
import retroid_audit as r
import sync_sd
from translate_conversion import translate


def image(system="gc", nkit=True):
    data = bytearray(4096)
    if system == "gc":
        data[:6] = b"GTEST1"
        data[28:32] = bytes.fromhex("c2339f3d")
    else:
        data[:6] = b"RTEST1"
        data[24:28] = bytes.fromhex("5d1c9ea3")
    if nkit:
        data[0x200:0x208] = b"NKIT v01"
    return data


class NKitTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.root, self.out = base / "games", base / "reports"
        self.root.mkdir()

    def file(self, name, data):
        path = self.root / name
        path.write_bytes(data)
        return path

    def test_names_and_raw_marker_preserve_console_identity(self):
        for system in ("gc", "wii"):
            for name, marker in (("Example.NkiT.IsO", False), ("Renamed.iso", True),
                                 ("Other.gcm", True)):
                if system == "wii" and name.endswith(".gcm"):
                    continue
                with self.subTest(system=system, name=name):
                    path = self.file(name, image(system, marker))
                    self.assertTrue(r.is_nkit(path))
                    entries, warnings = r.scan(self.root)
                    self.assertFalse(warnings)
                    e, = entries
                    self.assertEqual((e.system, e.status, e.method, e.target),
                                     (system, "manuel", "", ""))
                    self.assertIn("NKit", e.note)
                    self.assertIn("Keep", translate(e.note))
                    self.assertEqual(r.summarize(entries)["auto_jobs"], 0)
                    self.assertEqual(r.execute(self.root, self.out, entries, {}, say=lambda _: None), [])
                    self.assertEqual(path.read_bytes(), image(system, marker))
                    path.unlink()

    def test_named_containers_not_labelled_as_optimised(self):
        for suffix in ("", ".gcz", ".rvz", ".wbfs", ".wia", ".ciso"):
            self.file("Demo.NKIT" + suffix, b"example")
        entries, _ = r.scan(self.root)
        self.assertEqual(len(entries), 6)
        self.assertTrue(all(e.status == "manuel" and e.note == r.NKIT_NOTE for e in entries))

    def test_only_supported_archives_mention_the_unified_batch(self):
        for suffix in ("ZIP", "7z", "rar"):
            self.file("Demo." + suffix, b"example")
        entries, _ = r.scan(self.root)
        self.assertEqual(len(entries), 3)
        for e in entries:
            self.assertEqual((e.status, e.method), ("manuel", ""))
            supported = not e.path.endswith(".rar")
            self.assertEqual("Vérifier tous mes jeux" in e.note, supported)
            self.assertEqual("Verify all my games" in translate(e.note), supported)

    def test_non_markers_and_normal_disc(self):
        data = image(nkit=False)
        data[0x210:0x214] = b"NKIT"
        src = self.file("NKit info.iso", data)
        self.assertFalse(r.is_nkit(src))
        container = self.file("Example.rvz", image())
        self.assertFalse(r.is_nkit(container))  # Not a logical disc offset.
        entries = {e.path: e for e in r.scan(self.root)[0]}
        self.assertEqual(entries[src.name].method, "rvz")
        self.assertEqual(entries[container.name].status, "optimise")

    def test_changed_since_scan_refused_before_any_tool(self):
        path = self.file("Test.iso", image(nkit=False))
        job, = r.scan(self.root)[0]
        self.assertEqual(job.method, "rvz")
        path.write_bytes(image())  # Same length as the original.
        with patch.object(r, "check_converter") as check, patch.object(r, "run") as run:
            with self.assertRaisesRegex(ValueError, "NKit"):
                r.convert_one(job, self.root, self.out, {"dolphin": "unused"},
                              lambda: False, io.StringIO())
            check.assert_not_called()
            run.assert_not_called()
        self.assertFalse((self.out / "convertis").exists())

    def test_legacy_job_and_receipt_cannot_authorize_managed_copy(self):
        src = self.file("Test.nkit.iso", image())
        job = r.Entry(src.name, "gc", src.stat().st_size, "auto", "rvz", target="Test.nkit.rvz")
        dest = self.out / "convertis" / job.target
        dest.parent.mkdir(parents=True)
        dest.write_bytes(b"synthetic prior result")
        # Model the previous policy, which could accept the source unconditionally.
        with patch.object(r, "_check_disc_source", return_value=None):
            ids.record_verified(self.out, dest, self.root, job, "legacy",
                                r.sha([src]), r.sha([dest]), lambda: False)
            self.assertTrue(ids.receipt(self.out, dest))
        self.assertFalse(ids.receipt(self.out, dest))
        with self.assertRaises(ValueError):
            r.transfer_digest(dest)
        card = self.out.parent / "card"
        card.mkdir()
        with self.assertRaises(sync_sd.SyncError):
            sync_sd.plan(dest.parent, card)
        with self.assertRaisesRegex(ValueError, "NKit"):
            r.convert_one(job, self.root, self.out, {}, lambda: False, io.StringIO())
        self.assertFalse(ids._record(self.out, dest).exists())
        self.assertEqual(dest.read_bytes(), b"synthetic prior result")
        self.assertEqual(src.read_bytes(), image())
        self.assertIsNone(r.transfer_digest(src))  # Original remains the user's choice.

    def test_unreadable_never_scheduled(self):
        path = self.file("Test.iso", image(nkit=False))
        with patch.object(r, "is_nkit", side_effect=OSError("unreadable")):
            entries, warnings = r.scan(self.root)
        self.assertEqual(entries[0].status, "manuel")
        self.assertFalse(entries[0].method)
        self.assertIn(path.name, warnings[0])
