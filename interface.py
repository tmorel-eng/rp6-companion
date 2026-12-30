"""Interface locale pour Windows, macOS et Linux."""
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from tkinter.scrolledtext import ScrolledText

import atelier
import bases
import conseils
import bibliotheque as lib
import diagnostic_usb as usb

def show(r):
    win=tk.Tk()
    win.title("Retroid Pocket 6   •   Atelier de jeux   /   "+r.VERSION)
    win.geometry(f"{min(1050,win.winfo_screenwidth()-24)}x{min(740,win.winfo_screenheight()-70)}")
    win.minsize(800,580)
    style=ttk.Style(win)
    if "clam" in style.theme_names(): style.theme_use("clam")
    style.configure(".",font=("Segoe UI",10))
    style.configure("Treeview",rowheight=24)
    style.configure("TNotebook.Tab",padding=(10,6))
    style.configure("TButton",padding=(9,4))
    style.configure("Accent.TButton",background="#00695c",foreground="white")
    style.map("Accent.TButton",background=[("active","#005346")])
    top=tk.Frame(win,bg="#122643",pady=8,padx=12)
    top.pack(fill="x")
    tk.Label(top,text="RETROID   /   POCKET 6",fg="#72e0cb",bg="#122643",font=("Segoe UI",12,"bold")).pack(side="left")
    tk.Label(top,text="8 Go     •     Outils locaux     •     v"+r.VERSION,fg="white",bg="#122643").pack(side="right")
    main=ttk.Frame(win,padding=(10,5))
    main.pack(fill="both",expand=True)
    state=tk.StringVar(value="Prêt")
    cancel=threading.Event()
    work=queue.Queue()
    busy=False
    def say(s):
        work.put(("line",str(s)))
    def pump():
        nonlocal busy
        for _ in range(120):
            try: kind,v=work.get_nowait()
            except queue.Empty: break
            if kind=="line":
                journal.configure(state="normal")
                journal.insert("end",v+"\n")
                journal.see("end")
                journal.configure(state="disabled")
            elif kind=="end":
                busy=False
                state.set("Prêt")
                bar.stop()
            elif kind=="call":
                try: v()
                except Exception as exc: say("Erreur d'affichage — "+str(exc))
            elif kind=="error": messagebox.showerror("Opération non terminée",v)
        win.after(90,pump)
    def run(label,fn,done=None):
        nonlocal busy
        if busy:
            say("Une opération est déjà en cours.")
            return
        busy=True
        cancel.clear()
        state.set(label)
        bar.start(12)
        def worker():
            try:
                result=fn()
                if done: work.put(("call",lambda: done(result)))
            except InterruptedError: say("Arrêt demandé.")
            except Exception as exc:
                say("Erreur — "+str(exc))
                work.put(("error",str(exc)))
            finally: work.put(("end",None))
        threading.Thread(target=worker,daemon=True).start()
    def safe(fn):
        def wrapped():
            try: fn()
            except Exception as exc: messagebox.showerror("À vérifier",str(exc))
        return wrapped
    def line(parent):
        f=ttk.Frame(parent)
        f.pack(fill="x",pady=3)
        return f
    def btn(parent,text,fn,accent=False):
        b=ttk.Button(parent,text=text,command=safe(fn),style="Accent.TButton" if accent else "TButton")
        b.pack(side="left",padx=(0,6))
        return b
    def label(parent,text,width=None):
        ttk.Label(parent,text=text,width=width if width else -1).pack(side="left",padx=(0,6))
    def hint(parent,text):
        ttk.Label(parent,text=text,foreground="#344d63",wraplength=760).pack(anchor="w",pady=(3,5))
    def entry(parent,var,caption="",width=0):
        if caption: label(parent,caption)
        e=ttk.Entry(parent,textvariable=var,width=width or 32)
        e.pack(side="left",expand=not width,fill="x" if not width else "none",padx=(0,5))
    def pick(parent,caption,var,folder=False):
        f=line(parent)
        label(f,caption,20)
        entry(f,var)
        def choose():
            path=filedialog.askdirectory() if folder else filedialog.askopenfilename()
            if path: var.set(path)
        btn(f,"Parcourir",choose)
    def check(f,text,var):
        ttk.Checkbutton(f,text=text,variable=var).pack(side="left",padx=(0,12))
    def grid(parent,cols):
        frame=ttk.Frame(parent)
        frame.pack(fill="both",expand=True,pady=4)
        tree=ttk.Treeview(frame,columns=[c[0] for c in cols],show="headings",height=5,selectmode="browse")
        for i,(name,width) in enumerate(cols):
            tree.heading(name,text=name)
            tree.column(name,width=width,stretch=(i==len(cols)-1),minwidth=55)
        scroll=ttk.Scrollbar(frame,orient="vertical",command=tree.yview)
        scroll.pack(side="right",fill="y")
        xscroll=ttk.Scrollbar(frame,orient="horizontal",command=tree.xview)
        xscroll.pack(side="bottom",fill="x")
        tree.configure(yscrollcommand=scroll.set,xscrollcommand=xscroll.set)
        tree.pack(fill="both",expand=True)
        return tree
    def openpath(path):
        if not path.exists(): raise ValueError("Le dossier ou le document n'existe pas encore.")
        if os.name=="nt": os.startfile(str(path))
        else: subprocess.Popen(["open" if sys.platform=="darwin" else "xdg-open",str(path)])
    source=tk.StringVar()
    output=tk.StringVar(value=str(Path.home()/"Retroid-resultats"))
    def dest():
        if not output.get().strip(): raise ValueError("Indiquer un dossier de résultats.")
        if source.get().strip(): return r.check_roots(source.get(),output.get())[1]
        return Path(output.get()).expanduser().resolve()
    pick(main,"Dossier de résultats",output,True)
    foot=line(main)
    foot.pack_configure(side="bottom")
    btn(foot,"Arrêter",lambda: cancel.set())
    btn(foot,"Ouvrir les résultats",lambda: openpath(dest()))
    btn(foot,"Mode d’emploi",lambda: openpath(r.BASE/"LISEZ-MOI.md"))
    ttk.Label(foot,textvariable=state).pack(side="left",padx=8)
    bar=ttk.Progressbar(foot,mode="indeterminate",length=110)
    bar.pack(side="right")
    journal=ScrolledText(main,height=5,font=("Consolas",9),bg="#152c42",fg="#def5f4",state="disabled",wrap="word")
    journal.pack(side="bottom",fill="x",pady=3)
    book=ttk.Notebook(main)
    book.pack(fill="both",expand=True)
    def tab(text):
        f=ttk.Frame(book,padding=8)
        book.add(f,text=text)
        return f
    pc=tab("Audit PC")
    advisor=tab("Conseils")
    refs=tab("Sources")
    cat=tab("Bibliothèque USB")
    prof=tab("Profils et ES-DE")
    test=tab("Diagnostic USB")
    settings=tab("Utilitaires")
    tools={k:tk.StringVar() for k in r.TOOLS}
    def toolset(): return {k:r.find_tool(k,v.get().strip()) for k,v in tools.items()}
    def device(): return usb.Device(r.find_tool("adb",tools["adb"].get().strip()))
    hint(settings,"Laisser vide pour la détection dans tools ou dans le PATH. Indiquer seulement des exécutables de confiance.")
    for key,name in zip(tools,["CHDMan","DolphinTool","maxcso","ZArchive","NSZ","ADB"]):
        pick(settings,name,tools[key])
    btn(line(settings),"Vérifier les chemins",lambda: [say(k+" — "+(v or "absent")) for k,v in toolset().items()])
    cards=[]
    originals=[]
    scanned=[]
    report_path=None
    simulated=False
    objective=tk.StringVar(value="Équilibre")
    psp_data=tk.StringVar()
    gc_data=tk.StringVar()
    linked_key=tk.StringVar()
    linked_name=tk.StringVar()
    term=tk.StringVar()
    def opts(): return (objective.get(),psp_data.get(),gc_data.get())
    def make(dataset,out,options,demo=False):
        return atelier.build(r,dataset,out,say,cancel.is_set,*options,demo)
    def refresh_cards(*args):
        cardview.delete(*cardview.get_children())
        for i,g in enumerate(cards):
            if term.get().casefold() not in " ".join((g["title"],g["console"],g["gid"],g["format"],g["status"],g["emu"])).casefold(): continue
            cardview.insert("","end",iid=str(i),values=(g["console"],g["format"],g["title"],g["gid"],g["status"],g["recommendations"][0]["value"]))
    def setcards(bundle,jump=False,demo=False):
        nonlocal report_path,simulated
        data,games,report_path=bundle
        originals[:]=data
        cards[:]=games
        simulated=demo
        linked_key.set("")
        linked_name.set("")
        term.set("")
        refresh_cards()
        if jump: book.select(advisor)
        if demo: say("Démonstration avec titres fictivement présents. Relancer l’audit pour voir ses jeux.")
    def rebuild():
        if report_path is None: raise ValueError("Commencer par un audit, une importation ou la démonstration.")
        args=(list(originals),dest(),opts(),simulated)
        run("Recalcul",lambda: make(*args),lambda result:setcards(result,True,args[-1]))
    def report():
        if not report_path: raise ValueError("Commencer par un audit, une importation ou la démonstration.")
        openpath(report_path)
    def selected():
        if not cardview.selection(): raise ValueError("Choisir un titre dans le tableau Conseils.")
        return cards[int(cardview.selection()[0])]
    def observe_card():
        if simulated: raise ValueError("Lancer d’abord un audit réel.")
        if busy: return
        g=selected()
        if g["kind"]: raise ValueError("Choisir un jeu de base non ambigu.")
        linked_key.set(g["game_key"])
        linked_name.set(g["title"]+" • "+g["format"])
        trial_name.set(linked_name.get())
        transfer.set(False)
        pkg.set({"ps3":"aenu.aps3e"}.get(g["system"],""))
        book.select(test)
        say("Choisir le paquet Android de "+g["emu"]+" et lancer ce jeu. Le rapport se rattache à la fiche sélectionnée.")
    def note_card():
        if simulated: raise ValueError("Lancer d’abord un audit réel.")
        if busy: return
        g=selected()
        dialog=tk.Toplevel(win)
        dialog.title("Retour de test • "+g["title"])
        dialog.transient(win)
        dialog.grab_set()
        form=ttk.Frame(dialog,padding=15)
        form.pack(fill="both",expand=True)
        hint(form,g["path"]+"  •  "+g["identity"])
        version=tk.StringVar()
        code=tk.StringVar(value=g["gid"])
        status=tk.StringVar(value="À tester")
        entry(line(form),code,"ID confirmé (facultatif)")
        entry(line(form),version,"Version de l’émulateur")
        row=line(form)
        label(row,"Résultat")
        ttk.Combobox(row,textvariable=status,values=conseils.STATUSES,state="readonly").pack(side="left")
        hint(form,"Noter la version, le pilote, les options changées et le résultat. Valider seulement après une partie, un test des commandes, du son et de la sauvegarde.")
        content=ScrolledText(form,width=65,height=5,wrap="word")
        content.pack(fill="both",expand=True)
        def save():
            if busy: return
            conseils.observation(dest(),g,status.get(),content.get("1.0","end").strip(),code.get().strip(),version.get().strip())
            dialog.destroy()
            rebuild()
        btn(line(form),"Enregistrer",save,True)
    def import_report():
        path=filedialog.askopenfilename(filetypes=[("Audit JSON ou catalogue CSV","*.json *.csv")])
        if not path: return
        out,options=dest(),opts()
        run("Import local",lambda:make(atelier.from_report(r,Path(path),cancel.is_set),out,options),lambda value:setcards(value,True))
    def demo():
        out,options=dest(),opts()
        run("Exemple",lambda:make(atelier.example(),out,options,True),lambda value:setcards(value,True,True))
    row=line(advisor)
    btn(row,"Ouvrir le rapport",report,True)
    ttk.Combobox(row,textvariable=objective,values=conseils.STRATEGIES,state="readonly",width=11).pack(side="left",padx=(0,5))
    btn(row,"Recalculer",rebuild)
    btn(row,"Importer un rapport",import_report)
    btn(row,"Démonstration",demo)
    hint(advisor,"Audit PC ou bibliothèque USB pour commencer. Ouvre le rapport HTML pour les options détaillées et leurs sources. Les résultats restent à vérifier en jeu.")
    row=line(advisor)
    entry(row,term,"Filtre")
    btn(row,"Noter un essai",note_card)
    btn(row,"Diagnostic lié",observe_card)
    btn(row,"Profil",lambda:preset(selected()["title"],selected()["console"],selected()["path"],selected()["gid"]))
    cardview=grid(advisor,[("Console",77),("Format",74),("Titre",199),("Identifiant",153),("État",130),("Première piste",430)])
    term.trace_add("write",refresh_cards)
    cardview.bind("<<TreeviewSelect>>",lambda event:say(selected()["path"]+" • "+selected()["recommendations"][0]["reason"]) if cardview.selection() else None)
    def open_game(event):
        import webbrowser
        item=cardview.identify_row(event.y)
        if not item or not report_path: return
        link=report_path.resolve().as_uri()+"#fiche-"+item
        if not webbrowser.open(link): report()
    cardview.bind("<Double-1>",lambda event:safe(lambda:open_game(event))())
    hint(refs,"Facultatif. L’audit fonctionne hors ligne. Les boutons ci-dessous actualisent seulement des données publiques, conservées sous bases dans les résultats. Les réglages de la console restent inchangés.")
    def update(mode):
        out,options,data=dest(),opts(),list(cards)
        message={"catalogues":"Télécharger les catalogues complets DuckStation, PCSX2 et PPSSPP (GitHub) ? Aucune liste de jeux transmise.",
                 "dolphin":"Demander à GitHub les fichiers INI publics correspondant aux identifiants GameCube et Wii détectés ? Les noms de ces INI révèlent les identifiants des jeux et parfois leurs révisions.",
                 "communaute":"Demander les rapports publics du modèle Retroid Pocket 6 à EmuReady ? Aucun titre, réglage ou résultat personnel ne sera envoyé."}[mode]
        if mode=="dolphin" and not any(g["system"] in {"gc","wii"} and g["gid"] for g in data):
            raise ValueError("Aucun identifiant GameCube ou Wii dans l’audit actif.")
        if not messagebox.askyesno("Connexion Internet facultative",message,default="no"): return
        old=list(originals)
        sim=simulated
        def do():
            bases.refresh(out,data,mode,cancel.is_set,say)
            if old: return make(old,out,options,sim)
        run("Actualisation",do,lambda value:setcards(value,True,sim) if value else None)
    row=line(refs)
    btn(row,"PS1 · PS2 · PSP",lambda:update("catalogues"),True)
    btn(row,"Profils Dolphin",lambda:update("dolphin"))
    btn(row,"Retours Pocket 6",lambda:update("communaute"))
    hint(refs,"Pour Dolphin, auditer les jeux avant de demander les profils. Les retours communautaires ne prouvent pas la compatibilité avec la version 8 Go. PCSX2 sert uniquement de référence pour NetherSX2.")
    pick(refs,"PPSSPP · INI / APK",psp_data)
    pick(refs,"Dolphin · APK / ZIP",gc_data)
    btn(line(refs),"Choisir un dossier GameSettings",lambda:gc_data.set(filedialog.askdirectory() or gc_data.get()))
    hint(refs,"Ces choix locaux remplacent les données téléchargées pour la session. Utiliser un fichier de confiance de la version installée, puis Recalculer dans Conseils. Effacer le champ pour revenir au cache.")
    pick(pc,"Dossier de jeux PC",source,True)
    flags=[tk.BooleanVar() for _ in range(4)]
    row=line(pc)
    for name,var in zip(["PS2 DVD","Repérer les doublons","Wii U (WUA / WUX)","Switch 1 (essai Eden)"],flags):
        check(row,name,var)
    hint(pc,"Les conversions Nintendo sont facultatives. Valide chaque format sur la Retroid avant de lancer un lot.")
    jobs=[]
    last=None
    filter_var=tk.StringVar(value="Tous")
    search=tk.StringVar()
    def scan_args():
        if not source.get().strip(): raise ValueError("Choisir un dossier de jeux sur le PC.")
        out=dest()
        return (Path(source.get()).expanduser().resolve(),out,*[v.get() for v in flags])
    def matches():
        return [(i,e) for i,e in enumerate(jobs) if (filter_var.get()=="Tous" or e.method==filter_var.get())
                and search.get().casefold() in e.path.casefold()]
    def refresh(*a):
        table.delete(*table.get_children())
        for i,e in matches():
            table.insert("","end",iid=str(i),values=(r.NAMES.get(e.system,e.system),e.method or "—",e.status,r.gib(e.effective()),e.path))
    def audit():
        args=scan_args()
        options=opts()
        root,out,*scan_flags=args
        def do():
            entries,warnings=r.scan(root,cancel.is_set,say,*scan_flags)
            if cancel.is_set(): raise InterruptedError()
            _,csv=r.save_reports(out,root,entries,warnings)
            r.print_summary(r.summarize(entries),say)
            say(f"Rapport — {csv}   •   {len(warnings)} avertissement(s)")
            info=atelier.ids.entries(r,entries,root,out,cancel.is_set)
            return [e for e in entries if e.status not in {"interne","piste","annexe"}],make(info,out,options)
        def done(data):
            nonlocal last
            last=args
            jobs[:]=data[0]
            scanned[:]=data[1][0]
            setcards(data[1])
            filters.configure(values=["Tous"]+sorted({e.method for e in jobs if e.method}))
            filter_var.set("Tous")
            search.set("")
            refresh()
        run("Audit",do,done)
    row=line(pc)
    btn(row,"Auditer",audit,True)
    btn(row,"Rapport de réglages",report)
    filters=ttk.Combobox(row,textvariable=filter_var,values=["Tous"],state="readonly",width=10)
    filters.pack(side="left",padx=5)
    filters.bind("<<ComboboxSelected>>",refresh)
    entry(row,search,"Recherche")
    search.trace_add("write",refresh)
    actions=line(pc)
    def picked():
        if not table.selection(): raise ValueError("Sélectionner un jeu dans le tableau.")
        return jobs[int(table.selection()[0])]
    def convert(batch):
        if not last or last!=scan_args(): raise ValueError("Lancer un audit avec les options actuelles.")
        root,out=last[:2]
        selection=[e for _,e in matches() if e.method] if batch else [picked()]
        if not selection or not selection[0].method: raise ValueError("Aucune conversion active pour cette sélection. Voir le rapport.")
        prompt=f"{len(selection)} conversion(s) vers {out / 'convertis'}.\nLes sources restent en place."
        if batch and any(e.method in r.nt.NINTENDO or e.method=="ps2dvd" for e in selection):
            prompt+="\n\nAs-tu testé chaque format du lot sur la Retroid, avec les mises à jour et sauvegardes ?"
        if not messagebox.askyesno("Confirmer",prompt,default="no"): return
        paths=toolset()
        options=opts()
        prior=list(scanned)
        def process():
            rows=r.execute(root,out,selection,paths,cancel.is_set,say)
            new=atelier.export_after(r,out,prior,rows,say)
            return rows,None if cancel.is_set() else make(new,out,options)
        def done(result):
            rows,bundle=result
            if bundle:
                scanned[:]=bundle[0]
                setcards(bundle)
            targets=[x[1] for x in rows if x[2]=="converti"]
            if len(targets)==1:
                usbfile.set(str(out/"convertis"/targets[0]))
                say("Fichier proposé dans Diagnostic USB. Transfert désactivé par défaut.")
        run("Conversions",process,done)
    btn(actions,"Convertir la ligne",lambda: convert(False),True)
    btn(actions,"Convertir le lot filtré",lambda: convert(True))
    btn(actions,"Préparer un profil",lambda: from_pc(picked()))
    table=grid(pc,[("Console",95),("Format",74),("État",88),("Volume",90),("Source",580)])
    table.bind("<<TreeviewSelect>>",lambda e:say(picked().note or picked().target or picked().path) if table.selection() else None)
    titles=tk.StringVar()
    serial=tk.StringVar()
    emu=tk.StringVar(value="aPS3e")
    assoc=tk.StringVar()
    native=tk.StringVar()
    trial=tk.BooleanVar()
    row=line(prof)
    entry(row,titles,"Titre")
    entry(row,serial,"Identifiant",19)
    entry(row,emu,"Émulateur",14)
    entry(line(prof),assoc,"Jeu associé")
    pick(prof,"Profil exporté (fac.)",native)
    check(line(prof),"Essai aPS3e sur une copie du YML de ce jeu, tâches de compilation LLVM 4 → 2",trial)
    hint(prof,"Notes de réglage, version de l’émulateur et résultat de l’essai. L’application du profil se fait dans l’émulateur.")
    row=line(prof)
    def saveprofile():
        say("Profil enregistré — "+str(lib.profile(r,dest(),titles.get(),serial.get().strip(),emu.get(),notes.get("1.0","end").strip(),assoc.get(),native.get(),trial.get())))
    btn(row,"Sauvegarder le profil",saveprofile,True)
    btn(row,"Créer le raccourci PS3",lambda: say("Raccourci — "+str(lib.shortcut(r,dest(),titles.get(),serial.get().strip()))))
    btn(row,"Voir les profils",lambda: openpath(dest()/"profils"))
    notes=ScrolledText(prof,height=4,wrap="word",font=("Segoe UI",10))
    notes.pack(fill="both",expand=True)
    def preset(name,system,path,ident=""):
        titles.set(re.sub(r'[\x00-\x1f\\/:*?"<>|]+', ' –', name)[:140].strip().rstrip('.'))
        serial.set(ident)
        assoc.set(path)
        native.set("")
        trial.set(False)
        emu.set(next((conseils.EMULATORS.get(k,"") for k,v in r.NAMES.items() if v==system),""))
        notes.delete("1.0","end")
        book.select(prof)
    def from_pc(e):
        name=Path(e.path).parent.parent.name if e.titles else Path(e.path).stem
        codes=re.findall(r"(?i)(?<![a-z0-9])([a-z]{4}\d{5}|01[a-f0-9]{14})(?![a-z0-9])",name)
        ident=next((x[:16] for x in e.titles.values() if x.startswith("00050000")),codes[0].upper() if len(codes)==1 else "")
        preset(name,r.NAMES.get(e.system),e.target or e.path,ident)
    folders=tk.StringVar(value="/sdcard/ROMs")
    query=tk.StringVar()
    records=[]
    hint(cat,"Vue des fichiers de jeux accessibles sur la console. Sépare les dossiers par un point-virgule. Les installations privées peuvent manquer. Pour jouer sur la Retroid, utilise ES-DE.")
    row=line(cat)
    entry(row,folders,"Dossiers Android")
    def loadcat():
        dev,path,out=device(),folders.get(),dest()
        options=opts()
        def do():
            data=lib.catalog(r,dev,path,out,cancel.is_set,say)
            return data,make(atelier.from_usb(r,data),out,options)
        def done(data):
            records[:]=data[0]
            setcards(data[1])
            showcat()
        run("Bibliothèque",do,done)
    btn(row,"Lire par USB",loadcat,True)
    row=line(cat)
    entry(row,query,"Filtrer les jeux")
    def catprofile():
        if not listing.selection(): raise ValueError("Sélectionner un jeu.")
        name,system,_,_,path=records[int(listing.selection()[0])]
        preset(name,system,path)
    btn(row,"Préparer un profil",catprofile)
    listing=grid(cat,[("Titre présumé",240),("Console",98),("Format",72),("Type",96),("Chemin Android",510)])
    def showcat(*a):
        listing.delete(*listing.get_children())
        for i,row in enumerate(records):
            if query.get().casefold() in " ".join(row).casefold(): listing.insert("","end",iid=str(i),values=row)
    query.trace_add("write",showcat)
    pkg=tk.StringVar(value="aenu.aps3e")
    duration=tk.StringVar(value="120")
    trial_name=tk.StringVar()
    visual=tk.BooleanVar()
    transfer=tk.BooleanVar()
    usbfile=tk.StringVar()
    receipts=[]
    hint(test,"Relie la console par USB. Autorise le débogage sur ce PC de confiance. Ferme le jeu avant le test. En observation seule, ouvre le jeu toi-même au signal.")
    row=line(test)
    packages=ttk.Combobox(row,textvariable=pkg,width=35)
    packages.pack(side="left",padx=(0,5))
    def detect():
        dev=device()
        def done(data):
            packages.configure(values=data)
            if data and pkg.get() not in data: pkg.set(data[0])
            say("Paquets possibles — "+(", ".join(data) or "aucun, saisie manuelle possible"))
        run("Détection",dev.detect,done)
    btn(row,"Détecter",detect)
    entry(row,duration,"Durée en secondes",6)
    entry(line(test),trial_name,"Jeu et réglage testé")
    row=line(test)
    btn(row,"Détacher la fiche",lambda:(linked_name.set(""),linked_key.set("")))
    ttk.Label(row,textvariable=linked_name).pack(side="left")
    check(line(test),"Analyser des images de l’écran en mémoire, sans les enregistrer (facultatif)",visual)
    row=line(test)
    check(row,"Copier un jeu et tenter le lancement (hors PS3 et Switch 2)",transfer)
    def prepare():
        dev=device()
        run("Préparation",dev.prepare,lambda _: say("Autorise Stockage interne / RP6_Test dans l’émulateur, puis lance le test."))
    btn(row,"Créer RP6_Test",prepare)
    pick(test,"Fichier PC à copier",usbfile)
    hint(test,"Le transfert nécessite l’accès de l’émulateur à RP6_Test. L’outil ne ferme aucun jeu. Le menu seul peut suffire à déclencher les mesures.")
    def monitor():
        dev=device()
        out=dest()
        ident=usb.package(pkg.get().strip())
        filename=Path(usbfile.get()) if transfer.get() else None
        if filename and ("aps3e" in ident or "sx2a" in ident): raise ValueError("Utiliser l'observation seule pour ce système.")
        if filename and not messagebox.askyesno("Copie sur la Retroid",f"Copier {filename.name} vers RP6_Test et demander le lancement dans {ident} ?\nAprès le test, ferme le jeu puis retire la copie avec le bouton prévu.",default="no"): return
        def receive(receipt): work.put(("call",lambda: receipts.append((dev,receipt))))
        key=linked_key.get()
        if key and not messagebox.askyesno("Diagnostic lié","Confirmer l’association avec "+linked_name.get()+" et le paquet "+ident+" ? Vérifie que le jeu lancé correspond bien à cette édition.",default="no"): return
        args=(ident,out,int(duration.get()),trial_name.get(),visual.get(),cancel.is_set,say,filename,receive,key)
        choices=opts()
        old=list(originals)
        def do():
            dev.observe(*args)
            if key and old and not cancel.is_set(): return make(old,out,choices)
        def on_result(value):
            if value: setcards(value,True)
            linked_name.set("")
            linked_key.set("")
        run("Observation",do,on_result)
    def remove():
        if not receipts: raise ValueError("Aucune copie USB vérifiée dans cette session.")
        dev,receipt=receipts[-1]
        if messagebox.askyesno("Nettoyage",f"Jeu fermé sur la même console ? Retirer uniquement RP6_Test/{receipt[0]} après vérification ?",default="no"):
            def done(_):
                receipts.pop()
                say("Copie de test retirée.")
            run("Nettoyage USB",lambda: dev.cleanup(receipt),done)
    row=line(test)
    btn(row,"Démarrer le diagnostic",monitor,True)
    btn(row,"Retirer la dernière copie USB",remove)
    def close():
        if busy:
            cancel.set()
            say("Arrêt demandé. Attendre la fin de l'opération avant de fermer.")
            return
        if receipts and not messagebox.askyesno("Copies USB","Il reste des copies dans RP6_Test. Quitter et les gérer ensuite depuis Fichiers ?"): return
        win.destroy()
    win.protocol("WM_DELETE_WINDOW",close)
    say("Choisis un dossier source puis Auditer. Les onglets USB peuvent être utilisés séparément.")
    pump()
    win.mainloop()
