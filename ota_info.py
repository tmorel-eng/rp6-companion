"""Offline inspection of AOSP OTA *metadata* only. No payload unpacking or device writes."""
from __future__ import annotations

from pathlib import Path
import struct
import zipfile
import zlib

METADATA = "META-INF/com/android/metadata"
LIMIT = 65536
LABELS = {
    "pre-device": ("Declared devices", "Appareils déclarés"),
    "pre-build-incremental": ("Required revision", "Révision requise"),
    "pre-build": ("Required build", "Version requise"),
    "post-build-incremental": ("Target revision", "Révision cible"),
    "post-build": ("Target build", "Version cible"),
    "post-security-patch-level": ("Target security patch", "Correctif de sécurité cible"),
    "post-sdk-level": ("Target API", "API cible"),
    "ota-type": ("Update type", "Type de mise à jour"),
}


def _bounded_zip(f):
    # Reject huge central directories before constructing ZipInfo objects. Android
    # updates can use ZIP64 even though the text metadata is tiny.
    f.seek(0, 2)
    end = f.tell()
    f.seek(max(0, end - 65557))
    tail = f.read()
    pos = tail.rfind(b"PK\x05\x06")
    if pos < 0 or len(tail) < pos + 22:
        raise ValueError
    _, disk, start, _, count, size, _, comment = struct.unpack_from("<4s4H2LH", tail, pos)
    if disk or start or pos + 22 + comment != len(tail):
        raise ValueError
    if pos >= 20 and tail[pos-20:pos-16] == b"PK\x06\x07":
        if pos < 76 or tail[pos-76:pos-72] != b"PK\x06\x06":
            raise ValueError
        count, size = struct.unpack_from("<QQ", tail, pos - 44)
    if count > 8192 or size > 2 * 1024**2:
        raise ValueError
    f.seek(0)
    with zipfile.ZipFile(f) as z:
        info, = (i for i in z.infolist() if i.filename == METADATA)
        if (info.file_size > LIMIT or info.compress_size > 2 * LIMIT or info.flag_bits & 1
                or info.compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}):
            raise ValueError
        with z.open(info) as meta:
            return meta.read(LIMIT+1)


def inspect(path, lang="en"):
    path = Path(path)
    try:
        if not path.is_file() or path.is_symlink():
            raise ValueError
        with path.open("rb") as f:
            raw = _bounded_zip(f) if path.suffix.casefold() == ".zip" else f.read(LIMIT+1)
        if len(raw) > LIMIT:
            raise ValueError
        fields = {}
        for line in raw.decode("utf-8-sig").splitlines():
            k, _, v = line.partition("=")
            if k not in LABELS:
                continue
            if k in fields or not v.isprintable() or not 1 <= len(v) <= 1024:
                raise ValueError
            fields[k] = v
        if not fields.get("pre-device") or not (fields.get("post-build") or fields.get("post-build-incremental")):
            raise ValueError
        return fields
    except (OSError, EOFError, ValueError, RuntimeError, zipfile.BadZipFile, zlib.error, struct.error) as exc:
        raise ValueError("Métadonnées OTA Android absentes ou format non pris en charge." if lang=="fr" else
                         "No readable Android OTA metadata or unsupported format.") from exc


def describe(fields, lang="en"):
    fr = lang == "fr"
    lines = ["OTA Android · Lecture seule" if fr else "Android OTA · Read only"]
    lines.extend(labels[int(fr)] + "  ·  " + fields[k] for k, labels in LABELS.items() if k in fields)
    if "pre-build" in fields or "pre-build-incremental" in fields:
        lines.append("Une version de départ est imposée." if fr else "A specific starting build is required.")
    lines.append("Métadonnées déclaratives. Authenticité, variante mémoire et compatibilité non vérifiées. "
                 "Aucun contenu installé. Refaire les essais après une mise à jour officielle." if fr else
                 "Declared metadata only. Authenticity, memory variant and compatibility are unverified. "
                 "Nothing installed. Repeat tests after an official update.")
    return "\n".join(lines)
