"""Local parent editor for an existing seven-emulator report."""
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import kiosk_export as kiosk


def show(parent, lang, folder):
    def tr(fr, en):
        return en if lang == "en" else fr

    def error(owner, issue):
        if isinstance(issue, kiosk.Invalid):
            message = tr(issue.fr, str(issue))
        elif isinstance(issue, FileExistsError):
            message = tr("Choisis un nouveau nom. Aucun fichier remplacé.",
                         "Choose a new name. No file was replaced.")
        else:
            message = str(issue)
        messagebox.showwarning("Companion Kiosk", message, parent=owner)

    files = [("JSON", "*.json")]
    report = filedialog.askopenfilename(parent=parent, initialdir=folder, filetypes=files,
        title=tr("Vérifier tous mes jeux · Choisir report.json", "Verify all my games · Choose report.json"))
    if not report:
        return
    try:
        data = kiosk.read(report)
        images = kiosk.candidates(data)
    except (OSError, kiosk.Invalid) as issue:
        error(parent, issue)
        return

    win = tk.Toplevel(parent)
    win.transient(parent)
    win.title("Companion Kiosk · " + Path(report).parent.name)
    main = ttk.Frame(win, padding=12)
    main.pack(fill="both", expand=True)
    main.columnconfigure(0, weight=1)
    main.rowconfigure(2, weight=1)
    header = ttk.Frame(main)
    header.grid(row=0, column=0, sticky="ew")
    server = tk.StringVar(win)
    ttk.Label(header, text=tr("Alias RomM (ex. maison)", "RomM alias (e.g. home)")).pack(side="left")
    alias = ttk.Entry(header, textvariable=server, width=16)
    alias.pack(side="left", padx=8)
    count = ttk.Label(header, foreground="#005d55")
    count.pack(side="right")
    ttk.Label(main, wraplength=670, text=tr(
        "Seules les images complètes et distinctes sont proposées. Associe chaque édition à son ID RomM. "
        "Sans âge ou sans validation sur la console, le jeu reste masqué.",
        "Only distinct complete images are listed. Map each edition to its RomM ID. "
        "Games stay hidden until age and on-device validation are available.")).grid(
            row=1, column=0, sticky="w", pady=7)
    grid = ttk.Frame(main)
    grid.grid(row=2, column=0, sticky="nsew")
    columns = [(tr("Source PC", "PC source"), 250), ("PC", 80), ("RomM", 70),
               (tr("Titre", "Title"), 180), (tr("Accord", "Allowed"), 75)]
    table = ttk.Treeview(grid, columns=list(range(len(columns))), show="headings", selectmode="browse",
                         height=9)
    scroll = ttk.Scrollbar(grid, command=table.yview)
    table.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    table.pack(fill="both", expand=True)
    for pos, (label, width) in enumerate(columns):
        table.heading(pos, text=label)
        table.column(pos, width=width, minwidth=40)
    detail = tk.StringVar(win)
    ttk.Label(main, textvariable=detail, wraplength=670).grid(row=3, column=0, sticky="w", pady=5)
    actions = ttk.Frame(main)
    actions.grid(row=4, column=0, sticky="ew")
    chosen = {}

    def refresh():
        alias.configure(state="readonly" if chosen else "normal")
        n, eligible, total = len(chosen), len(images), len(data["rows"])
        count.configure(text=tr(f"{n} associés · {eligible} images sur {total} lignes",
                                f"{n} mapped · {eligible} images from {total} rows"))
        for key, image in images.items():
            item = chosen.get(key, {})
            approved = tr("Oui", "Yes") if item.get("parent_allowed") else tr("Non", "No")
            values = (image.source, image.engine, item.get("romm_id", ""), item.get("title", ""),
                      approved if item else "")
            if table.exists(key):
                table.item(key, values=values)
            else:
                table.insert("", "end", iid=key, values=values)

    def mapping(items):
        return dict(schema=kiosk.MAP_SCHEMA, server=server.get().strip(), games=list(items.values()))

    def edit(*_):
        if not table.selection():
            return
        key = table.selection()[0]
        image = images[key]
        item = chosen.get(key, image.blank())
        dialog = tk.Toplevel(win)
        dialog.transient(win)
        dialog.title(tr("Associer une édition", "Map edition"))
        form = ttk.Frame(dialog, padding=12)
        form.pack(fill="both", expand=True)
        form.columnconfigure(1, weight=1)
        ttk.Label(form, text=image.source[:260], wraplength=460).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        fields = {}
        labels = [("platform", tr("Console", "System")), ("title", tr("Titre", "Title")),
                  ("edition_id", tr("ID de l’édition", "Edition ID")), ("romm_id", "ID RomM"),
                  ("emulator", tr("Paquet Android", "Android package")),
                  ("min_age", tr("Âge minimum (0–18)", "Minimum age (0–18)"))]
        choices = {"platform": image.platforms, "emulator": kiosk.PACKAGES[image.platforms[0]]}
        for row, (name, label) in enumerate(labels, 1):
            ttk.Label(form, text=label).grid(row=row, column=0, sticky="w", padx=(0, 12))
            var = fields[name] = tk.StringVar(dialog, "" if item[name] is None else str(item[name]))
            if name in choices:
                field = ttk.Combobox(form, textvariable=var, values=choices[name], state="readonly", width=33)
            else:
                field = ttk.Entry(form, textvariable=var)
            field.grid(row=row, column=1, sticky="ew", pady=3)
        allowed = tk.BooleanVar(dialog, item["parent_allowed"])
        ttk.Checkbutton(form, text=tr("Autoriser cette édition", "Allow this edition"),
                        variable=allowed).grid(row=7, column=1, sticky="w", pady=6)

        def close():
            dialog.destroy()
            win.grab_set()

        def save():
            result = {name: var.get().strip() for name, var in fields.items()}
            for name in ("romm_id", "min_age"):
                raw = result[name]
                if raw.isdecimal() and len(raw) <= 10:
                    result[name] = int(raw)
                elif name == "min_age" and not raw:
                    result[name] = None
            result.update(sha256=key, parent_allowed=allowed.get())
            try:
                kiosk.catalog(images, mapping({**chosen, key: result}))
            except kiosk.Invalid as issue:
                error(dialog, issue)
                return
            chosen[key] = result
            refresh()
            close()

        ttk.Button(form, text=tr("Annuler", "Cancel"), command=close).grid(row=8, column=0, sticky="w")
        ttk.Button(form, text=tr("Valider", "Apply"), command=save).grid(row=8, column=1, sticky="e")
        dialog.protocol("WM_DELETE_WINDOW", close)
        dialog.grab_set()

    def remove():
        if table.selection():
            chosen.pop(table.selection()[0], None)
            refresh()

    def load():
        path = filedialog.askopenfilename(parent=win, initialdir=Path(report).parent, filetypes=files,
                                          title=tr("Ouvrir les associations", "Open mappings"))
        if not path:
            return
        try:
            saved = kiosk.read(path)
            kiosk.catalog(images, saved)
        except (OSError, kiosk.Invalid) as issue:
            error(win, issue)
            return
        if chosen and not messagebox.askyesno(win.title(), tr("Remplacer les associations actuelles ?",
                    "Replace current mappings?"), default="no", parent=win):
            return
        server.set(saved["server"])
        chosen.clear()
        chosen.update((item["sha256"], item) for item in saved["games"] if item["romm_id"] is not None)
        refresh()

    def export(android):
        try:
            values = mapping(chosen)
            catalog = kiosk.catalog(images, values)
            path = filedialog.asksaveasfilename(parent=win, initialdir=Path(report).parent, filetypes=files,
                initialfile="companion-kiosk.json" if android else "kiosk-map.json",
                defaultextension=".json", confirmoverwrite=False)
            if path:
                kiosk.write(path, catalog if android else values)
                messagebox.showinfo(win.title(), tr("Fichier créé", "File created") + "\n" + path, parent=win)
        except (OSError, kiosk.Invalid) as issue:
            error(win, issue)

    for label, fn in [(tr("Associer", "Map"), edit), (tr("Dissocier", "Unmap"), remove),
                      (tr("Charger", "Load"), load), (tr("Enregistrer les liens", "Save mappings"),
                                                       lambda: export(False))]:
        ttk.Button(actions, text=label, command=fn).pack(side="left", padx=(0, 5))
    ttk.Button(actions, text=tr("Exporter Android", "Export Android"), style="Accent.TButton",
               command=lambda: export(True)).pack(side="right")
    table.bind("<<TreeviewSelect>>", lambda _: detail.set("SHA-256 · " + table.selection()[0]
               if table.selection() else ""))
    table.bind("<Double-1>", edit)
    table.bind("<Return>", edit)
    refresh()
    table.selection_set(next(iter(images)))
    alias.focus_set()
    win.grab_set()
    return win
