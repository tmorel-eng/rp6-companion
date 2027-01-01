"""Contrôles du rapport autonome, sans dépendance de navigateur."""
from __future__ import annotations

import base64
import hashlib
from html.parser import HTMLParser
import re
import unittest

import rapport


class Markup(HTMLParser):
    def __init__(self, content):
        super().__init__()
        self.tags = []
        self.ids = []
        self.anchors = []
        self.csp = ""
        self.feed(content)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrib = dict(attrs)
        self.tags.append((tag, attrib))
        if "id" in attrib:
            self.ids.append(attrib["id"])
        if tag == "a":
            self.anchors.append(attrib)
        if attrib.get("http-equiv") == "Content-Security-Policy":
            self.csp = attrib["content"]


class ReportTests(unittest.TestCase):
    def test_injection_and_policy(self):
        payload = '"></script></style><img src=x onerror=alert(1)><script>alert("x")</script>'
        values = {k: payload for k in (
            "title", "format", "console", "gid", "identity", "revision", "status", "system",
            "strategy", "emu", "path", "setting", "value", "action", "confidence", "reason",
        )}
        item = dict(values, recommendations=[dict(values, source="javascript:alert(1)")],
                    notes=[payload], history=[payload], proposed=payload+"x")
        page = rapport.render([item], [payload], payload)
        parsed = Markup(page)
        self.assertIn("&lt;img", page)
        self.assertNotIn(payload, page)
        self.assertEqual(len([t for t, _ in parsed.tags if t == "script"]), 1)
        self.assertEqual(len([t for t, _ in parsed.tags if t == "style"]), 1)
        for tag, attrs in parsed.tags:
            self.assertNotIn(tag, {"image","iframe","scriptlet","img","link","object","embed","form","base"})
            self.assertFalse(any(key.startswith("on") or key in ("style", "src") for key in attrs))
        for tag in ("script", "style"):
            content = re.search(fr"<{tag}>(.*?)</{tag}>", page, re.S).group(1)
            digest = base64.b64encode(hashlib.sha256(content.encode()).digest()).decode()
            self.assertIn(f"{tag}-src 'sha256-{digest}'", parsed.csp)
            self.assertNotIn("alert(", content)
        self.assertIn("default-src 'none'", parsed.csp)
        self.assertNotIn("unsafe-inline", parsed.csp)
        self.assertNotIn("innerHTML", page)
        self.assertTrue(all(a["href"].startswith("#") for a in parsed.anchors))

    def test_links(self):
        bad = [
            "javascript:alert(1)", "http://example.org", "data:abc", "//example.org",
            "https://127.0.0.1/x", "https://[::1]/", "https://user@unsafe.org/",
            'https://x.org/"onload=alert(1)', "https://example.org/hi\\there",
            "https://example.org:5555/", "https://.org", "https://[",
            "https://example.org/a\r\nx", "https://example.org/%0Adanger",
            "https://localhost/", "https://example.org/\u202emalicious",
        ]
        ok = "https://github.com/dolphin-emu/dolphin/blob/master/test.ini?x=3&y=4#L5"
        page = rapport.render([dict(recommendations=[dict(source=url) for url in bad])],
                              bad+[ok,ok,"GameIndex.yaml • 2026-12-30"],"date")
        external = [a for a in Markup(page).anchors if not a["href"].startswith("#")]
        self.assertEqual([a["href"] for a in external], [ok])
        self.assertEqual(external[0]["rel"],"noopener noreferrer")
        self.assertEqual(external[0]["referrerpolicy"],"no-referrer")
        self.assertIn("GameIndex.yaml • 2026-12-30",page)

    def test_direct_conversion_links(self):
        src = dict(title="Jeu", system="gc", gid="GMAP01", game_key="a"*32, format="ISO", status="Validé à la main")
        dst = dict(title="Jeu", system="gc", gid="GMAP01", game_key="b"*32, format="RVZ", status="À tester",
                   source_game_key=src["game_key"])
        page = rapport.render([dst, {}, src], [], "")
        self.assertIn('href="#fiche-2">Voir l’original · ISO · Validé à la main', page)
        self.assertIn('href="#fiche-0">Voir la copie convertie · RVZ · À tester', page)
        self.assertEqual(page.count('class="version"'), 2)
        self.assertNotIn(src["game_key"], page)

    def test_no_assumed_or_ambiguous_conversion(self):
        src = dict(game_key="a"*32, system="gc", gid="GMAP01", title="Jeu", path="test.iso", proposed="test.rvz")
        dst = dict(game_key="b"*32, system="gc", gid="GMAP01", title="Jeu", path="test.rvz", source_game_key="a"*32)
        for rows in ([src, dict(dst, source_game_key=None)], [dst], [src, src, dst],
                     [src, dst, dst], [src, dict(dst, source_game_key="b"*32)],
                     [src, dict(dst, kind="conflit")], [src,dict(dst, gid="GMAP02")],
                     [src, dict(dst, revision=0)], [src,dict(dst, system="wii")],
                     [src, dict(dst, source_game_key=[])], [src, dict(dst, game_key={})]):
            self.assertNotIn('class="version"', rapport.render(rows, [], ""))

    def test_zero_and_optional(self):
        page = rapport.render([], [], "")
        self.assertIn("Aucun jeu recensé",page)
        self.assertIn("Retroid Pocket 6 • 8 Go",page)
        page = rapport.render([{}, dict(emu=None, gid=None, history=None, notes=[], recommendations=None)],[], "")
        self.assertIn("Titre inconnu",page)
        self.assertNotIn("None",page)

    def test_list_detail_and_controls(self):
        game = dict(title="Étoile & Cie", status="À tester", console="GameCube", format="RVZ",
                    emu="Dolphin", gid="ABCD01", revision=0, identity="En-tête", specific=True,
                    strategy="Équilibre", path="test.iso", proposed="test.rvz", notes=["Une note"],
                    history=["Un essai"], recommendations=[dict(setting="Option A", action="Comparer",
                    value="Désactivé",reason="Test sur console",confidence="Essai",source="https://example.org")])
        page = rapport.render([game,dict(game,status="Validé à la main",specific=False)],[],"30/12/2026")
        parsed = Markup(page)
        self.assertEqual(len(parsed.ids), len(set(parsed.ids)))
        for href in [a["href"] for a in parsed.anchors if a["href"].startswith("#")]:
            self.assertIn(href[1:], parsed.ids)
        for control in ("query", "console", "emu", "status", "specific", "clear", "back", "print"):
            self.assertIn(control, parsed.ids)
        self.assertEqual(page.count('class="sheet"'),2)
        self.assertIn("Étoile &amp; Cie",page)
        for fragment in ("rév. 0", "test.iso", "test.rvz", "Un essai", "Une note", "Option A",
                         "Équilibre","Désactivé","Test sur console","Un lancement observé ne suffit pas"):
            self.assertIn(fragment,page)


if __name__=="__main__":
    unittest.main()
