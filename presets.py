"""One global graphics trial per supported export, always on a new private copy."""
from pathlib import Path
from tempfile import TemporaryDirectory

import dolphin_profile
import emu_setup
import firmware
import psp_profile

PROFILES = {"ppsspp.ini": psp_profile, "gfx.ini": dolphin_profile}
SAMPLES = {"ppsspp.ini": b"[Graphics]\nInternalResolution = 1\n",
           "GFX.ini": b"[Settings]\nInternalResolution = 4\nMSAA = 4\nSSAA = True\n"}


def select(path, lang):
    module = PROFILES.get(Path(path).name.casefold())
    if not module:
        raise ValueError("Choisir ppsspp.ini ou GFX.ini." if lang=="fr" else "Select ppsspp.ini or GFX.ini.")
    return module


def overview(path=None, goal="balanced", lang="en"):
    snapshot = firmware.load_snapshot(path,lang) if path else None
    return emu_setup.overview(snapshot,goal,lang)


def demo(goal="balanced", lang="en", *, verify=False):
    sections = ["SIMULATION · Fichiers fictifs" if lang=="fr" else "SIMULATION · Fictional settings"]
    with TemporaryDirectory() as folder:
        root = Path(folder).resolve()
        for name,data in SAMPLES.items():
            src = root/name
            src.write_bytes(data)
            module = select(src,lang)
            text = module.preview(src,goal,lang)
            sections.append(text)
            if verify:
                result = module.export(src,root/"out",goal,lang,expected_preview=text)
                if (src.read_bytes()!=data or next((result/"original").rglob(name)).read_bytes()!=data
                        or not next((result/"proposed").rglob(name)).read_bytes()
                        or not (result/"README.txt").is_file()):
                    raise RuntimeError("Preset roundtrip failed")
    return "\n\n".join(sections)
