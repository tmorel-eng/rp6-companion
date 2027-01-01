"""Local executable suggestions. Nothing found here is executed by discovery."""
from __future__ import annotations

from collections import deque
import json
import os
from pathlib import Path
import tempfile

import retroid_audit as audit

# Additional names are aliases from distributions, not fuzzy matches.
NAMES = {
    "7-Zip": ("7z.exe", "7zz.exe", "7za.exe"),
    "Dolphin": ("DolphinTool.exe",),
    "Azahar": ("azahar.exe",),
    "Cemu": ("Cemu.exe",),
    "Eden": ("eden.exe",),
    "PCSX2": ("pcsx2-qt.exe",),
    "PPSSPP": ("PPSSPPWindows64.exe", "PPSSPPWindows.exe", "PPSSPPWindowsARM64.exe"),
    "RPCS3": ("rpcs3.exe",),
}
ALIASES = {"7-Zip": {"7zfm.exe", "7zg.exe"}, "Dolphin": {"dolphin.exe"}}
MATCH = {filename.lower(): key for key, names in NAMES.items() for filename in names}
FOLDERS = ("emulators", "emulateurs", "émulateurs", "emulation", "émulation", "tools",
           "programs", "programmes", "7-zip", "7zip", "dolphin", "azahar", "cemu",
           "eden", "pcsx2", "ppsspp", "rpcs3")
LIMIT = 65536


def config_path():
    root = os.getenv("LOCALAPPDATA") if os.name == "nt" else os.getenv("XDG_CONFIG_HOME")
    base = Path(root) if root and Path(root).is_absolute() else Path.home()/".config"
    return base/"RP6-Companion"/"emulators.json"


def safe(path):
    return not any(os.path.lexists(p) and audit.linked(p) for p in (path, *path.parents))


def normalize(key, raw):
    text = str(raw).strip().strip('"')
    if not text:
        return ""
    try:
        p = Path(text).expanduser()
    except (RuntimeError, ValueError):
        return text  # Incomplete ~user prefix while typing. Reject on validation.
    if p.name.casefold() in ALIASES.get(key, ()):
        p = p.with_name(NAMES[key][0])
    return str(p)


def valid(key, path, *, windows=None):
    if not path or key not in NAMES:
        return False
    if windows is None:
        windows = os.name == "nt"
    p = Path(path)
    try:
        # Stored paths must be local and absolute. Never interpret a command line.
        return (p.is_absolute() and ".." not in p.parts
                and not str(p).startswith(("//", "\\\\"))
                and (not windows or MATCH.get(p.name.casefold()) == key)
                and p.is_file() and safe(p))
    except (OSError, ValueError):
        return False


def load(file=None):
    file = file or config_path()
    try:
        if not safe(file) or not file.is_file():
            return {}
        with file.open("rb") as stream:
            raw = stream.read(LIMIT+1)
        if len(raw) > LIMIT:
            return {}
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict) or data.get("schema") != 1 or not isinstance(data.get("paths"), dict):
            return {}
        return {key: value for key, value in data["paths"].items() if key in NAMES and
                isinstance(value, str) and (value == "" or valid(key, value))}
    except (OSError, ValueError, RecursionError):
        return {}


def save(paths, file=None):
    """Atomic replace within the user's private settings folder. Empty paths opt out."""
    file = file or config_path()
    selected = {k: normalize(k, v) for k, v in paths.items() if k in NAMES}
    if any(v and not valid(k, v) for k, v in selected.items()):
        raise ValueError("Invalid executable path")
    data = json.dumps({"schema":1, "paths":selected}, ensure_ascii=False, indent=2).encode()
    if not safe(file) or len(data) > LIMIT:
        raise ValueError("Unsafe settings path or oversized settings")
    file.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    fd, path = tempfile.mkstemp(prefix=".rp6-", dir=file.parent)
    try:
        with os.fdopen(fd,"wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(path,file)
    finally:
        Path(path).unlink(missing_ok=True)


def _windows_known():
    """Only registered App Paths and current user's local known folders."""
    if os.name != "nt":
        return
    import winreg
    with_names = [*MATCH, "dolphin.exe", "7zfm.exe"]
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for name in with_names:
            try:
                key = r"Software\Microsoft\Windows\CurrentVersion\App Paths" + "\\" + name
                with winreg.OpenKey(hive, key) as handle:
                    val = winreg.QueryValueEx(handle, "")[0]
                yield Path(os.path.expandvars(val.strip('"'))).parent
            except (OSError, AttributeError, ValueError):
                continue
    for name in ("Desktop", "{374DE290-123F-4565-9164-39C4925E467B}"):
        try:
            key = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
                val = winreg.QueryValueEx(handle, name)[0]
            yield Path(os.path.expandvars(val))
        except (OSError, AttributeError, ValueError):
            continue


def roots(source=None):
    home = Path.home()
    yield from _windows_known()
    for var in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        if os.getenv(var):
            yield Path(os.environ[var])
    for name in ("Downloads", "Desktop", "Emulators", "Emulateurs", "Émulateurs"):
        yield home/name
    for p in (audit.BASE, audit.BASE/"tools", audit.BASE.parent):
        yield p
    if os.name == "nt":
        for drive in {"C:/", "D:/", Path(source).anchor if source else ""}:
            if drive and not drive.startswith("\\\\"):
                for name in ("Emulateurs", "Émulateurs", "Emulators", "Emulation"):
                    yield Path(drive)/name
    for raw in os.environ.get("PATH","").split(os.pathsep):
        p = Path(raw.strip('"'))
        if p.is_absolute() and (p.name.casefold().startswith(FOLDERS) or p.name.lower()=="bin"):
            yield p


def discover(locations=None, *, source=None):
    """Bounded scan of known locations and matching app folders only.

    Ambiguous installations require a manual choice. Do not recurse into game,
    cache or download trees looking for executables.
    """
    starts = locations if locations is not None else roots(source)
    pending = deque((Path(p),0) for p in starts)
    seen, hits = set(), {k: {} for k in NAMES}
    budget = 12000
    while pending and len(seen) < 160 and budget > 0:
        folder, depth = pending.popleft()
        if (not folder.is_absolute() or folder in seen or ".." in folder.parts
                or str(folder).startswith(("//", "\\\\")) or folder == folder.parent):
            continue
        seen.add(folder)
        try:
            if not safe(folder) or not folder.is_dir():
                continue
            with os.scandir(folder) as listing:
                for i, item in enumerate(listing):
                    if i >= 1800 or budget <= 0:
                        break
                    budget -= 1
                    name = item.name.casefold()
                    key = MATCH.get(name)
                    if key and item.is_file(follow_symlinks=False) and valid(key, item.path, windows=True):
                        rank = tuple(x.lower() for x in NAMES[key]).index(name)
                        found = hits[key]
                        if folder not in found or rank < found[folder][0]:
                            found[folder] = (rank,item.path)
                    elif (depth < 3 and name.startswith(FOLDERS) and
                          item.is_dir(follow_symlinks=False) and not audit.linked(Path(item.path))):
                        pending.append((Path(item.path),depth+1))
        except (OSError, ValueError):
            continue
    return {key: next(iter(choices.values()))[1] for key, choices in hits.items() if len(choices)==1}
