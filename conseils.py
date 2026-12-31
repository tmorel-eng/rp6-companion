"""Synthèse des recommandations RP6. Aucun réglage d'émulateur n'est modifié."""
from __future__ import annotations

import csv
from datetime import datetime
import json
from pathlib import Path, PurePosixPath
import re
import uuid
import bases
import dolphin_data
import identification as ids
import ppsspp_data
import titres
from nintendo import check_stop

EMULATORS={"gc":"Dolphin","wii":"Dolphin","ps1":"DuckStation","ps2":"NetherSX2","ps3":"aPS3e",
           "psp":"PPSSPP","wiiu":"Cemu","switch":"Eden","3ds":"Azahar","nds":"melonDS",
           "vita":"Vita3K","dc":"Flycast","n64":"M64Plus FZ","switch2":"Expérimental"}
ANDROID="https://developer.android.com/reference/android/app/ApplicationExitInfo"
EDEN="https://git.eden-emu.dev/eden-emu/eden/pulls/4924"
PS3="https://github.com/aenu1/aps3e/wiki/FAQ-for-aPS3e_EN"
PS2="https://github.com/Trixarian/NetherSX2-patch"
PSP="https://www.ppsspp.org/docs/settings/recommended/"
GC="https://dolphin-emu.org/docs/guides/performance-guide/"
PS1="https://github.com/stenzek/duckstation"
AZ="https://github.com/azahar-emu/azahar/blob/master/src/android/app/src/main/jni/default_ini.h"
STATUSES=("À tester","Validé à la main","À revoir","Incident")
STRATEGIES=("Équilibre","Autonomie","Qualité")

def rec(setting,value,reason,source="",confidence="Point de départ RP6",action="Tester"):
    return dict(setting=setting,value=value,reason=reason,source=source,confidence=confidence,action=action)

def defaults(g,mode,flags):
    system=g["system"]
    eco=mode=="Autonomie"
    quality=mode=="Qualité"
    if system=="switch2":
        return [rec("Matériel","Écarter du lot pour 8 Go","Le projet Android expérimental indique 16 Go préférables et 12 Go possibles pour les petits jeux. Une conversion ne libère pas la RAM nécessaire à l’émulation.",
                    "https://github.com/JaviiDeveloper/eden-nx2-android","Limite matérielle probable","Conserver")]
    if system=="switch":
        return [rec("Eden · mode de jeu","Portable, échelle native 1× si disponible",
                    "Comparer une scène jouable en mode portable avant le mode docké. Sur 8 Go, laisser les extensions mémoire et les textures HD désactivées pour le premier essai."),
                rec("Pilote graphique","Garder le pilote fonctionnel pour comparer les formats",
                    "En cas d’artefacts sur les deux versions, comparer le pilote système au pilote déjà installé sur la même scène. Une version de Turnip supérieure ne garantit aucun gain."),
                rec("Cadence et précision","Cadence d’origine et précision par défaut",
                    "Désactiver les modifications de cadence pour le test. Les options de précision varient selon la version d’Eden.",
                    "https://git.eden-emu.dev/eden-emu/eden/pulls/4182")]
    if system=="wiiu":
        return [rec("Cemu · packs graphiques","Désactiver les packs optionnels au premier lancement",
                    "Vérifier le rendu d’origine, les commandes GamePad et la mise à jour avant de comparer un pack. Les versions Android diffèrent de Cemu PC.",
                    "https://github.com/SapphireRhodonite/Cemu")]
    if system=="ps3":
        return [rec("aPS3e · configuration personnalisée","Profil de ce jeu, résolution à 100 %",
                    "Appui long sur le jeu. Conserver les décodeurs et la cadence d’origine, noter le pilote et isoler la compilation du test en partie. Une compression ne réduit pas la charge LLVM.",PS3)]
    if system=="ps2":
        return [rec("NetherSX2 · préréglage","Optimal / Safe",
                    "Conserver les correctifs automatiques. Si le jeu reste stable, comparer Vulkan au moteur actuel sans changer d’autre paramètre.",PS2,"FAQ NetherSX2","Privilégier"),
                rec("Résolution interne","1× d’abord" if eco or flags else ("2× puis 3× si stable" if quality else "1× puis 2× si stable"),
                    "Observer l’interface et les ombres. Si ces éléments se décalent, revenir à la résolution native avant de toucher aux correctifs.")]
    if system=="psp":
        return [rec("PPSSPP · moteur graphique","Vulkan si disponible",
                    "Conserver la vitesse normale et les effets en mémoire tampon, sauf correctif spécifique de la version utilisée.",PSP,"Guide PPSSPP","Privilégier"),
                rec("Résolution PSP","2×, puis comparer 3×" if eco else "4× pour l’écran 1080p si fluide",
                    "Réduire d’un palier en cas de ralentissements en jeu. Garder la fréquence PSP automatique et mesurer sans saut d’images.",PSP)]
    if system in {"gc","wii"}:
        return [rec("Dolphin · résolution interne","1× native" if eco else ("2× puis 3× si stable" if quality else "1× puis 2× si stable"),
                    "Garder les réglages EFB du profil du jeu et l’anticrénelage d’origine. Si le jeu ralentit après la hausse, revenir au palier précédent.",GC),
                rec("Dolphin · moteur graphique","Vulkan, puis OpenGL en cas de défaut persistant",
                    "Vérifier les effets et la vitesse dans une scène reproductible. Écarter les premières saccades de compilation de la comparaison.",GC)]
    if system=="ps1":
        return [rec("DuckStation · compatibilité","Réglages automatiques du jeu, format d’origine",
                    "Garder les améliorations facultatives désactivées pour le premier essai. Si le jeu est stable, essayer la mise à l’échelle uniquement si le profil l’autorise.",PS1)]
    if system=="3ds":
        return [rec("Azahar · rendu","Vulkan, échelle 1× au premier essai",
                    "Comparer 2× si stable et vérifier aussi le second écran, les cinématiques et le tactile.",AZ)]
    if system in {"xbox","xbox360","?"}:
        return [rec("Identification de la plateforme","Confirmer le système et le logiciel utilisé",
                    "Aucune optimisation spécifique proposée pour cette entrée. Vérifier la compatibilité sur Android avant toute modification.","","Informations insuffisantes","Vérifier")]
    return [rec("Réglages initiaux","Vitesse 100 %, aspect d’origine, saut d’images désactivé",
                "Vérifier le son, les commandes et la sauvegarde avant toute amélioration graphique. Conserver le profil actuel si la partie est stable.","","Conseil général","Privilégier")]

PS1_RULES={
    "DisableWidescreen":("Hacks écran large","Désactivés"),
    "DisableAutoAnalogMode":("Mode analogique automatique","Désactivé au démarrage"),
    "DisablePGXP":("PGXP","Désactivé"),
    "DisableSpriteTextureFiltering":("Filtrage des sprites","Désactivé"),
    "DisableUpscaling":("Mise à l’échelle","Résolution native 1×"),
    "DisableMultitap":("Multitap","Désactivé"),
    "DisableTrueColor":("Couleurs 24 bits","Désactivées"),
    "ForceInterpreter":("Mode CPU","Interpréteur selon le profil"),
    "ForceSoftwareRenderer":("Rendu","Logiciel selon le profil"),
    "DisableCDROMReadSpeedup":("Accélération CD-ROM","Désactivée"),
    "ForcePGXPCPUMode":("PGXP · mode CPU","Respecter la sélection automatique si PGXP est actif"),
    "ForceRecompilerICache":("Cache d’instructions","Conserver l’émulation ICache"),
    "DisableFastForwardMemoryCardAccess":("Accès à la carte mémoire","Vitesse normale"),
    "DisableCDROMSpeedupOnMDEC":("Vidéos MDEC","Pas d’accélération de lecture CD"),
    "DisablePGXPCulling":("PGXP · élimination des faces","Désactivée"),
    "ForceSoftwareRendererForReadbacks":("Relectures graphiques","Rendu logiciel pour les relectures"),
}
def sony_rows(system,data):
    if not data: return []
    flags=data["flags"]
    result=[]
    link=bases.source(system)
    if system=="ps1":
        for key,(setting,value) in PS1_RULES.items():
            if key in flags:
                result.append(rec(setting,value,"La base indique "+key+". Vérifier que le correctif automatique n’est pas écrasé par un réglage manuel.",link,"Profil DuckStation","Conserver"))
        if data.get("players",0)>1 and "DisableMultitap" not in flags:
            result.append(rec("Manettes locales",f"Jusqu’à {data['players']} joueurs selon la fiche",
                "Tester le Multitap si plus de deux manettes sont nécessaires." if data.get("tap") else "Vérifier le mode multijoueur du jeu et les ports actifs. La fiche ne confirme pas le fonctionnement sur Android.",
                link,"Métadonnées DuckStation","Vérifier"))
    if system=="ps2":
        def advise(key,setting,value,reason):
            result.append(rec(setting,value,f"Indice PCSX2 ({key}). {reason} Vérifier la présence du correctif dans la version de NetherSX2 utilisée.",
                link,"Piste PC, à vérifier sur Android","Vérifier"))
        if "SoftwareRendererFMVHack" in flags:
            advise("SoftwareRendererFMVHack","Cinématiques","Tester la première vidéo en entier","En cas d’image noire, comparer un lancement en rendu logiciel si proposé.")
        pixels=flags&{"halfPixelOffset","roundSprite","alignSprite","nativeScaling"}
        if pixels:
            advise(", ".join(sorted(pixels)),"Décalage des sprites et textes","Comparer avec 1× si défaut d’affichage","Ne pas recopier les valeurs numériques du moteur PC.")
        blending=flags&{"autoFlush","textureInsideRT","minimumBlendingLevel","recommendedBlendingLevel","preloadFrameData"}
        if blending:
            advise(", ".join(sorted(blending)),"Effets et transparences","Rétablir les paramètres matériels automatiques si artefacts","Éviter de désactiver systématiquement les lectures graphiques.")
        timing=flags&{"EETimingHack","InstantDMAHack","XGKickHack","VUSyncHack","GIFFIFOHack"}
        if timing:
            advise(", ".join(sorted(timing)),"Cycles EE et synchronisation","Valeurs par défaut","Éviter les raccourcis de synchronisation en cas de blocage ou de son décalé.")
    return result

def format_tips(g):
    ext=g["format"]
    if ext in {"NSZ","XCZ"}:
        return [rec("Lecture dans Eden","Comparer avec le NSP ou XCI d’origine",
            "Même pilote, même version du jeu et mêmes réglages. Vérifier la mise à jour et les DLC. Si seule la copie compressée reste noire, revenir à la source. Éviter les deux exemplaires dans les dossiers indexés simultanément.",
            EDEN,"Incident Android documenté","Vérifier")]
    if ext in {"WUA","WUX"}:
        return [rec("Version chargée dans Cemu","Comparer base, mise à jour et DLC",
            "Vérifier le numéro de version, la détection dans le lanceur et la sauvegarde. Un WUX ne regroupe pas les mises à jour séparées.",
            "https://github.com/Exzap/ZArchive","Contrôle après conversion","Vérifier")]
    if ext in {"RVZ","CSO","CHD"}:
        return [rec("Comparaison avec la source","Même réglage que l’original",
            "Vérifier chargements, musique, transitions, sauvegarde et reprise. Si seule la copie échoue, vérifier le format pris en charge avant de modifier le rendu.","","Contrôle après conversion","Vérifier")]
    return []

def observation(out,g,status,notes,override="",version=""):
    import retroid_audit as r
    if status not in STATUSES: raise ValueError("État non reconnu")
    code=ids.normalize(g["system"],override) if override else ""
    if override and not code: raise ValueError("Identifiant non conforme pour cette console.")
    if ids.is_extra(g["system"],code): raise ValueError("Identifier le jeu de base, hors mise à jour ou DLC.")
    if g["kind"]: raise ValueError("Choisir un jeu de base sans conflit.")
    if code and g["identity"] in {"Métadonnées","Métadonnées Wii U","Correspondance de conversion"} and code!=g["gid"]:
        raise ValueError("L’identifiant contredit des métadonnées internes. Vérifier le fichier.")
    if status=="Validé à la main" and (not notes.strip() or not version.strip() or
            (g["system"] in ids.ID_RULES and not (code or g["gid"])) or g["system"]=="?"):
        raise ValueError("Pour valider, indiquer version, réglages et résultats du test sur un jeu identifié sans conflit.")
    dest=out/"suivi"/(datetime.now().strftime("%Y%m%d-%H%M%S-%f")+"-"+uuid.uuid4().hex[:6]+".json")
    r.safe_output(out,dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    import gallery
    gallery.invalidate(out)
    with dest.open("x",encoding="utf-8") as file:
        json.dump(dict(game_key=g["game_key"],status=status,notes=notes[:900],version=version[:100],override=code),file,ensure_ascii=False)

def records(out):
    index={}
    for folder,pattern,kind in [(out/"suivi","*.json","manuel"),(out,"diagnostic-*.json","usb")]:
        if not folder.is_dir() or folder.is_symlink(): continue
        for p in folder.glob(pattern):
            try:
                if p.is_symlink() or not p.is_file() or p.stat().st_size>2*1024**2: continue
                d=json.loads(p.read_bytes())
                if not isinstance(d,dict) or not isinstance(d.get("game_key"),str) or not re.fullmatch("[0-9a-f]{32}",d["game_key"]): continue
                index.setdefault(d["game_key"],[]).append((p.stat().st_mtime_ns,kind,d))
            except (OSError,ValueError,RecursionError): continue
    for v in index.values(): v.sort(key=lambda t:t[0],reverse=True)
    return index

def symptoms(d,system):
    reasons=d.get("codes_sortie_android") or []
    if not isinstance(reasons,list): return []
    run=d.get("codes_sortie_rendu",reasons)
    if 3 in reasons:
        hint="Fermer les autres applications et refaire exactement le même essai. Comparer les relevés avant d’augmenter la résolution."
        if system=="ps3" and isinstance(run,list) and 3 in run:
            hint="Si la fermeture a lieu pendant la compilation et si la valeur actuelle est 4, essayer 2 pour les threads max de compilation LLVM sans modifier PPU Threads."
        return [rec("Fermeture signalée par Android","Manque de mémoire signalé pour le processus",hint,ANDROID,"Diagnostic de l’application · code 3","Mesurer")]
    if set(x for x in reasons if isinstance(x,int))&{4,5,6}:
        return [rec("Incident Android","Revenir au profil de référence",
            "L’application a signalé un plantage ou une absence de réponse. Reproduire sur la source à réglages identiques et conserver le journal de l’émulateur. La cause reste à établir.",ANDROID,"Diagnostic USB","Vérifier")]
    if d.get("processus_rendu_perdu") or d.get("retour_menu_possible") or re.search("noire possible|image fixe|processus disparu",str(d.get("bilan","")),re.I):
        return [rec("Comportement à reproduire","Comparer avec un lancement manuel",
            "Contrôler le retour éventuel au menu et distinguer écran de chargement, compilation et blocage. Une image fixe seule ne suffit pas.","","Observation USB","Vérifier")]
    if d.get("etat_observation") in {"non_concluant","interrompu"}:
        if d.get("lancement_accepte") is False:
            return [rec("Lancement USB","Vérifier le dossier autorisé",
                "Ouvrir ce jeu dans l’émulateur puis vérifier son dossier et le paquet Android avant de relancer la série.",ANDROID,"Diagnostic USB","Vérifier")]
        return [rec("Observation incomplète","Refaire un essai manuel",
            "Confirmer le jeu au premier plan, la connexion USB et la durée du test.",ANDROID,"Diagnostic USB","Vérifier")]
    return []

def personalise(g,history,lang="fr"):
    import i18n
    tr=lambda s:i18n.text(s,lang)
    g["history"]=[]
    status="À tester"
    advice=[]
    manual=next((x for _,k,x in history if k=="manuel"),{})
    override=ids.normalize(g["system"],manual.get("override",""))
    if override and not g["kind"] and g["identity"] in {"Non identifié","Nom du fichier"}:
        g.update(gid=override,identity="Saisie manuelle")
        if ids.is_extra(g["system"],override): g["kind"]="complément"
    if not g["gid"]: status="À identifier"
    if manual.get("status") in STATUSES and (g["gid"] or g["system"] not in ids.ID_RULES or manual["status"] in {"Incident","À revoir"}):
        status=manual["status"]
    # A damaged or mismatched local note must not grant an approval that the
    # regular write path would refuse for this game.
    if status=="Validé à la main" and (
        g["system"]=="?" or any(not isinstance(manual.get(k),str) or not manual[k].strip() for k in ("version","notes"))
        or (manual.get("override") and (not override or override!=g["gid"]))):
        status="À revoir"
    # A later automatic sample cannot clear an incident or restore an old approval.
    if status=="Validé à la main":
        for _,kind,run in history:
            if kind=="manuel": break
            if (run.get("etat_observation")!="observe" or symptoms(run,g["system"])
                    or str(run.get("version") or "")!=manual.get("version")):
                status="À revoir"
                break
    newest=True
    for stamp,k,data in history[:6]:
        try: day=datetime.fromtimestamp(stamp/1e9).strftime("%d/%m/%Y %H:%M")
        except (ValueError,OSError,OverflowError): day="Date inconnue"
        if k=="manuel":
            text=" · ".join([tr(str(data.get("status",""))),str(data.get("version","")),str(data.get("notes",""))])
        else:
            text=f'USB · {data.get("essai","")} · {data.get("version") or tr("version inconnue")} · {tr(str(data.get("bilan","")))}'
            if data.get("ram_disponible_min_mio") is not None: text+=f' · {tr("RAM min. disponible")} {data["ram_disponible_min_mio"]} {tr("Mio")}'
            if data.get("pss_premier_plan_max_mio") is not None:
                text+=f' · {tr("PSS max.")} {data["pss_premier_plan_max_mio"]} {tr("Mio")}'
            if newest:
                advice=symptoms(data,g["system"])
                if advice: status="Incident" if any(x in (data.get("codes_sortie_android") or []) for x in (3,4,5,6)) else "À revoir"
        g["history"].append(day+" · "+text[:1100])
        newest=False
    g.update(status=status,diagnostic=advice)
    if g["kind"]=="conflit": g["status"]="À identifier"
    if g["kind"]=="complément": g["status"]="Complément"

def advise(r,raw,out,mode="Équilibre",say=print,stop=lambda:False,ppsspp="",dolphin="",lang="fr",*,history=None):
    if mode not in STRATEGIES: raise ValueError("Objectif inconnu")
    if history is None: history=records(out)
    games=[dict(game,notes=list(game["notes"])) for game in raw]
    for g in games: personalise(g,history.get(g["game_key"],[]),lang)
    linked=dict(ids.comparisons(games))
    for index,g in enumerate(games):
        if index not in linked: g.pop("source_game_key",None)
    cache=bases.Cache(out,games,say,ppsspp,dolphin)
    for g in games:
        check_stop(stop)
        system,code=g["system"],g["gid"]
        g.update(console=r.NAMES.get(system,"Inconnue"),emu=EMULATORS.get(system,"À confirmer"),strategy=mode)
        recommendations=g.pop("diagnostic")
        exact=[]
        catalog=cache.db.get(system,{}).get(code,{})
        official=titres.TITLES.get((system,code)) or catalog.get("name")
        if official: g["title"]=official
        if g["kind"]:
            msg="Lancer le jeu de base, vérifier ensuite l’installation du complément." if g["kind"]=="complément" else "Vérifier l’édition et les fichiers associés dans l’émulateur."
            recommendations.append(rec("Contenu à vérifier","Profil suspendu",msg,"","Identification","Vérifier"))
        else:
            if not code:
                options=titres.candidates(system,g["title"]) or sorted(cache.candidates.get(system,{}).get(bases.title_key(g["title"]),()))
                if options:
                    recommendations.append(rec("Identifiant à confirmer",", ".join(options[:8])+("…" if len(options)>8 else ""),
                        "Même titre et même console. Vérifier la référence affichée par l’émulateur puis la saisir dans « Noter un essai ». La région reste à confirmer.",
                        bases.source(system) if system in bases.SONY else "","Indice par nom uniquement","Vérifier"))
            if system=="psp": exact=ppsspp_data.lookup(code,cache.psp)
            elif system in {"wii","gc"}: exact=dolphin_data.lookup(code,g["revision"],cache.dolphin)
            elif system in {"ps1","ps2"}: exact=sony_rows(system,catalog)
            exact.extend(titres.lookup(system,code))
            if recommendations and system=="ps3" and "mémoire" in recommendations[0]["value"]:
                exact=[x for x in exact if "LLVM" not in x["setting"]]
            recommendations.extend(exact)
            recommendations.extend(format_tips(g))
            initial=defaults(g,mode,catalog.get("flags",set()))
            if system=="switch" and code=="0100D2F00D5C0000":
                initial=initial[1:]  # Switch Sports requires motion controls.
            recommendations.extend(initial)
            if system in {"wii","gc","ps2","psp","3ds","wiiu","switch","ps3"}:
                instruction={"Qualité":"Monter d’un seul palier après une partie stable, puis comparer la netteté et les ralentissements.",
                    "Autonomie":"Comparer le mode normal sur la même scène, sans surplus de résolution. Garder la cadence du jeu si le mode normal ralentit.",
                    "Équilibre":"Commencer en mode normal. Si la vitesse baisse durablement, comparer le mode Performance sur la même scène avant de le conserver."}[mode]
                recommendations.append(rec("Pocket 6 · "+mode,"Comparer après la compilation",instruction,
                    "","Essai sur 8 Go","Mesurer"))
            for entry in bases.er_matches(cache.er,g,g["emu"]):
                details=" · ".join(str(x)[:150] for x in entry["details"][:8]) or "Aucune valeur de réglage exploitable dans ce retour."
                recommendations.append(rec("Autre Pocket 6 · "+entry["model"],str(entry.get("label",""))[:65]+" · "+str(entry.get("date",""))[:10],
                   details+" Comparaison par nom exact normalisé, système et émulateur. Édition et version à vérifier.",
                   "https://www.emuready.com/listings/"+str(entry.get("id",""))[:70],"Communauté · non validé chez vous","Comparer"))
        g.update(specific=bool(exact),recommendations=recommendations)
        if not exact and not g["kind"]: g["notes"].append("Aucun conseil spécifique confirmé dans les bases chargées. Points de départ à tester.")
    return games,cache.ref

def save(r,out,games,refs,say=print,demo=False,lang="fr"):
    import rapport, i18n
    tr=lambda s:i18n.text(s,lang)
    games=i18n.localized(games,lang)
    if lang=="en":
        for g in games:
            if g.get("format")=="DOSSIER": g["format"]="FOLDER"
    out.mkdir(parents=True,exist_ok=True)
    now=datetime.now()
    tag=("exemple-" if demo else "conseils-")+now.strftime("%Y%m%d-%H%M%S")+"-"+uuid.uuid4().hex[:6]
    html,flat,detail=(out/(tag+suffix) for suffix in (".html",".csv",".json"))
    generated=now.strftime("%d/%m/%Y à %H:%M")
    if lang=="en": generated=now.strftime("%Y-%m-%d %H:%M")
    if demo: generated=tr("DÉMONSTRATION • Données fictives")+" • "+generated
    with html.open("x",encoding="utf8") as f: f.write(rapport.render(games,refs,generated,lang))
    with flat.open("x",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f,delimiter=";")
        writer.writerow([tr(label) for label in ["Titre","Console","Identifiant","Origine ID","Émulateur","Format","État","Chemin","Option","Action","Valeur","Pourquoi","Portée","Référence","Source"]])
        for g in games:
            for a in g["recommendations"]:
                row=[g[k] for k in ("title","console","gid","identity","emu","format","status","path")]+[a[k] for k in ("setting","action","value","reason","confidence","source")]
                writer.writerow([r.csvsafe(x) for x in row+[g.get("origin","")]])
    with detail.open("x",encoding="utf-8") as f:
        json.dump(dict(version=r.VERSION,date=generated,refs=refs,games=games),f,indent=2,ensure_ascii=False)
    say(f"{len(games)} fiches • {sum(g['specific'] for g in games)} avec conseil spécifique • {html}")
    return html
