"""Verify the Windows launcher and export its exact, offline source distribution.

The batch file obtains and verifies the archive before any Python executes.
This module never downloads data, installs dependencies or scans user folders.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import zipfile

import retroid_audit as audit

RUNTIME = "cpython-3.12.16-20261215-x64.tar.gz"
SHA256 = "51ce1061f62891598a63d3adefd55d4e6381ac82f2d2dbc7fe352511789831da"
ROOT = "RP6-Companion/"

# A fixed allowlist prevents including local settings, reports, tools, ROMs,
# or credentials that might happen to be in the project directory.
FILES = (
    "Start_Windows.bat", "README.md", "GUIDE.md", "LISEZ-MOI.md", "WINDOWS.md",
    "CONTRIBUTING.md", "SOURCES.md", "SOURCES-FIRMWARE.md", "SOURCES-LINEAGE.md", "SOURCES-RESTORE.md", "SOURCES-OPTIMIZER.md",
    "SOURCES-AZAHAR.md", "SOURCES-PROFILES.md", "SOURCES-SWITCH-WIIU.md",
                "SOURCES-SETUP.md", "SOURCES-DOLPHIN.md", "SOURCES-PPSSPP.md", "SOURCES-LANCEURS.md", "SOURCES-TITRES.md",
    "SOURCES-USB.md", "tools/UTILITAIRES.txt",
    "atelier.py", "bases.py", "bibliotheque.py", "cli_language.py",
    "collection_rp6.py", "conseils.py", "diagnostic_usb.py", "dolphin_data.py",
    "i18n.py", "identification.py", "interface.py", "lanceurs_usb.py", "nintendo.py",
    "ppsspp_data.py", "rapport.py", "retroid_audit.py", "rp6_check.py", "sony_disc.py", "titres.py",
    "titres_en.py", "translate_advice.py", "translate_conversion.py", "translate_data.py",
    "ui_en.py", "usb_series.py", "verifier_bases.py", "windows_offline.py",
    "windows_portable.py", "gallery.py", "companion_cli.py", "ota_info.py", "device_rp6.py",
    "emu_setup.py", "presets.py", "psp_profile.py", "dolphin_profile.py",
    "os_lab.py", "os_lab_ui.py", "os_trials.py", "os_page.py",
    "azahar_profile.py", "dolphin_titles.py", "switch_wiiu.py", "pocket.py",
    "coach.py", "coach_ui.py", "coach_page.py", "telemetry.py", "firmware.py", "optimizer.py",
    "emulator_paths.py", "local_reference.py", "batch_dialog.py", "pcsx2_check.py", "ppsspp_check.py", "rpcs3_check.py",
    "kiosk_dialog.py", "kiosk_export.py", "KIOSK-WINDOWS.md",
    "nintendo_batch.py", "nintendo_launch.py", "eden_check.py", "azahar_check.py", "cemu_check.py",
    "dolphin_archive.py", "dolphin_batch.py", "dolphin_report.py", "dolphin_verify.py",
    "benchmark_ui.py", "benchmarks.py", "sync_sd.py", "sync_ui.py", "shelf_ui.py",
)


def _digest(stream):
    digest = hashlib.sha256()
    for data in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(data)
    return digest.hexdigest()


def verify_reports(folder: Path) -> None:
    if (folder / "succes.txt").read_text("utf-8") != audit.VERSION:
        raise ValueError("Missing or stale Windows smoke test result")
    for lang in ("fr", "en"):
        files = list((folder / lang).glob("exemple-*.json"))
        if len(files) != 1:
            raise ValueError(f"Expected one fresh demo report ({lang})")
        path = files[0]
        data = json.loads(path.read_text("utf-8"))
        html = path.with_suffix(".html").read_text("utf-8")
        with path.with_suffix(".csv").open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.reader(stream, delimiter=";"))
        if (data.get("version") != audit.VERSION or not data.get("games")
                or f'lang="{lang}"' not in html or 'class="version"' not in html
                or len(rows) < 2 or len(rows) - 1 != sum(
                    len(game["recommendations"]) for game in data["games"])):
            raise ValueError(f"Failed to verify HTML, CSV and JSON reports ({lang})")


def export(base: Path, archive: Path) -> Path:
    """Create one validated ZIP in base. Never replace an existing ZIP."""
    if not re.fullmatch(r"[a-zA-Z0-9._-]{1,48}", audit.VERSION):
        raise ValueError("Invalid version string")
    if archive.name != RUNTIME or audit.linked(archive) or not archive.is_file():
        raise ValueError("Expected the pinned CPython archive")
    with archive.open("rb") as stream:
        if _digest(stream) != SHA256:
            raise ValueError("CPython archive failed SHA-256 verification")
    dest = base / f"RP6-Companion-{audit.VERSION}-Offline-Windows-x64.zip"
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    runtime = ROOT + "runtime/" + RUNTIME
    with tempfile.TemporaryDirectory(prefix=".rp6-", dir=base) as tmp:
        work = Path(tmp) / "bundle.zip"
        with zipfile.ZipFile(work, "x", compression=zipfile.ZIP_DEFLATED) as bundle:
            for name in FILES:
                src = base / name
                audit.safe_output(base, src)
                if not src.is_file() or audit.linked(src):
                    raise ValueError(f"Missing or linked project file: {name}")
                if name == "Start_Windows.bat":
                    # The exported launcher stays offline even if someone
                    # extracts only part of the ZIP, or deletes the runtime.
                    launcher = src.read_text("ascii")
                    setting = 'set "RP6_OFFLINE=1"'
                    launcher = launcher.replace('set "RP6_OFFLINE=0"', setting)
                    if launcher.count(setting) != 1:
                        raise ValueError("Unexpected Windows launcher")
                    bundle.writestr(ROOT + name, launcher.replace("\n", "\r\n"))
                else:
                    bundle.write(src, ROOT + name)
            bundle.writestr(ROOT + "OFFLINE.txt",
                            "Run Start_Windows.bat from this extracted folder. See WINDOWS.md.\r\n"
                            "Lancez Start_Windows.bat dans ce dossier extrait. Voir WINDOWS.md.\r\n"
                            f"SHA-256  {SHA256}  runtime/{RUNTIME}\r\n")
            # Preserve the original tarball, including upstream license notices.
            bundle.write(archive, runtime, compress_type=zipfile.ZIP_STORED)
        with zipfile.ZipFile(work) as bundle:
            if bundle.testzip() is not None:
                raise ValueError("Failed ZIP integrity check")
            with bundle.open(runtime) as saved:
                if _digest(saved) != SHA256:
                    raise ValueError("Embedded Python archive changed during export")
        # Windows rename fails if dest exists. A POSIX link has the same
        # no-replace semantics and lets us run the packaging tests off Windows.
        if os.name == "nt":
            work.rename(dest)
        else:
            os.link(work, dest)
    return dest


def main() -> None:
    import windows_portable
    _, app, archive, stage, mode = sys.argv
    if mode not in {"test", "export"} or Path(app).resolve() != audit.BASE:
        raise ValueError("Run Start_Windows.bat --self-test or --portable")
    out = Path(stage) / "smoke"
    out.mkdir()
    windows_portable.smoke(out)
    verify_reports(out)
    print(f"RP6 Companion {audit.VERSION} - OK (Tk, English and French HTML, CSV, JSON)")
    if mode == "export":
        dest = export(audit.BASE, Path(archive))
        with dest.open("rb") as stream:
            print("SHA-256", _digest(stream), dest.name)
