"""Recompter les références utilisables du cache local, hors ligne et sans jeux."""
import argparse
from collections import Counter
import hashlib
from pathlib import Path
import re
import bases
import conseils
import ppsspp_data
import titres


def verifier(dossier):
    print("Séries et éditions distinctes, sans déduction de compatibilité.")
    print("Base intégrée",len(titres.TITLES),"ID,",len({(k[0],v) for k,v in titres.TITLES.items()}),"couples titre / console")
    for system,n in Counter(k[0] for k in titres.TITLES).items():
        print(" ",system,n)
    for system,(name,_) in bases.SONY.items():
        p=dossier/name
        if not p.is_file() or p.is_symlink() or p.stat().st_size>bases.LIMIT:
            print(system,"• catalogue absent ou non admissible")
            continue
        data=p.read_bytes()
        ids=set(re.findall(r"^([A-Z]{4}-[0-9]{5}):",data.decode("utf-8-sig"),re.M))
        db=bases.sony_entries(p,ids)
        recs=[conseils.sony_rows(system,v) for v in db.values()]
        options=sum(any(item["setting"]!="Manettes locales" for item in rows) for rows in recs)
        print(system,"•",len(db),"séries,",sum(map(bool,recs)),"avec conseil dont",options,"hors seule mention des manettes")
        print(name,hashlib.sha256(data).hexdigest())
    ini=dossier/"compat.ini"
    if ini.is_file() and not ini.is_symlink() and ini.stat().st_size<=1024**2:
        data=ini.read_bytes()
        version,flags=ppsspp_data._parse(data)
        print("PPSSPP",version or "version inconnue","•",sum(bool(ppsspp_data.lookup(k,ini)) for k in flags),"ID avec règle")
        print("compat.ini",hashlib.sha256(data).hexdigest())
    else:
        print("PPSSPP • base absente ou non admissible")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dossier",type=Path,help="Sous-dossier bases des résultats")
    verifier(parser.parse_args().dossier)
