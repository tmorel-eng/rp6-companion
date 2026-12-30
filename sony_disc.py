"""Lecture seule et bornée de métadonnées publiques de jeux Sony.

identify(Path(...)) renvoie (système, identifiant, titre) ou trois chaînes
vides. Pour un CUE fournir la première piste de données. ISO 9660 en secteurs
de 2048, 2352 (Mode 1 / Mode 2 Form 1), CSO v1 DEFLATE, PBP et PARAM.SFO.
read_sfo(data) renvoie seulement l'identifiant et le titre. Pas d'exécution,
d'écriture, de déchiffrement ou de décompression complète du jeu. L'identité
déclarée ne constitue pas un contrôle d'intégrité ou de compatibilité.

Formats de référence
https://github.com/hrydgard/ppsspp/blob/v2.0.2/Core/FileSystems/BlockDevices.cpp
https://github.com/hrydgard/ppsspp/blob/v2.0.2/Core/FileSystems/ISOFileSystem.cpp
https://github.com/hrydgard/ppsspp/blob/v2.0.2/Core/ELF/ParamSFO.cpp
https://github.com/hrydgard/ppsspp/blob/v2.0.2/Core/ELF/PBPReader.cpp
https://github.com/PCSX2/pcsx2/blob/master/pcsx2/CDVD/CDVD.cpp
https://github.com/stenzek/duckstation/blob/master/src/core/system.cpp
https://github.com/RPCS3/rpcs3/blob/master/rpcs3/Emu/System.cpp
"""
from __future__ import annotations

import os
from pathlib import Path
import re
import stat
import struct
import unicodedata
import zlib

_EMPTY = ("", "", "")
_SECTOR = 2048
_MAX_SFO = 1024 * 1024
_MAX_DIR = 2 * 1024 * 1024
_MAX_BOOT = 64 * 1024
_MAX_CSO = 4 * 1024**3
_ID = re.compile(r"([A-Z]{4})[-_ ]?([0-9]{5})", re.ASCII)


def _require(test):
    if not test:
        raise ValueError("Format non pris en charge ou métadonnées incomplètes")


def _title(raw):
    try:
        title = raw.decode("utf8")
    except UnicodeError:
        return ""
    # Pas de caractères de contrôle ou de séquences directionnelles dans le rapport.
    title = "".join(" " if unicodedata.category(c).startswith("C") else c for c in title)
    return " ".join(title.split())[:180]


def _sfo(data):
    _require(20 <= len(data) <= _MAX_SFO)
    data = bytes(data)
    magic, _version, keys, values, n = struct.unpack_from("<4sIIII", data)
    _require(magic == b"\0PSF" and 1 <= n <= 2048 and 20 + 16 * n <= keys < values <= len(data))
    fields = {}
    for i in range(n):
        pos, kind, size, capacity, offset = struct.unpack_from("<HHIII", data, 20 + 16*i)
        key_pos = keys + pos
        end = data.find(b"\0", key_pos, min(values, key_pos + 128))
        _require(key_pos < end and size <= capacity and values + offset + size <= len(data))
        key = data[key_pos:end]
        if key not in (b"TITLE_ID", b"DISC_ID", b"TITLE", b"CATEGORY", b"TITLE_02", b"TITLE_01"):
            continue
        _require(key not in fields and kind == 0x0204 and size <= 4096)
        start = values + offset
        text = data[start:start+size]
        fields[key] = text.split(b"\0", 1)[0].strip()
    codes = set()
    for key in (b"TITLE_ID", b"DISC_ID"):
        if fields.get(key):
            match = _ID.fullmatch(fields[key].decode("ascii").upper())
            _require(match)
            codes.add("".join(match.groups()))
    _require(len(codes) == 1)
    system = "ps3" if fields.get(b"TITLE_ID") else "psp"
    # Écarte les versions PlayStation empaquetées pour la PSP.
    _require(system != "psp" or fields.get(b"CATEGORY") != b"ME")
    title = fields.get(b"TITLE_02") or fields.get(b"TITLE") or fields.get(b"TITLE_01", b"")
    return system, codes.pop(), _title(title)


def read_sfo(data: bytes) -> tuple[str, str]:
    """Lire les octets de PARAM.SFO hors image. Retour vide si ID ambigu ou non standard."""
    if not isinstance(data, (bytes, bytearray)):
        return "", ""
    try:
        _, code, title = _sfo(data)
        return code, title
    except (ValueError, struct.error):
        return "", ""


def _boot(data):
    # BOOT sur PS1 et BOOT2 sur PS2. Aucun lien du fichier n'est suivi.
    targets = set()
    for line in data.split(b"\0", 1)[0].splitlines():
        key, sep, body = line.partition(b"=")
        key = key.strip().upper()
        if not sep or key not in (b"BOOT", b"BOOT2"):
            continue
        location = body.strip().strip(b'"').split(b";", 1)[0].strip().upper()
        _require(re.match(rb"^CDROM[0-9]?:", location))
        exe = location.split(b":", 1)[1].replace(b"/", b"\\").rsplit(b"\\", 1)[-1]
        m = re.fullmatch(rb"([A-Z]{4})[_-]?([0-9]{3})\.?([0-9]{2})", exe)
        _require(m)
        serial = (m[1]+b"-"+m[2]+m[3]).decode("ascii")
        targets.add(("ps2" if key == b"BOOT2" else "ps1", serial, ""))
    _require(len(targets) == 1)
    return targets.pop()


class _Reader:
    def __init__(self, stream):
        self.stream = stream
        self.size = os.fstat(stream.fileno()).st_size

    def raw(self, offset, length):
        _require(0 <= offset and 0 < length <= _MAX_DIR and offset + length <= self.size)
        self.stream.seek(offset)
        b = self.stream.read(length)
        _require(len(b) == length)
        return b

    def pbp(self):
        # PARAM.SFO occupe l'espace entre les deux premiers décalages du PBP.
        start, end = struct.unpack("<II", self.raw(8, 8))
        _require(40 <= start < end <= self.size and end - start <= _MAX_SFO)
        result = _sfo(self.raw(start, end-start))
        _require(result[0] == "psp")
        return result

    def cso_reader(self):
        magic, _header, length, block, version, shift = struct.unpack("<4sIQIBB2x", self.raw(0, 24))
        _require(magic == b"CISO" and version == 1 and shift <= 16)
        _require(_SECTOR <= block <= 65536 and not (block & (block-1)))
        _require(17 * _SECTOR <= length <= _MAX_CSO and length % _SECTOR == 0)
        count = (length + block-1) // block
        table_end = 24 + 4*(count+1)
        _require(table_end <= self.size)
        last = struct.unpack("<I", self.raw(table_end-4, 4))[0]
        _require(table_end < ((last & 0x7fffffff) << shift) <= self.size)
        # PPSSPP lit un en-tête de 24 octets en v1 même si header_size vaut 0.
        previous, frame = None, b""

        def sector(n):
            nonlocal previous, frame
            index, within = divmod(n * _SECTOR, block)
            _require(0 <= n * _SECTOR < length)
            if previous != index:
                first, after = struct.unpack("<II", self.raw(24 + index * 4, 8))
                start = (first & 0x7fffffff) << shift
                stop = (after & 0x7fffffff) << shift
                _require(table_end <= start < stop <= self.size and stop-start <= block+(1 << shift))
                data = self.raw(start, stop-start)
                if first & 0x80000000:
                    _require(len(data) >= block)
                    frame = data[:block]
                else:
                    inflater = zlib.decompressobj(-15)
                    frame = inflater.decompress(data, block+1)
                    _require(inflater.eof and len(frame) == block)
                previous = index
            return frame[within:within+_SECTOR]
        return sector

    def sector_reader(self, stride, offset, skip):
        def sector(n):
            start = (n + skip) * stride
            if stride == _SECTOR:
                return self.raw(start, _SECTOR)
            raw = self.raw(start, stride)
            _require(raw[15] == (1 if offset == 16 else 2))
            if offset == 24:
                _require(not (raw[18] & 0x20))  # Mode 2 Form 2 ne porte pas ces métadonnées.
            return raw[offset:offset+_SECTOR]
        return sector


def _extent(record):
    _require(len(record) >= 34 and record[0] == len(record))
    _require(not record[25] & 0x80 and not record[26] and not record[27])  # Simple et non entrelacé.
    start, size = struct.unpack_from("<I4xI", record, 2)
    _require(start > 0 and size > 0)
    return start + record[1], size


def _read(sector, extent, limit):
    block, size = extent
    _require(0 < size <= limit)
    return b"".join(sector(block+i) for i in range((size+_SECTOR-1)//_SECTOR))[:size]


def _directory(sector, extent, wanted):
    data = _read(sector, extent, _MAX_DIR)
    pos, found = 0, {}
    while pos < len(data):
        size = data[pos]
        if not size:
            pos = (pos//_SECTOR + 1) * _SECTOR
            continue
        _require(34 <= size <= len(data)-pos and pos % _SECTOR + size <= _SECTOR)
        entry = data[pos:pos+size]
        pos += size
        _require(0 < entry[32] <= size-33)
        name = entry[33:33+entry[32]].upper().split(b";", 1)[0]
        if name in wanted:
            _require(name not in found and bool(entry[25]&2) == wanted[name])
            found[name] = _extent(entry)
    return found


def _iso(sector):
    for block in range(16, 32):
        pvd = sector(block)
        _require(pvd[1:6] == b"CD001" and pvd[6] == 1 and pvd[0] != 255)
        if pvd[0] == 1:
            break
    else:
        raise ValueError("Descripteur principal ISO absent")
    _require(int.from_bytes(pvd[128:130], "little") in (0, _SECTOR))
    root = _extent(pvd[156:156+pvd[156]])
    candidates = _directory(sector, root, {b"SYSTEM.CNF": False, b"PSP_GAME": True, b"PS3_GAME": True})
    _require(len(candidates) == 1)
    name, extent = candidates.popitem()
    if name == b"SYSTEM.CNF":
        return _boot(_read(sector, extent, _MAX_BOOT))
    files = _directory(sector, extent, {b"PARAM.SFO": False})
    _require(b"PARAM.SFO" in files)
    result = _sfo(_read(sector, files[b"PARAM.SFO"], _MAX_SFO))
    _require(result[0] == ("psp" if name == b"PSP_GAME" else "ps3"))
    return result


def identify(path: Path) -> tuple[str, str, str]:
    """Exemples de séries retournées : SLUS-12345, UCES00842 ou NPEB02461."""
    try:
        path = Path(path)
        if not stat.S_ISREG(path.lstat().st_mode):
            return _EMPTY
        with path.open("rb") as stream:
            reader = _Reader(stream)
            magic = reader.raw(0, 4)
            if magic == b"\0PBP":
                return reader.pbp()
            if magic == b"\0PSF" and path.name.lower() == "param.sfo":
                _require(reader.size <= _MAX_SFO)
                return _sfo(reader.raw(0, reader.size))
            if magic == b"CISO":
                result = _iso(reader.cso_reader())
                return result if result[0] == "psp" else _EMPTY
            for stride, offset, skip in ((_SECTOR, 0, 0), (2352, 16, 0), (2352, 24, 0),
                                         (2352, 16, 150), (2352, 24, 150)):
                try:
                    return _iso(reader.sector_reader(stride, offset, skip))
                except (ValueError, struct.error):
                    continue
    except (OSError, ValueError, TypeError, struct.error, zlib.error, OverflowError):
        pass
    return _EMPTY
