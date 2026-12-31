"""Portable bilingual RP6 test notebook. The browser only handles manual answers."""
from html import escape
from statistics import median

_DEVICE = "https://github.com/LineageOS/android_device_retroidpocket_RP6/blob/210b8f95fc2e604bb1ca8ba0abdb84d9f2320afe/"
_SOURCES = (
    ("Retroid", "https://www.goretroid.com/products/retroid-pocket-6-handheld"),
    ("LineageOS · RP6", "https://wiki.lineageos.org/devices/RP6/"),
    ("LineageOS · Android 13", "https://wiki.lineageos.org/devices/RP6/install/"),
    ("Google · Android Backup", "https://support.google.com/android/answer/2819582"),
    ("RP6 · ARM64", _DEVICE + "lineage_RP6.mk"),
    ("RP6 · device.mk", _DEVICE + "device.mk"),
    ("RP6 · vendor.prop", _DEVICE + "properties/vendor.prop"),
    ("RP6 · MCU", _DEVICE + "proprietary-files.txt"),
    ("LineageOS · Gamepad", "https://github.com/LineageOS/android_kernel_ayn_common-modules/blob/8eae05a6ef0d5dbfcc95d054503ebbd96f0fab41/moorechip-joystick.c"),
    ("LineageOS · PWM", "https://github.com/LineageOS/android_kernel_ayn_qcs8550-devicetrees/blob/a4c9c5429e88f03e865e1b9ee1830e5d72408693/moorechip/thermal/kalamap-moorechip-thermal.dtsi"),
)


def render(before=None, after=None, result=None, demo=False, lang="en", charts=()):
    if lang not in ("fr", "en"):
        raise ValueError("Invalid language")

    def t(en, fr):
        return fr if lang == "fr" else en

    prep = [
        t("Retroid confirmed a return to the original OS for this 8 GB revision, with the exact files and procedure or a service route.",
          "Retroid a confirmé le retour au système d’origine pour cette révision 8 Go, avec les fichiers et la procédure adaptés ou une prise en charge en atelier."),
        t("I checked the 8 GB variant and recorded the original Android 13 build, emulator versions, drivers and button layout.",
          "J’ai vérifié la variante 8 Go et noté la version Retroid Android 13, les émulateurs, les pilotes et la position des commandes."),
        t("I kept two separate copies of the game saves, memory cards, settings, mappings and other internal files off the handheld.",
          "J’ai conservé hors console deux copies séparées des sauvegardes, cartes mémoire, réglages, commandes et autres fichiers internes."),
        t("I compared the copies and loaded an ordinary game save in every relevant emulator. A save state alone may become unusable.",
          "J’ai comparé les copies et chargé une sauvegarde du jeu dans chaque émulateur concerné. Un état instantané peut devenir inutilisable."),
        t("I verified account access, the latest Retroid prerequisites and the stock hardware tests below.",
          "J’ai vérifié l’accès aux comptes, les prérequis actualisés de Retroid et le fonctionnement du matériel d’origine ci-dessous."),
    ]
    subjects = [
        (t("Controls", "Commandes"), t("Check both sticks, neutral drift, D-pad, A/B and X/Y, Start, Select and analog L2/R2 before and after standby.",
             "Vérifie les deux sticks au repos et en mouvement, la croix, A/B et X/Y, Start, Select et la course de L2/R2 avant et après veille.")),
        (t("Vibration and audio", "Vibrations et son"), t("Trigger an in-game rumble. Check both speakers, headphones and audio sync.",
             "Déclenche une vibration en jeu. Vérifie les deux haut-parleurs, le casque et la synchro du son.")),
        (t("Display", "Affichage"), t("Test orientation, touch alignment, brightness and available 60/120 Hz modes. Compare games at the same refresh rate.",
             "Contrôle la rotation, le tactile, la luminosité et les modes 60/120 Hz disponibles. Compare les jeux à fréquence identique.")),
        (t("Fan and heat", "Ventilateur et chauffe"), t("Play for 15 minutes under normal cooling. Note fan controls, performance modes and any slowdown. Stop at a heat warning.",
             "Joue 15 min avec la ventilation habituelle. Note les commandes du ventilateur, les modes de performance et les ralentissements. Arrête en cas d’alerte thermique.")),
        (t("TV and dock", "TV et station d’accueil"), t("Connect the dock, verify picture and sound, then disconnect and resume handheld play.",
             "Branche la station, vérifie l’image et le son sur la TV, puis débranche et reprends sur la console.")),
        (t("Four gamepads", "Quatre manettes"), t("Check four Bluetooth controllers in local multiplayer, player order, input lag and reconnection after sleep.",
             "En multijoueur local, vérifie les quatre manettes Bluetooth, l’ordre des joueurs, la latence et la reconnexion après veille.")),
        (t("Storage and saves", "microSD et sauvegardes"), t("Reopen a game from the card after reboot. Save to a spare slot and reload. Keep original backups intact.",
             "Relance un jeu de la carte après redémarrage. Sauvegarde sur un autre emplacement, puis recharge. Préserve les copies d’origine.")),
        (t("Battery and standby", "Batterie et veille"), t("Record battery drain for the same duration, brightness and scene. Verify Wi-Fi and controls after resume.",
             "Note la décharge à durée, luminosité et scène identiques. Vérifie le Wi-Fi et les commandes à la sortie de veille.")),
        (t("Child’s library", "Bibliothèque enfant"), t("Try the launcher, parental settings, touch mapping, app sign-in, offline launch and return to the library.",
             "Teste le lanceur, le contrôle parental, le mappage tactile, les connexions aux applis, le lancement hors ligne et le retour à la bibliothèque.")),
        (t("Game stability", "Stabilité en jeu"), t("Track crashes and black screens separately, including the first compilation. A failed trial must remain in your notes.",
             "Note à part les plantages et écrans noirs, y compris à la première compilation. Conserve les essais échoués dans ton bilan.")),
    ]
    notes = [
        (t("Which emulators to check first", "Émulateurs à vérifier en priorité"),
         t("This LineageOS target is 64-bit only. If the inventory shows a 32-bit emulator, look for an ARM64 version and check plugins. Android’s primary ABI describes the installed selection. It cannot certify all APK variants.",
           "Cette version de LineageOS cible uniquement le 64 bits. Si un émulateur apparaît en 32 bits, cherche une version ARM64 et vérifie ses extensions. L’ABI principale décrit la version installée et ne suffit pas à juger toutes les variantes de l’APK.")),
        (t("What the code confirms", "Ce que montre le code"),
         t("The RP6 has its own display settings and vibration configuration. The shared controller driver handles analog and digital triggers. The thermal configuration describes fan control for CPU and GPU load.",
           "La RP6 a ses propres réglages d’affichage et de vibration. Le pilote commun traite les gâchettes analogiques et numériques. La configuration thermique prévoit une commande du ventilateur liée au processeur et au circuit graphique.")),
        (t("What still needs a device", "À vérifier sur la console"),
         t("The presence of drivers cannot establish that the Retroid sidebar, game profiles, fan presets, controller order or TV output behave the same. Some apps may reject the new system.",
           "Les pilotes présents dans le code ne garantissent pas le maintien du volet Retroid, des profils de jeu, des modes de ventilation, de l’ordre des joueurs ou de la sortie TV. Certaines applications peuvent refuser le nouveau système.")),
        (t("What an upgrade cannot promise", "Ce qu’une mise à niveau ne garantit pas"),
         t("Android 17 still relies on device firmware and proprietary components. A 120 Hz screen is not a measurement of gameplay FPS. No speed, battery or memory benefit has been demonstrated here.",
           "Android 17 dépend toujours du micrologiciel et de composants propriétaires. Les 120 Hz de l’écran n’indiquent pas les FPS du jeu. Aucun gain de vitesse, d’autonomie ou de mémoire n’est démontré ici.")),
    ]
    def inventory(info):
        if not info:
            return ""
        def package(a):
            abi = a.get("abi")
            marker = ("ARM64" if abi == "arm64-v8a" else t("32-bit · check ARM64", "32 bits · vérifier ARM64")
                      if abi in ("armeabi", "armeabi-v7a") else t("unknown ABI", "ABI inconnue"))
            return f"{a['name']} {a['version'] or '—'} ({marker})"

        apps = ", ".join(sorted(package(a) for a in info["emulators"]))
        fields = [
            (t("Build", "Version"), info["firmware"]),
            (t("Android patch", "Correctif Android"), info["correctif_android"]),
            (t("Vendor patch", "Correctif fournisseur"), info.get("vendor_patch")),
            ("ro.lineage.version", info.get("lineage_version")),
            (t("Usable RAM (MiB)", "RAM utilisable (Mio)"), info.get("ram_totale_mio")),
            (t("Emulators", "Émulateurs"), apps),
        ]
        rows = "".join(f'<dt>{key}</dt><dd>{escape(str(value or "—"))}</dd>' for key, value in fields)
        return f'<article><h3>Android {escape(info["version_android"])}</h3><dl>{rows}</dl></article>'

    checks = "".join(f'<label class="check"><input type="checkbox" id="c{i}"><span>{desc}</span></label>'
                     for i, desc in enumerate(prep))
    options = "".join(f'<option value="{i}">{v}</option>'
                      for i, v in enumerate([t("Untested", "À tester"), "OK", t("Issue", "Problème"), t("Unused", "Sans objet")]))
    def select(index, name, release):
        return f'<label>Android {release}<select aria-label="{name} · Android {release}" id="v{index}_{release}">{options}</select></label>'
    tests = "".join(f'<div class="test"><div><h3>{name}</h3><p>{desc}</p></div>'
                    f'{select(i,name,13)}{select(i,name,17)}<small class="flag"></small></div>'
                    for i,(name,desc) in enumerate(subjects))
    facts = "".join(f'<article><h3>{title}</h3><p>{desc}</p></article>' for title,desc in notes)
    links = "".join(f'<a href="{url}" rel="noreferrer" target="_blank">{title} ↗</a>' for title,url in _SOURCES)
    mode = "demo" if demo else "pair" if after else "stock" if before else "blank"
    badge = {"demo": t("Simulation · synthetic data", "Simulation · données fictives"),
             "pair": t("Local reports", "Relevés locaux"), "stock": t("Starting inventory", "Inventaire initial"),
             "blank": t("Blank checklist", "Fiche vierge")}[mode]
    tabs = [t("Preparation","Préparation"), t("Hardware","Matériel"), t("Measurements","Mesures"), t("Sources","Sources")]
    nav = "".join(f'<button type="button" aria-controls="p{i}" aria-pressed="false">{label}</button>'
                  for i,label in enumerate(tabs))
    text = t("Retroid and LineageOS", "Retroid et LineageOS")
    results = ""
    if result:
        def plot(name, unit, a, b):
            bottom, top = min(a + b), max(a + b)
            def pos(v):
                return 50 if top == bottom else 6 + 88 * (v-bottom) / (top-bottom)

            def series(release, values):
                x = pos(min(values))
                distance = pos(max(values)) - x
                marks = "".join(f'<i style="left:{pos(v):.3f}%"></i>' for v in set(values))
                return (f'<div class="series"><b>{release}</b><div class="scale" aria-hidden="true">'
                        f'<div class="band" style="left:{x:.3f}%;width:{distance:.3f}%"></div>{marks}'
                        f'<b style="left:{pos(median(values)):.3f}%"></b></div>'
                        f'<strong>{median(values):g} {unit}</strong></div>')
            overlap = max(min(a),min(b)) <= min(max(a),max(b))
            note = (t("Ranges overlap", "Plages superposées") if overlap else
                    t("Distinct ranges in this sample", "Plages distinctes sur cet échantillon"))
            return (f'<article class="plot"><h3>{escape(name)}</h3>{series(13, a)}{series(17, b)}'
                    f'<small>{bottom:g} – {top:g} {unit} · {note}</small></article>')

        guide = t("Each point is a reading. The vertical bar shows the median. Scales vary by metric. No game FPS are inferred.",
                  "Chaque point représente une valeur mesurée. Le trait vertical indique la médiane. Chaque graphique a sa propre échelle. Ces valeurs ne mesurent pas les FPS en jeu.")
        if demo:
            guide = t("Fictional example. ", "Exemple fictif. ") + guide
        results = (f'<p><b>{badge}</b> · {guide}</p><div class="graphs">' +
                   "".join(plot(*m) for m in charts) + "</div>" +
                   f'<details open><summary>{t("Trial details","Détail des essais")}</summary>'
                   f'<pre id="result">{escape(result)}</pre></details>')
    return f'''<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>{text} · RP6 Companion 3.4</title><style>{_STYLE}</style></head>
<body><main>
<header><div class="brand"><b class="mark">R6</b> RP6 Companion <span>3.4</span></div><b class="badge">{badge}</b></header>
<div class="hero"><div><div class="over">RETROID POCKET 6 &nbsp; / &nbsp; {t("8 GB","8 GO")}</div>
<h1>Android 13 <span>↔</span> 17</h1>
<p>{t("Compare Retroid’s original system with LineageOS 24.0. No firmware changes.",
      "Compare le système Retroid d’origine à LineageOS 24.0. Aucun changement de système.")}</p></div>
<div class="meter"><strong id="score">0 / 5</strong><span>{t("preparation checks","points vérifiés")}</span><progress max="5" value="0"></progress></div></div>
<nav>{nav}</nav>
<noscript>{t("JavaScript is required to track answers. All sections appear below.",
             "Active JavaScript pour suivre tes réponses. Toutes les sections figurent ci-dessous.")}</noscript>
<section id="p0"><h2>{t("Before considering a switch","Avant d’envisager la migration")}</h2>
<aside><strong>{t("Keep Android 13 for now.","Garde Android 13 pour le moment.")}</strong>
{t("Installing LineageOS erases internal data. No complete public Retroid restore procedure was verified for the 8 GB model. A factory reset leaves the installed system in place.",
   "L’installation de LineageOS efface les données internes. Aucune procédure publique de restauration complète de Retroid n’a été confirmée pour le modèle 8 Go. Une réinitialisation conserve le système installé.")}</aside>
<p id="next" aria-live="polite"></p><div class="checks">{checks}</div>
<details><summary>{t("Request a recovery procedure from Retroid","Demander la procédure de retour à Retroid")}</summary>
<p>{t("Suggested text in English for sales@goretroid.com. Nothing is sent.","Texte proposé en anglais pour sales@goretroid.com. Aucun envoi automatique.")}</p>
<blockquote>I have a Retroid Pocket 6 with 8 GB of RAM. Before considering LineageOS, could you confirm whether I can restore Retroid Android 13 on my exact hardware revision? Please share the full recovery package and verification details, supported tools, data loss, restrictions and service options. My stock build is ____ and my D-pad position is ____.</blockquote></details>
<details><summary>{t("What to preserve","Sauvegardes à conserver")}</summary>
<p>{t("Keep the original Android 13 exports. Google does not support restoring a newer Android backup to an older version. Check internal storage and microSD separately. In Companion use Check saves on exported folders. It checks matching bytes only.",
      "Conserve les exports d’origine Android 13. Google ne permet pas de restaurer une sauvegarde d’un Android plus récent sur une version antérieure. Vérifie le stockage interne et la microSD séparément. Dans Companion, « Vérifier les copies » compare le contenu des fichiers exportés.")}</p></details>
</section>
<section id="p1"><h2>{t("Test both systems","Tester les deux systèmes")}</h2>
<p>{t("Mark only what you observed. Complete Android 13 first. Leave Android 17 untested if it is unavailable.",
      "Note uniquement ce que tu as observé. Commence par Android 13. Laisse Android 17 à tester s’il est indisponible.")}</p>
<div id="totals" aria-live="polite"></div>{tests}</section>
<section id="p2"><h2>{t("Paired trials","Essais comparés")}</h2>
{results}<div class="pair">{inventory(before)}{inventory(after)}</div>
<p>{t("A dash means unavailable. Android version, usable RAM and build properties alone cannot identify a device or authenticate an image.",
      "Un tiret signale une donnée indisponible. Version Android, RAM et propriétés déclarées ne suffisent pas à identifier une console ou à authentifier un système.")}</p>
<h3>{t("Repeatable protocol","Protocole reproductible")}</h3>
<ol><li>{t("On Android 13, save the USB inventory. Record a cold launch, compilation time and any crash separately.",
           "Sous Android 13, conserve l’inventaire USB. Note à part le démarrage à froid, le temps de compilation et les éventuels plantages.")}</li>
<li>{t("After warm-up, record at least three linked diagnostics of the same scene. Use identical duration, emulator version, game revision, driver, renderer, resolution, power source, cooling and display mode.",
       "Après échauffement, capture au moins trois diagnostics liés à la même scène. Garde la même durée, la même version du jeu et de l’émulateur, le même pilote, moteur graphique, réglage de résolution, mode d’alimentation, ventilation et fréquence d’écran.")}</li>
<li>{t("Only if you already have comparable Android 17 data, use Compare runs in Companion. Keep unsuccessful runs in the notes. Never edit identifiers to force a match.",
       "Si tu disposes déjà de relevés comparables sous Android 17, utilise « Comparer les essais » dans Companion. Note les essais en échec. Ne modifie jamais les identifiants pour forcer une correspondance.")}</li></ol>
<p>{t("PSS estimates memory charged to the process. P95 measures the upper tail of Android frame intervals. Verify actual FPS inside the emulator.",
      "La PSS estime la mémoire attribuée au processus. Le P95 indique le délai que 95 % des intervalles Android ne dépassent pas. Vérifie les FPS dans l’émulateur.")}</p></section>
<section id="p3"><h2>{t("Source review","Ce que confirment les sources")}</h2>{facts}
<p>{t("Reviewed 31 December 2026. Links open online only when selected.","Vérification du 31 décembre 2026. Seuls les liens ouverts volontairement nécessitent Internet.")}</p>
<div class="links">{links}</div></section>
<footer><label for="notes"><b>{t("Test notes","Notes d’essai")}</b></label>
<textarea id="notes" rows="3" maxlength="4000" placeholder="{t("Game, scene, FPS, crashes, controller order…","Jeu, scène, FPS, plantages, ordre des manettes…")}"></textarea>
<div class="actions"><button id="save">{t("Save answers","Enregistrer mes réponses")}</button><button id="import">{t("Load answers","Recharger mes réponses")}</button>
<input hidden id="file" type="file" accept=".json,application/json"><button id="print">{t("Print","Imprimer")}</button></div>
<p role="status" id="msg"></p><small>{t("Answers are lost on closing unless exported to JSON. Import replaces answers for this worksheet only. Keep personal information out of notes.",
"Enregistre le JSON avant de fermer. Le rechargement remplace les réponses de cette fiche. Évite les informations personnelles dans les notes.")}</small></footer>
</main><script>const mode="{mode}", first={2 if result else 0};
{_SCRIPT}</script></body></html>'''


_STYLE = """
*{box-sizing:border-box}
:root{color:#122c41;background:#f1f5f7;font:16px/1.5 system-ui,sans-serif;--teal:#026655;--rule:#d8e2e7}
body,h1,h2,h3,p{margin:0}
main{width:min(960px,100%);margin:auto;padding:0 20px 36px}
header,.brand,.hero,nav,.actions,.links{display:flex;align-items:center;gap:12px}
header,.hero{justify-content:space-between}header{padding:21px 0;flex-wrap:wrap}
.brand{font-weight:750}.brand span{color:#537088;font-size:14px}
.mark{padding:7px 8px;background:#152f47;color:#94f3d9;border-radius:11px;letter-spacing:-.7px}
.badge{font-size:13px;border:1px solid #b8cfda;color:#284f66;border-radius:24px;padding:5px 12px}
.hero{background:#112e46;color:white;border-radius:22px;padding:32px 38px;gap:36px}
.over{color:#99edcd;font-size:12px;font-weight:800;letter-spacing:.14em}
h1{font-size:clamp(28px,5vw,47px);letter-spacing:-.042em;line-height:1.26;margin:6px 0}
h1 span{color:#85e7cb} .hero p{color:#dbe9f0;max-width:535px}
.meter{min-width:155px;display:grid;gap:4px}.meter strong{font-size:29px;letter-spacing:-1px}
.meter span{font-size:14px;color:#dbe9f0}progress{width:100%;height:12px;accent-color:#70ebc0}
nav{display:grid;grid-template-columns:repeat(4,1fr);padding:5px;background:#dfe9ec;border-radius:14px;margin:18px 0;gap:4px}
button,input,textarea,select{font:inherit;color:inherit;accent-color:var(--teal)}
button,select{padding:10px 15px;border-radius:10px;border:1px solid #b5c8d2;background:white;cursor:pointer;font-size:15px}
button{font-weight:650}nav button{background:transparent;border-color:transparent;padding-inline:4px}
button:hover,select:hover{border-color:var(--teal)}button[aria-pressed=true],#save{background:var(--teal);color:white}
:focus-visible{outline:3px solid #ad5c08;outline-offset:3px}
section,footer{padding:26px 30px;background:white;border-radius:18px;border:1px solid var(--rule);margin-top:14px}
h2{font-size:24px;line-height:1.22;letter-spacing:-.03em;margin-bottom:16px}h3{font-size:17px}
p,li{color:#3a5263;margin:7px 0}aside{background:#fff3dd;border-left:4px solid #d28a24;color:#764200;padding:14px 18px;border-radius:4px 12px 12px 4px}
#next,#totals{color:var(--teal);font-weight:700;margin:18px 0 7px}
.check{display:flex;align-items:flex-start;gap:12px;padding:14px 0;cursor:pointer;border-top:1px solid var(--rule)}
.check:has(:checked){color:var(--teal)}input[type=checkbox]{width:21px;height:21px;flex-shrink:0;margin:2px 0}
summary{font-weight:650;cursor:pointer;color:var(--teal);padding:11px 0}details{border-top:1px solid var(--rule)}
blockquote{margin:12px 0;padding:16px;background:#f1f6f7;border-radius:8px;user-select:all;overflow-wrap:anywhere}
.graphs{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(246px,100%),1fr));gap:12px;margin:17px 0}
.graphs .plot{border:1px solid var(--rule);padding:16px;border-radius:12px;min-width:0;background:#f8fbfc}
.plot h3{min-height:48px;line-height:1.35;font-size:16px}.plot small{font-size:12px}
.series{display:grid;grid-template-columns:22px 1fr 86px;gap:6px;align-items:center;margin:10px 0;font-size:14px;color:#245681}
.series+.series{color:#006855}.series strong{text-align:right;font-variant-numeric:tabular-nums}
.scale{height:2px;background:#d6e0e6;position:relative}
.scale i,.scale b,.band{position:absolute;background:currentColor;top:50%;transform:translate(-50%,-50%);border-radius:8px}
.scale i{height:8px;width:8px}.scale b{height:19px;width:4px}.band{height:4px;transform:translateY(-50%);opacity:.65}
article,.test{border-top:1px solid var(--rule);padding:17px 0 11px}
.test{display:grid;grid-template-columns:minmax(0,1fr) repeat(2,142px);gap:4px 18px;align-items:start}
.test label{display:grid;gap:6px;font-size:13px;color:#40546a}.test p{font-size:15px;margin-bottom:0}
select{max-width:100%;padding:8px;color:#142d41}select[data-s="1"]{color:#005d44;background:#dcf6ec}
select[data-s="2"]{background:#ffebdb;color:#863600}
.flag{grid-column:1/-1;color:#9e3a18;font-weight:700}
.pair{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(280px,100%),1fr));gap:16px}
.pair article{padding:16px;border:1px solid var(--rule);border-radius:12px}
dl{margin:8px 0 0;display:grid;grid-template-columns:1fr 1fr;gap:9px;font-size:14px}
dt{color:#516373}dd{margin:0;font-weight:650}dd,dt,pre,p,li,aside{overflow-wrap:anywhere}
pre{white-space:pre-wrap;background:#102e47;color:#edfaff;font:14px/1.7 ui-monospace,monospace;padding:20px;border-radius:14px}
.links,.actions{gap:9px;flex-wrap:wrap;margin:15px 0 8px}.links a{padding:7px 10px;background:#edf5f5;color:var(--teal);border-radius:7px}
small{color:#436077}textarea:not([hidden]){display:block;width:100%;margin-top:10px;border:1px solid #b5c8d2;border-radius:10px;resize:vertical;padding:10px}
#msg{color:#75431e}ol{padding-left:22px}
@media(max-width:720px){
main{padding:0 12px 20px}header{padding:14px 2px;gap:8px}.brand{gap:7px}.hero{align-items:stretch;flex-direction:column;gap:12px;padding:21px}
.meter{display:flex;align-items:center;gap:9px}.meter strong{font-size:18px;white-space:nowrap}.meter span{font-size:12px}.meter progress{width:auto;min-width:30px;flex:1}
nav{grid-template-columns:repeat(2,1fr);margin:12px 0}section,footer{padding:18px 16px}
h2{font-size:21px}aside{padding:11px 12px}.test{grid-template-columns:1fr 1fr;gap:10px}
.test div{grid-column:1/-1}.test label{min-width:0}select{width:100%;font-size:14px;padding:9px 3px}
button{font-size:14px;padding:10px}pre{padding:12px;font-size:13px}
}
@media print{body,main,header,section,.hero,footer{color:black;background:white;padding:2px;border:none}
nav,.actions,progress,.meter,.links,#msg,footer small{display:none}section[hidden]{display:block}
.hero p,.over,pre{color:black;background:white}.test,article,.check{break-inside:avoid}
textarea{height:auto;overflow:visible}#printnotes{display:block;white-space:pre-wrap;overflow-wrap:anywhere}}
"""

_SCRIPT = """
'use strict';
const byId=id=>document.getElementById(id);
const tr=(en,fr)=>document.documentElement.lang==='fr'?fr:en;
const tabs=[...document.querySelectorAll('nav button')], checks=[...document.querySelectorAll('.check input')];
const picks=[...document.querySelectorAll('select')], notes=byId('notes');
const msg=s=>byId('msg').textContent=s;
function show(i){
 tabs.forEach((b,j)=>{b.setAttribute('aria-pressed',String(i===j));byId('p'+j).hidden=i!==j});
}
tabs.forEach((b,i)=>b.onclick=()=>show(i));
function refresh(){
 const n=checks.filter(c=>c.checked).length;
 byId('score').textContent=n+' / '+checks.length;
 document.querySelector('progress').value=n;
 byId('next').textContent=!checks[0].checked?tr('First priority · confirm a way back with Retroid','Priorité · confirmer le retour au système Retroid')
   : n<checks.length?tr('Next check · ','Prochain point · ')+(1+checks.findIndex(c=>!c.checked))
   :tr('Self-reported checks only. Recovery remains unverified.','Déclarations personnelles. Restauration toujours non vérifiée.');
 let errors=0, regressions=0, complete=0;
 document.querySelectorAll('.test').forEach(row=>{
   const [a,b]=[...row.querySelectorAll('select')].map(e=>{e.dataset.s=e.value;return e.value});
   if(a==='1'&&b==='2')regressions++;
   if(a==='2'||b==='2')errors++;
   if(['1','2'].includes(a)&&['1','2'].includes(b))complete++;
   row.querySelector('.flag').textContent=a==='1'&&b==='2'?tr('New issue under Android 17 · retest','Problème apparu sous Android 17 · à retester')
      :a==='2'||b==='2'?tr('Investigate this issue','Problème à examiner'):'';
 });
 byId('totals').textContent=complete+tr(' pairs tested',' paires testées')+'  ·  '+errors+tr(' with issues',' avec problème')+'  ·  '+regressions+tr(' new on 17',' nouveaux sous 17');
}
const answers=()=>({schema:'rp6-notes-v1',mode,checks:checks.map(c=>c.checked),hardware:picks.map(c=>c.value),notes:notes.value});
function restore(x){
 const list=(a,length,ok)=>Array.isArray(a)&&a.length===length&&a.every(ok);
 if(!x||x.schema!=='rp6-notes-v1'||x.mode!==mode||!list(x.checks,checks.length,v=>typeof v==='boolean')||
 !list(x.hardware,picks.length,v=>['0','1','2','3'].includes(v))||typeof x.notes!=='string'||x.notes.length>4000)throw Error();
 checks.forEach((c,i)=>c.checked=x.checks[i]);picks.forEach((p,i)=>p.value=x.hardware[i]);notes.value=x.notes;refresh();
}
[...picks,...checks].forEach(el=>el.onchange=()=>{msg('');refresh()});
byId('save').onclick=()=>{
 const link=document.createElement('a'), url=URL.createObjectURL(new Blob([JSON.stringify(answers(),null,2)],{type:'application/json'}));
 link.href=url;link.download='RP6-'+mode+'-'+new Date().toISOString().slice(0,10)+'.json';
 document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),2000);
 msg(tr('Check the downloaded JSON before closing.','Vérifie le JSON téléchargé avant de fermer.'));
};
byId('import').onclick=()=>byId('file').click();
byId('file').onchange=async e=>{
 const file=e.target.files[0];if(!file)return;e.target.value='';
 try{
  if(file.size>32768)throw Error();
  const data=JSON.parse(await file.text());
  if((notes.value||checks.some(c=>c.checked)||picks.some(p=>p.value!=='0'))&&
    !confirm(tr('Replace current answers?','Remplacer les réponses actuelles ?')))return;
  restore(data);msg(tr('Answers loaded. Check they belong to this session.','Réponses chargées. Vérifie qu’elles correspondent à cette session.'));
 }catch{msg(tr('Invalid answers or different worksheet type.','Réponses invalides ou autre type de fiche.'))}
};
byId('print').onclick=()=>window.print();
window.addEventListener('beforeprint',()=>{let p=document.createElement('div');p.id='printnotes';p.textContent=notes.value;notes.hidden=true;notes.after(p)});
window.addEventListener('afterprint',()=>{byId('printnotes')?.remove();notes.hidden=false});
show(first);refresh();
"""
