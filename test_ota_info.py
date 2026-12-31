"""AOSP-style package fixtures. Nothing is installed or extracted."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import ota_info as ota
import retroid_audit as r


class Metadata(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.path=self.root/"ota.zip"
        self.sample=("pre-device=sample|device2\npre-build-incremental=old\n"
                     "post-build-incremental=new\npost-security-patch-level=2026-03-05\n"
                     "private=do not show\n")

    def test_selective_read_only(self):
        with zipfile.ZipFile(self.path,"w",compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr(ota.METADATA,self.sample)
            z.writestr("../never-write","unsafe")
            z.writestr("payload.bin",b"fixture")
        before=self.path.read_bytes()
        for lang in ("fr","en"):
            with patch("sys.argv",["rp6","--lang",lang,"ota",str(self.path)]), redirect_stdout(io.StringIO()) as log:
                r.main()
            text=log.getvalue()
            self.assertIn("sample|device2",text)
            self.assertIn("new",text)
            self.assertIn("Révision requise" if lang=="fr" else "Required revision",text)
            self.assertNotIn("do not show",text)
        self.assertEqual(list(self.root.iterdir()),[self.path])
        self.assertEqual(self.path.read_bytes(),before)

    def test_plain_file_and_rejections(self):
        path=self.root/"metadata"
        path.write_text(self.sample)
        self.assertEqual(ota.inspect(path)["pre-build-incremental"],"old")
        for extra in ("pre-device=other", "ota-type=a\x00b","a"*ota.LIMIT):
            path.write_text(self.sample+extra)
            with self.assertRaises(ValueError):
                ota.inspect(path)
        for key,data in [(ota.METADATA,self.sample+"A"*ota.LIMIT),("../metadata",self.sample),
                         (ota.METADATA,"pre-device=alone")]:
            with zipfile.ZipFile(self.path,"w") as z:
                z.writestr(key,data)
            with self.assertRaisesRegex(ValueError,"Métadonnées"):
                ota.inspect(self.path,"fr")
        self.path.write_bytes(b"malformed")
        with self.assertRaises(ValueError):
            ota.inspect(self.path)
