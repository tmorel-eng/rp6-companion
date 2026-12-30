"""Rapport de réglages autonome. Écrire le résultat de render() en UTF-8.

Les données sont insérées dans le HTML après échappement, jamais dans le JS
ou le CSS. Le document reste lisible quand les scripts sont désactivés.
"""
from __future__ import annotations

import i18n
import base64
import hashlib
import html
import re
from urllib.parse import urlsplit


def _text(value) -> str:
    """Conserve accents et retours à la ligne, retire contrôles et surcharges bidi."""
    text = "" if value is None else str(value)
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069\ud800-\udfff]", "", text)


def _h(value) -> str:
    return html.escape(_text(value), quote=True)


def _values(items):
    return [v for v in items if v is not None] if isinstance(items, (list, tuple)) else []


def _source(value, full=False, lang="fr") -> str:
    """Uniquement HTTPS explicite, sans identifiants, IP, port ou nom ambigu."""
    if not isinstance(value, str) or not 1 <= len(value) <= 4096:
        return ""
    if not value.startswith("https://") or re.search(r"""[\s\x00-\x1f\x7f-\x9f\\<>"'«»]""", value):
        return ""
    if _text(value) != value or re.search(r"%(?:0[0-9a-f]|1[0-9a-f]|7f|5c)", value, re.I):
        return ""
    try:
        split = urlsplit(value)
        host = split.hostname
    except ValueError:
        return ""
    if not host or split.netloc.lower() != host or len(host) > 253:
        return ""
    parts = host.split(".")
    if len(parts) < 2 or not re.fullmatch(r"[a-z]{2,63}", parts[-1]):
        return ""
    if parts[-1] in {"localhost", "local", "internal", "invalid", "test", "onion", "arpa"}:
        return ""
    if any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
           or label.startswith("xn--") for label in parts):
        return ""
    label = value if full else host
    return (f'<a class="source" href="{_h(value)}" target="_blank" rel="noopener noreferrer" '
            f'referrerpolicy="no-referrer">{_h(label)} <span aria-hidden="true">↗</span>'
            f'<span class="sr"> ({i18n.text("nouvel onglet",lang)})</span></a>' )


def _integrity(data: str) -> str:
    return base64.b64encode(hashlib.sha256(data.encode("utf-8")).digest()).decode("ascii")


def _options(records, key, initial):
    values = sorted({_text(g.get(key)) for g in records if g.get(key)}, key=str.casefold)
    options = "".join(f'<option value="{_h(v)}">{_h(v)}</option>' for v in values)
    return f'<option value="">{initial}</option>' + options


def _list(items, kind=""):
    entries = "".join(f"<li>{_h(v)}</li>" for v in _values(items) if _text(v).strip())
    return f'<ul class="{kind}">{entries}</ul>' if entries else ""


def _recommendation(row,lang):
    tr=lambda s:i18n.text(s,lang)
    action = _h(row.get("action") or tr("Vérifier"))
    setting = _h(row.get("setting") or tr("Réglage à préciser"))
    value = _h(row.get("value") or tr("À vérifier"))
    reason = _h(row.get("reason"))
    confidence = _h(row.get("confidence"))
    source = _source(row.get("source"),lang=lang)
    evidence = f"<span>{confidence}</span>" if confidence else ""
    if evidence or source:
        evidence = f'<div class="evidence">{evidence}{source}</div>'
    return (
        '<li class="advice">'
        f'<div class="action">{action}</div>'
        f'<div class="choice"><h4>{setting}</h4><p class="value">{value}</p>'
        + (f"<p>{reason}</p>" if reason else "") + evidence + "</div></li>"
    )


_TONES = {"Manually verified":"ok","Untested":"trial","Review needed":"review","Identification needed":"neutral","Add-on":"neutral","Validé à la main": "ok", "À tester": "trial", "À revoir": "review",
          "Incident": "alert", "À identifier": "neutral", "Complément": "neutral"}


def _version_links(rows,lang):
    """Liens locaux issus des seules conversions connues, sans fusion des essais."""
    unique = {}
    links = [[] for _ in rows]
    for i, row in enumerate(rows):
        key = row.get("game_key")
        if isinstance(key, str) and re.fullmatch("[0-9a-f]{32}", key):
            unique[key] = i if key not in unique else None

    def link(i, label):
        tr=lambda s:i18n.text(s,lang)
        fmt = _h(rows[i].get("format") or tr("Format inconnu"))
        status = _h(rows[i].get("status") or tr("À identifier"))
        return f'<a class="version" href="#fiche-{i}">{i18n.text(label,lang)} · {fmt} · {status}</a>'

    for i, row in enumerate(rows):
        source = row.get("source_game_key")
        key = row.get("game_key")
        if not isinstance(source, str) or not isinstance(key, str) or unique.get(key) != i:
            continue
        j = unique.get(source)
        if j is None or j == i or rows[j].get("source_game_key"):
            continue
        original = rows[j]
        if row.get("kind") or original.get("kind") or not row.get("gid"):
            continue
        if any(original.get(k) != row.get(k) for k in ("system", "gid", "revision")):
            continue
        links[i].append(link(j, "Voir l’original"))
        links[j].append(link(i, "Voir la copie convertie"))
    return ["".join(group) for group in links]


def _entry(game, index, versions, lang):
    tr=lambda s:i18n.text(s,lang)
    origin=_h(game.get("origin"))
    place=f" · {origin}" if origin else ""
    title = _h(game.get("title") or tr("Titre inconnu"))
    console = _h(game.get("console") or game.get("system") or tr("Console inconnue"))
    status = _h(game.get("status") or tr("À identifier"))
    emu = _h(game.get("emu") or tr("Émulateur à préciser"))
    fmt = _h(game.get("format") or tr("Format inconnu"))
    gid = _h(game.get("gid"))
    identity = _h(game.get("identity"))
    strategy = _h(game.get("strategy"))
    revision = game.get("revision")
    path = _h(game.get("path"))
    target = _h(game.get("proposed"))
    specific = game.get("specific") is True
    identity_line = f'<code>{gid}</code>' if gid else tr("Non identifié")
    if revision is not None and revision != "":
        identity_line += f' <span>· {tr("rév.")} {_h(revision)}</span>'
    if identity:
        identity_line += f'<small>{identity}</small>'
    badge = f'<span class="badge {_TONES.get(status, "neutral")}">{status}</span>'
    list_gid = f" · {gid}" if gid else ""
    title_flag = f'<span class="targeted">{tr("Par titre")}</span>' if specific else ""
    searchable = " ".join(_text(game.get(k)) for k in ("title", "console", "system", "gid", "emu",
                                                         "format", "path", "proposed", "status", "origin"))
    link = (
        f'<a class="game" href="#fiche-{index}" data-console="{_h(game.get("console"))}" '
        f'data-emu="{_h(game.get("emu"))}" data-status="{status}" data-specific="{int(specific)}" '
        f'data-origin="{origin}" data-search="{_h(searchable)}" aria-controls="fiche-{index}">'
        f'<span class="name">{title}</span>'
        f'<span class="mini">{console} · {fmt}{place}{list_gid}</span>'
        f'<span class="tagline">{badge}{title_flag}</span></a>'
    )
    choices = "".join(_recommendation(v,lang) for v in _values(game.get("recommendations")) if isinstance(v, dict))
    if choices:
        advice = f'<ol class="choices">{choices}</ol>'
    else:
        advice = f'<p class="muted">{tr("Aucun réglage particulier proposé pour cette entrée.")}</p>'
    notes = _list(game.get("notes"), "notes")
    history = _list(game.get("history"), "history")
    if history:
        history = f'<section><h3>{tr("Historique des essais")}</h3>'  + history + "</section>"
    files = ""
    if origin:
        files += f'<div><dt>{tr("Source")}</dt><dd>{origin} · {_h(game.get("inventory_date"))}</dd></div>'
    if path:
        files += f'<div><dt>{tr("Fichier recensé")}</dt><dd><code>{path}</code></dd></div>'
    if target and target != path:
        files += f'<div><dt>{tr("Cible proposée")}</dt><dd><code>{target}</code></dd></div>'
    if files:
        files = f'<details class="files"><summary>{tr("Fichiers et chemins")}</summary><dl>' + files + '</dl></details>'
    scope = "Conseils propres au titre" if specific else "Conseils généraux"
    if status in {"Complément","Add-on"}:
        scope = "Contenu complémentaire"
    scope=tr(scope)
    if strategy:
        scope += " · " + strategy
    sheet = (
        f'<article class="sheet" id="fiche-{index}" aria-labelledby="titre-{index}">'
        f'<div class="sheet-top"><span class="scope">{scope}</span>{badge}</div>'
        f'<h2 id="titre-{index}" tabindex="-1">{title}</h2>'
        '<dl class="facts">'
        f'<div><dt>{tr("Console")}</dt><dd>{console} · {fmt}{place}</dd></div>'
        f'<div><dt>{tr("Émulateur")}</dt><dd>{emu}</dd></div>'
        f'<div><dt>{tr("Identifiant")}</dt><dd>{identity_line}</dd></div></dl>'
        f'{versions}{files}{notes}{history}<section><h3>{tr("Réglages et vérifications")}</h3>{advice}</section>'
        f'<p class="footnote">{tr("Un lancement observé ne suffit pas à valider un jeu. Vérifie une partie, le son, les commandes, la sauvegarde et le rechargement sur la console.")}</p></article>'
    )
    return link, sheet


def render(games: list[dict], refs: list[str], generated: str, lang="fr") -> str:
    """Génère le rapport interactif sans modifier les enregistrements ni le disque."""
    if lang not in ("fr","en"): raise ValueError("Invalid language")
    tr=lambda s:i18n.text(s,lang)
    rows = [g for g in games if isinstance(g, dict)]
    versions = _version_links(rows,lang)
    pairs = [_entry(g, i, versions[i],lang) for i, g in enumerate(rows)]
    links = "".join(pair[0] for pair in pairs)
    sheets = "".join(pair[1] for pair in pairs)
    sources = {}
    for value in _values(refs):
        link = _source(value, full=True,lang=lang)
        if link:
            sources[link] = None
        elif isinstance(value, str) and value.strip() and not re.match(r"^\s*[A-Za-z][A-Za-z0-9+.-]*:", value):
            # Les étiquettes locales « nom de base • date » ne sont pas des URL.
            sources[_h(value)] = None
    refs_html = ""
    if sources:
        refs_html = (f'<details id="references"><summary>{tr("Sources générales")}</summary><ul>'
                     + "".join(f"<li>{link}</li>" for link in sources) + '</ul></details>')
    title_count = sum(g.get("specific") is True for g in rows)
    validated = sum(g.get("status") in {"Validé à la main","Manually verified"} for g in rows)
    incident = sum(g.get("status") == "Incident" for g in rows)
    counters = (("Entrées", len(rows)), ("Conseils par titre", title_count),
                ("Incidents", incident), ("Validés à la main", validated))
    metrics = "".join(f"<div><dt>{tr(label)}</dt><dd>{n}</dd></div>" for label, n in counters)
    empty = "Aucun résultat pour ces filtres." if rows else "Aucun jeu recensé dans cette analyse."
    no_results = '<p class="empty" id="empty"' + (" hidden" if rows else "") + f'>{tr(empty)}</p>'
    policy = (
        "default-src 'none'; base-uri 'none'; object-src 'none'; form-action 'none'; "
        f"script-src 'sha256-{_integrity(_SCRIPT)}'; style-src 'sha256-{_integrity(_STYLE)}'"
    )
    return f'''<!doctype html>
<html lang="{lang}"><head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>{tr("Réglages par jeu — Retroid Pocket 6 • 8 Go")}</title>
<style>{_STYLE}</style></head>
<body><a class="skip" href="#catalogue">{tr("Aller à la liste")}</a>
<div class="app">
<header>
<div class="hero">
<div><p class="device">Retroid Pocket 6 • {tr('8 Go')} <span>v3.1-dev</span></p>
<h1>{tr("Réglages par jeu")}</h1></div>
<div class="stamp"><span>{tr("Rapport local")} · {_h(generated)}</span>
<button id="print" type="button" class="js-only" hidden>{tr("Imprimer la fiche")}</button></div>
</div>
<dl class="counts" aria-label="{tr('Résumé de l’analyse complète')}">{metrics}</dl>
</header>
<div id="filters" hidden>
<label class="search"><span class="sr">{tr("Recherche dans la bibliothèque")}</span>
<input id="query" type="search" placeholder="{tr('Titre, identifiant, format…')}" autocomplete="off"></label>
<label><span class="sr">{tr("Console")}</span><select id="console">{_options(rows,"console",tr("Toutes les consoles"))}</select></label>
<label><span class="sr">{tr("Émulateur")}</span><select id="emu">{_options(rows,"emu",tr("Tous les émulateurs"))}</select></label>
<label><span class="sr">{tr("État du jeu")}</span><select id="status">{_options(rows,"status",tr("Tous les états"))}</select></label>
<label><span class="sr">{tr("Source")}</span><select id="origin">{_options(rows,"origin",tr("Toutes les sources"))}</select></label>
<label class="specific"><input type="checkbox" id="specific">{tr("Conseils par titre")}</label>
<button id="clear" type="button">{tr("Réinitialiser")}</button>
</div>
<noscript><p>{tr("JavaScript est désactivé. Choisis une entrée pour accéder à sa fiche ci-dessous.")}</p></noscript>
<div class="workspace">
<nav id="catalogue" aria-label="{tr('Bibliothèque')}" tabindex="-1">
<div class="nav-title"><strong>{tr("Bibliothèque")}</strong><span id="count" aria-live="polite">{len(rows)}</span></div>
<div class="games">{links}{no_results}</div>
{refs_html}</nav>
<main id="viewer" tabindex="-1" aria-label="{tr('Réglages du jeu sélectionné')}">
<button id="back" type="button" hidden>{tr("← Bibliothèque")}</button>
{sheets}<p id="blank" class="empty" hidden>{tr("Sélectionne un jeu dans la bibliothèque.")}</p>
</main></div>
</div>
<script>{_SCRIPT}</script>
</body></html>'''


_STYLE = """
:root{color-scheme:light;--navy:#132e45;--text:#18364b;--sub:#4c6577;--teal:#006856;--mint:#dff5ee;--border:#d8e2e8;--paper:#fff;--pale:#f4f8fa}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;background:#eaf0f3;color:var(--text);font:15px/1.48 system-ui,-apple-system,"Segoe UI",sans-serif}
button,input,select{font:inherit;color:inherit;min-width:0}
a{color:var(--teal);text-underline-offset:3px}
a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible,summary:focus-visible,[tabindex]:focus-visible{outline:3px solid #ca6511;outline-offset:2px}
button,select,input[type=search]{border:1px solid #bacbd5;background:white;border-radius:8px;min-height:42px;padding:8px 11px}
button,select,summary,input[type=checkbox]{cursor:pointer}
button{font-weight:650}
button:hover,select:hover{background:#edf6f6}
h1,h2,h3,h4,p,dl,dd,ol,ul{margin:0}
ol,ul{padding:0}
p,li,dd,a,code,h2,h4,span{overflow-wrap:anywhere}
code{font: .9em/1.45 ui-monospace,Consolas,monospace}
.sr,.skip:not(:focus){position:absolute;width:1px;height:1px;overflow:hidden;padding:0;clip-path:inset(50%);white-space:nowrap}
.skip:focus{position:absolute;z-index:10;left:1rem;top:1rem;padding:10px;background:white}
.app{width:min(1520px,100%);margin:0 auto;padding:18px;display:flex;flex-direction:column;gap:14px}
.js .app{height:100vh;height:100dvh}
header{background:var(--navy);color:white;border-radius:15px;overflow:hidden;flex-shrink:0}
.hero,.sheet-top,.nav-title,.tagline,.evidence,.stamp{display:flex;align-items:center;justify-content:space-between;gap:10px}
.hero{padding:19px 24px 16px}
.device{color:#8ce4cf;font-size:.81rem;font-weight:650;letter-spacing:.025em}
.device span{display:inline-block;margin-left:6px;border:1px solid #568091;color:#e3f3fa;font-size:.7rem;border-radius:5px;padding:0 6px}
h1{font-size:clamp(1.48rem,2.4vw,2rem);line-height:1.15;letter-spacing:-.035em;margin-top:3px}
.stamp{color:#cfdee8;font-size:.82rem;flex-wrap:wrap;justify-content:flex-end}
.stamp button{margin-left:10px;background:#22455f;color:#fff;border-color:#58758b}
.stamp button:hover{background:#33566f}
.stamp button:disabled{opacity:.55;cursor:default}
.counts{display:grid;grid-template-columns:repeat(4,1fr);background:#193b54}
.counts div{display:flex;flex-direction:row-reverse;align-items:center;justify-content:flex-end;gap:10px;padding:10px 24px;border-top:1px solid #38576d}
.counts div+div{border-left:1px solid #38576d}
.counts dt{font-size:.82rem;color:#deebf1}
.counts dd{font-size:1.3rem;font-weight:720;line-height:1.2;font-variant-numeric:tabular-nums}
.counts div:last-child dd{color:#97ead4}
#filters{display:grid;grid-template-columns:minmax(160px,1.7fr) repeat(4,minmax(95px,1fr)) auto auto;gap:8px;font-size:.86rem;align-items:center}
#filters label{min-width:0}
#filters select,#query{width:100%;text-overflow:ellipsis}
.specific{display:flex;align-items:center;gap:6px;padding:0 5px;line-height:1.2;cursor:pointer}
.specific input{accent-color:var(--teal);height:18px;width:18px;flex-shrink:0}
.workspace{min-height:0;flex:1}
.js .workspace{display:grid;grid-template-columns:minmax(270px,30%) minmax(0,1fr);gap:14px}
nav,main{background:white;border:1px solid var(--border);border-radius:13px;min-width:0;min-height:0}
nav{display:flex;flex-direction:column}
.nav-title{padding:13px 17px;border-bottom:1px solid var(--border)}
#count{font-size:.83rem;color:var(--sub);font-variant-numeric:tabular-nums}
.js main,.js .games{overflow:auto;scrollbar-color:#adc0cd transparent;scrollbar-width:thin}
.js .games{flex:1}
.game{display:block;color:var(--text);text-decoration:none;padding:12px 16px;border-bottom:1px solid #e6edf1;border-left:4px solid transparent}
.game:focus-visible{outline-offset:-3px}
.game:hover{background:var(--pale)}
.game[aria-current=true]{border-left-color:var(--teal);background:#e8f7f3}
.name{font-weight:660;display:block;letter-spacing:-.01em}
.mini{display:block;font-size:.8rem;margin-top:3px;color:var(--sub)}
.tagline{margin-top:7px;flex-wrap:wrap;gap:5px}
.targeted{font-size:.73rem;font-weight:640;color:var(--teal)}
.badge{font-size:.75rem;font-weight:660;padding:3px 9px;border-radius:6px;line-height:1.4;background:#e9eff3;color:#465c6a}
.badge.ok{color:#075b49;background:#d3f0e2}
.badge.trial{color:#225887;background:#e1efff}
.badge.review{color:#814600;background:#ffedc9}
.badge.alert{color:#942831;background:#ffe5e5}
#references{font-size:.8rem;border-top:1px solid var(--border);background:var(--pale);border-radius:0 0 13px 13px}
#references summary{padding:12px 16px}
#references ul{padding:0 16px 10px;overflow:auto;max-height:20vh;list-style:none}
#references li{margin:0 0 8px}
summary{font-weight:620;color:var(--teal)}
.sheet{max-width:1080px;padding:clamp(18px,2.5vw,36px);margin:0 auto}
.scope{color:var(--teal);font-size:.76rem;letter-spacing:.055em;text-transform:uppercase;font-weight:700}
h2{font-size:clamp(1.35rem,2.2vw,1.85rem);line-height:1.19;letter-spacing:-.035em;margin:8px 0 16px}
.facts{display:grid;grid-template-columns:1fr 1fr 1.3fr;gap:12px;background:var(--pale);border-radius:10px;padding:13px 16px}
.facts dt,.files dt{color:var(--sub);font-weight:570;font-size:.78rem}
.facts dd{font-size:.92rem;font-weight:650}
.facts small{display:block;color:var(--sub);font-weight:450;margin-top:2px}
.version{display:block;background:var(--mint);padding:10px 14px;border-radius:8px;margin-top:8px;font-size:.88rem;font-weight:650}
.files{font-size:.84rem;margin:10px 0}
.files dl{display:grid;gap:8px;margin:8px 0 0;padding:10px 14px;border:1px solid var(--border);border-radius:8px}
.notes,.history{margin-top:14px;background:#fff7e6;border-radius:8px;padding:12px 18px 12px 32px;color:#684210;font-size:.9rem}
.history{background:#edf3f7;color:var(--text);margin-top:8px}
.notes li+li,.history li+li{margin-top:5px}
h3{font-size:1.03rem;margin-top:22px;letter-spacing:-.015em}
.choices{list-style:none;margin:9px 0 0;border-top:1px solid var(--border)}
.advice{display:grid;grid-template-columns:minmax(85px,16%) 1fr;gap:16px;padding:15px 0;border-bottom:1px solid var(--border)}
.action{color:var(--teal);font-weight:670;font-size:.8rem;overflow-wrap:anywhere}
.choice{min-width:0}
h4{font-weight:680;line-height:1.32}
.choice p{font-size:.89rem;margin-top:5px;white-space:pre-line}
.choice .value{color:var(--teal);font-size:1.02rem;line-height:1.37;font-weight:660;margin-top:3px}
.evidence{font-size:.78rem;color:var(--sub);margin-top:8px;justify-content:flex-start;flex-wrap:wrap;gap:4px 14px}
.source{font-weight:620}
.footnote,.muted,.empty{color:var(--sub);margin-top:15px;font-size:.85rem}
.empty{padding:22px;text-align:center}
.footnote{padding:13px 15px;border-radius:8px;background:var(--pale);margin-bottom:4px}
#back{display:none}
@media(min-width:821px) and (max-width:1160px){
  #filters{grid-template-columns:repeat(4,minmax(0,1fr))}
  .search{grid-column:span 2}
  .counts div{padding:10px 14px}
  .facts{grid-template-columns:1fr 1fr}
  .facts div:last-child{grid-column:span 2}
}
@media(max-width:820px){
  .app{padding:10px;gap:10px}
  .hero{padding:14px 16px;flex-wrap:wrap;gap:5px}
  .stamp{font-size:.75rem}
  .stamp button{display:none}
  .counts{grid-template-columns:repeat(2,1fr)}
  .counts div{padding:8px 13px;gap:8px}
  .counts dt{font-size:.76rem}
  .counts dd{font-size:1.07rem}
  #filters{grid-template-columns:repeat(2,minmax(0,1fr));gap:6px}
  #query,#filters select{font-size:1rem;padding-left:7px}
  .js .workspace{display:flex;flex-direction:column}
  .js nav,.js main{flex:1}
  .js:not(.detail) main,.js.detail nav,.js.detail #filters,.js.detail header,.js.detail .skip{display:none}
  .js.detail #back{display:block;margin:10px 14px 0}
  .js.detail .sheet{padding-top:12px}
  .facts{grid-template-columns:1fr 1fr;padding:12px}
  .facts div:last-child{grid-column:span 2}
  .advice{grid-template-columns:1fr;gap:5px}
  .sheet-top{flex-wrap:wrap}
}
@media(max-height:600px){
  .js .app{height:auto;min-height:100vh}
  .js .workspace{min-height:300px}
  .js .games{max-height:70vh}
  .js .workspace main{max-height:85vh}
}
@media print{
  body,.app,.js .app{display:block!important;background:white;height:auto;padding:0}
  header,.js.detail header{display:block;color:#182f42;background:white}
  .hero{padding:0}.device,.stamp,.device span{color:#182f42}
  .js .workspace{display:block}
  #filters,.counts,.js nav,#back,.js.detail #back,.stamp button,.skip,noscript{display:none!important}
  main,.js main,.js .workspace main,.js:not(.detail) main{display:block;max-height:none;overflow:visible;border:none}
  .sheet{padding:16px 0}
  html:not(.js) .sheet+.sheet{break-before:page}
  .advice,.facts,.notes,.history{break-inside:avoid}
  .advice{display:block}
}
"""

_SCRIPT = """
(() => {
  'use strict';
  const byId = id => document.getElementById(id);
  const root = document.documentElement;
  const mobile = window.matchMedia('(max-width:820px)');
  const normalize = s => s.normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').toLowerCase();
  const games = Array.from(document.querySelectorAll('.game'), (link, i) => ({
    link, article: byId('fiche-' + i), title: byId('titre-' + i),
    search: normalize(link.dataset.search)
  }));
  let selected = null;
  let filtered = [];
  const controls = ['console', 'emu', 'status', 'origin'].map(byId);
  function choose(game, open) {
    if (selected) {
      selected.link.removeAttribute('aria-current');
      selected.article.hidden = true;
    }
    selected = game;
    byId('blank').hidden = !!game;
    byId('print').disabled = !game;
    if (!game) return;
    game.link.setAttribute('aria-current', 'true');
    game.article.hidden = false;
    byId('viewer').scrollTop = 0;
    if (open) {
      if (mobile.matches) root.classList.add('detail');
      game.title.focus({preventScroll: true});
      if (mobile.matches || window.innerHeight <= 600) {
        byId('viewer').scrollIntoView({block: 'start'});
      }
    }
  }
  function applyFilters() {
    const terms = normalize(byId('query').value).split(/\\s+/).filter(Boolean);
    const targeted = byId('specific').checked;
    filtered = games.filter(game => {
      const row = game.link.dataset;
      const keep = (!targeted || row.specific === '1') &&
        controls.every(select => !select.value || row[select.id] === select.value) &&
        terms.every(word => game.search.includes(word));
      game.link.hidden = !keep;
      return keep;
    });
    byId('count').textContent = filtered.length + ' / ' + games.length;
    byId('empty').hidden = filtered.length > 0;
    if (!filtered.includes(selected)) choose(filtered[0] || null, false);
  }
  function returnToList() {
    root.classList.remove('detail');
    if (selected) {
      selected.link.focus({preventScroll: true});
      selected.link.scrollIntoView({block: 'nearest'});
    } else {
      byId('query').focus();
    }
  }
  for (const game of games) {
    game.article.hidden = true;
    game.link.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      choose(game, true);
    });
    game.link.addEventListener('keydown', event => {
      const i = filtered.indexOf(game);
      if (i < 0 || event.altKey || event.ctrlKey || event.metaKey) return;
      const dest = {ArrowDown: i + 1, ArrowUp: i - 1, Home: 0, End: filtered.length - 1};
      if (!Object.prototype.hasOwnProperty.call(dest, event.key)) return;
      event.preventDefault();
      const next = filtered[dest[event.key]];
      if (next) {
        next.link.focus();
        if (!mobile.matches) choose(next, false);
      }
    });
  }
  byId('query').addEventListener('input', applyFilters);
  for (const element of [...controls, byId('specific')]) {
    element.addEventListener('change', applyFilters);
  }
  byId('clear').addEventListener('click', () => {
    byId('query').value = '';
    byId('specific').checked = false;
    for (const select of controls) select.value = '';
    applyFilters();
    byId('query').focus();
  });
  byId('viewer').addEventListener('click', event => {
    const link = event.target.closest('a.version');
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    const game = games[Number(link.hash.slice('#fiche-'.length))];
    if (!game) return;
    event.preventDefault();
    if (game.link.hidden) byId('clear').click();
    choose(game, true);
    if (!mobile.matches) game.link.scrollIntoView({block: 'nearest'});
  });
  byId('back').addEventListener('click', returnToList);
  byId('print').addEventListener('click', () => window.print());
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && root.classList.contains('detail')) returnToList();
  });
  window.addEventListener('hashchange', openAnchor);
  function openAnchor() {
    const hit = /^#fiche-([0-9]+)$/.exec(window.location.hash);
    if (hit && games[Number(hit[1])]) choose(games[Number(hit[1])], true);
  }
  root.classList.add('js');
  for (const id of ['filters', 'print', 'back']) byId(id).hidden = false;
  applyFilters();
  openAnchor();
})();
"""
