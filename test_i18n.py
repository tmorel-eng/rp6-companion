"""Language selection and localized reports. No network, emulator or game files."""
from __future__ import annotations

from contextlib import redirect_stdout
from copy import deepcopy
import csv
import html
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import atelier
import conseils
import i18n
import identification as ids
import rapport
import retroid_audit as r


def outputs(path):
    with path.with_suffix(".csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter=";"))
    return (path.read_text("utf-8"), json.loads(path.with_suffix(".json").read_bytes()), rows)


class LanguageTests(unittest.TestCase):
    def test_locale_and_safe_default(self):
        with patch.object(sys, "platform", "linux"):
            for name, lang in (("fr_CA", "fr"), ("FR_fr", "fr"), ("de_DE", "en"), (None, "en")):
                with self.subTest(locale=name), patch.object(i18n.locale, "getlocale", return_value=(name, None)):
                    self.assertEqual(i18n.system_language(), lang)
            with patch.object(i18n.locale, "getlocale", side_effect=ValueError("Unknown locale")):
                self.assertEqual(i18n.system_language(), "en")

    def test_windows_language_tracks_ui_instead_of_the_code_page(self):
        import ctypes
        with (patch.object(sys, "platform", "win32"), patch.object(ctypes, "windll", create=True) as dll,
              patch.object(i18n.locale, "getlocale", return_value=("en_US", "cp1252"))):
            api = dll.kernel32.GetUserDefaultUILanguage
            for lang_id, expected in ((0x040C, "fr"), (0x0C0C, "fr"), (0x0409, "en"), (0xFFFF, "en")):
                api.return_value = lang_id
                self.assertEqual(i18n.system_language(), expected)
            api.side_effect = OSError("UI language unavailable")
            self.assertEqual(i18n.system_language(), "en")

    def test_invalid_language_and_empty_inventory(self):
        for lang, phrase in (("fr", "Aucun jeu recensé"), ("en", "No games in this inventory.")):
            page = rapport.render([], [], "", lang)
            self.assertIn(f'<html lang="{lang}">', page)
            self.assertIn(phrase, page)
        with self.assertRaises(ValueError):
            rapport.render([], [], "", 'en" onclick="')
        with self.assertRaises(ValueError):
            i18n.localized([], "other")

    def test_fallback_labels_for_partial_reports_and_conversion_links(self):
        src = dict(game_key="a" * 32, gid="RMCP01", system="wii")
        dst = dict(src, game_key="b" * 32, source_game_key=src["game_key"], recommendations=[{}])
        for lang, labels in (
            ("en", ("Unknown title", "Unknown platform", "Unspecified emulator", "Unspecified setting",
                    "View original · Unknown format · Identification needed")),
            ("fr", ("Titre inconnu", "Console inconnue", "Émulateur à préciser", "Réglage à préciser",
                    "Voir l’original · Format inconnu · À identifier")),
        ):
            page = rapport.render([src, dst, {}], [], "", lang)
            for label in labels:
                self.assertIn(label, page)

    def test_status_filters_and_summary_counts(self):
        statuses = [
            ("À tester", "Untested", "trial"), ("Validé à la main", "Manually verified", "ok"),
            ("À revoir", "Review needed", "review"), ("Incident", "Incident", "alert"),
            ("À identifier", "Identification needed", "neutral"), ("Complément", "Add-on", "neutral"),
        ]
        rows = [dict(title="Qualité", status=fr) for fr, _, _ in statuses]
        for lang, verified in (("en", "Manually verified"), ("fr", "Validés à la main")):
            page = rapport.render(i18n.localized(rows, lang), [], "", lang)
            self.assertIn(f"<dt>{verified}</dt><dd>1</dd>", page)
            self.assertIn("<dt>Incidents</dt><dd>1</dd>", page)
            for original, translation, tone in statuses:
                label = original if lang == "fr" else translation
                self.assertIn(f'<option value="{label}">{label}</option>', page)
                self.assertIn(f'data-status="{label}"', page)
                self.assertIn(f'class="badge {tone}">{label}</span>', page)
            self.assertIn('class="name">Qualité</span>', page)
        self.assertEqual([row["status"] for row in rows], [s[0] for s in statuses])

    def test_cli_demo_language_defaults_and_overrides(self):
        cases = (("advice", "--demo", "en"), ("conseils", "--exemple", "fr"),
                 ("advice", "--demo", "fr", "--lang", "fr"),
                 ("conseils", "--exemple", "en", "--lang", "en"))
        baseline = None
        for command, option, lang, *extra in cases:
            with self.subTest(command=command, lang=lang), tempfile.TemporaryDirectory() as temp:
                out = Path(temp)
                args = ["retroid_audit.py", command, option, "--out", temp, *extra]
                with patch.object(sys, "argv", args), redirect_stdout(io.StringIO()):
                    r.main()
                path, = out.glob("exemple-*.html")
                page, data, flat = outputs(path)
                self.assertIn(f'<html lang="{lang}">', page)
                demo, heading, title, status, strategy, action, original, converted = (
                    ("DEMO • Sample data", "Game settings", "Title", "Untested",
                     "Balanced", "Check", "View original", "View converted copy")
                    if lang == "en" else
                    ("DÉMONSTRATION • Données fictives", "Réglages par jeu", "Titre", "À tester",
                     "Équilibre", "Vérifier", "Voir l’original", "Voir la copie convertie")
                )
                self.assertIn(demo, data["date"])
                self.assertIn(demo, page)
                self.assertIn(f"<h1>{heading}</h1>", page)
                games = data["games"]
                self.assertEqual(len(games), 8)
                self.assertEqual(len(flat), sum(len(g["recommendations"]) for g in games))
                copy, = (g for g in games if g["format"] == "XCZ")
                source, = (g for g in games if g["format"] == "XCI")
                self.assertEqual(copy["source_game_key"], source["game_key"])
                self.assertIn(f">{original} · XCI · {status}</a>", page)
                self.assertIn(f">{converted} · XCZ · {status}</a>", page)
                self.assertEqual(copy["status"], status)
                self.assertEqual(copy["strategy"], strategy)
                self.assertEqual(copy["recommendations"][0]["action"], action)
                first = next(row for row in flat if row["Format"] == "XCZ")
                self.assertEqual(first[title], copy["title"])
                self.assertEqual(first["Status" if lang == "en" else "État"], status)
                self.assertEqual(first["Action"], action)
                self.assertEqual(first["Option"], copy["recommendations"][0]["setting"])
                current = [(g["game_key"], g["gid"], g["path"], g["title"],
                            [a["source"] for a in g["recommendations"]]) for g in games]
                if baseline is None:
                    baseline = current
                self.assertEqual(current, baseline)
                self.assertFalse((out / "suivi").exists())

    def test_private_history_and_csv_protection_survive_language_switch(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            name = '=Été & "jeu"; <île> 🎮'
            game = ids.game("psp", "psp/" + name + ".cso")
            game["title"] = name
            before = deepcopy(game)
            notes = 'À revoir · <script>privé</script> & "test"\nもう一度'
            version = "Qualité"
            conseils.observation(out, game, "Validé à la main", notes, "ULES01234", version)
            tracked, = (out / "suivi").glob("*.json")
            private = tracked.read_bytes()
            for lang, status, origin, history in (
                ("en", "Manually verified", "Manual entry", "Test history"),
                ("fr", "Validé à la main", "Saisie manuelle", "Historique des essais"),
            ):
                _, _, path = atelier.build(r, [game], out, say=lambda _: None, lang=lang)
                page, data, rows = outputs(path)
                item, = data["games"]
                self.assertEqual(item["status"], status)
                self.assertEqual(item["identity"], origin)
                self.assertEqual(item["title"], name)
                self.assertEqual(item["path"], game["path"])
                self.assertEqual(item["gid"], "ULES01234")
                self.assertEqual(item["game_key"], game["game_key"])
                self.assertIn(f"{status} · {version} · {notes}", item["history"][0])
                self.assertIn(f"<h3>{history}</h3>", page)
                self.assertIn(html.escape(notes), page)
                self.assertIn(html.escape(name), page)
                self.assertNotIn("<script>privé", page)
                self.assertEqual(rows[0]["Title" if lang == "en" else "Titre"], "'" + name)
                self.assertNotIn("privé", path.with_suffix(".csv").read_text("utf-8-sig"))
                self.assertEqual(game, before)
                self.assertEqual(tracked.read_bytes(), private)
                self.assertEqual(list((out / "suivi").iterdir()), [tracked])


if __name__ == "__main__":
    unittest.main()
