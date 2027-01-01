"""One graphics trial per supported export, always on a new private copy."""
from pathlib import Path
from tempfile import TemporaryDirectory

import re
import azahar_profile
import switch_wiiu
import dolphin_profile
import emu_setup
import firmware
import psp_profile

class _GamePSP:
    preview = staticmethod(psp_profile.preview_game)
    export = staticmethod(psp_profile.export_game)


class _GameCemu:
    @staticmethod
    def preview(path,goal,lang):
        return switch_wiiu.preview(path,Path(path).stem,goal,lang)

    @staticmethod
    def export(path,folder,goal,lang,*,expected_preview):
        return switch_wiiu.export(path,folder,Path(path).stem,goal,lang,expected_preview=expected_preview)


PROFILES = {"config.ini": azahar_profile, "ppsspp.ini": psp_profile, "gfx.ini": dolphin_profile}
SAMPLES = {"config.ini": b"[Renderer]\ngraphics_api = 2\nresolution_factor = 1\n",
           "00050000101c9400.ini": b"[Graphics]\naccurateShaderMul = false\n",
           "ULUS01234_ppsspp.ini": (b"[General]\nEnableCheats = False\n[CPU]\nCPUCore = 1\n"
                     b"[Graphics]\nSoftwareRenderer = False\nFrameSkip = 0\nInternalResolution = 1\n"
                     b"[Sound]\nEnable = True\n[SystemParam]\nPSPModel = 1\n"
                     b"[ControlMapping]\nCross = 1-96\nCircle = 1-97\nStart = 1-108\nSelect = 1-109\n"),
           "ppsspp.ini": b"[Graphics]\nInternalResolution = 1\n",
           "GFX.ini": b"[Settings]\nInternalResolution = 4\nMSAA = 4\nSSAA = True\n"}


def select(path, lang):
    name = Path(path).name
    if re.fullmatch(r"[A-Z]{4}[0-9]{5}_ppsspp[.]ini",name):
        return _GamePSP
    if re.fullmatch(r"00050000[0-9a-f]{8}[.]ini",name):
        return _GameCemu
    module = PROFILES.get(name.casefold())
    if not module:
        raise ValueError(("Profil non reconnu. Fichiers acceptés" if lang=="fr" else "Unknown profile. Supported files")
                         +" · ppsspp.ini, ID_ppsspp.ini, GFX.ini, config.ini, 00050000xxxxxxxx.ini")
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
