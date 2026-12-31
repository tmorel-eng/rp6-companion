"""Private, per-copy child exports and repeatable browser checks on synthetic data."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch
import base64
import os
import tempfile
import unittest

import atelier
import collection_rp6
import conseils
import gallery
import identification as ids
import retroid_audit as r


class GalleryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name).resolve()
        self.data = collection_rp6.save(r,self.out,"PC",[
            ids.game("psp","private/Game [ULES12345].cso"),
            ids.game("psp","private/Second [ULES12346].cso")])
        self.game = self.data[0]

    def verify(self):
        conseils.observation(self.out,self.game,gallery.VALIDATED,"Secret test notes",version="2.0")
        _, self.games, self.report = atelier.build(r,self.data,self.out,lambda _:None)
        self.card = self.games[0]
        self.assertTrue(gallery.flags(self.out,self.card)["eligible"])

    def test_child_file_contains_only_authorized_cards_and_no_parent_data(self):
        self.verify()
        gallery.configure(self.out,self.card,favorite=True,approved=False)
        self.assertFalse(gallery.entries(self.out,self.games,kids=True))
        gallery.configure(self.out,self.card,favorite=True,approved=True)
        for lang in ("fr","en"):
            page=gallery.export(self.out,self.games,kids=True,report=self.report,lang=lang)
            text=page.read_text("utf8")
            self.assertIn("<strong>Game</strong>",text)
            self.assertIn("★",text)
            for private in ("Second","private/","ULES","Secret","href=",".cso",self.report.name,
                            self.card["game_key"],"data:image/"):
                self.assertNotIn(private,text)
        self.assertFalse(gallery.entries(self.out,[self.card,self.card],kids=True))
        for changed in ({"gid":"ULES90000"},{"origin":"USB"},{"kind":"complément"},
                        {"game_key":"a"*32},{"system":"?"},{"title":"Another game"}):
            self.assertFalse(gallery.entries(self.out,[dict(self.card,**changed)],kids=True))
        gallery.configure(self.out,self.card,favorite=True,approved=False)
        self.assertNotIn("<strong>Game",page.read_text("utf8"))
        self.assertTrue(gallery.flags(self.out,self.card)["favorite"])

    def test_reject_stale_status_incident_and_reapproval(self):
        fake = dict(self.game,status=gallery.VALIDATED)
        with self.assertRaises(ValueError):
            gallery.configure(self.out,fake,favorite=False,approved=True)
        self.verify()
        gallery.configure(self.out,self.card,favorite=False,approved=True)
        old = next((self.out/"suivi").glob("*.json"))
        os.utime(old,(1000000,1000000))
        gallery.configure(self.out,self.card,favorite=False,approved=True)
        self.assertTrue(gallery.flags(self.out,self.card)["approved"])
        duplicate = old.with_name("copy.json")
        duplicate.write_bytes(old.read_bytes())
        os.utime(duplicate,(1000000,1000000))
        self.assertFalse(gallery.flags(self.out,self.card)["approved"])
        duplicate.unlink()
        conseils.observation(self.out,self.game,"Incident","crash")
        self.assertFalse(gallery.flags(self.out,self.card)["approved"])
        for p in (self.out/"suivi").glob("*.json"):
            os.utime(p,(2000000,2000000))
        self.verify()
        self.assertFalse(gallery.flags(self.out,self.card)["approved"])

    def test_empty_scan_preserves_history_but_excludes_stale_cards(self):
        self.verify()
        gallery.configure(self.out,self.card,favorite=True,approved=True)
        kids=gallery.export(self.out,self.games,kids=True)
        collection_rp6.save(r,self.out,"PC",[])
        self.assertNotIn("<strong>Game",kids.read_text("utf8"))
        self.assertEqual(len(collection_rp6.load(r,self.out)),2)
        self.assertFalse(gallery.entries(self.out,self.games,kids=True))

    def test_local_image_and_html_safety(self):
        self.verify()
        img=self.out/"picture.png"
        img.write_bytes(b"<svg onload='alert()'/>")
        with self.assertRaises(ValueError):
            gallery.configure(self.out,self.card,approved=False,favorite=False,cover=img)
        img.write_bytes(base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="))
        gallery.configure(self.out,self.card,approved=True,favorite=True,cover=img)
        self.games[1].update(title='</strong><script>leak()</script>',console='<private>')
        parent=gallery.export(self.out,self.games,report=self.report).read_text("utf8")
        self.assertIn("data:image/png;base64,",parent)
        self.assertIn(self.report.name+"#fiche-0",parent)
        self.assertNotIn("<script>leak",parent)
        self.assertIn("&lt;private&gt;",parent)
        self.assertNotIn("data:image/",gallery.export(self.out,self.games,kids=True).read_text("utf8"))
        gallery.configure(self.out,self.card,approved=True,favorite=True,cover="")
        self.assertFalse(gallery.flags(self.out,self.card)["cover"])

    def test_demo_cannot_mix_real_cards_and_keeps_user_file(self):
        self.verify()
        with self.assertRaises(ValueError):
            gallery.export(self.out,self.games,demo=True,kids=True)
        output=self.out/"kids-en.html"
        output.write_text("Personal file")
        gallery.invalidate(self.out)
        with self.assertRaises(ValueError):
            gallery.export(self.out,self.games,kids=True)
        self.assertEqual(output.read_text(),"Personal file")
        with self.assertRaises(InterruptedError):
            gallery.export(self.out,self.games,stop=lambda:True)
        with self.assertRaises(ValueError):
            gallery.export(self.out,self.games,lang="../../private")

    def test_cli_examples_and_localized_output(self):
        for lang in ("fr","en"):
            for kids, n in ((True,2),(False,8)):
                args=["rp6","--lang",lang,"gallery","--demo","--out",str(self.out)]
                with patch("sys.argv",args+(["--kids"] if kids else [])), redirect_stdout(StringIO()) as log:
                    r.main()
                html=Path(log.getvalue().splitlines()[-1]).read_text("utf8")
                self.assertEqual(html.count('class="tile"'),n)
                self.assertIn('lang="'+lang+'"',html)
                self.assertIn("Démo" if lang=="fr" else "Demo",html)
            with patch("sys.argv",["rp6","--lang",lang,"compare","--demo"]),redirect_stdout(StringIO()) as log:
                r.main()
                self.assertIn("DÉMO" if lang=="fr" else "DEMO", log.getvalue())


def browser_probe(folder):
    """Add assertions to temporary copies only. Chrome runs these against the production script."""
    for name in ("gallery", "kids"):
        source = Path(folder) / ("demo-" + name + "-" + Path(folder).name + ".html")
        script = """
        <script>
        (() => {
          const kids = !!document.querySelector('button.tile');
          const count = n => document.querySelectorAll('.tile:not([hidden])').length === n;
          if (!count(kids?2:8) || document.documentElement.scrollWidth>innerWidth) throw Error('layout');
          $('only').click();
          if (!count(2)) throw Error('favorites');
          $('only').click();
          $('q').value='kart'; $('q').dispatchEvent(new Event('input'));
          if (!count(kids?2:4)) throw Error('search');
          $('q').value=''; $('q').dispatchEvent(new Event('input'));
          $('console').selectedIndex=1; $('console').dispatchEvent(new Event('change'));
          if (!count(1)) throw Error('console');
          $('console').selectedIndex=0; $('console').dispatchEvent(new Event('change'));
          const first=grid.firstElementChild;
          first.focus();
          first.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));
          if (document.activeElement !== first.nextElementSibling) throw Error('keyboard');
          if (kids){
            first.click();
            if (!$('detail').open || document.querySelector('a')) throw Error('kids');
          } else if(!first.href.includes('#fiche-')) throw Error('report');
          document.body.dataset.tested='yes';
        })()
        </script>
        """
        source.with_name(name+"-probe.html").write_text(source.read_text("utf8").replace("</body>",script+"</body>"),"utf8")


def desktop_probe(folder):
    import tkinter as tk
    import sync_ui, benchmark_ui, shelf_ui, coach_ui, os_lab_ui
    import time
    root = tk.Tk()
    try:
        # Windows must process the parent's Map event before showing a transient child.
        root.geometry("800x560")
        root.update()
        g=ids.game("psp","Game [ULES12345].cso")
        for lang in ("fr","en"):
            for window in (lambda:sync_ui.show(root,lang), lambda:benchmark_ui.show(root,lang),
                           lambda:coach_ui.show(root,lang,Path(folder),r,None,None,None),
                           lambda:os_lab_ui.show(root,lang,Path(folder),None,None,None),
                           lambda:coach_ui.profiles(root,lang,Path(folder),None),
                           lambda:shelf_ui.edit(root,lang,Path(folder),dict(g,console="PSP",status="À tester"),lambda:None)):
                win=window()
                deadline = time.monotonic() + 3
                while True:
                    root.update()
                    width, height = win.winfo_width(), win.winfo_height()
                    if win.winfo_ismapped() and width >= 100 and height >= 100:
                        break
                    if time.monotonic() >= deadline:
                        raise RuntimeError(f"Dialog not mapped: {win.title()!r}, {width}x{height}, "
                                           f"dialog={win.state()}, parent={root.state()}")
                    time.sleep(.02)
                if not win.title() or not win.winfo_children():
                    raise RuntimeError(f"Empty dialog in {lang}")
                print(f"Tk {lang} {win.title()} {width}x{height}")
                win.destroy()
                root.update()
    finally:
        root.destroy()
