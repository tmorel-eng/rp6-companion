"""Optional PC load probes. Only the exact child process may be closed."""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import stat
import subprocess
import time

import retroid_audit as audit
import emulator_paths as paths

CEMU_SETTINGS = ("<content><use_discord_presence>false</use_discord_presence>"
                 "<check_update>false</check_update><gp_download>true</gp_download></content>")
LOG_CAP = 4 * 1024**2
WAIT = 35
SONY = {"PCSX2", "PPSSPP", "RPCS3"}
NOTES = {
    "missing": ("Eden demande une configuration supplémentaire. Essais Eden suspendus pour ce lot.",
                "Eden requires additional setup. Remaining Eden trials paused for this batch."),
    "off": ("Non demandé.", "Not requested."),
    "absent": ("Exécutable non choisi.", "Executable not selected."),
    "unsafe": ("Choisir l’exécutable officiel dans un dossier de confiance.", "Select the official executable in a trusted folder."),
    "portable": ("Choisir une copie de test d’Eden déjà configurée en mode portable (dossier user).",
                 "Select an already configured portable test copy of Eden (user folder)."),
    "busy": ("Fermer l’émulateur puis réessayer.", "Close the emulator and retry."),
    "blocked": ("Essai écarté pour ce fichier.", "Trial skipped for this file."),
    "loaded": ("Chargement observé dans le journal.", "Load observed in the log."),
    "started": ("Début d’exécution observé dans le journal.", "Execution start observed in the log."),
    "failed": ("Le journal signale un échec. Examiner le jeu dans l’émulateur.", "A failure was logged. Inspect this game in the emulator."),
    "timeout": ("Délai atteint sans preuve de chargement.", "Timed out without evidence of a load."),
    "unknown": ("Fermé sans preuve suffisante.", "Closed without sufficient evidence."),
    "setup": ("Essai indisponible. Vérifier la distribution complète et les droits d’accès.", "Trial unavailable. Check the full distribution and access permissions."),
    "closed": ("Fermeture forcée du processus de test.", "Test process forcibly closed."),
    "crash": ("Sortie anormale du processus. Vérifier le jeu manuellement.", "Abnormal process exit. Check manually."),
}


PROFILE = {
    ("PCSX2", "portable"): ("Choisir une copie PCSX2 de test configurée en mode portable (portable.txt et inis/PCSX2.ini).",
                            "Select a configured portable PCSX2 test copy with portable.txt and inis/PCSX2.ini."),
    ("PCSX2", "setup"): ("Contrôler la configuration et le BIOS dans la copie PCSX2 de test.",
                         "Check setup and BIOS in the PCSX2 test copy."),
    ("RPCS3", "portable"): ("Choisir une copie de test avec le dossier portable à côté de rpcs3.exe.",
                            "Select a test copy with a portable folder beside rpcs3.exe."),
    ("RPCS3", "setup"): ("Vérifier le firmware PS3 et les chemins par défaut du profil RPCS3 de test.",
                         "Check the PS3 firmware and default paths in the RPCS3 test profile."),
}


def note(code, lang, name=""):
    return PROFILE.get((name,code), NOTES[code])[lang == "en"]


def _safe(p):
    return all(not audit.linked(q) for q in (p, *p.parents))


def _binary(tool, work, stop):
    if os.name != "nt":
        return tool
    return _windows_copy(tool, work, stop)


def _windows_copy(tool, work, stop):
    """Stage only runtime files from the explicitly chosen Windows distribution."""
    copied = work / tool.name
    budget = 768 * 1024**2
    plugins = {"platforms", "imageformats", "iconengines", "styles", "tls",
               "networkinformation", "multimedia", "platformthemes", "audio"}
    sources = [tool]
    nested = tool.parent / "plugins"
    if _safe(nested) and nested.is_dir():
        (work / "qt.conf").write_text("[Paths]\nPrefix = .\nPlugins = plugins\n", encoding="ascii")
        for group in plugins | {"generic"}:
            sub = nested / group
            if _safe(sub) and sub.is_dir():
                sources.extend(d for d in sub.iterdir() if d.suffix.lower() == ".dll")
    for item in tool.parent.iterdir():
        if item.suffix.lower() == ".dll":
            sources.append(item)
        elif item.name.lower() in plugins and _safe(item) and item.is_dir():
            sources.extend(d for d in item.iterdir() if d.suffix.lower() == ".dll")
        if len(sources) > 1024:
            raise ValueError("runtime")
    if tool.name.casefold() == "cemu.exe":
        # Cemu ships fonts, translations and default profiles in these folders.
        # Exclude user overrides, updates, accounts, saves and configurations.
        for directory, suffixes in (("resources", {".mo", ".ttf"}), ("gameProfiles/default", {".ini"})):
            top = tool.parent / directory
            if _safe(top) and top.is_dir():
                for parent, dirs, names in os.walk(top, followlinks=False):
                    if stop():
                        raise InterruptedError()
                    dirs[:] = [d for d in dirs if _safe(Path(parent) / d)]
                    sources.extend(Path(parent)/n for n in names if Path(n).suffix.lower() in suffixes)
                    if len(sources) > 2048:
                        raise ValueError("runtime")
    for p in sources:
        if stop():
            raise InterruptedError()
        if not _safe(p) or not p.is_file():
            raise ValueError("runtime")
        budget -= p.stat().st_size
        if budget < 0:
            raise ValueError("runtime")
        dest = work / p.relative_to(tool.parent)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with p.open("rb") as src, dest.open("xb") as dst:
            shutil.copyfileobj(src, dst, 1024**2)
    return copied


def _running(name):
    if os.name != "nt":
        return False
    # Fail closed if Windows cannot tell us whether this application is open.
    cmd = Path(os.environ["SystemRoot"]) / "System32" / "tasklist.exe"
    res = subprocess.run([str(cmd), "/NH", "/FO", "CSV"], capture_output=True,
                         timeout=8, creationflags=subprocess.CREATE_NO_WINDOW)
    return res.returncode != 0 or any(exe.casefold().encode() in res.stdout.lower() for exe in paths.NAMES[name])


def _prepare(name, engine, tool, work, stop):
    env = os.environ.copy()
    cwd = work
    if name in SONY:
        prepared = engine.prepare(tool, work)
        if isinstance(prepared, str):
            return prepared
        cwd, env, log = prepared
    elif name == "Eden":
        # A fresh Eden profile has no user setup. Only use a dedicated portable
        # test copy chosen by its owner. Never copy or manage account material.
        cwd = tool.parent
        user = cwd / "user"
        if not user.is_dir() or not _safe(user):
            return "portable"
        log = user / "log" / "eden_log.txt"
    else:
        tool = _binary(tool, work, stop)
        if os.name != "nt":
            env.update(HOME=str(work), XDG_DATA_HOME=str(work / "data"),
                       XDG_CONFIG_HOME=str(work / "config"), XDG_CACHE_HOME=str(work / "cache"))
        if name == "Azahar":
            user = work / "user"
            (user / "config").mkdir(parents=True)
            (user / "config/qt-config.ini").write_text(engine.PORTABLE_INI, encoding="utf-8")
            log = user / "log/azahar_log.txt"
        else:
            user = work / "portable" if os.name == "nt" else work / "data/Cemu"
            user.mkdir(parents=True)
            (user / "settings.xml").write_text(CEMU_SETTINGS, encoding="utf-8")
            if os.name != "nt":
                (work / "config/Cemu").mkdir(parents=True)
                (work / "config/Cemu/settings.xml").write_text(CEMU_SETTINGS, encoding="utf-8")
            (work / "mlc01").mkdir(exist_ok=True)
            log = user / "log.txt"
    for path in (log, log.parent):
        if os.path.lexists(path) and not _safe(path):
            return "unsafe"
    return tool, cwd, env, log


def _windows(proc, closing=False):
    """Recognize Eden's blocking first-run prompt on this process only."""
    import ctypes
    from ctypes import wintypes as wt
    api = ctypes.WinDLL("user32", use_last_error=True)
    callback = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    api.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
    api.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
    api.IsWindowVisible.argtypes = [wt.HWND]
    api.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    found = False

    @callback
    def visit(hwnd, unused):
        nonlocal found
        owner = wt.DWORD()
        api.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == proc.pid and proc.poll() is None and api.IsWindowVisible(hwnd):
            if closing:
                api.PostMessageW(hwnd, 0x0010, 0, 0)
            else:
                title = ctypes.create_unicode_buffer(256)
                api.GetWindowTextW(hwnd, title, len(title))
                if title.value == "Derivation Components Missing":
                    found = True
        return True
    api.EnumWindows(visit, 0)
    return found


def _close(proc):
    if proc.poll() is not None:
        return False
    if os.name == "nt":
        _windows(proc, closing=True)
    else:
        proc.terminate()
    try:
        proc.wait(timeout=4)
        return False
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)
        return True


def _read(log, old):
    """Ignore old sessions, including an unchanged prefix in a reused file."""
    if not log.is_file() or not _safe(log):
        return ""
    s = log.stat()
    if not stat.S_ISREG(s.st_mode):
        return ""
    offset = 0
    if old and os.path.samestat(s, old):
        if s.st_size <= old.st_size:
            return ""
        offset = old.st_size
    with log.open("rb") as f:
        f.seek(offset)
        return f.read(LOG_CAP).decode("utf-8", "replace")


def _trial(engine, image, work, prepared, stop, timeout):
    tool, cwd, env, log = prepared
    args = engine.command(tool, image, work)
    if stop():
        raise InterruptedError()
    old = log.stat() if log.exists() else None
    outcome = ""
    proc = subprocess.Popen(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.monotonic() + timeout
        first_load = None
        while True:
            if stop():
                raise InterruptedError()
            ended = proc.poll() is not None
            try:
                content = _read(log, old)
            except OSError:
                content = ""
            outcome = engine.evidence(content, image) if content else ""
            if outcome == "setup":
                if tool.name.casefold() in {"eden", "eden.exe", "eden-cli"}:
                    outcome = "missing"
                break
            if os.name == "nt" and tool.name.casefold() == "eden.exe" and not ended and _windows(proc):
                outcome = "missing"
                break
            if ended:
                if proc.returncode and outcome != "failed":
                    outcome = "crash"
                break
            if outcome == "failed":
                break
            now = time.monotonic()
            if outcome in {"loaded", "started"}:
                # The loader runs before graphics setup. Give immediate failures
                # a chance to invalidate the early positive line.
                if first_load is None:
                    first_load = now
                if now - first_load >= 1.5:
                    break
            else:
                first_load = None
            if now >= deadline:
                outcome = "timeout"
                break
            time.sleep(.25)
    finally:
        try:
            forced = _close(proc)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
    if stop():
        raise InterruptedError()
    return outcome or "unknown", forced


def observe(name, engine, tool, image, tmp, stop, *, timeout=WAIT):
    """Return a conservative verdict, without persisting any emulator log."""
    if not tool:
        return "absent", False
    try:
        tool = Path(tool).expanduser().absolute()
        if (not tool.is_file() or not _safe(tool) or
                (os.name == "nt" and paths.MATCH.get(tool.name.casefold()) != name)):
            return "unsafe", False
        if _running(name):
            return "busy", False
        work = tmp / "probe"
        work.mkdir()
        prepared = _prepare(name, engine, tool, work, stop)
        if isinstance(prepared, str):
            return prepared, False
        return _trial(engine, image, work, prepared, stop, timeout)
    except InterruptedError:
        raise
    except (OSError, ValueError, subprocess.SubprocessError):
        return "setup", False
