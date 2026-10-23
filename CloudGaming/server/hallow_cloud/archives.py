# SPDX-License-Identifier: GPL-3.0-or-later
"""Verified worker ZIP extraction. No writes to the iPhone or user originals."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile
import zipfile

from .manifest import clean_path, safe_join
from .verified_io import BLOCK_BYTES, IntegrityError, NoSpace, PreparationError, hash_range

MAX_ENTRIES = 200_000
MAX_RECEIPT_BYTES = 32 * 1024 * 1024


def asset_path(raw: str) -> str:
    value = clean_path(raw)
    if value.split("/")[0].lower() == ".hallow":
        raise IntegrityError("archive entry conflicts with worker preparation metadata")
    return value


def receipt_valid(receipt: Path, root: Path) -> bool:
    try:
        if receipt.stat().st_size > MAX_RECEIPT_BYTES: return False
        raw = json.loads(receipt.read_text())
        files = raw["files"]
        if raw["version"] != 1 or not isinstance(files, list) or len(files) > MAX_ENTRIES: return False
        seen = set()
        for entry in files:
            relative, size, digest = asset_path(entry["path"]), entry["size"], entry["sha256"]
            if relative.lower() in seen or type(size) is not int or size < 0 or not isinstance(digest, str) or len(digest) != 64:
                return False
            seen.add(relative.lower())
            if hash_range(safe_join(root, relative), 0, size, size) != digest: return False
        return True
    except (OSError, ValueError, KeyError, TypeError, PreparationError):
        return False


def atomic_receipt(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(prefix="receipt-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w") as output:
            json.dump(value, output, sort_keys=True, separators=(",", ":"))
            output.flush(); os.fsync(output.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def extract_archive(archive: Path, root: Path, forbidden: set[str] | None = None, reserve: int = 0) -> dict:
    if archive.suffix.lower() != ".zip":
        raise PreparationError("this worker supports verified ZIP extraction; other archive formats are not qualified")
    forbidden = {p.lower() for p in (forbidden or set())}
    try:
        with zipfile.ZipFile(archive) as bundle:
            infos = bundle.infolist()
            if len(infos) > MAX_ENTRIES: raise IntegrityError("too many archive entries")
            entries = []; paths = set(); directories = set()
            for info in infos:
                relative = asset_path(info.filename.rstrip("/") if info.is_dir() else info.filename)
                mode = stat.S_IFMT(info.external_attr >> 16)
                if mode not in ((0, stat.S_IFDIR) if info.is_dir() else (0, stat.S_IFREG)):
                    raise IntegrityError("special or inconsistent archive entries are unsupported")
                if info.is_dir(): directories.add(relative.lower()); continue
                key = relative.lower()
                if key in paths or key in forbidden: raise IntegrityError("archive entry conflicts with an existing declared file")
                paths.add(key); entries.append((relative, info))
            for path in paths | directories:
                pieces = path.split("/")
                if any("/".join(pieces[:i]) in paths for i in range(1, len(pieces))) or path in paths & directories:
                    raise IntegrityError("archive file/directory paths conflict")
            need = sum(info.file_size for _, info in entries)
            if shutil.disk_usage(root).free - reserve < need:
                raise NoSpace("worker disk cannot stage the expanded archive while preserving its reserve")
            metadata = root / ".hallow"; metadata.mkdir(parents=True, exist_ok=True)
            files = []
            with tempfile.TemporaryDirectory(prefix="extract-", dir=metadata) as folder:
                stage = Path(folder)
                # Validate every member/CRC in staging before replacing assets.
                for relative, info in entries:
                    target = safe_join(stage, relative); target.parent.mkdir(parents=True, exist_ok=True)
                    count = 0; digest = hashlib.sha256()
                    with bundle.open(info) as source, target.open("wb") as output:
                        while data := source.read(BLOCK_BYTES):
                            if len(data) > info.file_size - count: raise IntegrityError("archive entry exceeds its declared size")
                            output.write(data); digest.update(data); count += len(data)
                        if count != info.file_size: raise IntegrityError("archive entry is truncated")
                        output.flush(); os.fsync(output.fileno())
                    files.append({"path": relative, "size": count, "sha256": digest.hexdigest()})
                for entry in files:
                    target = safe_join(root, entry["path"]); target.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(safe_join(stage, entry["path"]), target)
            return {"version": 1, "files": files}
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError) as error:
        raise IntegrityError("archive could not be verified and extracted") from error
