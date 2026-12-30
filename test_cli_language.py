"""CLI language tests. No network, external tools or physical device needed."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import atelier
import retroid_audit as r


class LocalCLITests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base=Path(tmp.name).resolve()
        self.src=base/"Jeux"
        self.out=base/"Résultats"
        (self.src/"PSP").mkdir(parents=True)
        (self.src/"PSP"/"Jeu [ULUS12345].cso").write_bytes(b"fixture")

    def invoke(self,*args,code=0):
        stdout,stderr=io.StringIO(),io.StringIO()
        with patch.object(r.sys,"argv",["retroid_audit.py",*map(str,args)]),redirect_stdout(stdout),redirect_stderr(stderr):
            try:
                r.main()
            except SystemExit as exc:
                self.assertEqual(exc.code,code,stderr.getvalue())
            else:
                self.assertEqual(code,0)
        return stdout.getvalue(),stderr.getvalue()

    def test_subcommand_default_language_and_override(self):
        with patch.object(atelier.bases,"refresh",side_effect=AssertionError("Unexpected network request")):
            cases=(("advice","en",[]), ("conseils","fr",[]),
                   ("advice","fr",["--lang","fr"]), ("conseils","en",["--lang=en"]))
            for index,(cmd,lang,extra) in enumerate(cases):
                out=self.out/str(index)
                text,err=self.invoke(cmd,"--demo","--out",out,*extra)
                self.assertFalse(err)
                self.assertIn("fiches" if lang=="fr" else "entries",text)
                report,=out.glob("exemple-*.html")
                self.assertIn(f'<html lang="{lang}">',report.read_text(encoding="utf-8"))

    def test_audit_languages_and_report_reader(self):
        note,_=self.invoke("audit","--source",self.src,"--sortie",self.out)
        self.assertIn("fichiers physiques",note)
        audit,=self.out.glob("audit-*.json")
        before=audit.read_bytes()
        text,_=self.invoke("advice","--report",audit,"--out",self.out/"en","--objective","battery")
        self.assertIn("entries",text)
        self.assertEqual(audit.read_bytes(),before)
        text,_=self.invoke("--lang","en","audit","--source",self.src,"--out",self.out/"audit",
                           "--duplicates","--ps2-trial","--system","psp")
        self.assertIn("Files on disk",text)
        self.assertNotIn("Statuts",text)
        report,=(self.out/"audit").glob("conseils-*.html")
        self.assertIn('<html lang="en">',report.read_text(encoding="utf-8"))
        record=json.loads(report.with_suffix(".json").read_bytes())
        self.assertIn("Jeu [ULUS12345].cso",record["games"][0]["path"])
        self.assertEqual(record["games"][0]["origin"],"PC")
        snapshot=json.loads((self.out/"audit"/"collection"/"PC.json").read_bytes())
        self.assertEqual(snapshot["games"][0]["game_key"],record["games"][0]["game_key"])

    def test_objectives_and_explicit_refresh(self):
        with patch.object(atelier,"build") as build, patch.object(atelier.bases,"refresh") as refresh:
            for index,(en,fr) in enumerate((("balanced","equilibre"),("battery","autonomie"),("quality","qualite"))):
                for cmd,key,value in (("advice","--objective",en),("conseils","--objectif",fr)):
                    self.invoke(cmd,"--exemple","--sortie",self.out,key,value)
                    self.assertEqual(build.call_args.kwargs["mode"],atelier.conseils.STRATEGIES[index])
            refresh.assert_not_called()
            self.invoke("advice","--out",self.out,"--demo","--refresh","catalogs","community",
                        "--actualiser","dolphin","communaute")
            self.assertEqual([c.args[2] for c in refresh.call_args_list],["catalogues","communaute","dolphin"])

    def test_confirmation_and_conversion_only_on_explicit_flag(self):
        with patch.object(r,"execute",return_value=[]) as execute,patch.object(r,"find_tool",return_value=None):
            note,_=self.invoke("convert","--lang","en","--source",self.src,"--out",self.out)
            self.assertIn("--yes",note)
            execute.assert_not_called()
            self.invoke("convert","--source",self.src,"--sortie",self.out,
                        "--lang=en","--yes","--limit","1","--tested-batch")
            execute.assert_called_once()
            self.assertEqual(execute.call_args.kwargs["limit"],1)
            _,error=self.invoke("convert","--source",self.src,"--sortie",self.out,"--y",code=2)
            self.assertIn("Erreur",error)
            self.assertEqual(execute.call_count,1)

    def test_help_and_errors(self):
        en,_=self.invoke("advice","--help")
        self.assertIn("--objective",en)
        self.assertIn("Offline".lower(),en.lower())
        fr,_=self.invoke("advice","--help","--lang","fr")
        self.assertIn("Afficher cette aide",fr)
        _,err=self.invoke("convert","--lang","en","--source",self.src,"--out",self.out,"--limit","-1",code=2)
        self.assertIn("--limit must be zero",err)
        _,err=self.invoke("audit","--source",self.src,"--limite","-1","--sortie",self.out,code=2)
        self.assertIn("--limite doit",err)

    def test_usb_preview_help_in_both_languages(self):
        for args,phrase in [(("--lang","fr","usb","--help"),"Préparer ou lancer"),
                            (("usb","--lang=en","--help"),"Preview or run")]:
            message,_=self.invoke(*args)
            self.assertIn(phrase,message)
            self.assertIn("--run",message)

    def test_gui_and_usb_dispatch_are_unchanged(self):
        with patch.object(r,"gui") as gui:
            self.invoke()
            gui.assert_called_once_with()
        with patch("usb_series.cli") as usb:
            self.invoke("usb","--help")
            usb.assert_called_once_with(r,["--help"])


if __name__=="__main__":
    unittest.main()
