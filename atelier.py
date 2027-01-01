"""Orchestration des audits et des fiches de réglages."""
from pathlib import Path
import json
import csv
import bases
import conseils
import identification as ids
from nintendo import check_stop

def build(r,raw,out,say=print,stop=lambda:False,mode="Équilibre",ppsspp="",dolphin="",demo=False,lang="fr"):
    games,refs=conseils.advise(r,raw,out,mode,say,stop,ppsspp,dolphin,lang)
    check_stop(stop)
    path=conseils.save(r,out,games,refs,say,demo,lang)
    return raw,games,path

def from_usb(r,rows):
    names={v:k for k,v in r.NAMES.items()}
    return [ids.game(names.get(row[1],"?"),row[-1]) for row in rows if len(row)==5]

def from_report(r,path,stop=lambda:False):
    if not path.is_file() or path.stat().st_size>64*1024**2: raise ValueError("Rapport absent ou supérieur à 64 Mio")
    # Imported names alone cannot prove two files from different reports are
    # the same edition. Keep their test histories scoped to this report.
    report=ids.receipt_id(path)
    def scoped(games):
        for g in games:
            g["game_key"]=ids.hashkey("report",report,g["game_key"])
        return games
    if path.suffix.lower()==".csv":
        with path.open("r",encoding="utf-8-sig",newline="") as file:
            table=csv.reader(file,delimiter=";")
            header=next(table,[])
            if not {"Chemin Android","Android path"}.intersection(header): raise ValueError("Choisir un fichier bibliotheque-*.csv ou audit-*.json")
            return scoped(from_usb(r,table))
    data=json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data,dict) or not isinstance(data.get("entries"),list): raise ValueError("Choisir un rapport d’audit JSON v2 ou v3.")
    entries=[]
    for entry in data["entries"]:
        check_stop(stop)
        if not isinstance(entry,dict) or not isinstance(entry.get("path"),str) or not isinstance(entry.get("system"),str): continue
        if entry.get("titles") and not isinstance(entry["titles"],dict): continue
        if not all(isinstance(v,str) for v in (entry.get("titles") or {}).values()): continue
        entries.append(r.Entry(entry["path"],entry["system"],0,str(entry.get("status","")),target=str(entry.get("target","")),titles=entry.get("titles") or {}))
    return scoped(ids.entries(r,entries,None,None,stop))

def example():
    games=[ids.game(s,p) for s,p in (
        ("ps3","ps3/FIFA 19 [NPEB02461].ps3"),("wiiu","wiiu/Mario Kart 8 [000500001010ED00].wua"),
        ("switch","switch/Mario Kart 8 Deluxe [0100152000022000].xcz"),
        ("switch","switch/Splatoon 3 [0100C2500FC20000].nsp"),
        ("wii","wii/Mario Kart Wii [RMCP01].rvz"),("psp","psp/Exemple PSP.cso"),
        ("ps2","ps2/Exemple PS2.chd"),
        ("switch","switch/Mario Kart 8 Deluxe [0100152000022000].xci"))]
    for g in games: g["game_key"]=ids.hashkey("demo",g["game_key"])
    # Le couple est créé uniquement pour montrer la navigation dans la démonstration.
    original=next(g for g in games if g["format"]=="XCI")
    copy=next(g for g in games if g["format"]=="XCZ")
    copy["source_game_key"]=original["game_key"]
    copy["notes"].append("Exemple fictif d’une conversion. Aucun lancement n’a été testé.")
    return games

def export_after(r,out,raw,results,say=print):
    """Transmet l’identité connue aux conversions réalisées par ce programme."""
    result=list(raw)
    bypath={g["path"]:g for g in raw}
    history=conseils.records(out)
    for path,target,status,*_ in results:
        if status!="converti": continue
        original=bypath.get(str(path).replace("\\","/"))
        if not original: continue
        original=dict(original)
        conseils.personalise(original,history.get(original["game_key"],[]))
        full=out/"convertis"/target
        recorded=False
        # A local receipt can rediscover even an unidentified copy. An ID is
        # still required before creating a comparison link or a title profile.
        if not original["kind"]:
            try:
                ids.remember(out,full,original)
                recorded=True
            except (OSError,ValueError) as err: say("Fiche de correspondance ignorée — "+str(err))
        output=ids.game(original["system"],target,out/"convertis",out=out if recorded else None)
        if output.get("source_game_key")!=original["game_key"]:
            output.pop("source_game_key",None)
        output["notes"].append("Copie contrôlée de "+original["path"]+". Validation en jeu distincte de celle de l’original.")
        result.append(output)
    return result

def cli(r,argv,default_lang="fr"):
    """Build local recommendations using either language's command aliases."""
    from cli_language import CLI
    import collection_rp6
    cli=CLI(argv,default_lang)
    choose=cli.choose
    cmd="advice" if default_lang=="en" else "conseils"
    parser=cli.parser(prog=f"{Path(r.sys.argv[0]).name} {cmd}",description=choose(
        "Recommandations hors ligne ou enrichies sur demande. Aucune conversion.",
        "Generate offline recommendations. Online updates are optional. No game files are converted."))
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument(*cli.aliases("--bibliotheque","--library"),dest="library",action="store_true",
                       help=choose("Relire les derniers inventaires PC et USB","Read the latest PC and USB inventories"))
    group.add_argument("--source",metavar=choose("DOSSIER","DIR"),
                       help=choose("Dossier local des jeux","Local games folder"))
    group.add_argument(*cli.aliases("--rapport","--report"),dest="rapport",metavar=choose("FICHIER","FILE"),
                       help=choose("audit-*.json v2/v3 ou bibliotheque-*.csv, sans accès aux jeux",
                                   "Read audit-*.json v2/v3 or bibliotheque-*.csv without opening game files"))
    group.add_argument(*cli.aliases("--exemple","--demo"),"--example",dest="exemple",action="store_true",
                       help=choose("Rapport de démonstration sans jeu","Show a sample report without needing any games"))
    parser.add_argument(*cli.aliases("--sortie","--out"),dest="sortie",required=True,
                        metavar=choose("DOSSIER","DIR"),help=choose("Dossier de sortie","Output folder"))
    objectives={"equilibre":"equilibre","autonomie":"autonomie","qualite":"qualite",
                "balanced":"equilibre","battery":"autonomie","quality":"qualite"}
    parser.add_argument(*cli.aliases("--objectif","--objective"),dest="objectif",choices=list(objectives),
                        metavar=choose("OBJECTIF","OBJECTIVE"),default="equilibre",
                        help=choose("Choisir equilibre (par défaut), autonomie ou qualite",
                                    "Choose balanced (default), battery or quality"))
    parser.add_argument("--ppsspp",default="",metavar=choose("CHEMIN","PATH"),
                        help=choose("compat.ini ou APK local du projet","Local PPSSPP compat.ini or APK"))
    parser.add_argument("--dolphin",default="",metavar=choose("CHEMIN","PATH"),
                        help=choose("Dossier GameSettings ou APK local du projet","Local Dolphin GameSettings folder or APK"))
    sources={"catalogues":"catalogues","catalogs":"catalogues","dolphin":"dolphin",
             "communaute":"communaute","community":"communaute"}
    parser.add_argument(*cli.aliases("--actualiser","--refresh"),dest="actualiser",nargs="+",action="extend",
                        choices=list(sources),metavar="SOURCE",help=choose(
                            "Autoriser l’accès à catalogues, dolphin ou communaute. dolphin demande les profils à GitHub par identifiant de jeu.",
                            "Allow network access to catalogs, dolphin or community. dolphin requests profiles from GitHub by detected game ID."))
    a=parser.parse_args(argv)
    out=Path(a.sortie).expanduser().resolve()
    if a.source:
        root,out=r.check_roots(a.source,a.sortie)
        es,ws=r.scan(root,say=cli.say)
        r.save_reports(out,root,es,ws)
        raw=ids.entries(r,es,root,out,lambda:False)
        raw=collection_rp6.save(r,out,"PC",raw)
    elif a.library: raw=collection_rp6.load(r,out)
    elif a.rapport: raw=from_report(r,Path(a.rapport))
    else: raw=example()
    mode=dict(zip(("equilibre","autonomie","qualite"),conseils.STRATEGIES))[objectives[a.objectif]]
    for name in dict.fromkeys(sources[x] for x in (a.actualiser or [])):
        try: bases.refresh(out,raw,name,lambda:False,cli.say)
        except (ValueError,OSError,KeyError,AttributeError,TypeError,RecursionError) as err:
            print(choose("Source indisponible, utilisation des données locales —",
                         "Source unavailable. Using local data —"),cli.text(str(err)))
    build(r,raw,out,say=cli.say,mode=mode,ppsspp=a.ppsspp,dolphin=a.dolphin,demo=a.exemple,lang=a.lang)
