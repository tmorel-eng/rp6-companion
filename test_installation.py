"""End-to-end installation checks never rely on the user's actual library."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import diagnostic_usb
import retroid_audit as r
import rp6_check as check


class Installation(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out=Path(temp.name).resolve()
        self.root="/sdcard/Games and more"
        self.serial="MY_PRIVATE_SERIAL"

    def test_offline_never_touches_existing_library_or_adb(self):
        sentinel=self.out/"collection"/"PC.json"
        sentinel.parent.mkdir()
        sentinel.write_bytes(b"private content")
        with patch.object(diagnostic_usb,"Device",side_effect=AssertionError), \
                patch("socket.getaddrinfo",side_effect=AssertionError):
            ok,text,file=check.run(r,self.out,"fr")
        self.assertTrue(ok)
        summary=json.loads(file.read_bytes())
        self.assertEqual(summary["synthetic"]["sample_library"],3)
        self.assertTrue(summary["synthetic"]["wux_roundtrip"])
        self.assertFalse(summary["gameplay_tested"])
        self.assertEqual(summary["usb"]["state"],"not_requested")
        self.assertIn("réussis",text)
        self.assertEqual(sentinel.read_bytes(),b"private content")
        self.assertEqual(set(self.out.iterdir()),{file,sentinel.parent})

    def test_no_device_or_sensitive_values_in_output(self):
        calls=[]
        def fake(device,*args,**kw):
            calls.append(args)
            if args==("get-serialno",):
                self.assertEqual(device._selector,("-d",))
                return self.serial
            if args==("get-state",): return "device"
            self.assertEqual(device._selector,("-s",self.serial))
            if args==("shell","pm","list","packages"):
                return "package:org.ppsspp.ppsspp\npackage:com.private.personal"
            if args==("shell","stat","-c","%f","'/sdcard/Games and more'"):
                return "41ed"
            self.fail(f"Not a permitted connection check {args!r}")
        with patch.object(diagnostic_usb.Device,"call",fake):
            ok,text,file=check.run(r,self.out,"en",usb_requested=True,adb="adb",folders=self.root)
        self.assertTrue(ok)
        self.assertIn("Preview tests",text)
        result=file.read_text(encoding="utf-8")
        self.assertEqual(json.loads(result)["usb"],dict(state="detected",folders=1,visible=1,platforms=["psp"]))
        for value in (self.serial,self.root,"personal","ppsspp","Mario","FIFA",str(self.out)):
            self.assertNotIn(value,result)
        self.assertEqual(calls.count(("get-serialno",)),1)

    def test_malformed_folder_and_cancellation(self):
        with patch.object(diagnostic_usb.Device,"call",side_effect=AssertionError):
            self.assertEqual(check.device_check(r,"adb","/sdcard/Android/data")["state"],"invalid_folder")
            with self.assertRaises(InterruptedError):
                check.run(r,self.out,usb_requested=True,adb="adb",folders=self.root,stop=lambda:True)
        self.assertFalse(list(self.out.glob("check-*.json")))

    def test_rejected_device_is_reported_without_raw_errors(self):
        for state in ("offline","unauthorized","more than one"):
            with patch.object(diagnostic_usb.Device,"call",side_effect=RuntimeError(self.serial+" "+state)):
                self.assertEqual(check.device_check(r,"adb",self.root),{"state":state})

    def test_bad_roundtrip_does_not_pass(self):
        with patch("nintendo.verify_wux",return_value="bad"):
            ok,_,file=check.run(r,self.out)
        self.assertFalse(ok)
        self.assertIn("error",json.loads(file.read_bytes())["synthetic"])

    def test_cli_explicit_approval_needed_for_usb(self):
        args=["retroid_audit.py","--lang","fr","check","--sortie",str(self.out)]
        with patch.object(r,"find_tool",return_value=None) as find, redirect_stdout(io.StringIO()) as buf:
            with patch("sys.argv",args):
                r.main()
                find.assert_not_called()
            with patch("sys.argv",args+["--dossier",self.root]), self.assertRaises(SystemExit) as exc:
                r.main()
            self.assertEqual(exc.exception.code,2)
            self.assertIn("Choisir adb.exe",buf.getvalue())
            find.assert_called_once_with("adb","")
