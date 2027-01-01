"""One local, bilingual PC batch dialog. No subprocess is started by discovery."""
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import emulator_paths as paths
import dolphin_archive as arc


def show(parent, root, out, games, lang, submit, *, hints=None):
    def tr(fr, en):
        return en if lang == "en" else fr

    win = tk.Toplevel(parent)
    win.transient(parent)
    win.title(tr("Vérifier tous mes jeux", "Verify all my games"))
    win.resizable(True, True)
    main = ttk.Frame(win, padding=12)
    main.pack(fill="both", expand=True)
    main.columnconfigure(0, weight=1)
    main.rowconfigure(2, weight=1)
    saved = paths.load()
    hints = hints or {}
    fields, checks, badges = {}, {}, {}
    launch = tk.BooleanVar(win,False)
    keep = tk.BooleanVar(win,False)
    archives = sum(Path(p).suffix.lower() in arc.ARCHIVES for p in games)
    title = tr(f"{len(games)} candidats du filtre · {archives} archives",
               f"{len(games)} candidates in filter · {archives} archives")
    banner = ttk.Frame(main)
    banner.grid(row=0,column=0,sticky="ew")
    ttk.Label(banner,text=title,font=("Segoe UI",11,"bold")).pack(side="left")
    count = ttk.Label(banner,foreground="#005d55")
    count.pack(side="right")
    wrap = min(745,win.winfo_screenwidth()-85)
    ttk.Label(main,wraplength=wrap,text=tr(
        "Vérifie les chemins proposés. Utilise des programmes de confiance et des téléchargements terminés.",
        "Check the suggested paths. Use trusted programs and finished downloads.")).grid(
            row=1,column=0,sticky="w",pady=(3,6))
    # Keep actions visible at high Windows DPI. Only the path rows scroll.
    holder = ttk.Frame(main)
    holder.grid(row=2,column=0,sticky="nsew")
    scroller = ttk.Scrollbar(holder,orient="vertical")
    canvas = tk.Canvas(holder,highlightthickness=0,bd=0,width=wrap,height=320,yscrollcommand=scroller.set)
    scroller.configure(command=canvas.yview)
    scroller.pack(side="right",fill="y")
    canvas.pack(side="left",expand=True,fill="both")
    grid = ttk.Frame(canvas)
    pane = canvas.create_window((0,0),window=grid,anchor="nw")
    canvas.bind("<Configure>",lambda e: canvas.itemconfigure(pane,width=e.width))
    grid.columnconfigure(1,weight=1)
    grid.bind("<Configure>",lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
    for col,caption in [(0,tr("Programme","Program")), (1,tr("Chemin de l’exécutable","Executable path")),
                        (4,tr("Essai PC","PC trial"))]:
        ttk.Label(grid,text=caption,foreground="#344d63").grid(row=0,column=col,sticky="w",padx=4)
    status = tk.StringVar(win,"")
    def update(*_):
        found = 0
        for key, var in fields.items():
            value = paths.normalize(key,var.get())
            ok = bool(value) and paths.valid(key,value)
            badges[key].configure(text=("OK" if ok else ("?" if value else "—")),
                                  foreground="#00695c" if ok else "#834e00")
            if ok and key != "7-Zip":
                found += 1
            if key in checks:
                checks[key][1].configure(state="normal" if ok and launch.get() else "disabled")
        count.configure(text=tr(f"{found}/7 chemins trouvés",f"{found}/7 paths found"))
    def choose(key):
        f = filedialog.askopenfilename(parent=win,title=key+" · "+paths.NAMES[key][0])
        if f:
            fields[key].set(paths.normalize(key,f))
    for i, key in enumerate(paths.NAMES,1):
        ttk.Label(grid,text=key if key!="Dolphin" else "DolphinTool").grid(row=i,column=0,sticky="w",padx=4)
        value = saved.get(key,hints.get(key,""))
        var = fields[key] = tk.StringVar(win,value)
        entry = ttk.Entry(grid,textvariable=var,width=24)
        entry.grid(row=i,column=1,sticky="ew",padx=4)
        badges[key] = ttk.Label(grid,width=3)
        badges[key].grid(row=i,column=2)
        ttk.Button(grid,text=tr("Parcourir","Browse"),command=lambda k=key:choose(k)).grid(
            row=i,column=3,padx=3,pady=2)
        if key not in {"7-Zip","Dolphin"}:
            selected = tk.BooleanVar(win,True)
            box = ttk.Checkbutton(grid,variable=selected)
            box.grid(row=i,column=4)
            checks[key] = (selected,box)
        else:
            ttk.Label(grid,text=tr("Fichier","File")).grid(row=i,column=4)
        var.trace_add("write",update)
    for child in (canvas,grid,*grid.winfo_children()):
        child.bind("<MouseWheel>", lambda e: canvas.yview_scroll(-1 if e.delta>0 else 1,"units"))
    launch.trace_add("write",update)
    update()
    options = ttk.Frame(main)
    options.grid(row=3,column=0,sticky="ew",pady=4)
    ttk.Checkbutton(options,variable=launch,text=tr("Essayer aussi le chargement sur PC","Also try loading on PC")).pack(side="left")
    ttk.Checkbutton(options,variable=keep,text=tr("Garder les copies après contrôle","Keep copies after checks")).pack(side="left",padx=12)
    ttk.Label(main,wraplength=wrap,text=tr(
        "Ferme les émulateurs avant les essais. Eden, PCSX2 et RPCS3 nécessitent des copies portables de test configurées. DolphinTool vérifie les fichiers. Comparaison aux bases locales Sony si disponibles. Une image par archive 7z ou ZIP.",
        "Close emulators before trials. Eden, PCSX2 and RPCS3 require configured portable test copies. DolphinTool checks files. Local Sony game databases are compared when available. One image per 7z or ZIP.")).grid(row=4,column=0,sticky="w")
    ttk.Label(main,wraplength=wrap,textvariable=status,foreground="#344d63").grid(row=5,column=0,sticky="w",pady=(5,2))
    controls = ttk.Frame(main)
    controls.grid(row=6,column=0,sticky="ew",pady=(3,0))
    def detect(manual):
        result = queue.SimpleQueue()
        def find():
            try:
                result.put(paths.discover(source=root))
            except Exception:
                result.put({})
        def poll():
            try:
                found = result.get_nowait()
            except queue.Empty:
                win.after(60,poll)
                return
            for key, path in found.items():
                if not fields[key].get().strip() and (manual or key not in saved):
                    fields[key].set(path)
            for button in (again, remember, go):
                button.configure(state="normal")
            status.set(tr("Chemins mémorisés au démarrage du lot. Résultats dans ",
                          "Paths saved when the batch starts. Reports in ")+str(out))
        status.set(tr("Recherche des programmes installés…","Looking for installed applications…"))
        for button in (again, remember, go):
            button.configure(state="disabled")
        threading.Thread(target=find,daemon=True).start()
        win.after(50,poll)
    def proceed(start):
        values = {k:paths.normalize(k,v.get()) for k,v in fields.items()}
        bad = [k for k,v in values.items() if v and not paths.valid(k,v)]
        if bad:
            messagebox.showwarning(win.title(),tr("Corrige ou efface les chemins de ","Correct or clear the paths for ")+", ".join(bad),parent=win)
            return
        selected = {k:v for k,v in values.items() if v and k in checks and checks[k][0].get()}
        if start:
            if launch.get() and not selected:
                messagebox.showwarning(win.title(),tr("Choisis un émulateur pour l’essai ou décoche la case de chargement.",
                                                       "Choose an emulator for trials or turn off PC loading."),parent=win)
                return
            if archives and not values["7-Zip"] and not messagebox.askokcancel(win.title(),
                    tr("7-Zip est absent. Poursuivre sans extraire les archives ?",
                       "7-Zip is unavailable. Continue without extracting archives?"),parent=win):
                return
            programs = {k:v for k,v in values.items() if v and (k in {"7-Zip","Dolphin"} or
                                                               (launch.get() and k in selected))}
            if programs and (launch.get() or any(saved.get(k) != v for k,v in programs.items())):
                text = tr("Utiliser les programmes sélectionnés ?","Use the selected programs?")
                if launch.get():
                    text += tr("\nEssais de 35 s par titre admissible. L’outil peut forcer la fermeture de son processus. Les émulateurs peuvent modifier leur profil de test et accéder au réseau.",
                               "\nTrials last up to 35 s per eligible game. The test process may be forcibly closed. Emulators can update test profiles and access the network.")
                if not messagebox.askokcancel(win.title(),text+"\n\n"+"\n".join(f"{k} · {v}" for k,v in programs.items()),parent=win):
                    return
        try:
            paths.save(values)
            saved.update(values)
        except (OSError,ValueError):
            if not start:
                messagebox.showwarning(win.title(),tr("Mémorisation impossible.","Could not save paths."),parent=win)
                return
            if not messagebox.askokcancel(win.title(),tr("Poursuivre sans mémoriser les chemins ?",
                                                         "Continue without saving paths?"),parent=win):
                return
        if not start:
            status.set(tr("Chemins enregistrés dans ","Paths saved in ")+str(paths.config_path()))
            return
        trial, retain = launch.get(), keep.get()
        win.destroy()
        submit({k:v for k,v in values.items() if v and k != "7-Zip"},
               values["7-Zip"],trial,retain,set(selected))
    again = ttk.Button(controls,text=tr("Détecter","Detect"),command=lambda:detect(True))
    again.pack(side="left")
    remember = ttk.Button(controls,text=tr("Mémoriser","Save paths"),command=lambda:proceed(False))
    remember.pack(side="left",padx=5)
    go = ttk.Button(controls,text=tr("Vérifier le lot","Verify batch"),command=lambda:proceed(True),style="Accent.TButton")
    go.pack(side="right")
    ttk.Button(controls,text=tr("Annuler","Cancel"),command=win.destroy).pack(side="right",padx=5)
    win.update_idletasks()
    extras = win.winfo_reqheight()-canvas.winfo_reqheight()
    canvas.configure(height=min(grid.winfo_reqheight(),max(96,win.winfo_screenheight()-extras-105)))
    win.update_idletasks()
    x=max(0,(win.winfo_screenwidth()-win.winfo_reqwidth())//2)
    y=max(10,(win.winfo_screenheight()-win.winfo_reqheight()-45)//2)
    win.geometry(f"+{x}+{y}")
    win.grab_set()
    detect(False)
    return win
