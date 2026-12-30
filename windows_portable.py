"""Entrée graphique autonome. Aucune consultation réseau au démarrage."""
import sys
import rp6_check
from pathlib import Path
import retroid_audit as r
import interface

def smoke(out):
    rp6_check.offline(r)
    interface.show(r,check_output=out)
    if not all((r.BASE/name).is_file() for name in ("LISEZ-MOI.md","GUIDE.md")):
        raise FileNotFoundError("Notice absente")
    for lang in ("fr","en"):
        path,=(out/lang).glob("exemple-*.html")
        html=path.read_text(encoding="utf-8")
        if 'class="version"' not in html or f'lang="{lang}"' not in html:
            raise ValueError(f"Incomplete report ({lang})")
    (out/"succes.txt").write_text(r.VERSION,encoding="utf-8")

if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="--autotest":
        smoke(Path(sys.argv[2]))
    else:
        interface.show(r)
