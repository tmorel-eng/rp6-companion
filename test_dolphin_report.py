import base64
import hashlib
from html.parser import HTMLParser
import re
import unittest

from dolphin_report import render


class Elements(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.tags = []
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


class DolphinReportTests(unittest.TestCase):
    def test_localized_summary_and_per_image_details(self):
        rows = [dict(source="Space & Ice.7z", member="Snow.nkit.iso", status="review", nkit=True,
                     image_sha256="b"*64, source_sha256="a"*64, sha1="c"*40,
                     crc32="1234abcd", severity="Low", size=177, detail="A\nB", note="test"),
                dict(source="Clean.iso", kept="retained/game.iso", status="ok"),
                dict(source="Bad.rvz", status="error"), dict(source="busy.7z", status="skip")]
        for lang, label in (("fr", "À examiner"), ("en", "Review")):
            page = render(iter(rows), lang)
            self.assertIn(f'lang="{lang}"', page)
            self.assertIn(f"<strong>1</strong> · {label}", page)
            self.assertEqual(page.count("<strong>1</strong>"), 4)
            self.assertEqual(page.count("<article "), 4)
            self.assertIn('data-status="review" data-nkit', page)
            for value in ("Space &amp; Ice.7z › Snow.nkit.iso", "retained/game.iso", "a"*64,
                          "b"*64, "c"*40, "1234abcd", "Low", "177", "<pre>A\nB</pre>"):
                self.assertIn(value, page)
            self.assertNotIn("<aside>", page)

    def test_empty_and_cancelled(self):
        self.assertIn("Aucun résultat", render([]))
        self.assertIn("Partial results", render([], "en", cancelled=True))
        self.assertIn("Résultats partiels", render([{"source": "a", "status": "ok"}], cancelled=True))

    def test_untrusted_archive_names_and_diagnostics_are_text_only(self):
        attack = '</h2><script>1</script><img src="http://bad">\u202e\udc80'
        page = render([{key: attack for key in ("source", "member", "status", "detail", "note",
                                                "kept", "severity", "crc32", "sha1", "image_sha256",
                                                "source_sha256", "size")}], attack)
        page.encode()
        parser = Elements(page)
        self.assertFalse(any(tag in ("img", "a", "iframe", "link") for tag, _ in parser.tags))
        self.assertEqual(sum(tag == "script" for tag, _ in parser.tags), 1)
        self.assertIn('data-status="review"', page)
        self.assertIn("&lt;script&gt;1&lt;/script&gt;", page)
        self.assertNotIn("\u202e", page)
        script = re.search(r"<script>(.*?)</script>", page, re.S)[1]
        digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        self.assertIn(f"default-src 'none'; script-src 'sha256-{digest}'", page)
