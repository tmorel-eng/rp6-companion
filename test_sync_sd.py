"""Card-reader workflow, all in synthetic folders on the same local volume."""
from contextlib import ExitStack, redirect_stdout, redirect_stderr
from dataclasses import replace
from io import BytesIO, StringIO, TextIOWrapper
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import sync_sd as sd


class SyncTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.pc, self.card, self.backup = (base / p for p in ("PC", "SD", "Backups"))
        for path in (self.pc, self.card, self.backup):
            path.mkdir()
        (self.pc / "Game").mkdir()
        (self.pc / "Game" / "disc.bin").write_bytes(b"game")
        (self.pc / "Game" / "disc.cue").write_bytes(b"sheet")
        (self.pc / "same").write_bytes(b"same")
        (self.card / "same").write_bytes(b"same")
        (self.pc / "conflict").write_bytes(b"new")
        (self.card / "conflict").write_bytes(b"old")
        (self.card / "extra").write_bytes(b"only on card")

    def replacing(self):
        return sd.plan(self.pc, self.card, replace=True, backup=self.backup)

    def test_skip_temporary_conversion_data(self):
        for name in (".retroid-old", ".rp6-work-running", "incomplete.!qB", "incoming.part"):
            (self.pc/name).mkdir()
            child = self.pc / name / "nested"
            child.mkdir()
            (child / "restore.iso").write_bytes(b"ignore")
            with self.assertRaises(sd.SyncError):
                sd.plan(child, self.card)
        for name in (".rp6-incomplete.part", "file.part", "file.CrDownload", "game.wux.!qB"):
            (self.pc / "Game" / name).write_bytes(b"ignore")
        result = sd.plan(self.pc,self.card)
        self.assertCountEqual([f.action for f in result.files],["copy","copy","same","conflict"])
        sd.apply(result)
        self.assertCountEqual([p.name for p in (self.card/"Game").iterdir()], ["disc.bin", "disc.cue"])

    def test_missing_proof_from_nested_source_blocks_preview(self):
        source = self.pc / "convertis" / "GameCube"
        source.mkdir(parents=True)
        (source / "game.rvz").write_bytes(b"unverified")
        for path in (self.pc, source.parent, source):
            with self.subTest(path=path), self.assertRaisesRegex(sd.SyncError, "conversion proof") as exc:
                sd.plan(path, self.card)
            self.assertIn("Preuve de conversion", sd.error_text(exc.exception, "fr"))
        self.assertFalse((self.card / "game.rvz").exists())

    def test_revoked_proof_after_backup_stops_before_copying(self):
        source = self.pc / "convertis" / "GameCube"
        source.mkdir(parents=True)
        path = source / "game.rvz"
        path.write_bytes(b"new")
        target = self.card / path.name
        target.write_bytes(b"old")
        expected = sd._digest(path, lambda: False).sha256
        with patch("retroid_audit.transfer_digest", return_value=expected) as proof:
            preview = sd.plan(source, self.card, replace=True, backup=self.backup)
            def revoke(message):
                if message.startswith("Backup verified"):
                    proof.side_effect = ValueError("revoked")
            with patch.object(sd, "_copy", wraps=sd._copy) as copy, self.assertRaises(sd.SyncError):
                sd.apply(preview, say=revoke)
            self.assertEqual([call.args[0] for call in copy.call_args_list], [target])
        self.assertEqual(target.read_bytes(), b"old")
        self.assertEqual(next(self.backup.rglob(path.name)).read_bytes(), b"old")

    def test_preview_copy_keeps_conflicts_and_card_only_data(self):
        preview = sd.plan(self.pc, self.card)
        self.assertCountEqual([f.action for f in preview.files], ["copy", "copy", "same", "conflict"])
        self.assertFalse((self.card / "Game").exists())
        self.assertEqual(preview.space[0].needed, 9)
        self.assertIn("Keep conflict", sd.describe(preview))
        self.assertIn("Conserver le conflit", sd.describe(preview, "fr"))
        before = (self.card / "same").stat().st_mtime_ns
        self.assertIsNone(sd.apply(preview))
        self.assertEqual((self.card / "same").stat().st_mtime_ns, before)
        self.assertEqual((self.card / "extra").read_bytes(), b"only on card")
        self.assertEqual((self.card / "conflict").read_bytes(), b"old")
        self.assertEqual((self.card / "Game" / "disc.cue").read_bytes(), b"sheet")
        self.assertEqual((self.card / "Game" / "disc.bin").read_bytes(), b"game")
        self.assertFalse(sd.plan(self.pc, self.card).ready)

    def test_repeated_replacement_preserves_every_original(self):
        first = sd.apply(self.replacing())
        self.assertEqual(first.parent, self.backup)
        self.assertEqual((self.card / "conflict").read_bytes(), b"new")
        (self.pc / "conflict").write_bytes(b"another")
        second = sd.apply(self.replacing())
        self.assertNotEqual(first, second)
        self.assertEqual((first / "conflict").read_bytes(), b"old")
        self.assertEqual((second / "conflict").read_bytes(), b"new")
        self.assertEqual((self.card / "conflict").read_bytes(), b"another")
        self.assertTrue(sd.self_test())

    def test_overlap_invalid_settings_and_traversal(self):
        for args in (dict(replace=True), dict(backup=self.backup), dict(replace=True, backup=self.pc),
                     dict(replace=True, backup=self.pc / "Game"), dict(replace=True, backup=self.card.parent)):
            with self.subTest(args=args), self.assertRaises(sd.SyncError):
                sd.plan(self.pc, self.card, **args)
        for path in (self.pc, self.pc / "Game", self.pc.parent, self.pc / ".." / "SD", ""):
            with self.subTest(path=path), self.assertRaises(sd.SyncError):
                sd.plan(self.pc, path)
        preview = self.replacing()
        forged = replace(preview.files[0], relative=Path("../Backups/escape"))
        with self.assertRaises(sd.SyncError):
            sd.apply(replace(preview, files=(forged,)))
        self.assertFalse(any(self.backup.iterdir()))

    def test_snapshots_catch_same_size_edits_and_new_targets(self):
        preview = self.replacing()
        for path in (self.pc / "conflict", self.card / "conflict", self.card / "same"):
            before = path.read_bytes()
            stamp = path.stat()
            path.write_bytes(b"!" * len(before))
            os.utime(path, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
            with self.assertRaises(sd.SyncError):
                sd.apply(preview)
            path.write_bytes(before)
        (self.card / "Game").mkdir()
        path = self.card / "Game" / "disc.cue"
        path.write_bytes(b"appeared")
        with self.assertRaises(sd.SyncError):
            sd.apply(preview)
        self.assertEqual(path.read_bytes(), b"appeared")
        self.assertFalse(any(self.backup.iterdir()))

    def test_capacity_includes_original_and_adjacent_temporary_copy(self):
        preview = self.replacing()
        self.assertEqual(len(preview.space), 1)
        self.assertEqual(preview.space[0].needed, 15)
        with patch.object(sd.shutil, "disk_usage") as usage:
            usage.return_value.free = 14
            self.assertFalse(self.replacing().ready)
            with self.assertRaisesRegex(sd.SyncError, "Insufficient space"):
                sd.apply(preview)
        self.assertFalse(any(self.backup.iterdir()))
        self.assertFalse((self.card / "Game").exists())

    def test_linked_source_card_and_parent_rejected(self):
        preview = self.replacing()
        try:
            (self.card / "Game").symlink_to(self.backup, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Creating symlinks requires privileges on this host")
        with self.assertRaises(sd.SyncError):
            sd.apply(preview)
        (self.card / "Game").unlink()
        alias = self.card.parent / "alias"
        alias.symlink_to(self.pc, target_is_directory=True)
        with self.assertRaises(sd.SyncError):
            sd.plan(alias / "Game", self.card)
        (self.pc / "dangling").symlink_to(self.pc / "absent")
        with self.assertRaises(sd.SyncError):
            self.replacing()
        self.assertFalse(any(self.backup.iterdir()))

    def test_reject_ambiguous_names_and_file_as_parent(self):
        (self.card / "Game").write_bytes(b"other")
        with self.assertRaises(sd.SyncError):
            self.replacing()
        self.assertEqual((self.card / "Game").read_bytes(), b"other")
        for name in ("con.txt", "a:b", "end.", "a\\b", "LPT2", "file\nname"):
            with self.subTest(name=name), self.assertRaises(sd.SyncError):
                sd._check_name(name)

    def test_failed_or_corrupted_backup_stops_before_writing_card(self):
        preview = self.replacing()
        real_digest = sd._digest

        def bad_backup(path, stop, output=None):
            if self.backup in path.parents:
                return sd.File(3, "bad hash")
            return real_digest(path, stop, output)

        with patch.object(sd, "_digest", bad_backup), self.assertRaisesRegex(sd.SyncError, "SHA-256"):
            sd.apply(preview)
        self.assertFalse((self.card / "Game").exists())
        self.assertEqual((self.card / "conflict").read_bytes(), b"old")

    def test_card_edit_after_backup_preserved_and_staging_cleaned(self):
        def changed(msg):
            if msg.startswith("Backup verified"):
                (self.card / "conflict").write_bytes(b"late")

        with self.assertRaises(sd.SyncError):
            sd.apply(self.replacing(), say=changed)
        self.assertEqual((self.card / "conflict").read_bytes(), b"late")
        self.assertFalse(list(self.card.glob("*.part")))
        saved, = self.backup.iterdir()
        self.assertEqual((saved / "conflict").read_bytes(), b"old")

    def test_late_collision_cannot_clobber_new_file(self):
        def collide(msg):
            if msg.startswith("Backup verified"):
                (self.card / "Game").mkdir()
                (self.card / "Game" / "disc.bin").write_bytes(b"late")

        with self.assertRaises(FileExistsError):
            sd.apply(self.replacing(), say=collide)
        self.assertEqual((self.card / "Game" / "disc.bin").read_bytes(), b"late")
        self.assertEqual((self.card / "conflict").read_bytes(), b"old")

    def test_cancel_during_copy_and_failed_publication(self):
        preview = sd.plan(self.pc, self.card)
        with self.assertRaises(InterruptedError):
            sd.apply(preview, stop=lambda: any((self.card / "Game").glob("*")))
        self.assertFalse(any((self.card / "Game").iterdir()))
        with patch.object(os, "replace", side_effect=OSError("read only")), self.assertRaises(OSError):
            sd.apply(self.replacing())
        self.assertEqual((self.card / "conflict").read_bytes(), b"old")
        self.assertFalse(list(self.card.glob("*.part")))

    def test_windows_new_copies_and_backups_staged_before_publication(self):
        published = []

        def publish(part, final):
            self.assertEqual(part.parent, final.parent)
            self.assertEqual(part.suffix, ".part")
            self.assertFalse(final.exists())
            published.append((final, part.read_bytes()))
            os.rename(part, final)

        with patch.object(sd, "_rename_new", publish):
            saved = sd.apply(self.replacing())
        self.assertEqual(published, [(saved / "conflict", b"old"),
                                     (self.card / "Game" / "disc.bin", b"game"),
                                     (self.card / "Game" / "disc.cue", b"sheet")])
        self.assertFalse(list(self.card.rglob("*.part")))

    def test_windows_cancel_and_collision_during_staging(self):
        preview = sd.plan(self.pc, self.card)

        def collide(part, final):
            final.write_bytes(b"other")
            raise FileExistsError(final)

        with patch.object(sd, "_rename_new", collide):
            with self.assertRaises(InterruptedError):
                sd.apply(preview, stop=lambda: any(self.card.rglob("*.part")))
            self.assertFalse(any((self.card / "Game").iterdir()))
            with self.assertRaises(FileExistsError):
                sd.apply(preview)
        self.assertEqual((self.card / "Game" / "disc.bin").read_bytes(), b"other")
        self.assertFalse(list(self.card.rglob("*.part")))

    def test_fat32_boundaries_without_large_files(self):
        real_digest = sd._digest
        large = self.pc / "Game" / "disc.bin"
        size = 2**32

        def synthetic_digest(path, stop):
            return sd.File(size, "large") if path == large else real_digest(path, stop)

        with patch.object(sd, "_digest", synthetic_digest), patch.object(sd, "_filesystem") as fs:
            fs.return_value = "FAT32"
            with self.assertRaisesRegex(sd.SyncError, "FAT32"):
                self.replacing()
            size -= 1
            self.assertFalse(self.replacing().check_format)
            size += 1
            fs.return_value = "EXFAT"
            self.assertFalse(self.replacing().check_format)
            fs.return_value = ""
            self.assertIn("FAT32", sd.describe(self.replacing(), "fr"))
            large = self.card / "conflict"
            fs.side_effect = lambda path: "FAT32" if path == self.backup else "NTFS"
            with self.assertRaisesRegex(sd.SyncError, "FAT32"):
                self.replacing()
            self.assertFalse(sd.plan(self.pc, self.card).check_format)
        self.assertFalse(any(self.backup.iterdir()))
        self.assertFalse((self.card / "Game").exists())

    def test_windows_volume_detection_and_unknown_drive(self):
        import ctypes
        from pathlib import PureWindowsPath

        def detect(root, _, size, serial, length, flags, name, capacity):
            self.assertEqual(root, "E:\\")
            self.assertGreaterEqual(capacity, 6)
            name.value = "fat32"
            return 1

        folder = PureWindowsPath("E:/ROMs")
        with patch.object(sd, "os") as system, patch.object(ctypes, "windll", create=True) as dll:
            system.name = "nt"
            query = dll.kernel32.GetVolumeInformationW
            query.side_effect = detect
            self.assertEqual(sd._filesystem(folder), "FAT32")
            query.side_effect = OSError("no volume")
            self.assertEqual(sd._filesystem(folder), "")

    def test_windows_reparse_point_rejected_even_for_directory(self):
        info = MagicMock(st_mode=sd.stat.S_IFDIR, st_file_attributes=sd.stat.FILE_ATTRIBUTE_REPARSE_POINT)
        with patch.object(Path, "lstat", return_value=info), self.assertRaises(sd.SyncError):
            sd._stat(self.card, True)

    def test_cli_legacy_windows_pipe_does_not_interrupt_copy(self):
        name = "été-遊.cso"
        (self.pc / name).write_bytes(b"game")
        with TextIOWrapper(BytesIO(), encoding="cp1252") as stream, redirect_stdout(stream):
            sd.cli(["--source", str(self.pc), "--card", str(self.card), "--apply"])
            stream.flush()
            text = stream.buffer.getvalue().decode("cp1252")
            self.assertIn("Sync complete", text)
            self.assertIn(" -> ", text)
        self.assertEqual((self.card / name).read_bytes(), b"game")

    def test_cli_writes_only_when_explicit_and_localizes(self):
        args = ["--source", str(self.pc), "--card", str(self.card)]
        with redirect_stdout(StringIO()) as output:
            sd.cli(args)
            self.assertIn("Dry run", output.getvalue())
            self.assertFalse((self.card / "Game").exists())
            sd.cli(args + ["--lang", "fr", "--apply"])
            self.assertIn("Synchronisation terminée", output.getvalue())
            self.assertEqual((self.card / "conflict").read_bytes(), b"old")
        with redirect_stderr(StringIO()) as error, self.assertRaises(SystemExit):
            sd.cli(args + ["--lang", "fr", "--replace", "--apply"])
        self.assertIn("sauvegarde", error.getvalue())

    def test_dialog_requires_current_preview_and_explicit_confirmation(self):
        try:
            import sync_ui as ui
        except ImportError as exc:
            if exc.name not in ("tkinter", "_tkinter"):
                raise
            self.skipTest("Tk is optional")
        # Use real Tk variable traces with an in-memory Tcl interpreter.
        tcl = ui.tk.Tcl()
        fields, buttons = [], {}
        window = MagicMock()
        window.winfo_screenwidth.return_value = 1200
        window.winfo_screenheight.return_value = 800

        def entry(parent, textvariable):
            fields.append(textvariable)
            return MagicMock()

        def button(parent, text, command, **options):
            widget = MagicMock()
            buttons[text] = widget, command
            return widget

        with ExitStack() as stack:
            def mock(obj, name, value):
                return stack.enter_context(patch.object(obj, name, value))
            for name in ("StringVar", "BooleanVar"):
                cls = getattr(ui.tk, name)
                mock(ui.tk, name, lambda parent, factory=cls, **kw: factory(tcl, **kw))
            mock(ui.tk, "Toplevel", lambda parent: window)
            mock(ui, "ScrolledText", MagicMock())
            for name in ("Frame", "Label", "Checkbutton", "Progressbar"):
                mock(ui.ttk, name, MagicMock())
            mock(ui.ttk, "Entry", entry)
            mock(ui.ttk, "Button", button)
            mock(ui.threading, "Thread", lambda target, **kw: MagicMock(start=target))
            confirm = mock(ui.messagebox, "askyesno", MagicMock(return_value=False))
            ui.show(None, "fr")
            fields[0].set(str(self.pc))
            fields[1].set(str(self.card))
            _, preview = buttons["Simuler"]
            widget, commit = buttons["Appliquer…"]
            widget.configure.assert_called_with(state="disabled")
            preview()
            window.after.call_args.args[-1]()
            widget.configure.assert_called_with(state="normal")
            commit()
            confirm.assert_called_once()
            self.assertFalse((self.card / "Game").exists())
            fields[1].set(str(self.backup))
            widget.configure.assert_called_with(state="disabled")
            commit()
            confirm.assert_called_once()
            fields[1].set(str(self.card))
            preview()
            window.after.call_args.args[-1]()
            confirm.return_value = True
            commit()
            window.after.call_args.args[-1]()
            self.assertEqual((self.card / "Game" / "disc.bin").read_bytes(), b"game")
            self.assertEqual((self.card / "conflict").read_bytes(), b"old")
            widget.configure.assert_called_with(state="disabled")


if __name__ == "__main__":
    unittest.main()
