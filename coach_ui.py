"""Desktop entry points. Bind UI state before passing work to the background queue."""
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk
import uuid

import coach
import firmware
import optimizer


def show(parent, lang, folder, r, run, opened, display, stop=lambda: False, goal="balanced"):
    def tr(en, fr):
        return fr if lang == "fr" else en

    win = tk.Toplevel(parent)
    win.transient(parent)
    win.title(tr("8 GB optimizer", "Optimisation 8 Go"))
    win.bind("<Escape>",lambda event:win.destroy())
    body = ttk.Frame(win,padding=18)
    body.pack(fill="both",expand=True)
    width = min(660, parent.winfo_screenwidth()-80)
    folder = Path(folder)

    def label(text, heading=False):
        ttk.Label(body,text=text,wraplength=width,foreground="#102944" if heading else "#394d60",
                  font=("Segoe UI",12,"bold") if heading else ("Segoe UI",10)).pack(
                  anchor="w",pady=(8,5) if heading else (0,5))

    def row():
        frame = ttk.Frame(body)
        frame.pack(fill="x",pady=4)
        return frame

    def choose(frame, options, index):
        box = ttk.Combobox(frame,state="readonly",values=options,width=16)
        box.current(index)
        box.pack(side="left",padx=(0,8))
        return box

    def button(frame,title,command,accent=False):
        ttk.Button(frame,text=title,command=command,
                   style="Accent.TButton" if accent else "TButton").pack(side="left",padx=(0,8))

    def pick(prompt, ota=False):
        return filedialog.askopenfilename(parent=win,title=prompt,initialdir=str(folder),
                    filetypes=[("OTA","*.zip metadata *.txt")] if ota else [("JSON","*.json")])

    def generate(demo=False, single=False):
        platform = path = None
        if single:
            path = pick(tr("USB diagnostic", "Diagnostic USB"))
            if not path:
                return
            platform = systems[system.current()]
        target = goals[mode.current()]
        win.destroy()
        run(tr("8 GB optimizer","Optimisation 8 Go"),
            lambda: coach.export(r,folder,lang=lang,goal=target,demo=demo,
                                 diagnostic=path,system=platform,stop=stop),opened)

    def compare(ota):
        earlier = pick(tr("1 · Original USB inventory (device-*.json)", "1 · Inventaire USB initial (device-*.json)"))
        if not earlier:
            return
        title = tr("OTA requirements","Prérequis OTA") if ota else tr("Firmware changes","Évolution du firmware")
        later = pick(tr("2 · OTA ZIP or metadata","2 · ZIP OTA ou fichier metadata") if ota else
                     tr("2 · New USB inventory (device-*.json)", "2 · Nouvel inventaire USB (device-*.json)"), ota)
        if not later:
            return

        def work():
            method = firmware.compare_ota if ota else firmware.compare_snapshots
            text = method(earlier,later,lang)
            folder.mkdir(parents=True,exist_ok=True)
            result = folder / ("firmware-" + uuid.uuid4().hex[:12] + ".txt")
            r.safe_output(folder,result)
            with result.open("x", encoding="utf-8") as f:
                f.write(text + "\n")
            return text + "\n\n" + str(result)
        win.destroy()
        run(title,work,lambda result:display(title,result))

    label(tr("Game advice","Conseils par jeu"),True)
    label(tr("Explore fictional examples or use your last saved PC and USB inventories. "
             "Change goals in the offline report. No settings are applied.",
             "Essaie les exemples fictifs ou utilise les derniers inventaires PC et USB enregistrés. "
             "L’objectif se change aussi dans le rapport hors ligne. Aucun réglage n’est appliqué."))
    line = row()
    goals = list(coach.STRATEGY)
    mode = choose(line,[tr("Balanced","Équilibre"),tr("Quality","Qualité"),tr("Battery","Autonomie")],goals.index(goal))
    button(line,tr("Open simulation","Voir la simulation"),lambda:generate(demo=True),True)
    button(line,tr("My library","Ma bibliothèque"),generate)
    label(tr("One USB test","Un essai USB"),True)
    label(tr("Select the emulated platform and open one diagnostic-*.json file.",
             "Choisis la console émulée puis ouvre un fichier diagnostic-*.json."))
    systems = [s for s in optimizer.SYSTEMS if optimizer.supported_packages(s)]
    line = row()
    system = choose(line,[r.NAMES[s] for s in systems],systems.index("ps3"))
    button(line,tr("Open diagnostic","Ouvrir un diagnostic"),lambda:generate(single=True))
    label(tr("Firmware and emulators","Firmware et émulateurs"),True)
    label(tr("Use a device-*.json from Home → Device & emulators. Compare it with a second inventory "
             "or a local OTA. Metadata alone cannot prove compatibility. No update is installed.",
             "Choisis un fichier device-*.json issu de l’accueil, bouton « Console et émulateurs ». "
             "Compare-le à un deuxième inventaire ou à une OTA locale. Les métadonnées ne garantissent "
             "pas la compatibilité. Aucune mise à jour n’est installée."))
    line = row()
    button(line,tr("Compare inventories","Comparer deux inventaires"),lambda:compare(False))
    button(line,tr("Check OTA requirements","Lire les prérequis OTA"),lambda:compare(True))
    return win


def profiles(parent, lang, folder, opened, cards=()):
    """Separate preview from explicit export. Never apply files to Android."""
    import presets, dolphin_titles
    from tkinter import messagebox
    from tkinter.scrolledtext import ScrolledText

    def tr(en, fr):
        return fr if lang=="fr" else en

    win = tk.Toplevel(parent)
    win.transient(parent)
    win.title(tr("Emulator presets","Profils émulateurs"))
    win.bind("<Escape>",lambda event:win.destroy())
    box = ttk.Frame(win,padding=12)
    box.pack(fill="both",expand=True)
    box.columnconfigure(0,weight=1)
    box.rowconfigure(2,weight=1)
    width=min(840, parent.winfo_screenwidth()-32)
    win.geometry(f"{width}x{min(620,parent.winfo_screenheight()-90)}")
    caption = tr("Open one exported INI for Dolphin, PPSSPP, Azahar or Cemu. For Dolphin per-game files, run a PC scan first. Review changes here before creating local copies.",
                 "Ouvre une copie INI de Dolphin, PPSSPP, Azahar ou Cemu. Pour les profils Dolphin par jeu, lance d’abord un audit PC. Vérifie les propositions avant de créer les copies locales.")
    ttk.Label(box,text=caption,wraplength=width-45).grid(row=0,sticky="w",pady=6)
    top = ttk.Frame(box)
    top.grid(row=1,sticky="ew",pady=6)
    mode = ttk.Combobox(top,state="readonly",width=14,values=[tr("Balanced","Équilibre"),
                       tr("Quality","Qualité"),tr("Battery","Autonomie")])
    mode.current(0)
    mode.pack(side="left",padx=(0,8))
    viewer = ScrolledText(box,width=40,height=12,wrap="word",padx=12,pady=10,font=("Segoe UI",10))
    viewer.grid(row=2,sticky="nsew")
    bottom = ttk.Frame(box)
    bottom.grid(row=3,sticky="ew",pady=(10,0))
    path = None
    source = "all"
    current = None

    def refresh(event=None):
        nonlocal current
        current = None
        save.configure(state="disabled")
        goal = list(coach.STRATEGY)[mode.current()]
        try:
            if source=="ini":
                module = presets.select(path,lang)
                text = module.preview(path,goal,lang)
                current = (module,path,goal,text)
                save.configure(state="normal")
            elif source=="titles":
                text = dolphin_titles.plan(cards,goal,lang)
                current = (dolphin_titles,cards,goal,text)
                save.configure(state="normal")
            elif source=="demo":
                text = presets.demo(goal,lang)
            else:
                text = presets.overview(path,goal,lang)
        except (ValueError,OSError) as exc:
            text = str(exc)
        viewer.configure(state="normal")
        viewer.delete("1.0","end")
        viewer.insert("1.0",text)
        viewer.configure(state="disabled")
        viewer.yview_moveto(0)

    def choose(kind):
        nonlocal source, path
        file = None
        if kind in ("ini","inventory"):
            ini = kind=="ini"
            file = filedialog.askopenfilename(parent=win, initialdir=str(folder),
                    title=tr("Exported settings","Copie exportée") if ini else "device-*.json",
                    filetypes=[("Dolphin / PPSSPP / Azahar / Cemu","*.ini")] if ini else [("JSON","*.json")])
            if not file:
                return
        path,source = file,kind
        refresh()

    def export():
        if not current:
            return
        module,file,target,expected = current
        try:
            if module is presets.azahar_profile and not messagebox.askyesno(win.title(),
                    tr("Is this a global config/config.ini from official Azahar Android 2127.1.1? Skip RF and Citra.",
                       "Ce config/config.ini global provient-il d’Azahar Android officiel 2127.1.1 ? Exclure RF et Citra."),
                    parent=win,default="no"):
                return
            result = module.export(file,folder,target,lang,expected_preview=expected)
            messagebox.showinfo(win.title(),tr("Local copies created. Review README.txt before applying.",
                                 "Copies locales créées. Lis README.txt avant toute application.")+"\n"+str(result),parent=win)
            opened(result)
        except (OSError,ValueError) as exc:
            messagebox.showerror(win.title(),str(exc),parent=win)

    for name,key in [(tr("All guides","Tous les guides"),"all"),(tr("USB inventory","Inventaire USB"),"inventory"),
                     (tr("Simulation","Simulation"),"demo"), (tr("Dolphin by game","Dolphin par jeu"),"titles")]:
        ttk.Button(top,text=name,command=lambda k=key:choose(k)).pack(side="left",padx=(0,6))
    ttk.Button(bottom,text=tr("Open exported INI","Ouvrir une copie INI"),
               command=lambda:choose("ini")).pack(side="left",padx=(0,8))
    save=ttk.Button(bottom,text=tr("Export copies","Exporter les copies"),
                    command=export,style="Accent.TButton")
    save.pack(side="left")
    mode.bind("<<ComboboxSelected>>",refresh)
    refresh()
    return win
