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
import collection_rp6
import usb_series
import i18n
import rp6_check
import bases
import conseils
import bibliotheque as lib
import diagnostic_usb as usb
import gallery
import device_rp6
import dolphin_batch
import nintendo_batch
import batch_dialog
import kiosk_dialog
import benchmark_ui
import coach_ui
import pocket
import os_lab_ui
import os_lab
import coach
import sync_ui
import ota_info
import shelf_ui

def show(r, *, check_output=None):
    lang=i18n.system_language()
    def tr(s): return i18n.text(str(s),lang)
    win=tk.Tk()
    if check_output is not None: win.withdraw()
    static=[]
    tabs=[]
    headings=[]
    def register(widget,text):
        static.append((widget,text))
        widget.configure(text=tr(text))
        return widget
    win.title("RP6 Companion   /   "+r.VERSION)
    win.geometry(f"{min(1050,win.winfo_screenwidth()-24)}x{min(740,win.winfo_screenheight()-70)}")
    win.minsize(800,580)
    style=ttk.Style(win)
    if "clam" in style.theme_names(): style.theme_use("clam")
    style.configure(".",font=("Segoe UI",10))
    style.configure("Treeview",rowheight=24)
    style.configure("TNotebook.Tab",padding=(6,6))
    style.configure("TButton",padding=(9,4))
    style.configure("Accent.TButton",background="#00695c",foreground="white")
    style.map("Accent.TButton",background=[("active","#005346")])
    top=tk.Frame(win,bg="#122643",pady=8,padx=12)
    top.pack(fill="x")
    tk.Label(top,text="RETROID   /   POCKET 6",fg="#72e0cb",bg="#122643",font=("Segoe UI",12,"bold")).pack(side="left")
    lang_choice=tk.StringVar(value={"fr":"Français","en":"English"}[lang])
    language=ttk.Combobox(top,textvariable=lang_choice,values=["English","Français"],state="readonly",width=10)
    language.pack(side="right",padx=(10,0))
    tk.Label(top,text="8 GB     •     RP6 Companion     •     v"+r.VERSION,fg="white",bg="#122643").pack(side="right")
    main=ttk.Frame(win,padding=(10,5))
    main.pack(fill="both",expand=True)
    state=tk.StringVar(value=tr("Prêt"))
    cancel=threading.Event()
    work=queue.Queue()
    busy=False
    def say(s):
        work.put(("line",tr(s)))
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
                state.set(tr("Prêt"))
                bar.stop()
            elif kind=="call":
                try: v()
                except Exception as exc: say("Erreur d'affichage — "+str(exc))
            elif kind=="error": messagebox.showerror(tr("Opération non terminée"),tr(v))
        win.after(90,pump)
    def run(label,fn,done=None):
        nonlocal busy
        if busy:
            say("Une opération est déjà en cours.")
            return
        busy=True
        cancel.clear()
        state.set(tr(label))
        bar.start(12)
        def worker():
            try:
                result=fn()
                if done: work.put(("call",lambda: done(result)))
            except InterruptedError: say("Arrêt demandé.")
            except Exception as exc:
                say(tr("Erreur — ")+tr(exc))
                work.put(("error",str(exc)))
            finally: work.put(("end",None))
        threading.Thread(target=worker,daemon=True).start()
    def safe(fn):
        def wrapped():
            try: fn()
            except Exception as exc: messagebox.showerror(tr("À vérifier"),tr(exc))
        return wrapped
    def line(parent):
        f=ttk.Frame(parent)
        f.pack(fill="x",pady=3)
        return f
    def btn(parent,text,fn,accent=False):
        b=ttk.Button(parent,text=text,command=safe(fn),style="Accent.TButton" if accent else "TButton")
        register(b,text)
        b.pack(side="left",padx=(0,6))
        return b
    def label(parent,text,width=None):
        register(ttk.Label(parent,width=width if width else -1),text).pack(side="left",padx=(0,6))
    def hint(parent,text):
        register(ttk.Label(parent,foreground="#344d63",wraplength=760),text).pack(anchor="w",pady=(3,5))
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
        register(ttk.Checkbutton(f,variable=var),text).pack(side="left",padx=(0,12))
    def grid(parent,cols):
        frame=ttk.Frame(parent)
        frame.pack(fill="both",expand=True,pady=4)
        tree=ttk.Treeview(frame,columns=[c[0] for c in cols],show="headings",height=5,selectmode="browse")
        for i,(name,width) in enumerate(cols):
            headings.append((tree,name))
            tree.heading(name,text=tr(name))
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
    btn(foot,"Mode d’emploi",lambda: openpath(r.BASE/("LISEZ-MOI.md" if lang=="fr" else "GUIDE.md")))
    ttk.Label(foot,textvariable=state).pack(side="left",padx=8)
    bar=ttk.Progressbar(foot,mode="indeterminate",length=110)
    bar.pack(side="right")
    journal=ScrolledText(main,height=5,font=("Consolas",9),bg="#152c42",fg="#def5f4",state="disabled",wrap="word")
    journal.pack(side="bottom",fill="x",pady=3)
    book=ttk.Notebook(main)
    book.pack(fill="both",expand=True)
    def tab(text):
        f=ttk.Frame(book,padding=8)
        book.add(f,text=tr(text))
        tabs.append((f,text))
        return f
    home=tab("Accueil")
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
    for key,name in zip(tools,["CHDMan","DolphinTool","maxcso","ZArchive","ADB"]):
        pick(settings,name,tools[key])
    def check_installation(with_usb):
        out=dest()
        adb=r.find_tool("adb",tools["adb"].get().strip()) if with_usb else None
        folder_list=folders.get() if with_usb else ""
        def work():
            return rp6_check.run(r,out,lang,usb_requested=with_usb,adb=adb,folders=folder_list,stop=cancel.is_set)
        def done(data):
            ok,summary,path=data
            say(summary)
            say(str(path))
            popup=messagebox.showinfo if ok else messagebox.showwarning
            popup(tr("Vérification de l’installation"),summary+"\n\n"+str(path))
        run("Vérification de l’installation",work,done)
    row=line(settings)
    btn(row,"Vérifier les chemins",lambda: [say(k+" — "+(v or tr("absent"))) for k,v in toolset().items()])
    btn(row,"Tester le programme",lambda:check_installation(False),True)
    cards=[]
    originals=[]
    scanned=[]
    report_path=None
    simulated=False
    objective=tk.StringVar(value=tr("Équilibre"))
    psp_data=tk.StringVar()
    gc_data=tk.StringVar()
    linked_key=tk.StringVar()
    linked_name=tk.StringVar()
    term=tk.StringVar()
    def source_label(value,choices):
        return next((s for s in choices if value in (s,i18n.text(s,"en"))),choices[0])
    def opts(): return (source_label(objective.get(),conseils.STRATEGIES),psp_data.get(),gc_data.get())
    def make(dataset,out,options,demo=False):
        return atelier.build(r,dataset,out,say,cancel.is_set,*options,demo,lang)
    def refresh_cards(*args):
        cardview.delete(*cardview.get_children())
        for i,g in enumerate(cards):
            if term.get().casefold() not in " ".join((g["title"],g["console"],g["gid"],g["format"],tr(g["status"]),g["emu"],g.get("origin",""))).casefold(): continue
            cardview.insert("","end",iid=str(i),values=(tr(g["console"]),g["format"],g["title"],g["gid"],tr(g["status"]),g.get("origin",""),tr(g["recommendations"][0]["value"])))
    def setcards(bundle,jump=False,demo=False):
        nonlocal report_path,simulated
        data,games,report_path=bundle
        originals[:]=data
        cards[:]=games
        simulated=demo
        mode_caption.set(tr("Démo active • Charger mes jeux pour revenir à la bibliothèque réelle.") if demo else "")
        linked_key.set("")
        linked_name.set("")
        term.set("")
        refresh_cards()
        if jump: book.select(advisor)
        if demo: say("Démonstration avec titres fictivement présents. Relancer l’audit pour voir ses jeux.")
    def require_current():
        if report_path and dest()!=report_path.parent.resolve():
            raise ValueError("Le dossier de résultats a changé. Recharge tes jeux ou relance l’audit.")
    def rebuild():
        require_current()
        if report_path is None: raise ValueError("Commencer par un audit, une importation ou la démonstration.")
        args=(list(originals),dest(),opts(),simulated)
        run("Recalcul",lambda: make(*args),lambda result:setcards(result,True,args[-1]))
    def report():
        if not report_path: raise ValueError("Commencer par un audit, une importation ou la démonstration.")
        openpath(report_path)
    def selected():
        if not cardview.selection(): raise ValueError("Choisir un titre dans le tableau Conseils.")
        return cards[int(cardview.selection()[0])]
    def manage_card():
        require_current()
        if busy: return
        if simulated: raise ValueError("Lancer d’abord un audit réel.")
        game=selected()
        if game.get("origin") not in {"USB","PC"} or game["kind"]:
            raise ValueError("Choisir un jeu de base issu d’un audit PC ou USB.")
        shelf_ui.edit(win,lang,dest(),game,lambda:say("Fiche enregistrée. Rouvre la galerie depuis Accueil."))
    def observe_card():
        require_current()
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
        say(tr("Choisir le paquet Android de ")+g["emu"]+tr(" et lancer ce jeu. Le rapport se rattache à la fiche sélectionnée."))
    def note_card():
        require_current()
        if simulated: raise ValueError("Lancer d’abord un audit réel.")
        if busy: return
        g=selected()
        dialog=tk.Toplevel(win)
        dialog.title(tr("Retour de test")+" • "+g["title"])
        dialog.transient(win)
        dialog.grab_set()
        form=ttk.Frame(dialog,padding=15)
        form.pack(fill="both",expand=True)
        hint(form,g["path"]+"  •  "+tr(g["identity"]))
        version=tk.StringVar()
        code=tk.StringVar(value=g["gid"])
        status=tk.StringVar(value=tr("À tester"))
        entry(line(form),code,"ID confirmé (facultatif)")
        entry(line(form),version,"Version de l’émulateur")
        row=line(form)
        label(row,"Résultat")
        ttk.Combobox(row,textvariable=status,values=[tr(x) for x in conseils.STATUSES],state="readonly").pack(side="left")
        hint(form,"Noter la version, le pilote, les options changées et le résultat. Valider seulement après une partie, un test des commandes, du son et de la sauvegarde.")
        content=ScrolledText(form,width=65,height=5,wrap="word")
        content.pack(fill="both",expand=True)
        def save():
            if busy: return
            conseils.observation(dest(),g,source_label(status.get(),conseils.STATUSES),content.get("1.0","end").strip(),code.get().strip(),version.get().strip())
            dialog.destroy()
            rebuild()
        btn(line(form),"Enregistrer",save,True)
    def import_report():
        path=filedialog.askopenfilename(filetypes=[(tr("Audit JSON ou catalogue CSV"),"*.json *.csv")])
        if not path: return
        out,options=dest(),opts()
        run("Import local",lambda:make(atelier.from_report(r,Path(path),cancel.is_set),out,options),lambda value:setcards(value,True))
    def demo():
        out,options=dest(),opts()
        run("Exemple",lambda:make(atelier.example(),out,options,True),lambda value:setcards(value,True,True))
    row=line(advisor)
    btn(row,"Ouvrir le rapport",report,True)
    objectives=ttk.Combobox(row,textvariable=objective,values=[tr(x) for x in conseils.STRATEGIES],state="readonly",width=11)
    objectives.pack(side="left",padx=(0,5))
    btn(row,"Recalculer",rebuild)
    btn(row,"Importer un rapport",import_report)
    btn(row,"Démonstration",demo)
    hint(advisor,"Audit PC ou bibliothèque USB pour commencer. Ouvre le rapport HTML pour les options détaillées et leurs sources. Les résultats restent à vérifier en jeu.")
    row=line(advisor)
    entry(row,term,"Filtre")
    btn(row,"Favori et accès",manage_card)
    btn(row,"Noter un essai",note_card)
    btn(row,"Diagnostic lié",observe_card)
    btn(row,"Profil",lambda:preset(selected()["title"],selected()["console"],selected()["path"],selected()["gid"]))
    cardview=grid(advisor,[("Console",77),("Format",74),("Titre",199),("Identifiant",153),("État",130),("Source",60),("Première piste",430)])
    term.trace_add("write",refresh_cards)
    cardview.bind("<<TreeviewSelect>>",lambda event:say(selected()["path"]+" • "+tr(selected()["recommendations"][0]["reason"])) if cardview.selection() else None)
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
        if not messagebox.askyesno(tr("Connexion Internet facultative"),tr(message),default="no"): return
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
    flags=[tk.BooleanVar() for _ in range(3)]
    row=line(pc)
    for name,var in zip(["PS2 DVD","Repérer les doublons","Wii U (WUA / WUX)"],flags):
        check(row,name,var)
    verify_row=row
    hint(pc,"Les conversions Nintendo sont facultatives. Valide chaque format sur la Retroid avant de lancer un lot.")
    jobs=[]
    last=None
    filter_var=tk.StringVar(value=tr("Tous"))
    search=tk.StringVar()
    def scan_args():
        if not source.get().strip(): raise ValueError("Choisir un dossier de jeux sur le PC.")
        out=dest()
        return (Path(source.get()).expanduser().resolve(),out,*[v.get() for v in flags])
    def matches():
        return [(i,e) for i,e in enumerate(jobs) if (filter_var.get()==tr("Tous") or e.method==filter_var.get())
                and search.get().casefold() in e.path.casefold()]
    def refresh(*a):
        table.delete(*table.get_children())
        for i,e in matches():
            table.insert("","end",iid=str(i),values=(r.NAMES.get(e.system,e.system),e.method or "—",tr(e.status),r.gib(e.effective()),e.path))
    def audit(after=None):
        args=scan_args()
        options=opts()
        root,out,*scan_flags=args
        def do():
            entries,warnings=r.scan(root,cancel.is_set,say,*scan_flags)
            if cancel.is_set(): raise InterruptedError()
            _,csv=r.save_reports(out,root,entries,warnings)
            r.print_summary(r.summarize(entries),say)
            say(tr("Rapport — ")+f"{csv}   •   {len(warnings)} "+tr("avertissement(s)"))
            info=atelier.ids.entries(r,entries,root,out,cancel.is_set)
            return [e for e in entries if e.status not in {"interne","piste","annexe"}],make(collection_rp6.save(r,out,"PC",info),out,options)
        def done(data):
            nonlocal last
            last=args
            jobs[:]=data[0]
            scanned[:]=data[1][0]
            setcards(data[1])
            filters.configure(values=[tr("Tous")]+sorted({e.method for e in jobs if e.method}))
            filter_var.set(tr("Tous"))
            search.set("")
            refresh()
            if after and not cancel.is_set() and args==scan_args():
                win.after_idle(safe(after))
        run("Audit",do,done)
    row=line(pc)
    btn(row,"Auditer",audit,True)
    btn(row,"Rapport de réglages",report)
    filters=ttk.Combobox(row,textvariable=filter_var,values=[tr("Tous")],state="readonly",width=10)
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
        prompt=f"{len(selection)} "+tr("conversion(s) vers")+f" {out / 'convertis'}.\n"+tr("Les sources restent en place.")
        if batch and any(e.method in r.nt.NINTENDO or e.method=="ps2dvd" for e in selection):
            prompt+="\n\n"+tr("As-tu testé chaque format du lot sur la Retroid, avec les mises à jour et sauvegardes ?")
        if not messagebox.askyesno(tr("Confirmer"),prompt,default="no"): return
        paths=toolset()
        options=opts()
        prior=list(scanned)
        def process():
            rows=r.execute(root,out,selection,paths,cancel.is_set,say)
            new=atelier.export_after(r,out,prior,rows,say,cancel.is_set)
            saved=collection_rp6.save(r,out,"PC",new)
            # When cancelled, invalidate stale cards without starting a new report.
            try: bundle=None if cancel.is_set() else make(saved,out,options)
            except InterruptedError: bundle=None
            return rows,saved,bundle
        def done(result):
            rows,saved,bundle=result
            scanned[:]=saved
            if bundle:
                setcards(bundle)
            elif rows:
                setcards((saved,[],None))
                return
            targets=[x[1] for x in rows if x[2]=="converti"]
            if len(targets)==1:
                usbfile.set(str(out/"convertis"/targets[0]))
                say("Fichier proposé dans Diagnostic USB. Transfert désactivé par défaut.")
        run("Conversions",process,done)
    btn(actions,"Convertir la ligne",lambda: convert(False),True)
    btn(actions,"Convertir le lot filtré",lambda: convert(True))
    btn(actions,"Préparer un profil",lambda: from_pc(picked()))
    seven_path=tk.StringVar()
    def dolphin_group():
        if busy: return
        if not last or last!=scan_args():
            raise ValueError("Lancer un audit avec les options actuelles.")
        root,out=last[:2]
        paths=dolphin_batch.candidates(e for _,e in matches())
        if not paths:
            raise ValueError(dolphin_batch.msg("empty",lang))
        def local(fr,en): return en if lang=="en" else fr
        d,z=dolphin_batch.find_tools(tools["dolphin"].get().strip(),seven_path.get().strip())
        exe=tk.StringVar(value=d)
        unlz=tk.StringVar(value=z)
        keep=tk.BooleanVar(value=False)
        dialog=tk.Toplevel(win)
        dialog.title(tr("Lot Dolphin"))
        dialog.transient(win)
        form=ttk.Frame(dialog,padding=14)
        form.pack(expand=True,fill="both")
        def note(text):
            ttk.Label(form,text=text,wraplength=605,justify="left").pack(anchor="w",pady=4)
        note(str(len(paths))+local(" fichier(s) du filtre actuel. Utilise uniquement des téléchargements terminés.",
                                   " file(s) in this filter. Only check finished downloads."))
        note(local("Contrôle local des images GameCube et Wii, sans lancer les jeux. Les archives 7z et ZIP doivent contenir une seule image.",
                   "Local GameCube and Wii disc checks without launching games. Each 7z or ZIP must contain a single image."))
        pick(form,"DolphinTool",exe)
        pick(form,"7-Zip (7z.exe)",unlz)
        note(local("Choisis les outils de tes installations de confiance. Les originaux restent en place. Une seule image est décompressée à la fois.",
                   "Select tools from trusted installations. Originals stay in place. Only one image is unpacked at a time."))
        ttk.Checkbutton(form,variable=keep,text=local("Garder les images extraites après vérification",
                                                     "Keep extracted images after verification")).pack(anchor="w",pady=5)
        note(local("Par défaut, seule la vérification est conservée. Si la case est cochée, les images sans anomalie vont dans images et les avertissements reconnus dans review. Les échecs restent sans copie.",
                   "By default only reports are saved. If enabled, clear images go to images and recognized warnings to review. Failed checks leave no copy."))
        note(str(out))
        def start():
            if busy: return
            tool,seven=dolphin_batch.find_tools(exe.get().strip(),unlz.get().strip())
            if not Path(tool).is_file():
                raise ValueError(dolphin_batch.msg("nodolphin",lang))
            if any(Path(p).suffix.lower() in dolphin_batch.arc.ARCHIVES for p in paths):
                if not Path(seven).is_file():
                    raise ValueError(dolphin_batch.msg("no7z",lang))
            else:
                seven=""
            tools["dolphin"].set(tool)
            if seven: seven_path.set(seven)
            retain=keep.get()
            dialog.destroy()
            def process():
                return dolphin_batch.run(root,out,paths,tool,seven,keep=retain,lang=lang,
                                         stop=cancel.is_set,say=say)
            def done(result):
                page,records=result
                say(f"{len(records)} / {len(paths)}  •  {page}")
                if not cancel.is_set():
                    openpath(page)
            run("Lot Dolphin",process,done)
        controls=line(form)
        btn(controls,"Vérifier le lot",start,True)
        btn(controls,"Annuler",dialog.destroy)
        dialog.grab_set()
    btn(actions,"Lot Dolphin",dolphin_group,True)
    def all_games():
        if busy: return
        if not last or last!=scan_args():
            audit(all_games)
            return
        root,out=last[:2]
        paths=nintendo_batch.candidates(e for _,e in matches())
        if not paths:
            raise ValueError(nintendo_batch.msg("empty",lang))
        language=lang
        def submit(selected,seven,launch,keep,trial_names):
            if selected.get("Dolphin"):
                tools["dolphin"].set(selected["Dolphin"])
            seven_path.set(seven)
            def process():
                return nintendo_batch.run(root,out,paths,seven,tools=selected,keep=keep,launch_games=launch,trial_names=trial_names,
                                          lang=language,stop=cancel.is_set,say=say)
            def done(result):
                page,records=result
                say(f"{len(records)} / {len(paths)}  •  {page}")
                if not cancel.is_set():
                    openpath(page)
            run("Vérifier tous mes jeux",process,done)
        hints={"7-Zip":seven_path.get().strip(),"Dolphin":tools["dolphin"].get().strip()}
        batch_dialog.show(win,root,out,paths,language,submit,hints=hints)
    btn(verify_row,"Vérifier tous mes jeux",all_games,True)
    btn(verify_row,"Kiosk…",lambda: kiosk_dialog.show(win,lang,output.get()))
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
        say(tr("Profil enregistré — ")+str(lib.profile(r,dest(),titles.get(),serial.get().strip(),emu.get(),notes.get("1.0","end").strip(),assoc.get(),native.get(),trial.get())))
    btn(row,"Sauvegarder le profil",saveprofile,True)
    btn(row,"Créer le raccourci PS3",lambda: say(tr("Raccourci — ")+str(lib.shortcut(r,dest(),titles.get(),serial.get().strip()))))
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
    active_inventory=None
    hint(cat,"Vue des fichiers de jeux accessibles sur la console. Sépare les dossiers par un point-virgule. Les installations privées peuvent manquer. Pour jouer sur la Retroid, utilise ES-DE.")
    row=line(cat)
    entry(row,folders,"Dossiers Android")
    def loadcat():
        nonlocal active_inventory
        if busy: return
        active_inventory=None
        records.clear()
        showcat()
        dev,path,out=device(),folders.get(),dest()
        options=opts()
        def do():
            live=usb_series.inventory(r,dev,path,out,cancel.is_set,say)
            return live,make(live.games,out,options)
        def done(data):
            nonlocal active_inventory
            active_inventory=(data[0],out,path,dev.adb)
            records[:]=data[0].rows
            setcards(data[1])
            showcat()
        run("Bibliothèque",do,done)
    def library():
        out,choices=dest(),opts()
        run("Bibliothèque",lambda:make(collection_rp6.load(r,out),out,choices),lambda result:setcards(result,True))
    btn(row,"Vérifier la connexion",lambda:check_installation(True))
    btn(row,"Lire par USB",loadcat,True)
    btn(row,"Réunir PC + USB",library)
    row=line(cat)
    entry(row,query,"Filtrer les jeux")
    def catprofile():
        if not listing.selection(): raise ValueError("Sélectionner un jeu.")
        name,system,_,_,path=records[int(listing.selection()[0])]
        preset(name,system,path)
    btn(row,"Préparer un profil",catprofile)
    seconds=tk.StringVar(value="60")
    resume=tk.BooleanVar(value=True)
    row=line(cat)
    entry(row,seconds,"Secondes par jeu",5)
    check(row,"Reprendre la série",resume)
    def preview():
        if busy: return
        if not active_inventory or active_inventory[1:]!=(dest(),folders.get(),device().adb):
            raise ValueError("Relire la bibliothèque USB.")
        selected_ids=[int(x) for x in listing.selection()]
        if not selected_ids: raise ValueError("Sélectionner un ou plusieurs jeux.")
        live,out=active_inventory[:2]
        sec,screen,skip=int(seconds.get()),bool(visual.get()),resume.get()
        preference=pkg.get().strip()
        def prepare():
            return usb_series.plan(live,selected_ids,out,sec,screen,skip,preference,cancel.is_set)
        def display(plan):
            total=sum(not x.reason for x in plan)
            dialog=tk.Toplevel(win)
            dialog.title(tr("Aperçu des essais USB"))
            dialog.transient(win)
            dialog.grab_set()
            form=ttk.Frame(dialog,padding=10)
            form.pack(fill="both",expand=True)
            hint(form,tr("Lancements prévus")+f" · {total}/{len(plan)} · {sec} s · "+tr("Images en mémoire" if screen else "Sans capture"))
            hint(form,"Confirme les éditions et les dossiers autorisés dans chaque émulateur. Ferme chaque jeu normalement pour passer au suivant. Aucun arrêt forcé.")
            listing2=grid(form,[("Jeu",205),("Dossier",168),("Paquet ou motif d’exclusion",344)])
            for request in plan:
                game=live.games[request.index]
                listing2.insert("","end",values=(game["title"],request.root,request.package or tr(request.reason)))
            def start():
                if busy: return
                dialog.destroy()
                options=opts()
                def process():
                    usb_series.run(r,live,plan,out,sec,screen,cancel.is_set,say,lang=lang)
                    if not cancel.is_set():
                        return make(collection_rp6.load(r,out),out,options)
                run("Série USB",process,lambda data:setcards(data,True) if data else None)
            f=line(form)
            if total: btn(f,"Lancer la série",start,True)
            btn(f,"Annuler",dialog.destroy)
        run("Aperçu des essais USB",prepare,display)
    btn(row,"Préparer les essais",preview,True)
    btn(row,"Tout sélectionner",lambda:listing.selection_set(*listing.get_children()))
    hint(cat,"Sélection multiple avec Ctrl ou Maj. Choisis le paquet préféré et l’analyse d’images facultative dans Diagnostic USB.")
    listing=grid(cat,[("Titre présumé",240),("Console",98),("Format",72),("Type",96),("Chemin Android",510)])
    listing.configure(selectmode="extended")
    def showcat(*a):
        listing.delete(*listing.get_children())
        for i,row in enumerate(records):
            if query.get().casefold() in " ".join(row).casefold(): listing.insert("","end",iid=str(i),values=(*row[:3],tr(row[3]),row[4]))
    query.trace_add("write",showcat)
    pkg=tk.StringVar(value="")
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
            say(tr("Paquets possibles — ")+(", ".join(data) or tr("aucun, saisie manuelle possible")))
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
        if filename and not messagebox.askyesno(tr("Copie sur la Retroid"),tr("Copier {file} vers RP6_Test et lancer dans {app} ? Fermer ensuite le jeu et retirer la copie.").format(file=filename.name,app=ident),default="no"): return
        def receive(receipt): work.put(("call",lambda: receipts.append((dev,receipt))))
        key=linked_key.get()
        if key: require_current()
        if key and not messagebox.askyesno(tr("Diagnostic lié"),tr("Associer {game} au paquet {app} ? Vérifier l’édition du jeu.").format(game=linked_name.get(),app=ident),default="no"): return
        args=(ident,out,int(duration.get()),trial_name.get(),visual.get(),cancel.is_set,say,filename,receive,key)
        choices=opts()
        old=list(originals)
        def do():
            sample=dev.observe(*args)
            say(device_rp6.summary(sample,lang))
            linked = next((g for g in old if g["game_key"]==key and not g["kind"]), None)
            if linked and coach._matches(sample,linked["system"]):
                goal=next(k for k,v in coach.STRATEGY.items() if v==choices[0])
                plan=coach.optimizer.optimize(sample, linked["system"], goal, lang)
                say(coach.optimizer.format_result(plan))
            if key and old and not cancel.is_set(): return make(old,out,choices)
        def on_result(value):
            if value: setcards(value,True)
            linked_name.set("")
            linked_key.set("")
        run("Observation",do,on_result)
    def remove():
        if not receipts: raise ValueError("Aucune copie USB vérifiée dans cette session.")
        dev,receipt=receipts[-1]
        if messagebox.askyesno(tr("Nettoyage"),tr("Jeu fermé sur la même console ? Retirer uniquement RP6_Test/{file} après vérification ?").format(file=receipt[0]),default="no"):
            def done(_):
                receipts.pop()
                say("Copie de test retirée.")
            run("Nettoyage USB",lambda: dev.cleanup(receipt),done)
    row=line(test)
    btn(row,"Démarrer le diagnostic",monitor,True)
    btn(row,"Retirer la dernière copie USB",remove)
    def popup(title, text):
        dialog=tk.Toplevel(win)
        dialog.title(tr(title))
        dialog.transient(win)
        view=ScrolledText(dialog,width=75,height=19,wrap="word",font=("Segoe UI",10),padx=12,pady=12)
        view.pack(fill="both",expand=True)
        view.insert("end",text)
        view.configure(state="disabled")
        dialog.bind("<Escape>",lambda event:dialog.destroy())
        return dialog

    def inspect_device():
        out,dev=dest(),device()
        def scan():
            info=device_rp6.inspect(dev,cancel.is_set)
            return info,device_rp6.save(info,out,lang)
        def done(data):
            info,path=data
            known=[app["paquet"] for app in info["emulators"]]
            packages.configure(values=known)
            if len(known)==1 and not pkg.get(): pkg.set(known[0])
            say(str(path))
            say(str(path.with_suffix(".json")))
            popup("Console et émulateurs",device_rp6.report(info,lang))
        run("Détection",scan,done)

    def inspect_update():
        if busy: return
        path=filedialog.askopenfilename(parent=win,filetypes=[("OTA","*.zip metadata *.txt")])
        if not path: return
        run("Lire une mise à jour",lambda:ota_info.describe(ota_info.inspect(path,lang),lang),
            lambda text:popup("Lire une mise à jour",text))

    def open_shelf(kids=False,example=False):
        if busy: return
        out,options=dest(),opts()
        demo_mode=example or simulated
        def generate():
            data=atelier.example() if demo_mode else collection_rp6.load(r,out)
            if kids:
                games,_=conseils.advise(r,data,out,options[0],say,cancel.is_set,lang=lang)
                bundle=None
            else:
                bundle=make(data,out,options,demo_mode)
                games=bundle[1]
            return bundle,gallery.export(out,games,kids=kids,demo=demo_mode,lang=lang,
                                         report=bundle[2] if bundle else None,stop=cancel.is_set)
        def done(result):
            bundle,path=result
            if bundle: setcards(bundle,False,demo_mode)
            say(str(path))
            openpath(path)
        run("Mode enfant" if kids else "Galerie",generate,done)

    def open_sync():
        if not busy: sync_ui.show(win,lang)

    def open_compare():
        if not busy: benchmark_ui.show(win,lang,dest())

    def pocket_guide():
        if busy: return
        require_current()
        games=[] if simulated else list(cards)
        out=dest()
        code=lang
        def done(folder):
            opened=folder/"index.html"
            if (folder/"rp6-games.json").exists():
                info=("Pour retrouver les fiches de tes jeux sur Android, transfère uniquement rp6-games.json puis touche « Importer la liste ». Ce fichier privé contient les ID reconnus."
                      if code=="fr" else "To filter the Android guide, transfer only rp6-games.json and tap Import list. This private file contains recognized IDs.")
                messagebox.showinfo(tr("Guide Pocket"),info+"\n"+str(folder),parent=win)
            say(str(folder))
            openpath(opened)
        run("Guide Pocket",lambda:pocket.export(out,games,code),done)

    def profiles():
        if busy: return
        require_current()
        coach_ui.profiles(win,lang,dest(),openpath,() if simulated else list(cards))

    def open_optimizer():
        if busy: return
        goal=next(key for key,label in coach.STRATEGY.items() if label==opts()[0])
        def opened(path):
            say(str(path))
            openpath(path)
        coach_ui.show(win,lang,dest(),r,run,opened,popup,cancel.is_set,goal)

    mode_caption=tk.StringVar()
    ttk.Label(home,textvariable=mode_caption,foreground="#975000").pack(anchor="w")
    hint(home,"Sans console, essaie la démo ou analyse tes jeux dans Audit PC. La galerie réunit les derniers inventaires PC et USB.")
    row=line(home)
    btn(row,"Galerie",open_shelf,True)
    btn(row,"Mode enfant",lambda:open_shelf(True))
    btn(row,"Essayer la démo",lambda:open_shelf(example=True))
    btn(row,"Charger mes jeux",library)
    btn(row,"Guide Pocket",pocket_guide)
    hint(home,"Dans Conseils, sélectionne un jeu puis Favori et accès. Le mode enfant affiche les copies validées en jeu et autorisées par un parent. C’est une sélection hors ligne, sans verrouillage Android.")
    row=line(home)
    btn(row,"Console et émulateurs",inspect_device,True)
    btn(row,"Comparer les réglages",open_compare)
    btn(row,"Lire une mise à jour",inspect_update)
    btn(row,"Android 13 et 17",lambda:os_lab_ui.show(win,lang,dest(),run,openpath,popup,cancel.is_set)
        if not busy else None)
    hint(home,"Détecte la console par USB, lance des essais dans Bibliothèque USB puis compare les diagnostics. Le lecteur OTA affiche seulement les métadonnées d’un fichier local.")
    row=line(home)
    btn(row,"Optimisation 8 Go",open_optimizer,True)
    btn(row,"Profils émulateurs",profiles)
    btn(row,"Synchroniser la microSD",open_sync)
    btn(row,"Autotest hors ligne",lambda:check_installation(False))
    hint(home,"Avec un lecteur de carte, simule la copie avant toute écriture. Pour essayer sans carte, utilise deux dossiers de test vides et ajoute un fichier fictif au premier.")
    def close():
        if busy:
            cancel.set()
            say("Arrêt demandé. Attendre la fin de l'opération avant de fermer.")
            return
        if receipts and not messagebox.askyesno(tr("Copies USB"),tr("Il reste des copies dans RP6_Test. Quitter et les gérer ensuite depuis Fichiers ?")): return
        win.destroy()
    def switch_lang(event):
        nonlocal lang
        if busy:
            lang_choice.set({"en":"English","fr":"Français"}[lang])
            return
        choice=opts()[0]
        lang="en" if lang_choice.get()=="English" else "fr"
        for widget,original in static:
            if widget.winfo_exists(): widget.configure(text=tr(original))
        for page,title in tabs: book.tab(page,text=tr(title))
        for tree,name in headings:
            if tree.winfo_exists(): tree.heading(name,text=tr(name))
        objectives.configure(values=[tr(x) for x in conseils.STRATEGIES])
        objective.set(tr(choice))
        state.set(tr("Prêt"))
        filters.configure(values=[tr("Tous")]+sorted({e.method for e in jobs if e.method}))
        filter_var.set(tr("Tous"))
        refresh()
        showcat()
        mode_caption.set(tr("Démo active • Charger mes jeux pour revenir à la bibliothèque réelle.") if simulated else "")
        if report_path is not None and dest()==report_path.parent.resolve(): rebuild()
    language.bind("<<ComboboxSelected>>",lambda event:safe(lambda:switch_lang(event))())
    win.protocol("WM_DELETE_WINDOW",close)
    if check_output is not None:
        # Construct the production Tk widgets and populate both language views.
        # This path runs synchronously, without ADB, a browser or dialogs.
        try:
            for code,name in (("fr","Français"),("en","English")):
                report_path=None
                lang_choice.set(name)
                switch_lang(None)
                setcards(make(atelier.example(),check_output/code,opts(),True),True,True)
                coach.export(r,check_output/code,demo=True,lang=code)
                os_lab.export(check_output/code, code, demo=True)
                guide=pocket.export(check_output/code,cards,code)
                if not (guide/"rp6-games.json").is_file() or not (guide/"index.html").is_file():
                    raise RuntimeError("Pocket guide check failed")
                for kids in (False,True):
                    gallery.export(check_output/code,cards,kids=kids,demo=True,lang=code,report=report_path)
                win.update_idletasks()
                if (len(cardview.get_children())!=8 or book.tab(advisor,"text")!=tr("Conseils")
                        or cardview.heading("État","text")!=tr("État") or lang!=code):
                    raise RuntimeError("Tk library check failed")
                term.set("XCZ")
                if len(cardview.get_children())!=1:
                    raise RuntimeError("Tk filter check failed")
        finally:
            win.destroy()
        return
    say("Choisis un dossier source puis Auditer. Les onglets USB peuvent être utilisés séparément.")
    pump()
    win.mainloop()
