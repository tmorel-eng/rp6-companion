"""Desktop controls for per-copy favorites, artwork and family approvals."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import gallery


def edit(parent, lang, out, game, done):
    def t(en, fr):
        return fr if lang == "fr" else en

    state = gallery.flags(out, game)
    win = tk.Toplevel(parent)
    win.title(t("Library card", "Fiche de bibliothèque"))
    win.transient(parent)
    form = ttk.Frame(win, padding=18)
    form.pack(fill="both", expand=True)

    def label(text):
        return ttk.Label(form, text=text, wraplength=500, justify="left")

    title = label(game["title"])
    title.configure(font=("Segoe UI", 13, "bold"))
    title.pack(anchor="w")
    label(" · ".join((game.get("origin", ""), game["console"], game["format"], game["gid"]))).pack(anchor="w")
    label(game["path"][-160:]).pack(anchor="w", pady=6)
    star = tk.BooleanVar(win, value=state["favorite"])
    child = tk.BooleanVar(win, value=state["approved"])
    ttk.Checkbutton(form, text=t("Favorite", "Favori"), variable=star).pack(anchor="w")
    ttk.Checkbutton(form, text=t("I approve this copy for my child", "J’autorise cette copie pour mon enfant"),
                    variable=child, state="normal" if state["eligible"] else "disabled").pack(anchor="w")
    if not state["eligible"]:
        label(t("First verify this copy during play. Use Settings → Record a test after a PC or USB scan.",
                "Après un audit PC ou USB, valide cette copie en jeu avec Conseils → Noter un essai.")).pack(anchor="w")
    label(t("After saving, reopen the kids shelf. Replace any copies you shared earlier.",
            "Après enregistrement, rouvre la sélection enfant. Remplace les copies déjà partagées.")).pack(anchor="w")
    cover = None
    status = label(t("Saved cover", "Jaquette enregistrée") if state["cover"] else t("Initials", "Initiales"))
    status.pack(anchor="w", pady=(14, 4))
    row = ttk.Frame(form)
    row.pack(fill="x")

    def change(clear):
        nonlocal cover
        path = "" if clear else filedialog.askopenfilename(parent=win,
            filetypes=[("PNG / JPEG", "*.png *.jpg *.jpeg")])
        if path or clear:
            cover = path
            status.configure(text=Path(path).name if path else t("Initials", "Initiales"))

    def save():
        try:
            gallery.configure(out, game, favorite=star.get(), approved=child.get(), cover=cover, lang=lang)
        except (ValueError, OSError) as exc:
            messagebox.showerror("RP6", str(exc), parent=win)
            return
        win.destroy()
        done()

    ttk.Button(row, text=t("Choose cover", "Choisir la jaquette"), command=lambda: change(False)).pack(side="left")
    ttk.Button(row, text=t("Clear", "Retirer"), command=lambda: change(True)).pack(side="left", padx=8)
    ttk.Button(row, text=t("Save", "Enregistrer"), command=save, style="Accent.TButton").pack(side="right")
    win.grab_set()
    return win
