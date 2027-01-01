"""Build the portable Windows app and test the exact distribution before publishing."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

import retroid_audit as r

APP = "RP6-Companion"
ZIP = f"{APP}-{r.VERSION}-Windows-x64.zip"
BASE = Path(__file__).resolve().parent


def _check_destination(base, unpack):
    for name in ([ZIP, APP] if unpack else [ZIP]):
        path = base / name
        if os.path.lexists(path):
            raise FileExistsError(f"Move the previous copy first / Déplacer la copie existante — {path}")


def _environment(work):
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("PIP_", "PYTHON", "PYINSTALLER_", "_PYI_"))}
    env.update(PIP_CONFIG_FILE=os.devnull, PYTHONNOUSERSITE="1", PYTHONUTF8="1",
               PYTHONDONTWRITEBYTECODE="1", PYINSTALLER_CONFIG_DIR=str(work / "cache"))
    return env


def _install_tools(stage, base, executable, run=subprocess.run):
    # The source launcher extracts a private, checksum-verified interpreter for this run.
    # Refuse to install anything into a system interpreter, user site or existing venv.
    stage = stage.resolve(strict=True)
    expected = stage / "python" / "python.exe"
    if (Path(executable).resolve(strict=True) != expected or r.linked(expected.parent)
            or r.linked(expected) or not expected.is_file()):
        raise RuntimeError("Start_Windows.bat --build requires its own temporary Python runtime")
    env = _environment(stage)
    env.update(TEMP=str(stage), TMP=str(stage))
    print("1/3  Verifying PyPI packages / Vérification des outils de compilation", flush=True)
    run([str(expected), "-I", "-B", "-m", "pip", "--isolated", "--disable-pip-version-check",
         "--no-input", "--no-cache-dir", "install", "--no-user", "--only-binary=:all:",
         "--require-hashes", "--force-reinstall", "--no-compile", "--index-url",
         "https://pypi.org/simple", "-r", str(base / "windows-build.txt")],
        cwd=stage, env=env, check=True, timeout=360)
    print("2/3  Checking the application / Vérification du programme", flush=True)
    run([str(expected), "-I", "-B", "-X", "utf8", "-m", "unittest", "discover",
         "-s", str(base), "-t", str(base), "-q"], cwd=stage, env=env, check=True, timeout=240)


def local_build(stage):
    if sys.platform != "win32" or sys.maxsize <= 2**32:
        raise SystemExit("Windows x64 required / Windows x64 nécessaire")
    _check_destination(BASE, True)
    work = Path(stage).resolve(strict=True)
    cache = Path(os.environ["LOCALAPPDATA"]).resolve() / "RP6Companion"
    if work.parent != cache or len(work.name) != 32 or any(c not in "0123456789abcdef" for c in work.name):
        raise ValueError("Invalid temporary build directory")
    _install_tools(work, BASE, sys.executable)
    print("3/3  Building and testing the EXE / Compilation et test de l’exécutable", flush=True)
    build(unpack=True)


def _package(base, root, unpack, run=subprocess.run):
    env = _environment(root)
    app = root / "dist" / APP
    run([sys.executable, "-I", "-B", "-m", "PyInstaller", "--clean", "--onedir", "--windowed",
         "--noupx", "--name", APP, "--specpath", str(root), "--workpath", str(root / "build"),
         "--distpath", str(root / "dist"), "--paths", str(base), str(base / "windows_portable.py")],
        cwd=base, env=env, check=True, timeout=600)
    (app / "tools").mkdir()
    for doc in ("README.md", "GUIDE.md", "WINDOWS.md", "LISEZ-MOI.md", "CONTRIBUTING.md",
                "tools/UTILITAIRES.txt", "SOURCES.md", "SOURCES-USB.md", "SOURCES-TITRES.md",
                "SOURCES-FIRMWARE.md", "SOURCES-LINEAGE.md", "SOURCES-RESTORE.md", "SOURCES-OPTIMIZER.md",
                "SOURCES-AZAHAR.md", "SOURCES-PROFILES.md", "SOURCES-SWITCH-WIIU.md",
                "SOURCES-SETUP.md", "SOURCES-DOLPHIN.md", "SOURCES-PPSSPP.md", "SOURCES-LANCEURS.md"):
        shutil.copyfile(base / doc, app / doc)
    bundle = root / "portable.zip"
    with zipfile.ZipFile(bundle, "x", compression=zipfile.ZIP_DEFLATED) as z:
        for f in sorted(app.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(app.parent).as_posix())
    unpacked = root / "Essai & vérification"
    with zipfile.ZipFile(bundle) as z:
        if z.testzip():
            raise RuntimeError("Invalid ZIP")
        z.extractall(unpacked)
    result = root / "offline test"
    # The app must supply its own Tcl/Tk and not inherit the build runtime's paths.
    for key in ("TK_LIBRARY", "TCL_LIBRARY", "TCLLIBPATH"):
        env.pop(key, None)
    run([str(unpacked / APP / (APP + ".exe")), "--autotest", str(result)],
        cwd=unpacked, env=env, check=True, timeout=120)
    import windows_offline
    windows_offline.verify_reports(result)
    # Keep the verified ZIP available even if creating the optional folder fails.
    _check_destination(base, unpack)
    target = base / ZIP
    bundle.rename(target)
    with target.open("rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
        print("SHA-256", digest.hexdigest(), target.name, flush=True)
        if unpack:
            # Windows may lock the smoke-test directory after the EXE exits.
            # Extract the checked bytes afresh and install the launcher last.
            try:
                (base / APP).mkdir(exist_ok=False)
                with zipfile.ZipFile(stream) as archive:
                    launcher = f"{APP}/{APP}.exe"
                    for item in archive.infolist():
                        if item.filename != launcher:
                            archive.extract(item, base)
                    archive.extract(launcher, base)
            except (OSError, zipfile.BadZipFile) as exc:
                raise RuntimeError(
                    f"Verified ZIP saved. Extract it to a new folder.\n"
                    f"Archive vérifiée. Extraire le ZIP dans un nouveau dossier.\n{target}"
                ) from exc


def build(unpack=False):
    if sys.platform != "win32" or sys.maxsize <= 2**32:
        raise SystemExit("Windows x64 required / Windows x64 nécessaire")
    _check_destination(BASE, unpack)
    with tempfile.TemporaryDirectory(prefix=".rp6-", dir=BASE) as folder:
        _package(BASE, Path(folder), unpack)


if __name__ == "__main__":
    build()
