"""Desktop, WebView data boundary and CI browser checks. All data is synthetic."""
import json
from pathlib import Path
import re
import tempfile
import unittest
from xml.etree import ElementTree

import atelier
import device_rp6
import pocket
import presets
import titres


class GuideTests(unittest.TestCase):
    def test_only_known_ids_leave_desktop(self):
        item = dict(system="wii",gid="RMCP01",identity="Nom du fichier",path="C:/PRIVATE",
                    notes="SECRET",title="</script>",status="Validé à la main")
        skipped = [dict(item,**change) for change in
                   ({"kind":"complément"},{"gid":"RMCP02"},{"identity":"Conflit à vérifier"},{"system":"psp"})]
        self.assertEqual(pocket.selection(skipped)["games"],[])
        self.assertEqual(pocket.selection([item])["games"],[["wii:RMCP01",False]])
        payload = pocket.selection([item,dict(item,identity="Métadonnées"),item,*skipped])
        self.assertEqual(payload,dict(schema="rp6-catalog-1",games=[["wii:RMCP01",True]]))
        self.assertLess(len(json.dumps(pocket.selection([dict(system=s,gid=i,identity="Saisie manuelle")
                                                         for s,i in titres.TITLES]))),65536)

    def test_anonymous_guide_and_separate_manifest(self):
        with tempfile.TemporaryDirectory() as folder:
            for lang in ("fr","en"):
                empty = pocket.export(folder,lang=lang)
                self.assertEqual([x.name for x in empty.iterdir()],["index.html"])
                games=atelier.example()
                for g in games:
                    g.update(path="PRIVATE",title="PRIVATE",notes=["SECRET"])
                out=pocket.export(folder,games,lang)
                self.assertNotEqual(out,empty)
                self.assertEqual((empty/"index.html").read_bytes(),(out/"index.html").read_bytes())
                raw=(out/"rp6-games.json").read_text("ascii")
                self.assertEqual(json.loads(raw),pocket.selection(games))
                self.assertNotIn("PRIVATE",raw)
                self.assertNotIn("SECRET",raw)
                page=(out/"index.html").read_text("utf8")
                self.assertIn(f'<html lang="{lang}">',page)
                for unsafe in ("innerHTML","localStorage","<script src=","eval(","fetch(","PRIVATE","SECRET"):
                    self.assertNotIn(unsafe,page)
                self.assertEqual(page.count("</script>"),1)
                self.assertLess(len(page.encode()),1048576)

    def test_catalog_matches_every_edition(self):
        for lang in ("fr","en"):
            data=pocket.catalog(lang)
            self.assertEqual(len(data["games"]),214)
            self.assertEqual(len(set((g["name"],g["system"]) for g in data["games"].values())),94)
            for (sys,gid),title in titres.TITLES.items():
                entry=data["games"][sys+":"+gid]
                self.assertEqual(entry["name"],title)
                self.assertTrue(entry["steps"])
                self.assertEqual(len(entry["tests"]),3 if sys in ("wiiu","switch") else 0)
                self.assertTrue(all(entry["sources"]))
            self.assertEqual(len(data["platforms"]),12)
            self.assertIn("4× PSP",data["platforms"]["psp"]["tips"][1][0])
        with self.assertRaises(ValueError):
            pocket.render("es")

    def test_two_languages_three_goals_five_presets(self):
        for lang in ("fr","en"):
            for goal in pocket.GOALS:
                report=presets.demo(goal,lang,verify=True)
                for name in ("PPSSPP","Dolphin","Cemu","Azahar","ULUS01234"):
                    self.assertIn(name,report)
        for bad in ("user.ini","0005000e101c9500.ini","foo_ppsspp.ini","ULES12345_ppssppvr.ini"):
            with self.assertRaises(ValueError):
                presets.select(bad,"en")

    def test_no_android_permissions_and_exact_launcher_list(self):
        root=Path(__file__).parent/"android"
        manifest=ElementTree.parse(root/"AndroidManifest.xml")
        self.assertEqual(manifest.findall("uses-permission"),[])
        queries={v.get("{http://schemas.android.com/apk/res/android}name")
                 for v in manifest.findall("./queries/package")}
        self.assertEqual(len(queries),16)
        self.assertTrue(queries.issubset(device_rp6._NAMES))
        java=(root/"MainActivity.java").read_text("utf8")
        self.assertEqual(queries,set(re.findall(r'"([a-z][a-z._0-9]+\.[a-z_0-9]+)"',
            java.split("String[] PACKAGES = {")[1].split("};")[0])))
        for rule in ("setAllowFileAccess(false)","setBlockNetworkLoads(true)",
                     "setAllowContentAccess(false)","Intent.ACTION_OPEN_DOCUMENT","Base64.NO_WRAP"):
            self.assertIn(rule,java)
        self.assertNotIn("addJavascriptInterface",java)


def browser_probe(folder):
    script = r"""
<script>
(()=>{
const check=(ok,name)=>{if(!ok)throw Error(name)};
const search=v=>{by('search').value=v;by('search').dispatchEvent(new Event('input'))};
const size=()=>document.documentElement.scrollWidth<=innerWidth;
const count=()=>by('list').querySelectorAll('button').length;
check(size()&&count()===94&&by('mine').disabled,'first paint');
search('Mario Kart 8');check(count()===2 && by('edition').length===3,'edition groups');
by('edition').selectedIndex=1;by('edition').dispatchEvent(new Event('change'));
check(by('edition').selectedIndex===1,'switch edition');
search('00050000101c9400');check(count()===1&&info.innerText.includes('accurateShaderMul'),'Cemu');
by('guides').click();check(count()===12,'emulator guide');
search('ppsspp');by('goal').selectedIndex=2;by('goal').dispatchEvent(new Event('change'));
check(count()===1&&info.innerText.includes('2× PSP'),'PSP goal');
const load=games=>window.importCards(btoa(JSON.stringify({schema:'rp6-catalog-1',games})));
check(load([['ps3:NPEB02461',false]]),'import');
check(count()===1 && info.innerText.includes('FIFA') && info.querySelector('.note'),'tentative ID');
check(!load([['__proto__',true]])&&!load([['wii:RMCP01',1]])&&!load([['wii:RMCP01',true],['wii:RMCP01',true]])&&
  !window.importCards('%%%')&&!load([['<img src=x>',false]])&&info.innerText.includes('FIFA'),'retain selection');
check(load([['wii:RMCP01',true]])&&!info.querySelector('.note'),'confirmed ID');
search('zzz');check(!count()&&size(),'empty layout');
by('all').click();check(count()===94&&size(),'reset');
document.body.dataset.tested='yes';
})();
</script>"""
    folder=Path(folder)
    source,=folder.glob('pocket-*/index.html')
    page=source.read_text("utf8")
    (folder/"pocket-probe.html").write_text(page.replace("</body>",script+"</body>"),"utf8")
