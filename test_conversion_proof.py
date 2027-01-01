"""Publication and transport regressions using an actual synthetic WUD/WUX pair."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import atelier
import collection_rp6
import diagnostic_usb as usb
import identification as ids
import nintendo as nt
import retroid_audit as r
import sync_sd as sd
from test_v2 import wud


def flip(path):
    stamp = path.stat()
    with path.open("r+b") as f:
        f.seek(-1, 2)
        value = f.read(1)[0]
        f.seek(-1, 2)
        f.write(bytes([value ^ 1]))
    os.utime(path, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    assert path.stat().st_size == stamp.st_size and path.stat().st_mtime_ns == stamp.st_mtime_ns


class RecordingDevice(usb.Device):
    def __init__(self):
        self.pushes = []

    def prepare(self):
        pass

    def call(self, *args, **kwargs):
        if args[:2] == ("shell", "df"):
            return "fs 9999999 0 9999999 1% /sdcard"
        if args[:2] == ("shell", "ls"):
            return ""
        if args[:2] != ("push", "-Z"):
            raise AssertionError(args)
        self.pushes.append(Path(args[2]).read_bytes())

    def hash(self, path):
        return hashlib.sha256(self.pushes[-1]).hexdigest()


class ConversionProof(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.root, self.out, self.card = base / "ROMs", base / "Results", base / "card"
        self.card.mkdir()
        self.source = self.root / "WiiU" / "Nested" / "Example.wud"
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(wud())
        self.jobs, _ = r.scan(self.root, wiiu=True)
        self.dest = self.out / "convertis" / self.jobs[0].target
        self.device = RecordingDevice()
        self.raw = self.inventory()

    def inventory(self):
        return ids.entries(r, self.jobs, self.root, self.out, lambda: False)

    def convert(self, status="converti"):
        result = r.execute(self.root, self.out, self.jobs, {}, say=lambda _: None)
        self.assertEqual(result[0][2], status, result)
        return result

    def push(self):
        return self.device.transfer(self.dest, lambda: False, lambda _: None)

    def assertBlocked(self):
        self.assertFalse(ids.receipt(self.out, self.dest))
        self.assertEqual(len(self.inventory()), 1)
        with self.assertRaises(sd.SyncError):
            sd.plan(self.dest.parent, self.card)
        with self.assertRaises(ValueError):
            self.push()
        self.assertFalse(self.device.pushes)
        self.assertFalse(list(self.card.iterdir()))
        self.assertFalse(list(self.out.rglob("*.part")))
        self.assertFalse(list(self.out.rglob(".rp6-work-*")))

    def test_receipt_precedes_next_job_and_survives_recheck(self):
        observed = []
        def message(line):
            if line.startswith("[2/"):
                observed.append(ids.receipt(self.out, self.dest))
        rows = r.execute(self.root, self.out, self.jobs * 2, {}, say=message)
        self.assertEqual([x[2] for x in rows], ["converti", "existe"])
        proof, = observed
        self.assertEqual((proof["method"], proof["tool"], proof["version"]), ("wux", "WUX", r.VERSION))
        self.assertEqual(proof["source_sha256"], r.sha([self.source]))
        digest = proof["output_sha256"]
        self.assertEqual(digest, r.sha([self.dest]))
        self.assertEqual(len(atelier.export_after(r, self.out, self.inventory(), rows)), 2)
        sd.apply(sd.plan(self.dest.parent, self.card))
        self.assertEqual(r.sha([self.card / self.dest.name]), digest)
        self.assertEqual(self.push()[1], digest)
        self.assertEqual(self.device.pushes, [self.dest.read_bytes()])

    def test_change_at_publish_cannot_be_blessed(self):
        publish = r.publish
        def damaged(*args):
            row = publish(*args)
            flip(self.dest)
            return row
        with patch.object(r, "publish", side_effect=damaged):
            rows = self.convert("erreur")
        self.assertEqual(atelier.export_after(r, self.out, self.raw, rows), self.raw)
        self.assertEqual(self.source.read_bytes(), wud())
        self.assertBlocked()

    def test_change_after_receipt_before_export_and_refused_recheck(self):
        rows = self.convert()
        linked = self.inventory()
        self.assertEqual(len(linked), 2)
        flip(self.dest)
        self.assertEqual(atelier.export_after(r, self.out, self.raw, rows), self.raw)
        self.assertBlocked()
        failed = self.convert("erreur")
        self.assertEqual(atelier.export_after(r, self.out, linked, failed), self.raw)
        flip(self.dest)  # Restoring bytes alone cannot undo a failed recheck.
        self.assertBlocked()
        self.convert("existe")
        self.assertTrue(ids.receipt(self.out, self.dest))

    def test_changes_between_plan_and_copy(self):
        self.convert()
        for path in (self.source, self.dest):
            with self.subTest(path=path):
                preview = sd.plan(self.dest.parent, self.card)
                flip(path)
                with self.assertRaises(sd.SyncError):
                    sd.apply(preview)
                self.assertBlocked()
                flip(path)

    def test_source_change_during_device_preparation(self):
        self.convert()
        with patch.object(self.device, "prepare", side_effect=lambda: flip(self.source)):
            with self.assertRaises(ValueError):
                self.push()
        self.assertBlocked()

    def test_legacy_record_needs_a_full_check(self):
        self.convert()
        record = ids._record(self.out, self.dest)
        data = json.loads(record.read_text())
        record.unlink()
        old = record.with_name(ids.receipt_id(self.dest) + ".json")
        old.write_text(json.dumps({k: data[k] for k in ("system", "gid", "game_key", "output_sha256")}))
        self.assertBlocked()
        with patch.object(nt, "verify_wux", wraps=nt.verify_wux) as verify:
            self.convert("existe")
            verify.assert_called_once()
        self.assertEqual(ids.receipt(self.out, self.dest)["schema"], 2)

    def test_interruption_invalidates_previous_proof(self):
        self.convert()
        with patch.object(nt, "verify_wux", side_effect=InterruptedError):
            self.convert("annule")
        self.assertBlocked()

    def test_atomic_record_failure_leaves_no_authority(self):
        with patch.object(ids.os, "replace", side_effect=OSError("disk full")):
            self.convert("erreur")
        self.assertBlocked()

    def test_change_during_round_trip_cannot_be_hidden_by_restoring_the_source(self):
        encode = nt.make_wux
        def temporary_change(*args):
            flip(self.source)
            try:
                return encode(*args)
            finally:
                flip(self.source)
        with patch.object(nt, "make_wux", side_effect=temporary_change):
            self.convert("erreur")
        self.assertEqual(self.source.read_bytes(), wud())
        self.assertFalse(self.dest.exists())
        self.assertFalse(list(self.out.rglob(".rp6-work-*")))

    def test_saved_snapshot_recheck_replaces_or_removes_the_card(self):
        self.convert()
        saved = collection_rp6.save(r, self.out, "PC", self.inventory())
        new = atelier.export_after(r, self.out, saved, self.convert("existe"))
        saved = collection_rp6.save(r, self.out, "PC", new)
        self.assertEqual(len(saved), 2)
        flip(self.dest)
        new = atelier.export_after(r, self.out, saved, self.convert("erreur"))
        self.assertEqual(new, saved[:1])
        self.assertBlocked()

    def test_failed_write_during_recheck_cannot_leave_previous_authority(self):
        self.convert()
        with patch.object(ids.os, "replace", side_effect=OSError("disk full")):
            self.convert("erreur")
        self.assertBlocked()
        self.convert("existe")
        self.assertTrue(ids.receipt(self.out, self.dest))
        self.assertFalse(list(self.out.rglob("*.revoked")))

    def test_cancellation_drops_stale_cards_without_starting_another_hash(self):
        rows = self.convert()
        linked = self.inventory()
        with patch.object(ids, "previous_copy", side_effect=AssertionError):
            self.assertEqual(atelier.export_after(r, self.out, linked, rows, stop=lambda: True), self.raw)

    def test_missing_source_and_malformed_records(self):
        self.convert()
        record = ids._record(self.out, self.dest)
        data = json.loads(record.read_text())
        for field in ("version", "tool", "source_sha256", "method", "verified", "target"):
            with self.subTest(field=field):
                record.write_text(json.dumps({k: v for k, v in data.items() if k != field}))
                self.assertBlocked()
        record.write_text(json.dumps(data))
        self.source.rename(self.source.with_suffix(".offline"))
        self.assertBlocked()
