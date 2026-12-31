"""Cross-module tests. No real device, external tools or Internet required."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import coach
import collection_rp6
import conseils
import identification as ids
import optimizer
import retroid_audit as r


def payload(src):
    return json.loads(src.split('id="payload">')[1].split('</script>')[0])


class CoachTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out=Path(tmp.name).resolve()
        self.g=ids.game("ps3","PRIVATE-PATH/FIFA 19 [NPEB02461].ps3")
        self.raw=dict(optimizer.demo_cases()["memory"],demo=False,game_key=self.g["game_key"],
                      run_id="a"*32,device_key="c"*32,essai="PRIVATE-LABEL",fichier="PRIVATE-PATH")
        self.file=self.out/"diagnostic-local.json"

    def write(self,**changes):
        self.file.write_text(json.dumps(dict(self.raw,**changes)),"utf8")

    def cli(self,*args):
        buf=StringIO()
        with patch.object(r.sys,"argv",["retroid_audit.py",*map(str,args)]),redirect_stdout(buf):
            r.main()
        return buf.getvalue().strip()

    def test_isolated_demo_and_both_cli_languages(self):
        with patch.object(conseils,"records",side_effect=AssertionError("demo read private history")):
            for lang in ("fr","en"):
                path=Path(self.cli("--lang",lang,"optimize","--demo","--out",self.out,"--goal","quality"))
                src=path.read_text("utf8")
                obj=payload(src)
                self.assertIn(f'<html lang="{lang}">',src)
                self.assertIn("DEMO-A",obj["firmware"])
                self.assertIn("DEMO-B",self.cli("firmware","--demo","--lang",lang))
                self.assertEqual(len(obj["items"]),8)
                self.assertEqual(obj["goal"],"quality")
                self.assertEqual([x["state"] for x in obj["items"]],["demo"]*7+["guide"])
                for item in obj["items"]:
                    self.assertEqual(set(item["plans"]),set(optimizer.GOALS))
                    self.assertTrue(item["tips"]["balanced"])
        self.assertEqual(len(list(self.out.iterdir())),2)

    def test_untrusted_display_and_unmeasured_inventory(self):
        g=ids.game("psp","hidden/game.cso")
        g.update(title='</script><img src=x onerror=alert(1)>')
        collection_rp6.save(r,self.out,"PC",[g])
        text=coach.export(r,self.out).read_text("utf8")
        self.assertNotIn("<img",text)
        self.assertNotIn("hidden/game",text)
        d=payload(text)
        self.assertFalse(d["firmware"])
        self.assertEqual(d["items"][0]["title"],g["title"])
        self.assertEqual(d["items"][0]["state"],"guide")
        self.assertEqual(d["items"][0]["metrics"],[])

    def test_per_copy_privacy_and_stale_or_mismatched_results(self):
        game2=ids.game("ps3","another/FIFA 19 [NPEB02461].ps3")
        collection_rp6.save(r,self.out,"PC",[self.g,game2])
        self.write()
        def latest():
            rows=coach.prepare(r,self.out)
            self.assertEqual([x["state"] for x in rows].count("guide"),1)
            return next(x for x in rows if x["state"]!="guide")
        item=latest()
        self.assertEqual(item["state"],"usb")
        self.assertEqual(item["plans"]["battery"]["actions"][0]["id"],"llvm")
        html=coach.export(r,self.out).read_text("utf8")
        for value in ("PRIVATE-",self.g["game_key"],"a"*32,"c"*32):
            self.assertNotIn(value,html)
        self.write(historique_accessible=False)
        row=latest()
        self.assertNotIn("llvm",[a["id"] for a in row["plans"]["balanced"]["actions"]])
        self.assertFalse(any("code 3" in t["confidence"] for t in row["tips"]["balanced"]))
        for change in (dict(paquet="org.ppsspp.ppsspp"),dict(demo=True),dict(run_id=None)):
            self.write(**change)
            item=latest()
            self.assertEqual(item["state"],"stale")
            self.assertEqual(item["metrics"],[])
        self.write()
        conseils.observation(self.out,self.g,"À revoir","PRIVATE-NOTE")
        self.assertEqual(latest()["state"],"stale")

    def test_no_profile_for_addon_or_conflict(self):
        collection_rp6.save(r,self.out,"USB",[dict(self.g,kind="conflit")])
        self.write()
        d=coach.prepare(r,self.out)[0]
        self.assertEqual((d["state"],d["plans"]["balanced"]["actions"]),("blocked",[]))
        self.assertFalse(d["metrics"])

    def test_standalone_filter_and_matching(self):
        self.write()
        path=Path(self.cli("optimize","--out",self.out,"--diagnostic",self.file,"--system","ps3"))
        self.assertEqual(payload(path.read_text("utf8"))["items"][0]["state"],"usb")
        for system in ("wii","vita","ps2"):
            with self.assertRaises(ValueError):
                coach.export(r,self.out,diagnostic=self.file,system=system)
        self.write(demo=True)
        with self.assertRaises(ValueError):
            coach.export(r,self.out,diagnostic=self.file,system="ps3")
        self.assertEqual(len(list(self.out.glob("*.html"))),1)

    def test_panel_and_power_are_heuristics(self):
        d=optimizer.demo_cases()["battery"]
        def actions(**changes):
            return [a["id"] for a in optimizer.optimize(dict(d,**changes),"psp","battery")["actions"]]
        self.assertIn("panel",actions())
        self.assertNotIn("panel",actions(display_mode=None))
        self.assertNotIn("panel",actions(thermique_max=3))
        self.assertEqual(optimizer.optimize(dict(d,low_power=True),"psp","quality")["next_test"]["id"],"saver")

    def test_preset_preview_and_cli_export_both_languages(self):
        for lang in ("fr","en"):
            text=self.cli("presets","--demo","--lang",lang)
            for name in ("PPSSPP","Dolphin"):
                self.assertIn(name,text)
                self.assertIn(name,self.cli("--lang",lang,"presets"))
        source=self.out/"ppsspp.ini"
        raw=b"[Graphics]\nInternalResolution = 1\n"
        source.write_bytes(raw)
        self.cli("presets","--ini",source)
        self.assertEqual(list(self.out.iterdir()),[source])
        result=self.cli("presets","--ini",source,"--export",self.out,"--goal","quality")
        bundle=Path(result.splitlines()[-1])
        self.assertEqual((bundle/"original"/source.name).read_bytes(),raw)
        self.assertEqual((bundle/"proposed"/source.name).read_bytes(),raw.replace(b"1",b"4"))


def browser_probe(folder):
    """Run inside the offline HTML in a real browser on both CI viewport sizes."""
    root=Path(folder)
    source,=root.glob("demo-optimizer-*.html")
    script="""
    <script>
    (() => {
      const check=(ok,name)=>{if(!ok)throw Error(name)};
      const shown=()=>document.querySelectorAll('.pick:not([hidden])').length;
      check(shown()===8 && by('sheet').innerText.includes('Mario Kart'),'initial');
      const width=()=>document.documentElement.scrollWidth<=innerWidth;
      check(width(),'page width');
      const search=s=>{ by('q').value=s;by('q').dispatchEvent(new Event('input')) };
      search('fifa');check(shown()===1 && by('sheet').innerText.includes('LLVM'),'game selection');
      search('absent title');check(shown()===0 && by('sheet').hidden,'empty');
      by('reset').click();check(shown()===8,'reset');
      by('scope').value='guide';by('scope').dispatchEvent(new Event('change'));
      check(shown()===1 && by('sheet').innerText.includes('Wii U'),'no observations');
      by('reset').click();
      document.querySelector('[data-goal="battery"]').click();
      search('ppsspp');check(shown()===1 && by('sheet').textContent.includes('60 Hz'),'power test');
      check(by('sheet').querySelectorAll('.stat').length===12,'metrics');
      for(const d of by('sheet').querySelectorAll('details'))d.open=true;
      check(width() && by('sheet').innerText.includes('DEMO-B'),'firmware details');
      document.body.dataset.tested='yes';
    })();
    </script>
    """
    (root/"optimizer-probe.html").write_text(source.read_text("utf8").replace("</body>",script+"</body>"),"utf8")
