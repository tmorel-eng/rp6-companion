"""Non-blocking, offline comparison dialog for the main Tk app."""
from __future__ import annotations

import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText
import uuid

import benchmarks as bench


def show(parent, lang, folder=None):
    def tr(en, fr):
        return fr if lang == "fr" else en

    win = tk.Toplevel(parent)
    win.transient(parent)
    title = tr("Compare settings", "Comparer les réglages")
    win.title(title)
    width = min(900, parent.winfo_screenwidth() - 36)
    win.geometry(f"{width}x{min(620, parent.winfo_screenheight() - 80)}")
    body = ttk.Frame(win, padding=12)
    body.pack(fill="both", expand=True)
    body.columnconfigure(1, weight=1)
    body.rowconfigure(5, weight=1)
    body.rowconfigure(7, weight=2)
    hint = tr("Apply one setting in the emulator. Replay the same scene with a linked USB diagnostic "
              "or guided test. Add its JSON files together, then repeat for each other setting.",
              "Appliquer un réglage dans l’émulateur. Rejouer la même scène avec un diagnostic USB lié "
              "ou une série guidée. Ajouter les fichiers JSON de ce réglage puis répéter pour les autres.")
    ttk.Label(body, text=hint, wraplength=width-45).grid(row=0, columnspan=2, sticky="w", pady=(0, 8))

    def entry(row, label):
        ttk.Label(body, text=label).grid(row=row, column=0, sticky="w", padx=(0, 12))
        box = ttk.Entry(body)
        box.grid(row=row, column=1, sticky="ew", pady=2)
        return box

    scene = entry(1, tr("Scene or checkpoint", "Scène ou point de reprise"))
    revision = entry(2, tr("Loaded game version", "Version du jeu chargée"))
    setting = entry(3, tr("Applied settings", "Réglages appliqués"))
    confirm = tk.BooleanVar(master=win)
    ttk.Checkbutton(body, variable=confirm, text=tr(
        "I checked the game, scene and settings for these files.",
        "J’ai vérifié le jeu, la scène et les réglages pour ces fichiers."
    )).grid(row=4, columnspan=2, sticky="w", pady=4)
    table = ttk.Frame(body)
    table.grid(row=5, columnspan=2, sticky="nsew")
    columns = [(tr("Settings", "Réglages"), 150), (tr("Test", "Essai"), 145),
               ("Diagnostic", 200), (tr("PSS (MiB)", "PSS (Mio)"), 82), ("P95 (ms)", 72)]
    tree = ttk.Treeview(table, columns=[str(i) for i in range(len(columns))],
                        show="headings", height=4, selectmode="extended")
    for i, (name, size) in enumerate(columns):
        tree.heading(str(i), text=name)
        tree.column(str(i), width=size, minwidth=45)
    bar = ttk.Scrollbar(table, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=bar.set)
    bar.pack(side="right", fill="y")
    tree.pack(side="left", fill="both", expand=True)
    actions = ttk.Frame(body)
    actions.grid(row=6, columnspan=2, sticky="ew", pady=6)
    output = ScrolledText(body, wrap="word", height=8, width=50, font=("Segoe UI", 10), padx=8, pady=6)
    output.grid(row=7, columnspan=2, sticky="nsew")
    runs = {}
    directory = str(folder or Path.home())

    def refresh():
        for widget in (scene, revision):
            widget.configure(state="readonly" if runs else "normal")
        confirm.set(False)
        ready = len({r.settings.casefold() for r in runs.values()}) >= 2
        save_button.configure(state="normal" if ready else "disabled")
        if ready:
            text = bench.format_result(bench.compare(runs.values(), lang), lang)
        elif runs:
            text = tr("Now add the second setting. Use the same device, game, emulator build and duration.",
                      "Ajouter le second réglage. Garder la même console, le même jeu, la même version "
                      "de l’émulateur et la même durée.")
        else:
            text = tr("Start with the baseline. Use a fresh diagnostic for each run. "
                      "A menu or a successful launch alone cannot establish gameplay.",
                      "Commencer par le réglage de référence. Utiliser un diagnostic distinct par essai. "
                      "Un menu ou un lancement réussi ne suffit pas à valider le jeu.")
        output.configure(state="normal")
        output.delete("1.0", "end")
        output.insert("1.0", text)
        output.configure(state="disabled")

    def add():
        nonlocal directory
        if not confirm.get() or not all(box.get().strip() for box in (scene, revision, setting)):
            messagebox.showwarning(title, tr("Complete all fields and confirm the test conditions.",
                                             "Remplir tous les champs et confirmer les conditions."), parent=win)
            return
        files = filedialog.askopenfilenames(parent=win, initialdir=directory, title=setting.get(),
                                            filetypes=[("Diagnostic USB", "diagnostic-*.json"), ("JSON", "*.json")])
        if not files:
            return
        directory = str(Path(files[0]).parent)
        pending = []
        try:
            for path in files:
                d = bench.read(path, lang)
                run = bench.trial(d, setting.get(), scene.get(), revision.get(), lang)
                pending.append((run, Path(path).name))
        except ValueError as exc:
            messagebox.showerror(title, f"{Path(path).name}\n{exc}", parent=win)
            return
        try:
            bench.check_group([*runs.values(), *(run for run, _ in pending)], lang)
        except ValueError as exc:
            messagebox.showerror(title, str(exc), parent=win)
            return
        for run, name in pending:
            runs[run.run_id] = run
            tree.insert("", "end", iid=run.run_id,
                        values=(run.settings, run.label or "—", name, run.peak, run.p95 if run.p95 is not None else "—"))
        setting.delete(0, "end")
        setting.focus_set()
        refresh()

    def remove():
        for key in tree.selection():
            del runs[key]
            tree.delete(key)
        refresh()

    def save():
        dest = filedialog.askdirectory(parent=win, initialdir=directory, mustexist=True)
        if not dest:
            return
        path = Path(dest) / f"benchmark-{uuid.uuid4().hex[:12]}.json"
        try:
            with path.open("x", encoding="utf-8") as file:
                json.dump(bench.compare(runs.values(), lang), file, ensure_ascii=False, indent=2)
        except OSError as exc:
            messagebox.showerror(title, str(exc), parent=win)
            return
        messagebox.showinfo(title, str(path), parent=win)

    def demo():
        result = bench.compare(bench.example(), lang)
        messagebox.showinfo(title, bench.format_result(result, lang), parent=win)

    def button(label, fn, style="TButton"):
        widget = ttk.Button(actions, text=label, command=fn, style=style)
        widget.pack(side="left", padx=(0, 6))
        return widget

    button(tr("Add diagnostics", "Ajouter des diagnostics"), add, "Accent.TButton")
    button(tr("Remove selected", "Retirer la sélection"), remove)
    save_button = button(tr("Save JSON", "Enregistrer JSON"), save)
    button(tr("Demo", "Démo"), demo)
    refresh()
    scene.focus_set()
    return win
