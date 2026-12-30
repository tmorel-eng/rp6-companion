"""Construire un dossier Windows autonome dans un environnement de compilation dédié."""
from pathlib import Path
import hashlib
import shutil
import subprocess
import sys
import tempfile
import zipfile
import retroid_audit as r

def build():
    if sys.platform!="win32" or sys.maxsize<=2**32:
        raise SystemExit("Une session Windows x64 est nécessaire.")
    base=Path(__file__).resolve().parent
    target=base/("RP6-Companion-"+r.VERSION+"-Windows-x64.zip")
    # Une compilation interrompue ne remplace jamais une distribution existante.
    if target.exists():
        raise FileExistsError("Déplacer d’abord "+str(target))
    with tempfile.TemporaryDirectory(prefix="RP6-") as work:
        root=Path(work)
        def run(*cmd):
            subprocess.run(list(map(str,cmd)),check=True,cwd=base,timeout=600)
        run(sys.executable,"-m","PyInstaller","--clean","--onedir","--windowed",
            "--noupx","--name","RP6-Companion","--specpath",root,"--workpath",root/"build",
            "--distpath",root/"dist","windows_portable.py")
        app=root/"dist"/"RP6-Companion"
        (app/"tools").mkdir()
        for doc in ["README.md","GUIDE.md","WINDOWS.md","LISEZ-MOI.md","CONTRIBUTING.md","tools/UTILITAIRES.txt",*(p.name for p in base.glob("SOURCES*.md"))]:
            shutil.copyfile(base/doc,app/doc)
        bundle=root/"portable.zip"
        with zipfile.ZipFile(bundle,"x",compression=zipfile.ZIP_DEFLATED) as z:
            for f in sorted(app.rglob("*")):
                if f.is_file(): z.write(f,f.relative_to(app.parent).as_posix())
        with zipfile.ZipFile(bundle) as z:
            if z.testzip(): raise RuntimeError("Archive invalide")
            unpacked=root/"Archive extraite & vérifiée"
            z.extractall(unpacked)
        # Exécuter le paquet depuis un autre répertoire, sans les modules du projet.
        result=root/"essai hors ligne"
        subprocess.run([str(unpacked/"RP6-Companion"/"RP6-Companion.exe"),"--autotest",str(result)],
                       cwd=root,check=True,timeout=90)
        if (result/"succes.txt").read_text(encoding="utf8")!=r.VERSION:
            raise RuntimeError("Échec du contrôle de la distribution")
        with bundle.open("rb") as src,target.open("xb") as dst:
            shutil.copyfileobj(src,dst)
    print(hashlib.sha256(target.read_bytes()).hexdigest(),target.name)

if __name__=="__main__": build()
