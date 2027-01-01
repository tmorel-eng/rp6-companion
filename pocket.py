"""Generate the private Windows-to-Android handoff and self-contained pocket guide."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile

import emu_setup
import i18n
import switch_wiiu
import titres

GOALS = ("balanced", "quality", "battery")
PLATFORMS = {
    "gc": ("GameCube", "Dolphin"), "wii": ("Wii", "Dolphin"),
    "wiiu": ("Wii U", "Cemu"), "switch": ("Switch", "Eden"),
    "ps3": ("PS3", "aPS3e"), "psp": ("PSP", "PPSSPP"),
    "3ds": ("3DS", "Azahar"), "ps2": ("PS2", "AetherSX2 / NetherSX2"),
    "ps1": ("PS1", "DuckStation"), "vita": ("PS Vita", "Vita3K"),
    "ds": ("DS", "melonDS"), "dc": ("Dreamcast", "Flycast"),
}
_CONFIRMED = {"Métadonnées", "Métadonnées Wii U", "Saisie manuelle"}
_SCHEMA = "rp6-catalog-1"


def selection(cards):
    """IDs only. Unknown games are counted locally but never leave the desktop."""
    items = {}
    for card in cards:
        key = card.get("system"), card.get("gid")
        if (key not in titres.TITLES or card.get("kind") or
                card.get("identity") not in _CONFIRMED | {"Correspondance de conversion", "Nom du fichier"}):
            continue
        token = ":".join(key)
        items[token] = items.get(token, False) or card["identity"] in _CONFIRMED
    return {"schema": _SCHEMA, "games": [[k,items[k]] for k in sorted(items)]}


def catalog(lang):
    """Use only the shipped catalog, never paths, titles, reports or executable input."""
    if lang not in ("fr", "en"):
        raise ValueError("Invalid language")
    entries = {}
    for (system, gid), name in titres.TITLES.items():
        key = system + ":" + gid
        if system in ("wiiu","switch"):
            plans = [switch_wiiu.suggest(system,gid,g,lang) for g in GOALS]
            steps = plans[0]["steps"][:-2]
            tests = [p["steps"][-2] for p in plans]
            sources = plans[0]["sources"]
        else:
            advice = titres.lookup(system,gid)
            steps = [" · ".join(i18n.text(r[k],lang) for k in ("setting","value","reason")) for r in advice]
            tests = []
            sources = list(dict.fromkeys(r["source"] for r in advice if r["source"]))
        entries[key] = dict(name=name, system=system, gid=gid, steps=steps, tests=tests, sources=sources)
    return dict(games=entries, platforms={s:dict(name=name,emu=app,
                tips=[emu_setup._tips(app,g,lang=="fr") for g in GOALS]) for s,(name,app) in PLATFORMS.items()})


def export(folder, cards=(), lang="en"):
    """Never include a library in a distributable HTML file."""
    manifest = selection(cards)
    out = Path(folder)
    out.mkdir(exist_ok=True, parents=True)
    data = render(lang)
    dest = Path(tempfile.mkdtemp(prefix="pocket-",dir=out))
    (dest/"index.html").write_text(data,encoding="utf-8")
    if manifest["games"]:
        (dest/"rp6-games.json").write_text(json.dumps(manifest),encoding="ascii")
    return dest


def render(lang="en"):
    def tr(en,fr):
        return fr if lang=="fr" else en
    db = json.dumps(catalog(lang),ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    words = {
        "check": tr("Check the ID in the emulator before testing.", "Confirme l’identifiant dans l’émulateur avant l’essai."),
        "imported": tr("IDs loaded", "Identifiants chargés"),
        "empty": tr("No match. Try a shorter name or another platform.", "Aucun résultat. Essaie un nom plus court ou une autre console."),
        "invalid": tr("Invalid list. Choose rp6-games.json exported by Companion 3.5.", "Liste invalide. Choisis le fichier rp6-games.json exporté par Companion 3.5."),
        "test": tr("Test one change at a time. Restore the original if play gets worse.", "Teste un réglage à la fois. Reviens à la valeur initiale en cas de problème."),
        "refs": tr("Sources", "Sources"),
        "start": tr("Starting settings", "Réglages de départ"),
        "game": tr("For this edition", "Pour cette édition"),
        "edition": tr("Edition ID", "Identifiant de l’édition"),
        "guides": tr("emulator guides", "guides par console"),
        "results": tr("game entries", "fiches de jeu"),
        "default": tr("All platforms","Toutes les consoles"),
        "noresults": tr("Clear filters","Effacer les filtres"),
    }
    return f"""<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>RP6 Companion · {tr("Game settings","Réglages de jeu")}</title>
<style>{_STYLE}</style></head>
<body><main>
<header><div class="brand"><b>R6</b> RP6 Companion <small>3.5</small></div>
<label id="upload" class="button">{tr("Import list","Importer la liste")}<input type="file" id="file" accept=".json,application/json"></label></header>
<h1>{tr("Game settings","Réglages de jeu")}</h1>
<p class="intro">{tr("Pocket 6 · 8 GB. Starting points to try in each emulator. No settings are applied.","Pocket 6 · 8 Go. Des repères à essayer dans chaque émulateur. Aucun réglage appliqué.")}</p>
<nav><button id="all" aria-pressed="true">{tr("Catalog","Catalogue")}</button>
<button id="mine" aria-pressed="false" disabled>{tr("My games","Mes jeux")}</button>
<button id="guides" aria-pressed="false">{tr("Emulators","Émulateurs")}</button></nav>
<p id="message" role="status"></p>
<div class="filters"><input type="search" id="search" aria-label="{tr("Search","Rechercher")}" placeholder="{tr("Title, ID or emulator","Titre, identifiant ou émulateur")}">
<select id="system" aria-label="{tr("Platform","Console")}"></select>
<select id="goal" aria-label="{tr("Goal","Objectif")}"><option>{tr("Balanced","Équilibre")}</option><option>{tr("Image quality","Qualité")}</option><option>{tr("Battery life","Autonomie")}</option></select></div>
<section><div class="left"><p id="count" aria-live="polite"></p><div id="list"></div></div>
<article id="details" tabindex="-1"></article></section>
<footer>{tr("To filter the catalog, import rp6-games.json from Home → Pocket guide in the Windows app. The list is kept in memory until you close this page.","Pour filtrer le catalogue, importe rp6-games.json depuis Accueil → Guide Pocket dans l’application Windows. La liste reste en mémoire jusqu’à la fermeture de cette page.")}</footer>
</main><script>
const data={db}, words={json.dumps(words,ensure_ascii=False)};
{_SCRIPT}</script></body></html>"""


_STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f3f5f8;color:#182d40;font:16px/1.48 system-ui,sans-serif}
main{max-width:1100px;margin:auto;padding:20px}header,.brand,nav,.filters{display:flex;align-items:center;gap:10px}
header{justify-content:space-between}.brand{font-weight:750}.brand b{padding:7px;background:#193952;color:white;border-radius:11px}
small,#count,footer,.intro{color:#506476;font-size:.88rem}h1{font-size:clamp(1.6rem,4vw,2.1rem);margin:18px 0 0;letter-spacing:-.04em}
p{margin:4px 0 12px}.intro{margin-bottom:18px}button,input,select,.button{font:inherit;color:inherit;min-height:44px;
padding:9px 13px;border:1px solid #c7d2de;background:white;border-radius:11px;cursor:pointer;min-width:0}
input[type=search]{cursor:text;flex:1}select{max-width:100%}.button{position:relative;font-size:.9rem;display:grid;place-items:center}
input[type=file]{opacity:0;position:absolute;inset:0;width:100%;cursor:pointer}button:disabled{opacity:.55;cursor:default}
button:focus-visible,select:focus-visible,input:focus-visible,.button:focus-within{outline:3px solid #3273ca;outline-offset:1px}
nav{gap:4px;margin:12px 0}nav button{font-weight:600;background:none;border-color:transparent;font-size:.95rem}
nav button[aria-pressed=true]{color:white;background:#193952}.filters{margin:12px 0}
section{display:grid;grid-template-columns: minmax(265px,36%) 1fr;gap:20px;align-items:start}
#count{margin:0 0 8px}#list{overflow:auto;max-height:64vh;padding:4px;display:grid;gap:6px;scroll-padding:4px}
#list button{width:100%;text-align:left;font-weight:600}#list small{display:block;font-weight:500;margin-bottom:3px}
#list button[aria-current=true]{border:2px solid #08786d;padding:8px 12px;background:#e6f6f1}
article{min-width:0;overflow-wrap:anywhere;padding:22px;border-radius:17px;background:white;border:1px solid #dfe6ee;outline:none}
h2{font-size:1.55rem;line-height:1.2;letter-spacing:-.026em;margin:8px 0 15px}
h3{margin:18px 0 4px;font-size:1rem}.tag{color:#087065;font-weight:700;font-size:.89rem}
article select{font: .94rem monospace;margin:2px 0 0}ol{margin:10px 0 16px;padding-left:22px}
li{margin:8px 0}li::marker{font-weight:700;color:#087065}summary{cursor:pointer;padding:9px 0;font-weight:600}
details{border-top:1px solid #dfe6ee}code{display:block;font-size:.8rem;margin:10px 0;user-select:all}
.note,#message:not(:empty){border-radius:8px;background:#fff2d6;color:#75430e;padding:10px;margin:10px 0;font-size:.92rem}
footer{padding:20px 2px 10px} [hidden]{display:none!important}
@media(max-width:700px){main{padding:12px}section{display:block}.filters{flex-wrap:wrap;gap:7px}
input[type=search]{flex:100%}.filters select{flex:1;padding:7px}article{padding:16px;margin-top:12px}
#list{max-height:210px}nav button{flex:1;font-size:.85rem;padding:6px 3px}.brand{gap:6px;font-size:.92rem}.button{font-size:.84rem;padding:8px}
h1{margin-top:12px}.intro{margin-bottom:10px}}
@media(max-height:500px) and (min-width:701px){main{padding:8px 18px}h1,.intro{display:none}nav,.filters{margin:5px 0}#list{max-height:60vh}}
"""
_SCRIPT = r"""
'use strict';
const by=id=>document.getElementById(id), games=data.games, platforms=data.platforms;
const node=(tag,text)=>{const n=document.createElement(tag); n.textContent=text; return n};
const norm=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
const modes=['all','mine','guides'], info=by('details'), list=by('list');
let mode='all', selection=new Map(), active='';
by('system').add(new Option(words.default,''));
for(const [key,p] of Object.entries(platforms)) by('system').add(new Option(p.name,key));
function show(ids,idx=0){
  info.replaceChildren();
  const id=ids[idx], general=mode==='guides', g=general?null:games[id];
  const p=platforms[general?id:g.system], goal=by('goal').selectedIndex;
  function steps(items){
    const ol=node('ol',''); for(const s of items) ol.append(node('li',s));
    info.append(ol)
  }
  active=id;
  const tag=node('div',p.name+(general?'':'  /  '+p.emu));tag.className='tag';
  info.append(tag,node('h2',general?p.emu:g.name));
  if(!general){
    const ed=node('select','');ed.id='edition';ed.setAttribute('aria-label',words.edition);
    for(const k of ids) ed.add(new Option(games[k].gid,k));
    ed.selectedIndex=idx;ed.onchange=()=>{show(ids,ed.selectedIndex);by('edition').focus({preventScroll:true})};
    info.append(ed);
    if(mode==='mine'&&!selection.get(id)){
      const note=node('p',words.check);note.className='note';info.append(note);
    }
    info.append(node('h3',words.game));steps(g.steps);
    if(g.tests.length)info.append(node('p',g.tests[goal]));
  }
  info.append(node('h3',words.start));steps(p.tips[goal]);info.append(node('p',words.test));
  if(g&&g.sources.length){
    const detail=node('details','');detail.append(node('summary',words.refs));
    for(const url of g.sources)detail.append(node('code',url));info.append(detail);
  }
}
function draw(){
  const q=norm(by('search').value.trim()), sys=by('system').value, groups=new Map();
  const general=mode==='guides';
  for(const id of Object.keys(general?platforms:games)){
    const game=general?null:games[id], s=general?id:game.system,p=platforms[s];
    if(sys&&s!==sys || mode==='mine'&&!selection.has(id))continue;
    const name=general?p.emu:game.name;
    if(!norm([name,p.name,p.emu,id].join(' ')).includes(q))continue;
    const key=s+' '+name;
    if(!groups.has(key))groups.set(key,{name,p,ids:[]});
    groups.get(key).ids.push(id)
  }
  list.replaceChildren();info.replaceChildren();
  by('count').textContent=groups.size+' '+(general?words.guides:words.results);
  if(!groups.size){
    const reset=node('button',words.noresults);reset.onclick=()=>change(mode);
    info.append(node('p',words.empty),reset);return
  }
  let selected, first;
  for(const {name,p,ids} of [...groups.values()].sort((a,b)=>a.name.localeCompare(b.name,document.documentElement.lang))){
    const b=node('button',name);
    b.prepend(node('small',p.name+(ids.length>1?'  ·  '+ids.length+' ID':'')));
    const choose=(scroll)=>{
      const old=list.querySelector('[aria-current=true]');if(old)old.removeAttribute('aria-current');
      b.setAttribute('aria-current','true');show(ids,Math.max(0,ids.indexOf(active)));
      if(scroll&&matchMedia('(max-width:700px)').matches)info.scrollIntoView({block:'start'});
    };
    b.onclick=()=>choose(true);list.append(b);
    if(ids.includes(active))selected=choose;
    if(!first)first=choose;
  }
  (selected||first)(false);
  list.scrollTop=0;
  const chosen=list.querySelector('[aria-current=true]');
  if(chosen)list.scrollTop=chosen.getBoundingClientRect().top-list.getBoundingClientRect().top-4;
}
function change(next){
  mode=next;active='';by('search').value='';by('system').value='';
  for(const key of modes)by(key).setAttribute('aria-pressed',String(key===mode));
  draw()
}
for(const key of modes)by(key).onclick=()=>change(key);
by('search').oninput=by('system').onchange=by('goal').onchange=draw;
function fail(){by('message').textContent=words.invalid}
function acceptList(txt){
  try{
    if(typeof txt!=='string'||txt.length>65536)throw Error();
    const d=JSON.parse(txt), temp=new Map();
    if(!d||d.schema!=='rp6-catalog-1'||Object.keys(d).length!==2||!Array.isArray(d.games)||
       !d.games.length||d.games.length>Object.keys(games).length)throw Error();
    for(const row of d.games){
      if(!Array.isArray(row)||row.length!==2||typeof row[0]!=='string'||typeof row[1]!=='boolean'||
         !Object.prototype.hasOwnProperty.call(games,row[0])||temp.has(row[0])) throw Error();
      temp.set(...row)
    }
    selection=temp;by('mine').disabled=false;change('mine');by('message').textContent=words.imported+' · '+temp.size;return true;
  }catch(e){fail();return false}
}
window.importCards=s=>{try{return acceptList(atob(s))}catch(e){fail();return false}};
by('file').onchange=e=>{
  const f=e.target.files[0];e.target.value='';if(!f)return;
  if(f.size>65536){fail();return}
  const reader=new FileReader();reader.onload=()=>acceptList(reader.result);reader.onerror=fail;reader.readAsText(f);
};
if(location.hash==='#app')by('upload').hidden=true;
draw();
"""
