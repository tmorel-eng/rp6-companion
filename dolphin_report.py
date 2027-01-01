"""Private, self-contained DolphinTool results. Untrusted values only enter text nodes."""
from __future__ import annotations

import base64
from collections import Counter
import hashlib
from html import escape
import re


_STYLE = """
*{box-sizing:border-box}body{margin:0;color:#163041;background:#f2f6f7;font:16px/1.5 system-ui,sans-serif}
main{width:min(1100px,94%);margin:1.5rem auto}header,article{background:white;border-radius:12px;padding:1rem 1.25rem}
header{background:#102e43;color:white}header b{color:#92efda}h1{font-size:1.65rem;margin:.25rem 0}p{margin:.4rem 0}
aside{background:#ffedc8;color:#613a01;padding:.6rem;font-weight:bold}
nav,section{display:flex;flex-wrap:wrap;gap:.5rem;margin:1rem 0;align-items:center}
input,select{font:inherit;background:white;color:inherit;border:1px solid #7d969f;padding:.55rem;border-radius:6px;max-width:100%}
input{flex:1;min-width:12rem}span{font-size:.92rem;padding:.2rem .6rem;border-radius:6px;background:#dfe9ef}
.ok{background:#c9f3e5;color:#005143}.review{background:#ffedc8;color:#613a01}.error{background:#ffe0dc;color:#872418}
article{margin:.65rem 0;overflow-wrap:anywhere;border:1px solid #dfe7ea}h2{font-size:1.08rem;margin:.45rem 0}
small,summary{color:#39576a}summary{cursor:pointer;font-weight:600}pre{white-space:pre-wrap;background:#f4f7f8;padding:.6rem}
code,pre{font-size:.9rem;overflow-wrap:anywhere}[hidden]{display:none}
@media print{section{display:none}article{break-inside:avoid}}
"""

_FILTER = """
const form=document.querySelector('section'), input=form.querySelector('input'), select=form.querySelector('select');
const emulator=form.querySelector('#emulator');
const items=[...document.querySelectorAll('article')].map(a=>[a,a.querySelector('h2').textContent.toLowerCase()]);
function update(){
  const q=input.value.toLowerCase().trim(), key=select.value;
  let n=0;
  for(const [a,name] of items){
    a.hidden=!((!emulator||!emulator.value||a.dataset.emulator===emulator.value)&&name.includes(q)&&(!key||a.dataset.status===key||(key==='nkit'&&a.hasAttribute('data-nkit'))));
    if(!a.hidden)n++;
  }
  form.querySelector('output').textContent=n+' / '+items.length;
}
form.hidden=false;
if(emulator)emulator.addEventListener('change',update);
input.addEventListener('input',update);
select.addEventListener('change',update);
update();
"""


def _text(value):
    # Paths and diagnostics may contain bidi overrides, controls or undecodable bytes.
    return escape(re.sub(r"[\x00-\x08\x0b-\x1f\x7f\u202a-\u202e\u2066-\u2069\ud800-\udfff]",
                         "�", str(value)))


def render(rows, lang="fr", cancelled=False, *, multi=False):
    """Render a read-only summary and collapsible per-image evidence in input order."""
    en = lang == "en"
    language = "en" if en else "fr"

    def tr(fr, english):
        return english if en else fr

    labels = {"ok": tr("Aucun problème signalé", "No issue reported"),
              "review": tr("À examiner", "Review"), "error": tr("Erreur", "Error"),
              "skip": tr("Ignoré", "Skipped")}
    if multi:
        labels["ok"] = tr("Contrôle du fichier réussi", "File check passed")
    fields = [("severity", tr("Gravité", "Severity")), ("size", tr("Taille de l’image en octets", "Image size in bytes")),
              ("source_sha256", tr("Source · SHA-256", "Source · SHA-256")),
              ("image_sha256", "Image · SHA-256"), ("sha1", "Dolphin · SHA-1"), ("crc32", "Dolphin · CRC32")]
    cards = []
    counts = Counter()
    for row in rows:
        status = row.get("status", "review")
        if status not in labels:
            status = "review"
        counts[status] += 1
        nkit = bool(row.get("nkit"))
        tag = ' <span>NKit</span>' if nkit else ""
        engine = row.get("emulator", "")
        extra = ""
        if multi:
            if engine:
                tag += f' <span>{_text(engine)}</span>'
            if row.get("kind"):
                tag += f' <span>{_text(row["kind"])}</span>'
            if row.get("extraction") == "ok":
                tag += " <span>" + tr("Extrait · CRC conforme", "Extracted · CRC matched") + "</span>"
            if row.get("launch_note"):
                extra = f'<p><b>{tr("Essai PC", "PC trial")}</b> · {_text(row["launch_note"])}</p>'
            if row.get("reference_note"):
                extra = f'<p><b>{tr("Référence locale", "Local reference")}</b> · {_text(row["reference_note"])}</p>' + extra
        name = _text(row["source"])
        if row.get("member"):
            name += " › " + _text(row["member"])
        kept = ""
        if row.get("kept"):
            kept = f'<p>{tr("Copie conservée", "Retained copy")} · <code>{_text(row["kept"])}</code></p>'
        details = "".join(f'<p>{label} · <code>{_text(row[key])}</code></p>'
                          for key, label in fields if row.get(key))
        if row.get("detail"):
            details += f'<pre>{_text(row["detail"])}</pre>'
        if details:
            details = f'<details><summary>{tr("Détails techniques", "Technical details")}</summary>{details}</details>'
        attr = " data-nkit" if nkit else ""
        if multi:
            attr += f' data-emulator="{_text(engine)}"'
        cards.append(f'<article data-status="{status}"{attr}><span class="{status}">{labels[status]}</span>{tag}'
                     f'<h2>{name}</h2><p>{_text(row.get("note", ""))}</p>{extra}{kept}{details}</article>')
    title = tr("Contrôle des images de jeux", "Disc image checks")
    scope = tr("DolphinTool examine les fichiers. La jouabilité et la fluidité sur la Pocket 6 restent à tester.",
               "DolphinTool checks files. Gameplay and frame pacing on the Pocket 6 still need testing.")
    heading, engines = "DolphinTool", ""
    if multi:
        heading = tr("Vérification PC", "PC checks")
        title = tr("Vérification de mes jeux", "Game verification")
        scope = tr("DolphinTool contrôle les disques GameCube et Wii. Pour les autres consoles, le contrôle du fichier et l’essai sur PC sont distincts. Un chargement ne garantit ni la jouabilité ni la fluidité sur la Pocket 6.",
                   "DolphinTool checks GameCube and Wii discs. For the other systems, file checks and PC trials are separate. A load does not establish playability or performance on the Pocket 6.")
        engines = '<select id="emulator" aria-label="Emulator"><option value="">' + tr("Tous les émulateurs","All emulators") + '</option>'
        engines += "".join(f'<option>{app}</option>' for app in ("Dolphin","Eden","Azahar","Cemu","PCSX2","PPSSPP","RPCS3")) + "</select>"
    warning = ""
    if cancelled:
        warning = "<aside>" + tr("Contrôle interrompu. Résultats partiels.", "Check cancelled. Partial results.") + "</aside>"
    if not cards:
        cards.append("<p>" + tr("Aucun résultat à afficher.", "No results to display.") + "</p>")
    stats = "".join(f'<span class="{key}"><strong>{counts[key]}</strong> · {label}</span>'
                    for key, label in labels.items())
    options = "".join(f'<option value="{key}">{label}</option>' for key, label in labels.items())
    search = tr("Rechercher un fichier", "Search files")
    digest = base64.b64encode(hashlib.sha256(_FILTER.encode()).digest()).decode()
    return f"""<!doctype html><html lang="{language}"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-{digest}'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · RP6 Companion</title><style>{_STYLE}</style></head>
<body><main><header><b>RP6 Companion · {heading}</b><h1>{title}</h1><p>{scope}</p>{warning}</header>
<nav>{stats}</nav><section hidden><input type="search" placeholder="{search}" aria-label="{search}">
<select aria-label="{tr("État", "Status")}"><option value="">{tr("Tous les résultats","All results")}</option>
{options}<option value="nkit">NKit</option></select>{engines}<output aria-live="polite"></output></section>
{''.join(cards)}</main><script>{_FILTER}</script></body></html>"""
