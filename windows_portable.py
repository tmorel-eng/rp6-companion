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
    if not all((r.BASE/name).is_file() for name in ("LISEZ-MOI.md","GUIDE.md")):
        raise FileNotFoundError("Notice absente")
    for lang in ("fr","en"):
        _,games,path=atelier.build(r,atelier.example(),out/lang,say=lambda _:None,demo=True,lang=lang)
        html=path.read_text(encoding="utf-8")
        if not games or 'class="version"' not in html or f'lang="{lang}"' not in html:
            raise ValueError(f"Incomplete report ({lang})")
    (out/"succes.txt").write_text(r.VERSION,encoding="utf-8")

if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="--autotest":
        smoke(Path(sys.argv[2]))
    else:
        interface.show(r)
