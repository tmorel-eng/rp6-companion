"""Private, offline game shelves. Child exports are filtered before serialization."""
from __future__ import annotations

import base64
from collections import Counter
import hashlib
from html import escape
import json
import os
from pathlib import Path
import re
import uuid

import conseils
import i18n
import identification as ids
import retroid_audit as r

MAX_IMAGE = 2 * 1024**2
MAX_ALBUM = 48 * 1024**2
VALIDATED = "Validé à la main"


def _file(out, name):
    path = Path(out) / "shelf" / name
    r.safe_output(Path(out), path)
    return path


def _write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(uuid.uuid4().hex + ".tmp")
    try:
        with tmp.open("xb") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def _key(g):
    key = g["game_key"]
    if not re.fullmatch("[a-f0-9]{32}", key):
        raise ValueError("Invalid game key")
    return key


def preferences(out, g):
    path = _file(out, _key(g) + ".json")
    if not path.exists():
        return {}
    if not path.is_file() or path.stat().st_size > 2048:
        raise ValueError("Invalid shelf settings")
    d = json.loads(path.read_bytes())
    if not isinstance(d, dict) or d.get("schema") != 1:
        raise ValueError("Invalid shelf settings")
    return d


def _image(raw, lang):
    if len(raw) <= MAX_IMAGE:
        if raw.startswith(b"\x89PNG\r\n\x1a\n") and raw[12:16] == b"IHDR":
            return "png"
        if raw.startswith(b"\xff\xd8\xff") and raw.endswith(b"\xff\xd9"):
            return "jpeg"
    raise ValueError("Choisis un PNG ou JPEG de 2 Mio maximum." if lang == "fr"
                     else "Choose a PNG or JPEG up to 2 MiB.")


def _approval(out, g, history):
    # Re-read local evidence. Never trust a status copied from a report or the UI.
    if (g.get("kind") or g.get("origin") not in {"USB", "PC"} or g["system"] in {"?", "switch2"}
            or ids.is_extra(g["system"], g["gid"]) or g.get("status") != VALIDATED):
        return ""
    if (Path(out) / "collection" / (g["origin"] + ".empty")).exists():
        return ""
    records = history.get(_key(g), [])
    latest = next((stamp for stamp, kind, _ in records if kind == "manuel"), None)
    if latest is None or sum(stamp == latest for stamp, _, _ in records) != 1:
        return ""
    verified = dict(g)
    conseils.personalise(verified, records)
    if verified["status"] != VALIDATED or verified["gid"] != g["gid"]:
        return ""
    stamp, manual = next((stamp, data) for stamp, kind, data in records if kind == "manuel")
    # Bind approval to a particular test. A re-test or another copy needs a new opt-in.
    return ids.hashkey("shelf-1", _key(g), g["system"], g["gid"], g["path"], g["title"],
                       g["origin"], stamp, json.dumps(manual, sort_keys=True))


def flags(out, g, history=None):
    pref = preferences(out, g)
    token = _approval(out, g, conseils.records(out) if history is None else history)
    return dict(favorite=pref.get("favorite") is True, eligible=bool(token),
                approved=bool(token and pref.get("approved") == token), cover=pref.get("cover", ""))


def configure(out, g, *, favorite, approved, cover=None, lang="en"):
    """None keeps the cover, an empty string removes it, a user-picked path imports it."""
    pref = preferences(out, g)
    token = _approval(out, g, conseils.records(out)) if approved else ""
    if approved and not token:
        raise ValueError("Valide d’abord cette édition en jeu, puis actualise la fiche." if lang == "fr"
                         else "Verify this edition in game first, then refresh its settings.")
    digest = pref.get("cover", "") if cover is None else ""
    if cover:
        path = Path(cover)
        if not path.is_file() or r.linked(path):
            raise ValueError("Jaquette inaccessible." if lang == "fr" else "Cannot read cover image.")
        with path.open("rb") as f:
            raw = f.read(MAX_IMAGE + 1)
        _image(raw, lang)
        digest = hashlib.sha256(raw).hexdigest()
        _write(_file(out, digest + ".img"), raw)
    invalidate(out)
    _write(_file(out, _key(g) + ".json"), json.dumps(dict(
        schema=1, favorite=bool(favorite), approved=token, cover=digest)).encode())


def _cover(out, digest, lang, remaining):
    if not isinstance(digest, str) or not re.fullmatch("[a-f0-9]{64}", digest):
        return "", 0
    try:
        with _file(out, digest + ".img").open("rb") as f:
            raw = f.read(min(MAX_IMAGE, remaining) + 1)
        if len(raw) > remaining or hashlib.sha256(raw).hexdigest() != digest:
            return "", 0
        mime = _image(raw, lang)
        return "data:image/" + mime + ";base64," + base64.b64encode(raw).decode("ascii"), len(raw)
    except (OSError, ValueError):
        return "", 0


def entries(out, games, *, kids=False, demo=False, lang="en", stop=lambda: False):
    if demo:
        import atelier
        if [g["game_key"] for g in games] != [g["game_key"] for g in atelier.example()]:
            raise ValueError("Invalid demo dataset")
    history = {} if demo else conseils.records(out)
    counts = Counter(_key(g) for g in games)
    remaining = MAX_ALBUM
    result = []
    for index, g in enumerate(games):
        if stop():
            raise InterruptedError()
        if g["kind"] == "complément":
            continue
        if demo:
            pref = dict(favorite=index in (1, 4), approved=kids and index in (1, 4), cover="")
        else:
            pref = flags(out, g, history)
        if kids and (not pref["approved"] or counts[_key(g)] != 1):
            continue
        # A family export must never contain a cover's EXIF or an embedded thumbnail.
        image, used = ("", 0) if kids else _cover(out, pref["cover"], lang, remaining)
        remaining -= used
        row = dict(title=g["title"], system=i18n.text(g["console"], lang), image=image,
                   favorite=pref["favorite"])
        if not kids:
            fmt = "FOLDER" if lang == "en" and g["format"] == "DOSSIER" else g["format"]
            row.update(status=i18n.text(g["status"], lang), fmt=fmt,
                       emulator=i18n.text(g["emu"], lang), origin=g.get("origin", ""),
                       rank={VALIDATED:0, "À tester":1, "À identifier":2, "À revoir":3, "Incident":4}.get(g["status"], 3),
                       approved=pref["approved"] and counts[_key(g)] == 1, index=index)
        result.append(row)
    return sorted(result, key=lambda x: (not x["favorite"], x["title"].casefold()))


def export(out, games, *, kids=False, demo=False, lang="en", report=None, stop=lambda:False):
    if lang not in {"fr", "en"}:
        raise ValueError("Unsupported language")
    rows = entries(out, games, kids=kids, demo=demo, lang=lang, stop=stop)
    name = ("demo-" if demo else "") + ("kids" if kids else "gallery") + "-" + lang + ".html"
    path = Path(out) / name
    r.safe_output(Path(out), path)
    if path.exists() and (not path.is_file() or not _owned(path)):
        raise ValueError("Un autre fichier porte ce nom." if lang == "fr" else "A different file uses this name.")
    link = ""
    if (not kids and report and Path(report).parent.resolve() == Path(out).resolve()
            and re.fullmatch(r"(?:exemple|conseils)-[a-zA-Z0-9_-]+\.html", Path(report).name)):
        link = Path(report).name
    data = page(rows, lang, kids, demo, link)
    if stop():
        raise InterruptedError()
    _write(path, data.encode("utf-8"))
    return path


MARKER = "<!doctype html><!-- RP6 shelf 1 -->"


def _owned(path):
    with path.open("rb") as f:
        return f.read(len(MARKER)) == MARKER.encode()


def invalidate(out):
    """Clear generated local child snapshots when their evidence changes. No files deleted."""
    for lang in ("fr", "en"):
        path = Path(out) / ("kids-" + lang + ".html")
        r.safe_output(Path(out), path)
        if path.is_file() and _owned(path):
            _write(path, page([], lang, True, False, "").encode("utf-8"))


def page(rows, lang, kids, demo, link):
    fr = lang == "fr"
    def t(en, french):
        return french if fr else en

    title = t("My games", "Mes jeux") if kids else t("Game library", "Bibliothèque de jeux")
    subtitle = t("Choose a game to see its console.", "Choisis un jeu pour voir sa console.") if kids else t(
        "Choose a game to view its settings. Edit covers and favorites in Companion.",
        "Choisis un jeu pour voir ses réglages. Modifie les jaquettes et favoris dans Companion.")
    if not kids and not link:
        subtitle = t("Choose a game to view its details.", "Choisis un jeu pour voir sa fiche.")
    if demo:
        subtitle = t("Demo • Sample games only. No device tests.", "Démo • Jeux fictivement présents. Aucun essai sur console.")
    art = []
    consoles = set()
    for i, row in enumerate(rows):
        system, name = escape(row["system"]), escape(row["title"])
        consoles.add(system)
        favorite = int(row["favorite"])
        rank = row.get("rank", 0)
        initials = escape("".join(w[0] for w in row["title"].split()[:3]).upper())
        color = sum(map(ord, row["title"])) % 6
        cover = f'<span class="monogram">{initials}</span>'
        if row["image"]:
            cover = f'<img alt="" loading="lazy" src="{row["image"]}">'
        star = '<span class="star" aria-label="'+t("Favorite", "Favori")+'">★</span>' if favorite else ""
        meta = details = ""
        if not kids:
            meta = f'<span class="status r{rank}">{escape(row["status"])}</span>'
            details = " · ".join(escape(row[k]) for k in ("fmt", "origin", "emulator") if row[k])
            if row["approved"]:
                details += t(" · Kids", " · Enfant")
        elif row["favorite"]:
            meta = '<span class="status r0">'+t("Favorite", "Favori")+'</span>'
        action = f'href="{link}#fiche-{row["index"]}"' if link else 'type="button"'
        tag = "a" if link else "button"
        art.append(f'<{tag} class="tile" {action} data-rank="{rank}" data-fav="{favorite}" data-order="{i}">'
                   f'<span class="poster c{color}">{cover}{star}<span class="console">{system}</span></span>'
                   f'<strong>{name}</strong>{meta}<span class="meta">{details}</span></{tag}>')
    options = "".join(f'<option>{s}</option>' for s in sorted(consoles))
    sort = "" if kids else '<option value="rank">'+t("Compatibility", "Compatibilité")+'</option>'
    empty = t("No games to show.", "Aucun jeu à afficher.")
    if kids and not rows:
        empty = t("No approved games yet. Ask a parent to refresh this shelf.",
                  "Aucun jeu approuvé pour le moment. Demande à un parent de mettre à jour cette sélection.")
    return f'''{MARKER}
<html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'">
<title>{title} · RP6</title><style>{STYLE}</style></head>
<body><main><header><span class="logo">RP6</span> <b>COMPANION</b><output id="count" aria-live="polite"></output></header>
<h1>{title}</h1><p>{subtitle}</p>
<nav><input id="q" type="search" aria-label="{t('Search','Recherche')}" placeholder="{t('Search by title…','Rechercher un titre…')}">
<select id="console" aria-label="Console"><option value="">{t("All systems", "Toutes les consoles")}</option>{options}</select>
<select id="sort" aria-label="{t('Sort','Trier')}"><option value="fav">{t("Favorites first", "Favoris en tête")}</option>
<option value="az">A – Z</option>{sort}</select><button id="only" aria-pressed="false">★ {t("Favorites", "Favoris")}</button></nav>
<section id="games">{"".join(art)}</section><p id="empty" {('hidden' if rows else '')}>{empty}</p>
<dialog id="detail"><form method="dialog"><button autofocus>{t("Close","Fermer")}</button></form>
<h2></h2><p></p></dialog></main><script>{SCRIPT}</script></body></html>'''


STYLE = """
*{box-sizing:border-box}[hidden]{display:none!important}body{margin:0;color:#f5f7fb;background:#10172a;font:16px/1.45 'Segoe UI',system-ui,sans-serif}
main{width:min(1200px,93%);margin:auto;padding:28px 0 64px}header{display:flex;align-items:center;gap:12px}
header b{font-size:.77rem;letter-spacing:.18em}.logo{background:#96f0d7;color:#10243a;border-radius:8px;
font-size:1.04rem;letter-spacing:-.04em;font-weight:900;padding:6px 10px}output{margin-left:auto;font-variant-numeric:tabular-nums}
h1{font-size:clamp(2rem,4vw,3rem);margin:26px 0 0;letter-spacing:-.045em}p{margin:5px 0 24px;color:#bccce3}
nav{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:24px}input,button,select{font:inherit;
border:1px solid #485675;background:#1a253e;border-radius:12px;padding:10px 15px;color:inherit;min-width:0;max-width:100%}
button,select{cursor:pointer}input{flex:1 1 270px}input::placeholder{color:#b4c3db}button[aria-pressed=true]{color:#10243a;background:#ffe699}
section{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(204px,100%),1fr));gap:22px 16px;align-items:stretch}
.tile{display:flex;flex-direction:column;align-items:flex-start;text-decoration:none;background:#1a253e;padding:0 0 15px;
border-radius:16px;border:1px solid #2e3c56;color:inherit;overflow:hidden;text-align:left;overflow-wrap:anywhere;min-width:0}
.tile:hover{background:#26334e}*:focus-visible{outline:3px solid #96f0d7;outline-offset:3px}
.poster{position:relative;display:grid;isolation:isolate;overflow:hidden;place-items:center;aspect-ratio:1.16;width:100%;
background:linear-gradient(125deg,var(--light),var(--dark));color:white}
.poster:before,.poster:after{content:'';position:absolute;border:14px solid #ffffff36;width:75%;aspect-ratio:1;
border-radius:28%;transform:rotate(36deg);z-index:-1;left:-42%;top:13%}.poster:after{inset:-56% -16% auto auto;border-radius:50%}
.c0{--light:#419b9d;--dark:#11466c}.c1{--light:#766bd3;--dark:#392875}.c2{--light:#d46951;--dark:#8b2f48}
.c3{--light:#be8b31;--dark:#994822}.c4{--light:#4299d5;--dark:#234199}.c5{--light:#379b74;--dark:#10524b}
.monogram{font-size:clamp(2.4rem,5vw,4.2rem);font-weight:900;letter-spacing:-.055em;transform:rotate(-7deg);text-shadow:0 5px #0f172a44}
img{position:absolute;height:100%;width:100%;object-fit:contain;background:#111b31}
.console,.star{color:#fff;background:#10172ae6;padding:4px 10px;position:absolute;border-radius:8px;font-weight:650;font-size:.81rem}
.console{left:10px;bottom:10px}.star{color:#ffdc76;right:9px;top:8px;font-size:1.08rem}
strong,.meta,.status{margin:12px 14px 0}strong{font-size:1.07rem;line-height:1.22}.meta,.status{font-size:.84rem;color:#c6d6ee}
.meta{margin-top:5px}.meta:empty{display:none}.r0{color:#91f0ce}.r3,.r2{color:#ffd47b}.r4{color:#ffadae}
dialog{background:#1a253e;color:white;border:1px solid #667798;padding:22px;max-width:min(90%,460px);
overflow-wrap:anywhere;border-radius:20px}dialog::backdrop{background:#0009}form{text-align:right}
@media(max-width:510px){section{grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}nav>*{flex:1 1 auto}
strong,.meta,.status{margin-left:10px;margin-right:10px}strong{font-size:1rem}main{padding-top:16px}}
"""

SCRIPT = """
const $ = id => document.getElementById(id);
const grid = $('games'), items = Array.from(grid.children);
const normalize = s => s.normalize('NFD').replace(/[\\u0300-\\u036f]/g,'').toLowerCase();
const text = (el,selector) => el.querySelector(selector).textContent;
const title = el => text(el,'strong');
function update(){
  const order = $('sort').value, q = normalize($('q').value.trim()), system = $('console').value;
  const fav = $('only').getAttribute('aria-pressed') === 'true';
  let n = 0;
  items.sort((a,b) => (order === 'rank' ? a.dataset.rank - b.dataset.rank :
                       order === 'fav' ? b.dataset.fav - a.dataset.fav : 0)
    || title(a).localeCompare(title(b)) || a.dataset.order - b.dataset.order);
  for (const tile of items) {
    tile.hidden = Boolean((fav && tile.dataset.fav === '0') ||
       (system && text(tile,'.console') !== system) || !normalize(title(tile)).includes(q));
    if(!tile.hidden) n++;
    grid.append(tile);
  }
  $('count').textContent = n + ' / ' + items.length;
  $('empty').hidden = n > 0;
}
$('only').onclick = () => {
  $('only').setAttribute('aria-pressed',String($('only').getAttribute('aria-pressed') !== 'true'));
  update();
};
$('q').oninput = $('console').onchange = $('sort').onchange = update;
for (const el of items) {
  if(el.tagName === 'BUTTON') el.onclick = () => {
    const d = $('detail');
    d.querySelector('h2').textContent = title(el);
    d.querySelector('p').textContent = [text(el,'.console'),text(el,'.meta')].filter(Boolean).join(' · ');
    d.showModal();
  };
}
grid.onkeydown = event => {
  const tiles = Array.from(grid.children).filter(el => !el.hidden);
  const i = tiles.indexOf(event.target);
  if(i<0) return;
  const columns = tiles.filter(el=>el.offsetTop===tiles[0].offsetTop).length;
  const step = {ArrowUp:-columns,ArrowDown:columns,ArrowLeft:-1,ArrowRight:1}[event.key];
  if(step){ event.preventDefault(); tiles[Math.max(0,Math.min(tiles.length-1,i+step))].focus(); }
};
update();
"""
