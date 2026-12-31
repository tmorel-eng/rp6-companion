"""Rehearse save integrity, bilingual offline worksheets and synthetic local imports."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import firmware
import os_lab
import os_trials


class Notebook(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()
        self.a = self.folder / "a"
        self.b = self.folder / "b"
        self.a.mkdir()
        self.b.mkdir()

    def write(self, name, obj):
        path = self.folder / name
        path.write_text(json.dumps(obj), "utf-8")
        return path

    def test_equal_with_different_drive_warning(self):
        for root in (self.a, self.b):
            (root / "Profile").mkdir()
            (root / "Profile" / "Test é.sav").write_bytes(b"1234")
        with patch("subprocess.run", side_effect=AssertionError):
            for lang, words in (("en", ("contents match", "Same volume")),
                                ("fr", ("correspondent", "Même volume"))):
                result = os_lab.verify_copies(self.a, self.b, lang)
                for word in (*words, "1 / 1", "SHA-256"):
                    self.assertIn(word, result)
        self.assertEqual(len(list(self.folder.rglob("*"))), 6)

    def test_differences_even_when_sizes_are_equal(self):
        (self.a / "s.bin").write_bytes(b"123")
        (self.b / "s.bin").write_bytes(b"321")
        (self.a / "missing").write_bytes(b"x")
        (self.b / "extra").write_bytes(b"x")
        result = os_lab.verify_copies(self.a, self.b)
        for word in ("Missing · 1", "Changed · 1", "Additional · 1", "0 / 2", "s.bin"):
            self.assertIn(word, result)
        self.assertEqual((self.b / "s.bin").read_bytes(), b"321")

    def test_empty_overlap_cancel(self):
        self.assertIn("Empty", os_lab.verify_copies(self.a, self.b))
        for args in ((self.a, self.a), (self.a, self.folder), (self.folder, self.b)):
            with self.assertRaises(ValueError):
                os_lab.verify_copies(*args)
        (self.a / "s").write_bytes(b"original")
        with self.assertRaises(InterruptedError):
            os_lab.verify_copies(self.a, self.b, stop=lambda: True)

    def test_hardlinked_save_is_not_a_copy(self):
        (self.a / "s").write_bytes(b"original")
        try:
            os.link(self.a / "s", self.b / "s")
        except OSError:
            self.skipTest("No hard link support")
        with self.assertRaises(ValueError):
            os_lab.verify_copies(self.a, self.b)

    def test_changed_during_verification(self):
        for root in (self.a, self.b):
            (root / "s").write_bytes(b"a")
        read = os_lab.sync_sd._digest
        def change(path, stop):
            data = read(path, stop)
            if path.parent == self.b:
                (self.a / "s").write_bytes(b"different")
            return data
        with patch.object(os_lab.sync_sd, "_digest", change), self.assertRaises(ValueError):
            os_lab.verify_copies(self.a, self.b)

    def test_old_inventories_and_hidden_fields(self):
        info = os_trials.demo_inputs()[0]
        for field in ("ram_totale_mio", "lineage_version", "vendor_patch"):
            info.pop(field)
        old = self.write("old.json", info)
        self.assertIsNone(firmware.load_snapshot(old)["ram_totale_mio"])
        for bad in (dict(ram_totale_mio=True), dict(vendor_patch="2026-02-31"),
                    dict(lineage_version="<script>"), dict(extra="PRIVATE")):
            with self.assertRaises(ValueError):
                firmware.load_snapshot(self.write("bad.json", dict(info, **bad)))

    def test_blank_demo_and_privacy(self):
        with patch("subprocess.run", side_effect=AssertionError):
            for lang in ("fr", "en"):
                empty = os_lab.export(self.folder, lang)
                sample = os_lab.export(self.folder, lang, demo=True)
                self.assertNotEqual(empty, sample)
                self.assertNotIn("DEMO-RP6", empty.read_text("utf8"))
                data = sample.read_text("utf8")
                for word in ('lang="'+lang+'"', "DEMO-RP6", "LineageOS", "P95", "n=3", "rp6-notes-v1"):
                    self.assertIn(word, data)
                self.assertNotIn("demo/rp6/", data)
                self.assertNotIn("fetch(", data)
                self.assertNotIn("localStorage", data)
                self.assertEqual(data.count('class="test"'), 10)
                self.assertEqual(data.count('class="plot"'), 3)
                self.assertEqual(data.count('class="series"'), 6)
        with self.assertRaises(ValueError):
            os_lab.export(self.folder, "xx")
        with self.assertRaises(ValueError):
            os_lab.export(self.folder, "en", baseline="any", demo=True)

    def test_simulation_cannot_be_submitted_as_real(self):
        x, y, a, b = os_trials.demo_inputs()
        with self.assertRaises(ValueError):
            os_lab.export(self.folder, "en", baseline=self.write("base", x))
        for item in (a[0], b[0]):
            with self.assertRaises(ValueError):
                os_lab._diagnostic(self.write("sample", item), "en")
        file = self.folder / "invalid"
        for raw in (b'{"demo":false,"demo":false}', b'{"demo":false,"junk":NaN}', b'{}', b'x'*(2*1024**2+1)):
            file.write_bytes(raw)
            with self.assertRaises(ValueError):
                os_lab._diagnostic(file, "fr")

    def test_offline_file_import_and_untrusted_scene(self):
        x, y, a, b = os_trials.demo_inputs()
        paths, batches = [], []
        for i, (info, reports) in enumerate(((x, a), (y, b))):
            info.update(fingerprint=f"PRIVATE{i}", device="RP6", display_id=f"Example{i}",
                        firmware=f"Example{i} / "+info["incremental"])
            for report in reports:
                report.update(firmware=info["firmware"], demo=False)
            paths.append(self.write(str(i), info))
            batches.append([self.write(f"test{i}-{j}", report) for j, report in enumerate(reports)])
        opts = dict(baseline=paths[0], target=paths[1], batches=batches, scene="<script>private()</script>",
                    settings="Vulkan", revision="1.0")
        with self.assertRaises(ValueError):
            os_lab.export(self.folder, "en", **opts)
        text = os_lab.export(self.folder, "en", confirmed=True, **opts).read_text("utf-8")
        self.assertNotIn("PRIVATE", text)
        self.assertNotIn("<script>private()", text)
        self.assertIn("&lt;script&gt;private()", text)
        self.assertIn("n=3", text)
        self.assertIn("Local reports", text)
        x["emulators"][0]["abi"] = "armeabi-v7a"
        path = self.write("abi", x)
        page = os_lab.export(self.folder, "fr", baseline=path)
        self.assertIn("32 bits · vérifier ARM64", page.read_text("utf-8"))
        with self.assertRaises(ValueError):
            os_lab.export(self.folder, "fr", baseline=self.write("other", dict(x, ram_totale_mio=11000)))

    def test_target_abi_conflict(self):
        x, y, a, b = os_trials.demo_inputs()
        y["emulators"][0]["abi"] = "armeabi-v7a"
        with self.assertRaisesRegex(ValueError, "ARM64"):
            os_trials.compare(x, y, a, b, "Vulkan", "Bridge", "1.0")


def browser_probe(folder):
    """Run on a disposable copy using Chrome in Actions, including narrow windows."""
    path, = Path(folder).glob("demo-android-*.html")
    script = """
    <script>
    (() => {
      if(byId('p2').hidden||!byId('result').innerText.includes('n=3'))throw Error('missing demo');
      for(const b of tabs){
        b.click();
        if(byId(b.getAttribute('aria-controls')).hidden||document.documentElement.scrollWidth>innerWidth)
          throw Error('layout');
      }
      checks[0].click(); checks[2].click();
      if(byId('score').textContent!=='2 / 5')throw Error('checks');
      picks[0].value='1';picks[1].value='2';notes.value='test <a>';refresh();
      if(!document.querySelector('.flag').textContent)throw Error('regression');
      const saved=JSON.parse(JSON.stringify(answers()));
      notes.value='';checks[0].checked=false;restore(saved);
      if(!checks[0].checked || notes.value!=='test <a>')throw Error('restore');
      let rejected=0;
      for(const change of [{mode:'stock'},{hardware:[]},{checks:[1]},{notes:'a'.repeat(4001)}]){
        try{restore({...saved,...change})}catch{rejected++}
      }
      if(rejected!==4||notes.value!=='test <a>')throw Error('validation');
      document.body.dataset.tested='yes';
    })()
    </script>
    """
    path.with_name("android-probe.html").write_text(path.read_text("utf8").replace("</body>",script+"</body>"),"utf8")
