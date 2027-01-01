"""Kiosk export tests. Use --fixture DIRECTORY for a synthetic Android import."""
import hashlib
import io
from contextlib import redirect_stdout
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import kiosk_export as kiosk
import nintendo_batch as batch
from test_dolphin_batch import clean, old
from test_dolphin_verify import synthetic_disc
from test_ppsspp_check import make_iso


def fixture(folder):
    """Run the actual audit and both CLI commands. Only use generated PSP bytes."""
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    image = folder / "portable.iso"
    with image.open("xb") as stream:
        stream.write(make_iso())
    old(image)
    with tempfile.TemporaryDirectory() as work:
        root = Path(work).resolve()
        src = root / "Private"
        src.mkdir()
        game = src / image.name
        game.write_bytes(image.read_bytes())
        old(game)
        page, _ = batch.run(src, root / "Results", [image.name])
        report = folder / "report.json"
        data = kiosk.read(page.with_suffix(".json"))
        data["source"] = "D:/Private"
        kiosk.write(report, data)
    form, mapping, result = folder / "template.json", folder / "mapping.json", folder / "catalog.json"
    kiosk.main(["template", str(report), str(form), "--server", "maison"])
    fields = kiosk.read(form)
    fields["games"][0].update(title="Essai portable", edition_id="UCES99001", romm_id=1234,
                              min_age=3, parent_allowed=True)
    kiosk.write(mapping, fields)
    kiosk.main(["export", str(report), str(mapping), str(result)])
    return report, mapping, result


class ExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name).resolve()
        with redirect_stdout(io.StringIO()):
            cls.report, cls.form, cls.result = fixture(cls.root / "sample")

    def setUp(self):
        self.data, self.mapping = kiosk.read(self.report), kiosk.read(self.form)
        self.row, self.item = self.data["rows"][0], self.mapping["games"][0]
        self.images = kiosk.candidates(self.data)

    def test_roundtrip(self):
        expected = dict(romm_id=1234, platform="psp", edition_id="UCES99001", title="Essai portable",
                        min_age=3, parent_allowed=True, size_bytes=len(make_iso()),
                        sha256=hashlib.sha256(make_iso()).hexdigest(), emulator="org.ppsspp.ppsspp")
        self.assertEqual(kiosk.read(self.result),
                         dict(schema="companion-kiosk-1", server="maison", games=[expected]))
        for doc in (self.form, self.result):
            raw = doc.read_text("utf-8")
            for value in ("Private", "portable.iso", "validated_on", "child_visible", "local_state"):
                self.assertNotIn(value, raw)
        with self.assertRaises(FileExistsError):
            kiosk.write(self.report, {})
        self.assertEqual(kiosk.read(self.report), self.data)

    def test_partial_or_unverified_images(self):
        for changes in (dict(kind="RPX", source="code/game.rpx", emulator="Cemu"),
                        dict(kind="EBOOT", source="PS3_GAME/USRDIR/EBOOT.BIN", emulator="RPCS3"),
                        dict(kind="BIN", source="EBOOT.BIN", emulator="PCSX2"),
                        dict(source="title.pkg", kind="PKG", emulator="RPCS3"),
                        dict(status="review"), dict(status="error"), dict(status="skip"),
                        dict(structure="review"), dict(archive_warning=True), dict(nkit=True),
                        dict(size=0), dict(size=True), dict(size=123.0), dict(image_sha256=""),
                        dict(image_sha256="x"*64), dict(source_sha256="a"*64), dict(source="foo.zip"),
                        dict(emulator="Dolphin", sha1=""), dict(source="title.cue")):
            with self.subTest(changes=changes), self.assertRaises(kiosk.Invalid):
                kiosk.candidates(dict(self.data, rows=[dict(self.row, **changes)]))
        for report in ({}, dict(self.data, cancelled=True), dict(self.data, requested=2)):
            with self.assertRaises(kiosk.Invalid):
                kiosk.candidates(report)

    def test_archive_uses_exact_extracted_bytes(self):
        self.row.update(source="PC/packed.zip", source_sha256="a"*64, member="sub\\title.iso")
        with self.assertRaises(kiosk.Invalid):
            kiosk.candidates(self.data)
        self.row["extraction"] = "ok"
        self.assertEqual(kiosk.catalog(kiosk.candidates(self.data), self.mapping), kiosk.read(self.result))

    def test_no_implicit_consent_or_metadata(self):
        mapping = kiosk.template(self.images, "family")
        item = mapping["games"][0]
        self.assertFalse(item["parent_allowed"])
        self.assertIsNone(item["min_age"])
        self.assertEqual(item["title"], "")
        with self.assertRaises(kiosk.Invalid):
            kiosk.catalog(self.images, mapping)
        item.update(title="Édition privée", edition_id="NEW", romm_id=777)
        result = kiosk.catalog(self.images, mapping)["games"][0]
        self.assertFalse(result["parent_allowed"])
        self.assertIsNone(result["min_age"])
        self.assertEqual(result["title"], "Édition privée")

    def test_reject_spoofing_and_type_coercion(self):
        for name, values in {
            "title": ["", " ", " x", "C:\\Title", "dir/game", "https://x", "a\n", "\u202eabc", "A"*97],
            "edition_id": ["", "a b", "a/b", None],
            "min_age": [-1, 19, True, 3.0, "3"],
            "parent_allowed": [0, None, "true", 1],
            "romm_id": [None, "1", True, 0, -1, 2**31, 1.0],
            "platform": ["gamecube", "PSP", [], None],
            "emulator": ["org.dolphinemu.dolphinemu", "com.other.app"],
            "sha256": ["b"*64, "portable.iso"],
            "child_visible": [True], "local_state": ["ready"], "validated_on": [[]], "path": ["x"],
        }.items():
            for value in values:
                with self.subTest(name=name, value=value), self.assertRaises(kiosk.Invalid):
                    kiosk.catalog(self.images, dict(self.mapping, games=[dict(self.item, **{name:value})]))
        for server in ("", "user:password", "https://private", "maison.lan", "a"*49):
            with self.assertRaises(kiosk.Invalid):
                kiosk.template(self.images, server)

    def test_duplicates(self):
        self.data.update(requested=2, rows=[self.row, dict(self.row, source="copy.iso")])
        self.assertEqual(len(kiosk.candidates(self.data)), 1)
        self.data["rows"][1]["size"] += 1
        with self.assertRaises(kiosk.Invalid):
            kiosk.candidates(self.data)
        self.data["rows"][1].update(source_sha256="b"*64, image_sha256="b"*64)
        images = kiosk.candidates(self.data)
        second = dict(self.item, sha256="b"*64, romm_id=2345, edition_id="ALT")
        self.mapping["games"].append(second)
        self.assertEqual(len(kiosk.catalog(images, self.mapping)["games"]), 2)
        for field in ("romm_id", "edition_id", "sha256"):
            with self.subTest(field=field), self.assertRaises(kiosk.Invalid):
                kiosk.catalog(images, dict(self.mapping, games=[
                    self.item, dict(second, **{field:self.item[field]})]))

    def test_json_duplicate_keys(self):
        path = self.root / "duplicate.json"
        path.write_text('{"parent_allowed":false,"parent_allowed":true}', "utf-8")
        with self.assertRaises(kiosk.Invalid):
            kiosk.read(path)

    def test_bilingual_editor_produces_the_cli_catalog(self):
        try:
            import tkinter as tk
            from tkinter import ttk
        except ImportError:
            self.skipTest("Tk unavailable")
        import kiosk_dialog as dialog

        def find(parent, kind):
            for child in parent.winfo_children():
                if isinstance(child, kind):
                    yield child
                yield from find(child, kind)

        def press(parent, text):
            next(button for button in find(parent, ttk.Button) if button.cget("text") == text).invoke()

        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk display unavailable ({exc})")
        root.withdraw()
        self.addCleanup(root.destroy)
        for lang, load, edit, apply, export in [
                ("fr", "Charger", "Associer", "Valider", "Exporter Android"),
                ("en", "Load", "Map", "Apply", "Export Android")]:
            target = self.root / (lang + ".json")
            with (self.subTest(lang=lang),
                  patch.object(dialog.filedialog, "askopenfilename", side_effect=[str(self.report), str(self.form)]),
                  patch.object(dialog.filedialog, "asksaveasfilename", return_value=str(target)),
                  patch.object(dialog.messagebox, "showinfo") as info,
                  patch.object(dialog.messagebox, "showwarning") as warning):
                win = dialog.show(root, lang, str(self.root))
                win.withdraw()
                press(win, load)
                press(win, edit)
                sub = next(find(win, tk.Toplevel))
                sub.withdraw()
                press(sub, apply)
                press(win, export)
                warning.assert_not_called()
                info.assert_called_once()
                self.assertEqual(target.read_bytes(), self.result.read_bytes())
                win.destroy()

    def test_real_seven_emulator_report(self):
        from test_azahar_check import make_cart
        from test_cemu_check import wua_fixture
        import test_eden_check as nx
        import test_pcsx2_check as ps2
        import test_rpcs3_check as ps3
        src = self.root / "Input"
        src.mkdir()
        synthetic_disc(src / "GC.iso")
        for file, raw in [("P.iso", make_iso()), ("S.iso", ps2.make_iso()), ("T.iso", ps3.disc_iso()),
                          ("A.3ds", make_cart()), ("C.wua", wua_fixture()), ("E.nsp", nx.table(nx.files()))]:
            (src / file).write_bytes(raw)
        inputs = [old(path).name for path in src.iterdir()]
        tool = self.root / "DolphinTool.exe"
        tool.touch()
        with patch("dolphin_verify.verify", side_effect=clean):
            page, _ = batch.run(src, self.root / "Output", inputs, tools={"Dolphin": tool})
        images = kiosk.candidates(kiosk.read(page.with_suffix(".json")))
        self.assertCountEqual([image.engine for image in images.values()], kiosk.FORMATS)
        mapping = kiosk.template(images, "test")
        for index, item in enumerate(mapping["games"], 1):
            item.update(romm_id=index, title=f"Trial {index}", edition_id="A")
            if not item["platform"]:
                item["platform"] = "gamecube"
        self.assertEqual(len(kiosk.catalog(images, mapping)["games"]), 7)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--fixture":
        fixture(sys.argv[2])
    else:
        unittest.main()
