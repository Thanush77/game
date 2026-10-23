# SPDX-License-Identifier: GPL-3.0-or-later
"""HALLOW's Telegram game manifest.

Version 1 is what HALLOW already writes (TelegramGameStore.swift): files split
into parts of at most 2000 MiB, one Telegram document per part. Version 2 adds
an optional SHA-256 per part and `extract` for archives that the server unpacks
into the game folder, such as the bundle of small files.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

GAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
MAX_PART_BYTES = 4000 * 1024 * 1024          # Telegram Premium document limit
MAX_FILES = 200_000
WINDOWS_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)),
                    *(f"lpt{i}" for i in range(1, 10))}


class ManifestError(ValueError):
    pass


@dataclass(frozen=True)
class Part:
    offset: int
    size: int
    sha256: str | None = None


@dataclass(frozen=True)
class File:
    path: str
    size: int
    parts: tuple[Part, ...]
    extract: bool = False


@dataclass(frozen=True)
class Manifest:
    game: str
    files: tuple[File, ...]

    @property
    def total(self) -> int:
        return sum(f.size for f in self.files)

    def canonical(self) -> dict:
        return {"version": 2, "game": self.game, "files": [
            {"path": f.path, "size": f.size, "extract": f.extract,
             "parts": [{"offset": p.offset, "size": p.size, "sha256": p.sha256} for p in f.parts]}
            for f in self.files]}

    @cached_property
    def digest(self) -> str:
        return hashlib.sha256(json.dumps(self.canonical(), sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def clean_path(raw: str) -> str:
    """A relative path that is safe on Windows and cannot leave its root."""
    if not isinstance(raw, str):
        raise ManifestError("path must be a string")
    path = raw.replace("\\", "/")
    if not path or len(path) > 240 or path.startswith("/") or ":" in path:
        raise ManifestError(f"unsafe path: {raw!r}")
    for segment in path.split("/"):
        if segment in ("", ".", "..") or segment[-1] in ". " or any(ord(c) < 32 for c in segment) \
                or any(c in '<>"|?*' for c in segment) or segment.split(".")[0].lower() in WINDOWS_RESERVED:
            raise ManifestError(f"unsafe path: {raw!r}")
    if path.split("/")[0].lower() == ".hallow":
        raise ManifestError("path conflicts with worker metadata")
    return path


def safe_join(root: Path, relative: str) -> Path:
    target = root.joinpath(*clean_path(relative).split("/"))
    if not target.resolve().is_relative_to(root.resolve()):
        raise ManifestError(f"path leaves its root: {relative!r}")
    return target


def _int(value, name: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ManifestError(f"{name} must be a non-negative integer")
    return value


def parse(obj) -> Manifest:
    if not isinstance(obj, dict):
        raise ManifestError("manifest must be an object")
    if obj.get("version", 1) not in (1, 2):
        raise ManifestError("unsupported manifest version")
    game = obj.get("game")
    if not isinstance(game, str) or not GAME_RE.match(game):
        raise ManifestError("invalid game name")
    clean_path(game)
    entries = obj.get("files")
    if not isinstance(entries, list) or not entries or len(entries) > MAX_FILES:
        raise ManifestError("files must be a non-empty list")

    files, seen = [], set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise ManifestError("file entry must be an object")
        path = clean_path(entry.get("path"))
        if path.lower() in seen:                  # Windows file names ignore case
            raise ManifestError(f"duplicate path: {path}")
        seen.add(path.lower())
        size = _int(entry.get("size"), f"{path} size")
        parts, expected = [], 0
        for raw_part in entry.get("parts", []):
            if not isinstance(raw_part, dict):
                raise ManifestError(f"{path}: part must be an object")
            offset = _int(raw_part.get("offset"), f"{path} part offset")
            length = _int(raw_part.get("size"), f"{path} part size")
            digest = raw_part.get("sha256")
            if offset != expected or not 0 < length <= MAX_PART_BYTES:
                raise ManifestError(f"{path}: parts must be contiguous and 1 byte to 4000 MiB")
            if digest is not None and (not isinstance(digest, str) or not SHA256_RE.match(digest)):
                raise ManifestError(f"{path}: sha256 must be 64 lowercase hex digits")
            parts.append(Part(offset, length, digest))
            expected += length
        if expected != size:
            raise ManifestError(f"{path}: parts cover {expected} of {size} bytes")
        files.append(File(path, size, tuple(parts), bool(entry.get("extract", False))))
    for path in seen:
        pieces = path.split("/")
        if any("/".join(pieces[:i]) in seen for i in range(1, len(pieces))):
            raise ManifestError("a file path is also used as a parent directory")
    return Manifest(game, tuple(files))
