"""Card-reader sync dialog. Only the Tk thread interacts with widgets."""
from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

import sync_sd


def show(parent, lang):
    def tr(en, fr):
        return fr if lang == "fr" else en

    win = tk.Toplevel(parent)
    win.title(tr("Sync microSD", "Synchroniser la microSD"))
    win.transient(parent)
    win.geometry(f"{min(780, win.winfo_screenwidth()-40)}x{min(560, win.winfo_screenheight()-90)}")
    frame = ttk.Frame(win, padding=12)
    frame.pack(fill="both", expand=True)
    frame.columnconfigure(1, weight=1)
    frame.rowconfigure(7, weight=1)
    source, card, backup = (tk.StringVar(win) for _ in range(3))
    replace = tk.BooleanVar(win, value=False)
    status = tk.StringVar(win)
    events = queue.Queue()
    stop = threading.Event()
    preview = None
    busy = False
    controls, backup_controls = [], []

    hint = tr("PC → microSD in a card reader. Close other apps using these folders. "
              "Known partial downloads are skipped. Unverified files in convertis block copying. "
              "Card-only files stay in place.",
              "PC → microSD dans un lecteur. Fermez les applications utilisant ces dossiers. "
              "Les téléchargements partiels reconnus sont ignorés. Un fichier non vérifié dans convertis bloque "
              "la copie. Les fichiers propres à la carte restent en place.")
    ttk.Label(frame, text=hint, wraplength=670, foreground="#344d63").grid(
        row=0, columnspan=3, sticky="w", pady=(0, 10))

    def folder(row, name, variable):
        def choose():
            path = filedialog.askdirectory(parent=win, title=name, mustexist=True)
            if path:
                variable.set(path)

        ttk.Label(frame, text=name).grid(row=row, column=0, sticky="w")
        entry = ttk.Entry(frame, textvariable=variable)
        entry.grid(row=row, column=1, sticky="ew", padx=8, pady=3)
        button = ttk.Button(frame, text=tr("Browse", "Parcourir"), command=choose)
        button.grid(row=row, column=2, sticky="ew")
        (backup_controls if variable is backup else controls).extend((entry, button))

    folder(1, tr("PC source", "Source PC"), source)
    folder(2, tr("microSD destination", "Destination microSD"), card)
    option = ttk.Checkbutton(frame, variable=replace, text=tr(
        "Replace different files after verifying a backup of each original",
        "Remplacer les fichiers différents après vérification de la sauvegarde de chaque original"))
    option.grid(row=3, columnspan=3, sticky="w", pady=5)
    controls.append(option)
    folder(4, tr("Separate backup folder", "Sauvegarde distincte"), backup)
    actions = ttk.Frame(frame)
    actions.grid(row=5, columnspan=3, sticky="ew", pady=(10, 4))
    bar = ttk.Progressbar(actions, mode="indeterminate", length=110)
    bar.pack(side="right")
    ttk.Label(frame, textvariable=status).grid(row=6, columnspan=3, sticky="w", pady=4)
    report = ScrolledText(frame, wrap="word", height=10, width=52, state="disabled")
    report.grid(row=7, columnspan=3, sticky="nsew")

    def write(text, reset=False):
        report.configure(state="normal")
        if reset:
            report.delete("1.0", "end")
        report.insert("end", text + "\n")
        report.see("1.0" if reset else "end")
        report.configure(state="disabled")

    def refresh():
        for widget in controls:
            widget.configure(state="disabled" if busy else "normal")
        for widget in backup_controls:
            widget.configure(state="normal" if not busy and replace.get() else "disabled")
        commit.configure(state="normal" if not busy and preview and preview.ready else "disabled")
        cancel.configure(state="normal" if busy else "disabled")

    def invalidate(*_):
        nonlocal preview
        preview = None
        status.set(tr("Preview before copying. No deletions.", "Simulez avant de copier. Aucune suppression."))
        write("", reset=True)
        refresh()

    def poll():
        nonlocal busy, preview
        lines = []
        for _ in range(100):
            try:
                kind, result = events.get_nowait()
            except queue.Empty:
                break
            if kind == "line":
                lines.append(result)
                continue
            busy = False
            bar.stop()
            if kind == "preview":
                preview, text = result
                write(text, reset=True)
                status.set(tr("Review the plan below.", "Vérifiez le plan ci-dessous.") if preview.ready else
                           tr("No changes to apply or insufficient space.",
                              "Aucun changement à appliquer ou espace insuffisant."))
            elif kind == "done":
                status.set(tr("Sync complete. Safely eject the card.", "Copie terminée. Éjectez la carte en sécurité."))
            else:
                status.set(tr("Stopped. Preview again before retrying.", "Arrêt. Relancez la simulation avant de réessayer."))
                lines.append(result)
                lines.append(tr("Completed copies and backups are kept.", "Les copies et sauvegardes terminées sont conservées."))
            refresh()
            break
        if lines:
            write("\n".join(lines))
        if busy:
            win.after(80, poll)

    def start(apply=False):
        nonlocal busy, preview
        if busy:
            return
        selected = preview
        if apply:
            if not selected or not selected.ready:
                return
            summary = sync_sd.describe(selected, lang, summary=True)
            prompt = tr("Apply this plan to the card?", "Appliquer ce plan à la carte ?")
            if not messagebox.askyesno(win.title(), f"{summary}\n\n{prompt}", parent=win, default="no"):
                return
        options = dict(source=source.get(), card=card.get(), replace=replace.get(),
                       backup=backup.get() if replace.get() else None)
        preview = None
        busy = True
        stop.clear()
        refresh()
        status.set(tr("Checking and copying…", "Vérification et copie…") if apply else
                   tr("Computing SHA-256…", "Calcul des empreintes SHA-256…"))
        if not apply:
            write("", reset=True)
        bar.start(15)

        def worker():
            try:
                if apply:
                    sync_sd.apply(selected, stop=stop.is_set, lang=lang, say=lambda s: events.put(("line", s)))
                    events.put(("done", None))
                else:
                    result = sync_sd.plan(**options, stop=stop.is_set)
                    events.put(("preview", (result, sync_sd.describe(result, lang))))
            except Exception as exc:
                events.put(("error", sync_sd.error_text(exc, lang)))

        threading.Thread(target=worker, daemon=False).start()
        win.after(80, poll)

    def request_stop():
        if busy:
            stop.set()
            status.set(tr("Stopping safely…", "Arrêt en cours…"))
        else:
            win.destroy()

    controls.append(ttk.Button(actions, text=tr("Preview", "Simuler"), command=start))
    commit = ttk.Button(actions, text=tr("Apply…", "Appliquer…"), command=lambda: start(True), style="Accent.TButton")
    cancel = ttk.Button(actions, text=tr("Stop", "Arrêter"), command=request_stop)
    for button in (controls[-1], commit, cancel):
        button.pack(side="left", padx=(0, 8))
    for variable in (source, card, backup, replace):
        variable.trace_add("write", invalidate)
    invalidate()
    win.protocol("WM_DELETE_WINDOW", request_stop)
    win.grab_set()
    return win
