"""Tests hors ligne. Les jeux, appareils et réponses de l’API sont fictifs."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs

import bases


def report(ram="8 GB", **kwargs):
    fields = [("RAM", ram), ("Resolution", "1x"), ("Driver", "Turnip"),
              ("Notes", "texte libre"), ("Renderer", "https://example.invalid/"),
              ("Build", "/storage/jeu")]
    row = {
        "id": "rapport-001", "status": "APPROVED",
        "device": {"modelName": "Pocket 6", "brand": {"name": "Retroid"},
                   "soc": {"name": "Snapdragon 8 Gen 2"}},
        "game": {"title": "Démo", "system": {"name": "Nintendo Switch"}},
        "emulator": {"name": "Eden"}, "performance": {"label": "Playable"},
        "createdAt": "2026-01-02T03:04:05Z",
        "user": {"name": "champ à exclure"},
        "customFieldValues": [{"customFieldDefinition": {"label": key}, "value": val}
                              for key, val in fields if val is not None],
    }
    return dict(row, **kwargs)


def rpc(payload):
    return json.dumps({"result": {"data": {"json": payload}}}).encode()


class BaseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name).resolve()/"Résultats"
        self.folder = self.out/"bases"
        self.folder.mkdir(parents=True)
        self.log = []
        self.game = dict(system="switch", title="Démo (Europe)", kind="", gid="01001234ABCD0000",
                         path="Dossier/Démo.nsp", revision=None)
        for obj, name, effect in ((bases.time, "sleep", None),
                                  (bases.urllib.request, "build_opener", AssertionError("Réseau interdit"))):
            guard = patch.object(obj, name, side_effect=effect)
            guard.start()
            self.addCleanup(guard.stop)

    def update(self, mode, reader, games=None):
        return bases.refresh(self.out, games if games is not None else [self.game], mode,
                             lambda: False, self.log.append, reader=reader)

    def test_public_fields_and_devices(self):
        valid = report()
        row = bases.compact(valid)
        self.assertEqual(row["model"], "8 Go")
        self.assertEqual(row["date"], "2026-01-02")
        self.assertEqual(row["details"], ["Resolution = 1x", "Driver = Turnip"])
        self.assertNotIn("user", row)
        self.assertEqual(bases.compact(report(None))["model"], "RAM non précisée")
        device = valid["device"]
        rejected = [report("12 GB"), report(status="PENDING"), report(id="../rapport.html")]
        for change in ({"modelName": "Pocket 5"}, {"modelName": "Pocket 6 12GB"},
                       {"brand": {"name": "Autre"}}, {"soc": {"name": "Snapdragon 8 Gen 1"}}):
            rejected.append(report(device=dict(device, **change)))
        for item in rejected:
            self.assertIsNone(bases.compact(item))

    def test_community_offline_and_pagination(self):
        calls = []
        def read(url, cap):
            self.assertGreater(cap, 0)
            method, query = url.split("?", 1)
            params = json.loads(parse_qs(query)["input"][0])["json"]
            calls.append((method, params))
            if method == bases.ER+"devices.get":
                self.assertEqual(params, {"search": "Pocket 6", "limit": 20})
                return rpc({"devices": [
                    {"brandName": "Retroid", "id": "device-01", "modelName": "Pocket 6"},
                    {"brandName": "Retroid", "id": "device-02", "modelName": "Pocket 5"},
                    {"brandName": "Autre", "id": "device-03", "modelName": "Pocket 6"},
                ]})
            self.assertEqual(method, bases.ER+"listings.get")
            self.assertEqual(params, {"deviceIds": ["device-01"], "page": len(calls)-1,
                                      "limit": 50, "includeCustomFieldValues": True})
            first = params["page"] == 1
            rows = ([report(), report(status="PENDING"), None, {}] if first else
                    [report(), report("12 GB", id="rapport-002"), report(None, id="rapport-003")])
            return rpc({"listings": rows, "pagination": {"hasNextPage": first}})
        self.assertEqual(self.update("communaute", read), 2)
        self.assertEqual(len(calls), 3)
        cache = bases.Cache(self.out, [self.game], self.log.append)
        matches = bases.er_matches(cache.er, self.game, "Eden")
        self.assertEqual([x["id"] for x in matches], ["rapport-001", "rapport-003"])
        data = (self.folder/"rp6.json").read_text(encoding="utf-8")
        for excluded in ("champ à exclure", "/storage", "texte libre", "example.invalid"):
            self.assertNotIn(excluded, data)

    def test_bad_community_response_keeps_cache(self):
        cache = self.folder/"rp6.json"
        cache.write_bytes(b"[]")
        with self.assertRaises(ValueError):
            self.update("communaute", lambda *_: rpc({"devices": []}))
        self.assertEqual(cache.read_bytes(), b"[]")
        cache.write_bytes(b"{")
        self.assertEqual(bases.Cache(self.out, [], self.log.append).er, [])
        self.assertTrue(self.log)

    def test_exact_match_only_and_limit(self):
        row = bases.compact(report())
        for game in (dict(self.game, title="Démo 2"), dict(self.game, system="ps2"),
                     dict(self.game, kind="complément"), dict(self.game, system="xbox")):
            self.assertFalse(bases.er_matches([row], game, "Eden"))
        self.assertFalse(bases.er_matches([row], self.game, "Autre"))
        for field in ("id", "label", "date", "details"):
            broken = row.copy()
            del broken[field]
            self.assertFalse(bases.er_matches([broken], self.game, "Eden"))
        self.assertFalse(bases.er_matches([dict(row, id="../abcde")], self.game, "Eden"))
        rows = [dict(row, date=f"2026-01-0{i}", id=f"rapport-00{i}") for i in range(1, 5)]
        rows.extend([dict(row, date="2026-01-07", model="RAM non précisée"), {}, None])
        self.assertEqual([x["date"] for x in bases.er_matches(rows, self.game, "EDEN")],
                         ["2026-01-04", "2026-01-03", "2026-01-02"])

    def test_yaml_subset_and_selection(self):
        p = self.folder/"gamedb.yaml"
        p.write_text("""ABCD-12345:
  name: "Essai"
  traits:
    - DisableFeature
  gameFixes:
    - SpecialFix  # commentaire
  gsHWFixes:
    mode: 2
  metadata:
    maxPlayers: 4
    multitap: true
  autre:
    - Ignore
ABCD-67890:
  name: "Hors sélection"
  traits:
    - Ignore
""", encoding="utf-8-sig")
        games = [{"system":"ps1", "gid":"ABCD-12345"}]
        cache = bases.Cache(self.out, games, self.log.append)
        self.assertEqual(cache.db["ps1"], {"ABCD-12345": {
            "name": "Essai", "flags": {"DisableFeature", "SpecialFix", "mode"},
            "players": 4, "tap": True,
        }})
        self.assertFalse(cache.db["ps2"])
        self.assertFalse(bases.sony_entries(p, set()))

    def test_catalogue_size_and_fingerprint(self):
        payload = "".join(f'ABCD-{i:05d}:\n  name: Essai\n' for i in range(510)).encode()
        (self.folder/"compat.ini").write_bytes(b"previous")
        (self.folder/"gamedb.yaml").write_bytes(b"previous")
        def read(url, cap):
            self.assertLess(len(payload), cap)
            if url == bases.ppsspp_data.DOWNLOAD_URL:
                return b"[Example]\nABCD12345 = true\n"
            return payload if url.endswith("/GameIndex.yaml") else b"ABCD-00001:\n  name: Test\n"
        self.assertEqual(self.update("catalogues", read), 1)
        self.assertEqual((self.folder/"GameIndex.yaml").read_bytes(), payload)
        for filename in ("gamedb.yaml", "compat.ini"):
            self.assertEqual((self.folder/filename).read_bytes(), b"previous")

    def test_dolphin_downloads_only_ids_and_handles_absence(self):
        urls = []
        def read(url, cap):
            urls.append(url)
            if url.endswith("/G.ini"):
                raise HTTPError(url, 404, "absent", None, None)
            return b"[Core]\nCPUThread = False\n"
        game = dict(self.game, system="gc", gid="GMAP01", revision=0)
        self.assertEqual(self.update("dolphin", read, [game, game, self.game, dict(game, gid="../x")]), 3)
        self.assertEqual(set(urls), {bases.DOLPHIN + f + ".ini" for f in ("G","GMA","GMAP01","GMAP01r0")})
        self.assertEqual(len(urls), 4)
        self.assertTrue((self.folder/"GameSettings/GMAP01r0.ini").is_file())

    def test_fetch_scheme_host_and_response_size(self):
        for url in ("http://www.emuready.com/a", "https://www.emuready.com.example.invalid/a",
                    "https://www.emuready.com@example.invalid", "file:///test"):
            with self.assertRaises(ValueError):
                bases.fetch(url, 10)
        with patch.object(bases.urllib.request, "build_opener") as fake:
            for data in (b"", b"binary\0", b"01234567890"):
                fake.return_value.open.return_value = io.BytesIO(data)
                with self.assertRaises(ValueError):
                    bases.fetch(bases.ER, 10)
            fake.return_value.open.return_value = io.BytesIO(b"0123456789")
            self.assertEqual(bases.fetch(bases.ER, 10), b"0123456789")

    def test_stop_before_contact_and_safe_output(self):
        for mode in ("communaute", "catalogues"):
            with self.assertRaises(InterruptedError):
                bases.refresh(self.out, [], mode, lambda: True, self.log.append,
                              reader=lambda *_: self.fail("Aucune requête admise après annulation"))
        with self.assertRaises(ValueError):
            bases.put(self.folder, "../../echappe", b"Non")
        self.assertFalse((self.out.parent/"echappe").exists())


if __name__ == "__main__":
    unittest.main()
