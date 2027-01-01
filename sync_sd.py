"""One-way, verified sync to a mounted card. Use with exclusive access to both trees."""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import unicodedata
import uuid


class SyncError(ValueError):
    def __init__(self, en, fr, path):
        super().__init__(f"{en} — {path}")
        self.fr = f"{fr} — {path}"


def error_text(exc, lang):
    if isinstance(exc, InterruptedError):
        return "Arrêt demandé." if lang == "fr" else "Stopped by request."
    return exc.fr if lang == "fr" and isinstance(exc, SyncError) else str(exc)


@dataclass(frozen=True)
class File:
    size: int
    sha256: str


@dataclass(frozen=True)
class Item:
    relative: Path
    source: File
    original: File | None
    action: str


@dataclass(frozen=True)
class Space:
    folder: Path
    needed: int
    free: int = field(compare=False)


@dataclass(frozen=True)
class Plan:
    source: Path
    card: Path
    backup: Path | None
    replace: bool
    volumes: tuple
    files: tuple[Item, ...]
    space: tuple[Space, ...]
    check_format: tuple[Path, ...]

    @property
    def ready(self):
        return (all(s.free >= s.needed for s in self.space)
                and any(f.action in ("copy", "replace") for f in self.files))


def _cancel(stop):
    if stop():
        raise InterruptedError()


def _changed(path):
    raise SyncError("File or folder changed. Preview again",
                    "Fichier ou dossier modifié. Relancer la simulation", path)


def _unsafe(path):
    raise SyncError("Unsafe path, link, name collision or unexpected file type",
                    "Chemin à risque, lien, conflit de noms ou type inattendu", path)


def _stat(path, directory):
    info = path.lstat()
    if (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or not (stat.S_ISDIR if directory else stat.S_ISREG)(info.st_mode)):
        _unsafe(path)
    return info


def _identity(path):
    for folder in reversed(path.parents):
        _stat(folder, True)
    info = _stat(path, True)
    return info.st_dev, info.st_ino


def _root(value):
    if not os.fspath(value).strip():
        raise SyncError("Choose an existing folder", "Choisir un dossier existant", value)
    path = Path(value).expanduser()
    if ".." in path.parts or (os.name == "nt" and path.drive.startswith("\\\\")):
        _unsafe(path)
    path = path.absolute()
    _identity(path)  # Reject links before resolving Windows short-name aliases.
    return path.resolve(strict=True)


def _key(name):
    return unicodedata.normalize("NFC", name).casefold()


def _check_name(name):
    # Also enforce portable card names when planning on a case-sensitive host.
    if (name.endswith((" ", ".")) or any(ord(c) < 32 or c in '<>:"/\\|?*' for c in name)
            or name.partition(".")[0].rstrip().upper() in _RESERVED):
        _unsafe(name)


_RESERVED = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"} | {
    prefix + suffix for prefix in ("COM", "LPT") for suffix in "123456789¹²³"
}


def _checked_path(root, volume, relative, *, create=False, names=None):
    """Walk one component at a time. Never mkdir through an unchecked parent."""
    if _identity(root) != volume or relative.anchor or ".." in relative.parts:
        _changed(root)
    folder = root
    for index, part in enumerate(relative.parts):
        _check_name(part)
        if names is not None:
            if folder not in names:
                entries = {}
                for p in folder.iterdir():
                    key = _key(p.name)
                    entries[key] = None if key in entries else p.name
                names[folder] = entries
            key = _key(part)
            if names[folder].get(key, part) != part:
                _unsafe(folder / part)
            # A DOS short name may resolve to an unrelated long-name entry.
            if os.name == "nt" and key not in names[folder] and os.path.lexists(folder / part):
                _unsafe(folder / part)
        if index == len(relative.parts) - 1:
            break
        folder /= part
        try:
            info = _stat(folder, True)
        except FileNotFoundError:
            if not create:
                raise
            folder.mkdir()
            info = _stat(folder, True)
        if info.st_dev != volume[0]:
            _unsafe(folder)
    return root / relative


def _unchanged(path, before):
    after = _stat(path, False)
    if (not os.path.samestat(before, after) or before.st_size != after.st_size
            or before.st_mtime_ns != after.st_mtime_ns):
        _changed(path)


def _digest(path, stop, output=None):
    """Hash the bytes actually read, reject changes during the read."""
    before = _stat(path, False)
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        if not os.path.samestat(before, os.fstat(stream.fileno())):
            _changed(path)
        while True:
            _cancel(stop)
            data = stream.read(1024 * 1024)
            if not data:
                break
            if output is not None:
                output.write(data)
            digest.update(data)
            size += len(data)
    _unchanged(path, before)
    if before.st_size != size:
        _changed(path)
    return File(size, digest.hexdigest())


def _proof(path, stop):
    """Revalidate managed sources. Independent originals have no receipt."""
    from retroid_audit import transfer_digest
    try:
        return transfer_digest(path, stop)
    except ValueError as exc:
        raise SyncError("Missing or mismatched conversion proof. Verify the conversion again",
                        "Preuve de conversion absente ou non concordante. Revérifier la conversion",
                        path) from exc


def _files(folder, device, stop):
    from retroid_audit import temporary_name
    seen = set()
    for path in sorted(folder.iterdir(), key=lambda p: p.name):
        _cancel(stop)
        if temporary_name(path.name): continue
        _check_name(path.name)
        key = _key(path.name)
        if key in seen:
            _unsafe(path)
        seen.add(key)
        info = path.lstat()
        if info.st_dev != device:
            _unsafe(path)
        if stat.S_ISDIR(info.st_mode):
            _stat(path, True)
            yield from _files(path, device, stop)
        else:
            _stat(path, False)
            yield path


def _filesystem(folder):
    """Best-effort detection on Windows local drives. Never infer from free space."""
    if os.name != "nt":
        return ""
    try:
        import ctypes
        name = ctypes.create_unicode_buffer(256)
        ok = ctypes.windll.kernel32.GetVolumeInformationW(
            folder.anchor, None, 0, None, None, None, name, len(name))
    except (ImportError, AttributeError, OSError):
        return ""
    return name.value.upper() if ok else ""


def plan(source, card, *, replace=False, backup=None, stop=lambda: False):
    """Read-only preview. Replacement requires its own existing backup folder."""
    from retroid_audit import temporary_name
    _cancel(stop)
    if replace != (backup is not None):
        raise SyncError("Use replacement and a separate backup folder together",
                        "Pour remplacer, indiquer un dossier de sauvegarde distinct", "--replace --backup")
    source, card = _root(source), _root(card)
    if any(temporary_name(part) for part in source.parts):
        _unsafe(source)
    backup = _root(backup) if replace else None
    roots = [source, card] + ([backup] if backup else [])
    volumes = tuple(_identity(p) for p in roots)
    for i, root in enumerate(roots):
        for j, other in enumerate(roots):
            if i != j and (volumes[i] == volumes[j] or root.is_relative_to(other)):
                raise SyncError("Folders must be separate and cannot overlap",
                                "Les dossiers doivent être distincts et sans chevauchement", root)
    files, names = [], {}
    formats = {p: _filesystem(p) for p in roots[1:]}
    check_format = set()

    def check_size(folder, relative, size):
        if size < 2**32:
            return
        if formats[folder] in ("FAT", "FAT32"):
            raise SyncError("FAT/FAT32 cannot store a file of 4 GiB or more",
                            "FAT/FAT32 ne peut pas stocker un fichier de 4 Gio ou plus", folder / relative)
        if not formats[folder]:
            check_format.add(folder)

    growth = peak = originals = 0
    for path in _files(source, volumes[0][0], stop):
        relative = path.relative_to(source)
        original = None
        try:
            target = _checked_path(card, volumes[1], relative, names=names)
            _stat(target, False)
        except FileNotFoundError:
            # Avoid reading multi-gigabyte source files that cannot fit on FAT.
            check_size(card, relative, _stat(path, False).st_size)
        else:
            original = _digest(target, stop)
        # A managed file has already been hashed against its validated receipt.
        proof = _proof(path, stop)
        src = _digest(path, stop) if proof is None else File(_stat(path, False).st_size, proof)
        if original is None:
            action = "copy"
        elif original == src:
            action = "same"
        elif replace:
            action = "replace"
            check_size(backup, relative, original.size)
        else:
            action = "conflict"
        if action in ("copy", "replace"):
            check_size(card, relative, src.size)
            # A staged replacement must fit alongside the old file.
            peak = max(peak, growth + src.size)
            growth += src.size
            if original:
                growth -= original.size
                originals += original.size
        files.append(Item(relative, src, original, action))
    shared = backup and volumes[1][0] == volumes[2][0]
    space = [Space(card, peak + (originals if shared else 0), shutil.disk_usage(card).free)]
    if backup and not shared:
        space.append(Space(backup, originals, shutil.disk_usage(backup).free))
    return Plan(source, card, backup, replace, volumes, tuple(files), tuple(space), tuple(sorted(check_format)))


def _remove_ours(path, created):
    """Only clean up our own incomplete output, never a pre-existing file."""
    try:
        if created is not None and os.path.samestat(created, path.lstat()):
            path.unlink()
    except OSError:
        pass  # The device may have been unplugged. Preserve the original error.


def _copy(source, target, expected, stop):
    created = None
    try:
        with target.open("xb") as output:
            created = os.fstat(output.fileno())
            if _digest(source, stop, output) != expected:
                _changed(source)
            output.flush()
            os.fsync(output.fileno())
        if _digest(target, stop) != expected:
            raise SyncError("SHA-256 verification failed", "Échec de la vérification SHA-256", target)
        verified = _stat(target, False)
        if not os.path.samestat(verified, created):
            _changed(target)
        return verified
    except BaseException:
        _remove_ours(target, created)
        raise


# Windows rename fails if the destination appeared in the meantime. POSIX
# rename silently replaces existing files, so retain exclusive creation there.
_rename_new = os.rename if os.name == "nt" else None


def _copy_new(source, root, volume, relative, expected, stop):
    target = _checked_path(root, volume, relative, create=True)
    if _rename_new is None:
        _copy(source, target, expected, stop)
        return
    staging = target.with_name(".rp6-" + uuid.uuid4().hex + ".part")
    created = _copy(source, staging, expected, stop)
    try:
        _cancel(stop)
        _checked_path(root, volume, relative)
        _unchanged(staging, created)
        _rename_new(staging, target)
    except BaseException:
        _remove_ours(staging, created)
        raise


def apply(preview, *, stop=lambda: False, say=lambda message: None, lang="en"):
    """Revalidate the whole preview, back up every conflict, then apply per file."""
    en = lang == "en"
    current = plan(preview.source, preview.card, replace=preview.replace, backup=preview.backup, stop=stop)
    if current != preview:
        _changed(current.card)
    for space in current.space:
        if space.needed > space.free:
            raise SyncError("Insufficient space", "Espace insuffisant", space.folder)
    pc, sd = current.volumes[:2]
    saved = None
    changes = [f for f in current.files if f.action in ("copy", "replace")]
    for item in changes:
        if item.action != "replace":
            continue
        _cancel(stop)
        if saved is None:
            if _identity(current.backup) != current.volumes[2]:
                _changed(current.backup)
            saved = current.backup / ("RP6-" + uuid.uuid4().hex)
            saved.mkdir()
            saved_volume = _identity(saved)
            say(("Backup folder" if en else "Dossier de sauvegarde") + f" — {saved}")
        old = _checked_path(current.card, sd, item.relative)
        _copy_new(old, saved, saved_volume, item.relative, item.original, stop)
        say(("Backup verified" if en else "Sauvegarde vérifiée") + f" — {item.relative}")
    for item in changes:
        _cancel(stop)
        source = _checked_path(current.source, pc, item.relative)
        # Backup can take minutes. Recheck the authorization just before writing.
        proof = _proof(source, stop)
        if proof is not None and proof != item.source.sha256:
            _changed(source)
        if item.action == "copy":
            _copy_new(source, current.card, sd, item.relative, item.source, stop)
        else:
            target = _checked_path(current.card, sd, item.relative)
            staging = target.with_name(".rp6-" + uuid.uuid4().hex + ".part")
            created = _copy(source, staging, item.source, stop)
            try:
                copy = _checked_path(saved, saved_volume, item.relative)
                original_backup = _stat(copy, False)
                if _digest(copy, stop) != item.original:
                    _changed(copy)
                if _digest(_checked_path(current.card, sd, item.relative), stop) != item.original:
                    _changed(target)
                # Large files can take minutes to read. Recheck the other
                # paths after hashing the old card file, immediately before commit.
                _unchanged(_checked_path(saved, saved_volume, item.relative), original_backup)
                _checked_path(current.card, sd, item.relative)
                _unchanged(staging, created)
                os.replace(staging, target)
            except BaseException:
                _remove_ours(staging, created)
                raise
        say(("Copy verified" if en else "Copie vérifiée") + f" — {item.relative}")
    return saved


def describe(preview, lang="en", *, summary=False, arrow="→"):
    en = lang == "en"
    labels = {"copy": "Copy" if en else "Copier", "same": "Identical" if en else "Identique",
              "conflict": "Keep conflict" if en else "Conserver le conflit",
              "replace": "Back up and replace" if en else "Sauvegarder et remplacer"}
    lines = ["Preview • SHA-256" if en else "Simulation • SHA-256", f"{preview.source} {arrow} {preview.card}"]
    if preview.backup:
        lines.append(("Backups" if en else "Sauvegardes") + f" — {preview.backup}")
    lines.append("   ·   ".join(f"{label} {sum(f.action == k for f in preview.files)}"
                              for k, label in labels.items()))
    for folder in preview.check_format:
        warning = ("Check the volume format. FAT32 cannot store files of 4 GiB or more." if en else
                   "Vérifiez le format du volume. FAT32 ne peut pas stocker de fichiers de 4 Gio ou plus.")
        lines.append(f"{warning} — {folder}")
    if summary:
        return "\n".join(lines)
    for s in preview.space:
        caption = "Bytes needed / free" if en else "Octets requis / libres"
        lines.append(f"{caption}   {s.needed:,} / {s.free:,} — {s.folder}")
        if s.needed > s.free:
            lines.append("Insufficient space" if en else "Espace insuffisant")
    lines.extend(f"{labels[f.action]} — {f.relative}" for f in preview.files)
    return "\n".join(lines)


def self_test():
    with tempfile.TemporaryDirectory() as temp:
        pc, sd, backup = (Path(temp).resolve() / p for p in ("PC", "SD", "Backups"))
        for folder in (pc, sd, backup):
            folder.mkdir()
        (pc / "game").write_bytes(b"new")
        (pc / "extra").write_bytes(b"copy")
        (sd / "game").write_bytes(b"old")
        preview = plan(pc, sd)
        if (sd / "extra").exists() or (sd / "game").read_bytes() != b"old":
            raise RuntimeError("SD preview")
        apply(preview)
        if (sd / "extra").read_bytes() != b"copy" or (sd / "game").read_bytes() != b"old":
            raise RuntimeError("SD conflict")
        saved = apply(plan(pc, sd, backup=backup, replace=True))
        if not saved or (saved / "game").read_bytes() != b"old" or (sd / "game").read_bytes() != b"new":
            raise RuntimeError("SD backup")
    return True


def cli(argv):
    from cli_language import CLI

    def printable(text, stream):
        encoding = getattr(stream, "encoding", None)
        if not encoding:
            return text
        return text.encode(encoding, errors="backslashreplace").decode(encoding)

    def say(text):
        # Legacy Windows pipes may use a code page unable to represent a filename.
        print(printable(text, sys.stdout))

    c = CLI(argv, default="en")
    p = c.parser(prog="retroid_audit.py sync-sd",
                 description=c.choose("Simuler la copie du PC vers une carte montée. Aucune suppression.",
                                      "Preview PC copies to a mounted card. No deletions."))
    p.add_argument("--source", required=True, help=c.choose("Dossier PC", "PC folder"))
    p.add_argument("--card", required=True, help=c.choose("Dossier microSD", "microSD folder"))
    p.add_argument("--replace", action="store_true", help=c.choose("Remplacer les conflits après sauvegarde",
                                                                   "Replace conflicts after backup"))
    p.add_argument("--backup", help=c.choose("Dossier de sauvegarde distinct", "Separate backup folder"))
    p.add_argument("--apply", action="store_true", help=c.choose("Autoriser la copie", "Allow writes"))
    a = p.parse_args(argv)
    try:
        preview = plan(a.source, a.card, replace=a.replace, backup=a.backup)
        say(describe(preview, a.lang, arrow="->"))
        if a.apply:
            apply(preview, lang=a.lang, say=say)
            say(c.choose("Synchronisation terminée.", "Sync complete."))
        else:
            say(c.choose("Simulation uniquement. Ajouter --apply pour copier.",
                         "Dry run only. Add --apply to copy."))
    except (OSError, ValueError) as exc:
        p.error(printable(error_text(exc, a.lang), sys.stderr))
