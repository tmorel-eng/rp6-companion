"""Portable bilingual optimization view. All variable strings are plain text."""
import json
from html import escape

_LABELS = {
    "fr": dict(title="Optimisation 8 Go", device="Retroid Pocket 6  ·  8 Go", games="Bibliothèque",
               overview="Un réglage à la fois, puis la même scène pour vérifier son effet.",
               demo="Simulation · Les chiffres et les incidents sont fictifs. Aucun jeu n’a été testé.",
               local="Rapport local · Aucun réglage modifié. Confirme les résultats sur la console.",
               goal="Objectif",balanced="Équilibre", battery="Autonomie", quality="Qualité",
               find="Titre, console, identifiant ou problème",all="Toutes les fiches", usb="Diagnostic USB",
               guide="Sans mesure", blocked="Édition à vérifier", stale="Essai à refaire", sample="Simulation",
               focus="Prochain essai", test="À essayer", success="Critère de réussite", revert="Retour au réglage initial",
               notes="Réglages du jeu et de l’émulateur", readings="Mesures", limits="Interpréter les mesures",
               fw="Exemple de comparaison du firmware et d’une mise à jour OTA",
               empty="Aucun résultat. Essaie un autre filtre.", more="Ensuite", proof="Indices",
               warn="Une note plus récente, une date ambiguë ou un diagnostic incompatible empêche de réutiliser cet essai.",
               units="Une valeur absente reste inconnue. Les intervalles Android ne donnent pas les FPS du jeu. Le niveau thermique va de 0 à 6.",
               none="Aucun relevé retenu pour cette copie. Ces conseils restent à vérifier.",
               nojs="Active JavaScript dans ton navigateur pour parcourir ce rapport hors ligne.",
               notice="Consulte ces réglages après avoir traité le premier problème. Vérifie l’édition et la version de l’émulateur.",
               print="Imprimer la fiche",source="Source",clear="Effacer les filtres",back="Retour aux jeux"),
    "en": dict(title="8 GB optimizer", device="Retroid Pocket 6  ·  8 GB", games="Library",
               overview="Change one setting at a time, then replay the same scene to check its effect.",
               demo="Simulation · All numbers and incidents are fictional. No game has been tested.",
               local="Local report · No settings changed. Verify results on the handheld.",
               goal="Goal",balanced="Balanced",battery="Battery",quality="Quality",
               find="Title, platform, ID or issue",all="All entries",usb="USB diagnostic",
               guide="No samples",blocked="Check edition",stale="Retest",sample="Simulation",
               focus="Next test",test="Try this",success="Success criterion",revert="Revert",
               notes="Game and emulator settings",readings="Readings",limits="Interpret the readings",
               fw="Sample firmware and OTA comparison",empty="No matches. Try a different filter.",
               more="Then",proof="Evidence",
               warn="A newer note, ambiguous timestamp or incompatible diagnostic prevented reusing a test.",
               units="Missing values remain unknown. Android intervals cannot establish game FPS. Thermal levels range from 0 to 6.",
               none="No usable measurements for this copy. These suggestions need testing.",
               nojs="Enable JavaScript in your browser to explore this offline report.",
               notice="Review these settings after addressing the first issue. Check the game edition and emulator version.",
               print="Print this sheet",source="Source",clear="Clear filters",back="Back to games"),
}

_STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f2f5f8;color:#152940;font:15px/1.48 'Segoe UI',system-ui,sans-serif}
[hidden]{display:none!important}h1,h2,h3,p{margin:0}h1{font-size:clamp(23px,3vw,34px);line-height:1.2;letter-spacing:-.03em}
h2{font-size:24px;line-height:1.22;letter-spacing:-.025em}h3{font-size:18px;line-height:1.3}
small,.soft{font-size:13px;color:#51657a}strong{font-weight:650}button,select,input{font:inherit;border:1px solid #cbd6e2;
border-radius:8px;color:inherit;background:white;padding:9px 12px;min-width:0}button,summary,select{cursor:pointer}
button:hover,select:hover{border-color:#008573}button:focus-visible,summary:focus-visible,input:focus-visible,select:focus-visible,
a:focus-visible{outline:3px solid #d87b00;outline-offset:2px}a{color:#006d68;text-underline-offset:3px}
.wrap{max-width:1250px;margin:auto;padding:0 24px}.bar,.brand,.head,.goal,.count{display:flex;align-items:center;gap:12px}
.bar,.head,.count{justify-content:space-between}.bar{padding:21px 0 17px;flex-wrap:wrap}
header{background:#102944;color:#fff}.logo{display:grid;place-items:center;background:#8df2d2;
color:#123149;font-weight:850;font-size:19px;border-radius:14px;width:50px;height:50px}
.brand small{color:#bdcfdf;font-weight:600;letter-spacing:.04em}
.goal{gap:4px;padding:4px;border-radius:12px;background:#213e5c}.goal button{border:0;background:none;color:#eef6ff;font-size:14px;
font-weight:600}.goal [aria-pressed=true]{background:#e2fff7;color:#005649}.goal button:hover{box-shadow:inset 0 0 0 1px #8df2d2}
.ribbon{background:#dbf3ee;color:#124a47;font-size:14px;padding:10px 0}.sim{background:#fff0ce;color:#764400}
.split{display:grid;grid-template-columns:310px minmax(0,1fr);align-items:start;gap:22px;padding-top:22px;padding-bottom:38px}
aside,article,.card,.panel{min-width:0;overflow-wrap:anywhere}aside{position:sticky;top:12px}
.panel,.card{border:1px solid #dce4ed;border-radius:15px;background:white;box-shadow:0 2px 6px #19345605}
.panel{padding:14px}#q,#scope{width:100%;margin-top:8px;font-size:14px}.count{margin:0 2px 4px}
#list{margin:10px -5px 0;max-height:calc(100vh - 365px);min-height:145px;overflow:auto;padding:4px}
.pick{width:100%;text-align:left;display:grid;gap:3px;border:1px solid transparent;border-radius:10px;
padding:12px;margin:1px 0 4px}.pick[aria-current=true]{border-color:#138173;background:#ecfaf7;box-shadow:inset 3px 0 #138173}
.pick strong{font-size:15px;line-height:1.35}.pick span{color:#3f586d;font-size:13px}.pick b,.tag{font-size:11px;
letter-spacing:.05em;text-transform:uppercase;font-weight:750;color:#006e63}.pick b{display:block}
article{display:grid;gap:14px}.head{align-items:flex-start;margin:5px 1px 2px}.head .soft{margin-top:6px}
#paper,#back,#reset{background:transparent;color:#365470;font-size:13px;padding:6px 9px;white-space:nowrap}#reset{border:0}
#back{display:none}.card{padding:20px}.lead{border-top:4px solid #0b8174}.tag{display:block;margin-bottom:6px}
.lead h3{font-size:21px}.evidence{margin:12px 0;background:#f0f5f9;padding:10px 13px;border-radius:8px;color:#364f65;font-size:14px}
.step{display:grid;grid-template-columns:155px 1fr;gap:14px;margin-top:12px}.step strong{color:#0a655f;font-size:14px}
.links{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:13px;margin-top:12px}
.grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:7px;margin:12px 0}
.stat{padding:9px 11px;background:#eff4f9;border-radius:8px}.stat strong,.stat small{display:block}
.stat strong{font-variant-numeric:tabular-nums;font-size:15px;margin-top:5px}.stat small{font-size:12px}
summary{font-weight:650}details[open] summary{margin-bottom:12px}.tip{padding-top:12px;margin-top:12px;border-top:1px solid #dde6ef}
.tip p{margin-top:5px}.tip span{font-size:13px;color:#1c5e65}.card a,.tip a{font-size:13px}
pre{font-size:14px;line-height:1.58;font-family:inherit;white-space:pre-wrap;overflow-wrap:anywhere}ul{padding-left:19px}li+li{margin-top:6px}
#intro{margin-top:10px;color:#ccdaea;font-size:14px}#empty{padding:20px}
@media(max-width:980px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}.split{grid-template-columns:260px minmax(0,1fr);gap:14px}
.step{display:block}.step strong{display:block;margin-bottom:3px}.head{flex-wrap:wrap}}
@media(max-width:760px){.wrap{padding-left:12px;padding-right:12px}.split{display:block;padding-top:12px}
aside{position:static;margin-bottom:16px}.goal{width:100%}.goal button{flex:1;padding:9px 4px;font-size:13px}
#list{max-height:218px}.card{padding:16px}article{gap:10px}.head{margin-bottom:6px}#back{display:inline}
h2{font-size:21px}.lead h3{font-size:18px}#intro{display:none}.bar{padding:14px 0}.stat strong{font-size:14px}}
@media print{aside,.head button,#intro{display:none!important}.split,.wrap{display:block;padding:0}body,header,.goal,.goal button{background:white;color:#111}
.goal button[aria-pressed=false]{display:none}.card{box-shadow:none;margin:10px 0;break-inside:avoid}.ribbon{border:1px solid #777}}
"""

_SCRIPT = """
'use strict';
const by=id=>document.getElementById(id);
const {items,L,goal:initial,firmware}=JSON.parse(by('payload').textContent);
let goal=initial, selected=0;
function node(tag,text,cls){
 const e=document.createElement(tag); if(text!=null)e.textContent=text; if(cls)e.className=cls; return e;
}
const fold=s=>s.normalize('NFD').replace(/[\\u0300-\\u036f]/g,'').toLowerCase();
const status=item=>L[item.state==='demo'?'sample':item.state];
const join=xs=>xs.filter(Boolean).join(' · ');
function link(parent,url){
 if(!url)return;
 try{
  const u=new URL(url);
  if(u.protocol!=='https:'||u.username||u.password)return;
  const a=node('a',L.source+' ↗ '+u.hostname);a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';
  parent.append(a);
 }catch(e){}
}
function details(label){
 const box=node('details',null,'card');box.append(node('summary',label));return box;
}
function action(a,index){
 const b=index?details(L.more+' · '+a.title):node('section',null,'card lead');
 if(!index)b.append(node('span',L.focus,'tag'),node('h3',a.title));
 if(a.evidence.length)b.append(node('p',join(a.evidence),'evidence'));
 for(const key of ['test','success','revert']){
   const line=node('div',null,'step');line.append(node('strong',L[key]),node('p',a[key]));b.append(line);
 }
 const refs=node('div',null,'links');a.sources.forEach(url=>link(refs,url));b.append(refs);return b;
}
function show(){
 const item=items[selected],p=item.plans[goal],pane=by('sheet');
 pane.replaceChildren();
 const head=node('div',null,'head'),info=node('div');
 info.append(node('span',join([status(item),item.console,item.ext,item.origin]),'tag'),
             node('h2',item.title),node('p',join([item.gid,item.identity,item.context]),'soft'));
 const print=node('button',L.print);print.id='paper';print.onclick=()=>window.print();
 const back=node('button',L.back);back.id='back';back.onclick=()=>by('q').focus();
 head.append(info,back,print);pane.append(head);
 if(!item.metrics.length)pane.append(node('p',item.state==='stale'?L.warn:L.none,'soft'));
 if(p.actions.length)pane.append(action(p.actions[0],0));
 else pane.append(node('p',p.summary,'card lead'));
 if(item.metrics.length){
   const b=node('section',null,'card'),grid=node('div',null,'grid');
   for(const [key,value] of item.metrics){
     const x=node('div',null,'stat');x.append(node('small',key),node('strong',value));grid.append(x);
   }
   b.append(node('h3',L.readings),grid,node('p',L.units,'soft'));pane.append(b);
 }
 p.actions.slice(1).forEach((a,i)=>pane.append(action(a,i+1)));
 if(item.tips[goal]?.length){
   const tips=details(L.notes+'  ·  '+item.tips[goal].length);
   tips.append(node('p',L.notice,'soft'));
   for(const tip of item.tips[goal]){
     const row=node('div',null,'tip');
     row.append(node('span',tip.confidence),node('p',tip.setting+' · '+tip.value),node('p',tip.reason,'soft'));
     link(row,tip.source);tips.append(row);
   }
   tips.open=!item.metrics.length;pane.append(tips);
 }
 if(p.limitations.length){
   const b=details(L.limits),ul=node('ul');
   for(const s of p.limitations)ul.append(node('li',s));
   b.append(ul);pane.append(b);
 }
 if(firmware){const b=details(L.fw);b.append(node('pre',firmware));pane.append(b)}
}
const buttons=items.map((item,i)=>{
 const b=node('button',null,'pick');
 b.append(node('b',join([item.console,item.ext,item.origin])),node('strong',item.title),node('span'));
 b.onclick=()=>{
  selected=i;refresh();
  if(innerWidth<=760)by('sheet').scrollIntoView({block:'start'});
  else window.scrollTo(0,0);
 };
 by('list').append(b);return b;
});
for(const key of ['balanced','battery','quality']){
 const b=node('button',L[key]);b.dataset.goal=key;b.onclick=()=>{goal=key;refresh()};by('goals').append(b);
}
for(const state of new Set(items.map(x=>x.state)))by('scope').add(new Option(L[state==='demo'?'sample':state],state));
function refresh(){
 const q=fold(by('q').value.trim()),state=by('scope').value;
 let n=0,first=-1;
 buttons.forEach((b,i)=>{
   const item=items[i],p=item.plans[goal];
   b.lastChild.textContent=p.actions[0]?.title||p.summary;
   const content=join([item.title,item.gid,item.ext,item.origin,item.console,status(item),p.summary,
       ...p.actions.flatMap(a=>[a.title,...a.evidence,a.test])]);
   b.hidden=(state&&item.state!==state)||!fold(content).includes(q);
   if(!b.hidden){if(!n)first=i;n++}
 });
 if(buttons[selected]?.hidden&&first>=0)selected=first;
 for(const b of by('goals').children)b.setAttribute('aria-pressed',String(goal===b.dataset.goal));
 buttons.forEach((b,i)=>b.setAttribute('aria-current',String(i===selected&&!b.hidden)));
 by('count').textContent=n+' / '+items.length;
 by('sheet').hidden=!n;by('empty').hidden=!!n;
 if(n)show();
}
by('q').oninput=by('scope').onchange=refresh;
by('reset').onclick=()=>{by('scope').value=by('q').value='';refresh();by('q').focus()};
refresh();
"""


def render(items, lang, goal, firmware):
    labels = _LABELS[lang]
    payload = json.dumps(dict(items=items, L=labels, goal=goal, firmware=firmware),
                         ensure_ascii=True, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    def t(k):
        return escape(labels[k])
    return f"""<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>RP6 Companion · {t('title')}</title><style>{_STYLE}</style></head>
<body><header><div class="wrap"><div class="bar"><div><div class="brand"><div class="logo">R6</div>
<div><small>RP6 Companion · 3.5</small><h1>{t('title')}</h1></div></div><p id="intro">{t('overview')}</p></div>
<div id="goals" class="goal" role="group" aria-label="{t('goal')}"></div></div></div></header>
<div class="ribbon {'sim' if firmware else ''}"><div class="wrap">{t('demo' if firmware else 'local')}</div></div>
<noscript>{t('nojs')}</noscript>
<main class="wrap split"><aside class="panel"><div class="count"><strong>{t('games')}</strong>
<small id="count" aria-live="polite"></small></div>
<input type="search" id="q" aria-label="{t('find')}" placeholder="{t('find')}">
<select id="scope" aria-label="{t('all')}"><option value="">{t('all')}</option></select>
<button id="reset">{t('clear')}</button><nav id="list" aria-label="{t('games')}"></nav></aside>
<article id="sheet" aria-live="polite"></article><div id="empty" class="panel" hidden>{t('empty')}</div>
</main><script type="application/json" id="payload">{payload}</script>
<script>{_SCRIPT}</script></body></html>"""
