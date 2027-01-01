"""Join a private seven-emulator report to explicit, per-image RomM mappings.

The report is descriptive data. Never open a path, run a program or connect to a
server it mentions. Android still has to recheck the selected file and qualify
the game locally. No PC result can grant that qualification.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path, PureWindowsPath
import re
import unicodedata


MAP_SCHEMA = "companion-kiosk-map-1"
SCHEMA = "companion-kiosk-1"
PACKAGES = {
    "gamecube": ("org.dolphinemu.dolphinemu",),
    "wii": ("org.dolphinemu.dolphinemu",),
    "psp": ("org.ppsspp.ppsspp", "org.ppsspp.ppssppgold"),
    "3ds": ("org.azahar_emu.azahar", "io.github.lime3ds.android", "org.citra.citra_emu"),
    "wiiu": ("info.cemu.cemu",),
    "switch": ("dev.eden.eden_emulator",),
    "ps2": ("xyz.aethersx2.android", "xyz.aethersx2.tturnip", "xyz.aethersx2.cturnip"),
    "ps3": ("aenu.aps3e",),
}
# An eligible file is a complete image, never an installer, track descriptor,
# RPX or EBOOT digest from a directory. Dolphin reports do not identify a console.
FORMATS = {
    "Dolphin": (("gamecube", "wii"), {"iso", "gcm", "rvz", "wia", "gcz", "wbfs", "ciso"}),
    "PPSSPP": (("psp",), {"iso", "cso"}),
    "Azahar": (("3ds",), {"3ds", "cci", "cxi"}),
    "Cemu": (("wiiu",), {"wua", "wux", "wud"}),
    "Eden": (("switch",), {"nsp", "xci"}),
    "PCSX2": (("ps2",), {"iso", "bin", "img", "cso"}),
    "RPCS3": (("ps3",), {"iso"}),
}
SHA256 = re.compile("[0-9a-f]{64}")


class Invalid(ValueError):
    """A validation error that never echoes private input values."""

    def __init__(self, fr, en):
        self.fr = fr
        super().__init__(en)


def _object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise Invalid("Clé JSON en double.", "Duplicate JSON key.")
    return result


def read(path):
    with Path(path).open("rb") as stream:
        limit = 32 * 1024**2
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise Invalid("Fichier JSON trop volumineux.", "JSON file too large.")
    try:
        return json.loads(data.decode("utf-8-sig"), object_pairs_hook=_object)
    except (ValueError, RecursionError):
        raise Invalid("Fichier JSON invalide.", "Invalid JSON file.") from None


def write(path, data):
    """Create a new document. Never overwrite an audit, game or previous export."""
    path = Path(path)
    if path.suffix.casefold() != ".json":
        raise Invalid("Choisis un fichier .json.", "Choose a .json file.")
    encoded = (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(encoded)


def _text(value, pattern):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _number(value, minimum, maximum):
    return type(value) is int and minimum <= value <= maximum


def _printable(value):
    return isinstance(value, str) and all(unicodedata.category(c) not in {"Cc", "Cf", "Cs", "Zl", "Zp"}
                                         for c in value)


@dataclass(frozen=True)
class Image:
    sha256: str
    size: int
    engine: str
    source: str  # Local display only. Never copy into a title, mapping or catalog.

    @property
    def platforms(self):
        return FORMATS[self.engine][0]

    def blank(self):
        return dict(sha256=self.sha256, romm_id=None, edition_id="", title="",
                    platform=self.platforms[0] if len(self.platforms) == 1 else "",
                    emulator=PACKAGES[self.platforms[0]][0], min_age=None, parent_allowed=False)


def _image(row):
    engine, source, member = row.get("emulator"), row.get("source"), row.get("member")
    digest, size = row.get("image_sha256"), row.get("size")
    if (row.get("status") != "ok" or row.get("archive_warning") is not False
            or row.get("nkit") is not False or not isinstance(engine, str) or engine not in FORMATS
            or not source or not _printable(source) or not _printable(member)
            or not _number(size, 1, 64 * 1024**3) or not _text(digest, SHA256)
            or not _text(row.get("source_sha256"), SHA256)):
        return None
    archived = PureWindowsPath(source).suffix.lower() in {".7z", ".zip"}
    if archived:
        if not member or row.get("extraction") != "ok":
            return None
    elif member or row.get("source_sha256") != digest:
        return None
    path = PureWindowsPath(member or source)
    ext = path.suffix[1:].lower()
    if path.name.casefold() == "eboot.bin" or ext not in FORMATS[engine][1]:
        return None
    if engine == "Dolphin":
        if not _text(row.get("sha1"), r"[0-9a-fA-F]{40}"):
            return None
    elif row.get("structure") != "ok" or row.get("kind") != ext.upper():
        return None
    return Image(digest, size, engine, f"{source} → {member}" if member else source)


def candidates(report):
    """Index by exact file bytes. Repeated copies count only once."""
    rows = report.get("rows") if isinstance(report, dict) else None
    if (not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows)
            or report.get("cancelled") is not False or type(report.get("requested")) is not int
            or report["requested"] != len(rows)):
        raise Invalid("Choisis le report.json d’un lot terminé.", "Choose report.json from a completed batch.")
    found = {}
    for row in rows:
        image = _image(row)
        if image:
            previous = found.setdefault(image.sha256, image)
            if (previous.engine, previous.size) != (image.engine, image.size):
                raise Invalid("Empreinte ambiguë.", "Conflicting evidence for the same SHA-256.")
    if not found:
        raise Invalid("Aucune image complète admissible. Vérifie le rapport des sept émulateurs.",
                      "No eligible complete images. Check the seven-emulator report.")
    return found


def _server(server):
    if not _text(server, r"[a-zA-Z0-9_-]{1,48}"):
        raise Invalid("Alias du serveur invalide. Utilise 1 à 48 lettres ASCII, chiffres, - ou _.",
                      "Invalid server alias. Use 1–48 ASCII letters, digits, - or _.")
    return server


def template(images, server):
    return dict(schema=MAP_SCHEMA, server=_server(server), games=[i.blank() for i in images.values()])


def _title(value):
    return (_printable(value) and 1 <= len(value) <= 96 and value.strip() == value
            and "/" not in value and "\\" not in value)


def catalog(images, mapping):
    """Use only the allowlisted fields. No name matching and no trusted visibility flag."""
    if (not isinstance(mapping, dict) or set(mapping) != {"schema", "server", "games"}
            or mapping["schema"] != MAP_SCHEMA or not isinstance(mapping["games"], list)):
        raise Invalid("Fichier de correspondance Kiosk invalide.", "Invalid Kiosk mapping file.")
    server = _server(mapping["server"])
    games, hashes, ids, editions = [], set(), set(), set()
    for index, item in enumerate(mapping["games"], 1):
        def check(ok, field):
            if not ok:
                raise Invalid(f"Entrée {index} · Vérifie {field}, valeur invalide ou en double.",
                              f"Entry {index} · Check {field}, invalid or duplicate value.")

        check(isinstance(item, dict), "JSON")
        sha = item.get("sha256")
        check(_text(sha, SHA256) and sha in images and sha not in hashes, "SHA-256")
        hashes.add(sha)
        image = images[sha]
        blank = image.blank()
        check(item.keys() == blank.keys(), "JSON")
        check(type(item["parent_allowed"]) is bool, "parent_allowed")
        if item == blank:
            continue
        rid, eid, title = item["romm_id"], item["edition_id"], item["title"]
        platform, emulator, age = item["platform"], item["emulator"], item["min_age"]
        check(_number(rid, 1, 2147483647) and rid not in ids, "romm_id")
        check(platform in image.platforms, "platform")
        check(emulator in PACKAGES[platform], "emulator")
        check(_text(eid, r"[A-Za-z0-9._-]{1,96}") and (platform, eid) not in editions, "edition_id")
        check(_title(title), "title")
        check(age is None or _number(age, 0, 18), "min_age")
        ids.add(rid)
        editions.add((platform, eid))
        games.append(dict(romm_id=rid, platform=platform, edition_id=eid, title=title, min_age=age,
                          parent_allowed=item["parent_allowed"], size_bytes=image.size,
                          sha256=image.sha256, emulator=emulator))
    if not 1 <= len(games) <= 500:
        raise Invalid("Renseigne de 1 à 500 éditions.", "Map between 1 and 500 editions.")
    return dict(schema=SCHEMA, server=server, games=games)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    form = commands.add_parser("template", help="Create a blank parent mapping from an audit")
    form.add_argument("report", type=Path)
    form.add_argument("mapping", type=Path)
    form.add_argument("--server", required=True, help="Local alias only, e.g. maison")
    export = commands.add_parser("export", help="Write an offline Android catalog")
    export.add_argument("report", type=Path)
    export.add_argument("mapping", type=Path)
    export.add_argument("output", type=Path)
    args = parser.parse_args(argv)
    try:
        images = candidates(read(args.report))
        if args.action == "template":
            write(args.mapping, template(images, args.server))
            print(f"{len(images)} eligible images. Fill chosen entries, leave others untouched.")
        else:
            data = catalog(images, read(args.mapping))
            write(args.output, data)
            print(f"{len(data['games'])} mapped editions. Device validation still required.")
    except (OSError, Invalid) as issue:
        parser.error(str(issue))


if __name__ == "__main__":
    main()
