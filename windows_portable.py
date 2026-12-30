"""Entrée graphique autonome. Aucune consultation réseau au démarrage."""
import sys
import tkinter as tk
from pathlib import Path
import retroid_audit as r
import atelier
import interface

def smoke(out):
    root=tk.Tk()
    root.withdraw()
    root.update_idletasks()
    root.destroy()
    if not (r.BASE/"LISEZ-MOI.md").is_file():
        raise FileNotFoundError("Notice absente")
    _,games,path=atelier.build(r,atelier.example(),out,say=lambda _:None,demo=True)
    if not games or 'class="version"' not in path.read_text(encoding="utf-8"):
        raise ValueError("Rapport incomplet")
    (out/"succes.txt").write_text(r.VERSION,encoding="utf-8")

if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="--autotest":
        smoke(Path(sys.argv[2]))
    else:
        interface.show(r)
