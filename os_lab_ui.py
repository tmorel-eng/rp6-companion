"""Desktop controls for read-only Android comparisons and backup checks."""
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import os_lab


def show(parent, lang, folder, run, opened, display, stop=lambda: False):
    def tr(en, fr):
        return fr if lang == "fr" else en

    win = tk.Toplevel(parent)
    win.transient(parent)
    win.title(tr("Android 13 and 17", "Android 13 et 17"))
    win.bind("<Escape>", lambda event: win.destroy())
    body = ttk.Frame(win, padding=16)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text=tr("Retroid Pocket 6  ·  8 GB", "Retroid Pocket 6  ·  8 Go"),
              font=("Segoe UI", 15, "bold")).pack(anchor="w")
    ttk.Label(body, foreground="#934207", wraplength=620,
              text=tr("Installing LineageOS erases internal data. No installation or firmware changes here.",
                      "Installer LineageOS efface les données internes. Aucun changement de système ici.")
              ).pack(anchor="w", pady=(4, 12))
    tabs = ttk.Notebook(body)
    tabs.pack(fill="both", expand=True)

    def panel(title):
        frame = ttk.Frame(tabs, padding=12)
        tabs.add(frame, text=title)
        return frame

    def hint(frame, text):
        ttk.Label(frame, wraplength=580, justify="left", text=text).pack(anchor="w", pady=(3, 8))

    def row(frame):
        bar = ttk.Frame(frame)
        bar.pack(fill="x", pady=3)
        return bar

    def button(bar, text, cmd, accent=False):
        ttk.Button(bar, text=text, style="Accent.TButton" if accent else "TButton", command=cmd
                   ).pack(side="left", padx=(0, 7))

    prep = panel(tr("Prepare", "Préparer"))
    copies = panel(tr("Check saves", "Vérifier les copies"))
    compare = panel(tr("Compare runs", "Comparer les essais"))
    title = win.title()

    def generate(**options):
        run(title, lambda: os_lab.export(folder, lang, stop=stop, **options), opened)

    def ask(title, multiple=False):
        choose = filedialog.askopenfilenames if multiple else filedialog.askopenfilename
        return choose(parent=win, title=title, filetypes=[("JSON", "*.json")], initialdir=str(folder))

    hint(prep, tr("Start without a console. Open an offline checklist or explore six simulated runs. "
                  "Save the answers from your browser. The simulation cannot establish performance.",
                  "Sans console, ouvre la fiche de contrôle ou découvre six relevés fictifs. "
                  "Enregistre tes réponses depuis le navigateur. La simulation ne mesure aucune performance."))
    line = row(prep)
    button(line, tr("Open checklist", "Ouvrir la fiche"), generate, True)
    button(line, tr("Simulation", "Simulation"), lambda: generate(demo=True))
    hint(prep, tr("With the handheld, first use Home → Device & emulators. Choose the resulting "
                  "device-*.json for Android 13 to include the starting build and emulator list.",
                  "Avec la console, commence par Accueil → Console et émulateurs. Choisis ensuite le fichier "
                  "device-*.json d’Android 13 pour inclure la version de départ et les émulateurs détectés."))

    def prepare():
        path = ask("Android 13 · device-*.json")
        if path:
            generate(baseline=path)

    button(row(prep), tr("Use Android 13 inventory", "Utiliser l’inventaire Android 13"), prepare)
    hint(copies, tr("Select the folder exported from your emulators, then a separate copy on a local drive. "
                    "Files are compared by relative path and SHA-256. No files are created or replaced.",
                    "Choisis le dossier de sauvegardes exporté de tes émulateurs, puis sa copie dans un autre "
                    "dossier local. Le contrôle compare chemins et SHA-256 sans créer ni remplacer de fichier."))
    hint(copies, tr("Use quiet folders without links. Also load a copy in the emulator. "
                    "An Android 17 cloud backup may be unusable on Android 13.",
                    "Utilise des dossiers au repos et sans liens. Teste aussi le chargement d’une copie dans "
                    "l’émulateur. Une sauvegarde cloud Android 17 peut être inutilisable sous Android 13."))

    def verify():
        paths = []
        for label in (tr("Original save export", "Export original des sauvegardes"),
                      tr("Second copy", "Seconde copie")):
            value = filedialog.askdirectory(parent=win, title=label, mustexist=True)
            if not value:
                return
            paths.append(value)
        run(title, lambda: os_lab.verify_copies(*paths, lang, stop), lambda text: display(title, text))

    button(row(copies), tr("Check two folders", "Vérifier deux dossiers"), verify, True)
    hint(compare, tr("For each OS, select one device-*.json inventory and 3–12 linked diagnostic-*.json runs of "
                     "the same game. Keep cold starts separate. Only select stable, warmed runs here.",
                     "Par système, choisis un inventaire device-*.json et 3 à 12 diagnostics JSON liés au même "
                     "jeu. Sépare les démarrages à froid. Ici, sélectionne uniquement les essais stables à chaud."))
    selections = {}
    ready = tk.BooleanVar(win, value=False)

    def choose(frame, key, many):
        prompt = key + (" · diagnostic-*.json" if many else " · device-*.json")
        value = tk.StringVar(win, value="—")

        def select():
            files = ask(prompt, many)
            if files:
                selections[prompt] = files
                value.set(str(len(files)) if many else Path(files).name[-32:])
                ready.set(False)

        button(frame, tr("Runs", "Essais") if many else tr("Inventory", "Inventaire"), select)
        ttk.Label(frame, textvariable=value, width=4 if many else 33).pack(side="left")
        return prompt

    pairs = []
    for version in ("Android 13", "Android 17"):
        bar = row(compare)
        ttk.Label(bar, text=version, width=12).pack(side="left")
        pairs.append((choose(bar, version, False), choose(bar, version, True)))

    def field(name):
        bar = row(compare)
        ttk.Label(bar, text=name, width=22).pack(side="left")
        data = tk.StringVar(win)
        data.trace_add("write", lambda *_: ready.set(False))
        ttk.Entry(bar, textvariable=data, width=38).pack(side="left", fill="x", expand=True)
        return data

    revision = field(tr("Game version", "Version du jeu"))
    scene = field(tr("Scene and route", "Scène et parcours"))
    settings = field(tr("Settings and driver", "Réglages et pilote"))
    check = tr("Same 8 GB RP6, Retroid 13 then LineageOS 24.0, same scene, driver, cooling and settings.",
               "Même RP6 8 Go, Retroid 13 puis LineageOS 24.0, mêmes scène, pilote, ventilation et réglages.")
    ttk.Checkbutton(compare, text=check, variable=ready).pack(anchor="w", pady=(5, 6))

    def analyze():
        if not ready.get() or len(selections) != 4 or any(not v.get().strip() for v in (revision, scene, settings)):
            messagebox.showwarning(title, tr("Complete both rows and confirm the test conditions.",
                                             "Complète les deux séries et confirme les conditions."), parent=win)
            return
        (a, ar), (b, br) = pairs
        generate(baseline=selections[a], target=selections[b], batches=(selections[ar], selections[br]),
                 confirmed=True, revision=revision.get(), scene=scene.get(), settings=settings.get())

    button(row(compare), tr("Generate comparison", "Créer le comparatif"), analyze, True)
    ttk.Button(body, text=tr("Close", "Fermer"), command=win.destroy).pack(anchor="e", pady=(10, 0))
    return win
