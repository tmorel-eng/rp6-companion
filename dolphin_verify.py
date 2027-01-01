"""Offline DolphinTool reports. A clear result never certifies gameplay or a good dump."""
from __future__ import annotations

import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import time

from retroid_audit import is_nkit, nkit_name

# DolphinTool 2612 exits successfully even when it reports high-severity issues.
# An unknown report layout must not silently pass. Do not select --algorithm,
# which asks Dolphin to exit after computing a digest and omits the diagnosis.
_CLEAR = re.compile(
    r"CRC32: [0-9a-fA-F]{8}\nMD5(?: not computed|: [0-9a-fA-F]{32})\n"
    r"SHA1: [0-9a-fA-F]{40}\nProblems Found: No"
)
_LIMIT = 65536


def _result(status, detail, **values):
    return {"status": status, "detail": detail[:1500], "sha1": "", "crc32": "",
            "severity": "", "nkit": False, **values}


def _parse(code, data, nkit=False):
    report = data.decode("utf-8", "replace").replace("\r\n", "\n").strip()
    nkit = nkit or "nkit" in report.casefold()
    if code != 0:
        return _result("error", f"DolphinTool exit {code}. {report}", nkit=nkit)
    levels = re.findall(r"^Severity: (\w+)$", report, re.M)
    severity = next((s for s in ("High", "Medium", "Low") if s in levels), "")
    if severity == "High":
        status = "error"
    elif _CLEAR.fullmatch(report) and not nkit:
        status = "ok"
    else:
        status = "review"

    def digest(label, length):
        matches = re.findall(rf"^{label}: ([a-fA-F0-9]{{{length}}})$", report, re.M)
        return matches[0].lower() if len(matches) == 1 else ""

    return _result(status, report or "DolphinTool returned no report.",
                   nkit=nkit, severity=severity, sha1=digest("SHA1", 40), crc32=digest("CRC32", 8))


def _run(args, work, stop, timeout, nkit):
    # Isolate the temporary Dolphin profile and platform-specific data.
    env = dict(os.environ, LC_ALL="C", LANG="C", HOME=work,
               XDG_CONFIG_HOME=work, XDG_DATA_HOME=work, XDG_CACHE_HOME=work)
    child = subprocess.Popen(args, cwd=work, env=env, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    captured = bytearray()

    def read_output():
        # A buffered read stops at EOF or the limit, including on Windows.
        with child.stdout as pipe:
            try:
                captured.extend(pipe.read(_LIMIT + 1))
            except OSError:
                pass  # An incomplete read never qualifies as a clean report.

    reader = threading.Thread(target=read_output, daemon=True)
    deadline = time.monotonic() + timeout
    reader.start()
    try:
        while True:
            if stop():
                raise InterruptedError("DolphinTool cancelled.")
            if len(captured) > _LIMIT:
                return _result("review", "DolphinTool report exceeds 64 KiB.", nkit=nkit)
            if child.poll() is not None and not reader.is_alive():
                return _parse(child.returncode, bytes(captured), nkit)
            left = deadline - time.monotonic()
            if left <= 0:
                return _result("review", f"DolphinTool timeout ({timeout:g} s).", nkit=nkit)
            if child.returncode is not None:
                reader.join(min(left, 0.1))
            else:
                try:
                    child.wait(timeout=min(left, 0.1))
                except subprocess.TimeoutExpired:
                    pass
    finally:
        if child.poll() is None:
            child.kill()
        child.wait(timeout=5)
        reader.join(timeout=1)


def verify(tool: Path, path: Path, stop=lambda: False, timeout=900):
    """Check a local disc image using a trusted executable selected by the user.

    sha1 / crc32 describe the logical disc read by Dolphin. They are never
    evidence that a container is unchanged or that a transfer is authorized.
    """
    if stop():
        raise InterruptedError("DolphinTool cancelled.")
    if not 0 < timeout < float("inf"):
        raise ValueError("Invalid DolphinTool timeout.")
    path, tool = Path(path), Path(tool)
    nkit = nkit_name(path)
    try:
        if not tool.is_file() or (os.name == "nt" and tool.resolve().suffix.lower() != ".exe"):
            return _result("error", "DolphinTool executable not found.", nkit=nkit)
        if path.is_symlink() or not path.is_file() or not path.stat().st_size:
            return _result("error", "Expected a non-empty local disc image.", nkit=nkit)
        path = path.resolve(strict=True)
        before = path.stat()
        nkit = is_nkit(path)
        with tempfile.TemporaryDirectory(prefix="rp6-dolphin-") as work:
            args = [str(tool.resolve(strict=True)), "verify", "-i", str(path),
                    "-u", str(Path(work) / "User")]
            result = _run(args, work, stop, timeout, nkit)
        after = path.stat()
        if (not os.path.samestat(before, after) or before.st_size != after.st_size
                or before.st_mtime_ns != after.st_mtime_ns):
            return _result("review", "Image changed during verification.", nkit=result["nkit"])
        return result
    except InterruptedError:
        raise
    except (OSError, subprocess.SubprocessError) as exc:
        return _result("error", f"DolphinTool unavailable. {exc}", nkit=nkit)
