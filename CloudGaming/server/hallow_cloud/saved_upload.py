# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact Saved Messages restores, without forwarding or game execution.

The shared preparer supplies bounded writes, disk verification and resumable
part hashes. Only a new, explicitly selected, owned workspace may be used.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import stat
from typing import BinaryIO, Callable

from .archives import atomic_receipt
from .config import HostConfig
from .manifest import Manifest, ManifestError, parse
from .preparation import Preparer, game_root
from .profiles import Profile
from .store import Store
from .telegram import PartUnavailable, REQUEST_BYTES
from .verified_io import IntegrityError
from .worker_lock import WorkerLock

TDLIB_MESSAGE_UNIT = 1 << 20
MAX_METADATA_BYTES = 8 * 1024 * 1024
MAX_PARTS = 200_000
MAX_INT64 = (1 << 63) - 1


def integer(value, maximum=MAX_INT64):
    if type(value) is not int or not 0 <= value <= maximum:
        raise ManifestError("invalid inventory integer")
    return value


@dataclass(frozen=True)
class SavedPart:
    path: str
    offset: int
    size: int
    message: int                         # MTProto ID, converted exactly once
    caption: str


@dataclass(frozen=True)
class SavedUpload:
    owner: int
    manifest: Manifest
    parts: tuple[SavedPart, ...]
    source_sha256: str

    @classmethod
    def read(cls, data: bytes):
        if not 0 < len(data) <= MAX_METADATA_BYTES:
            raise ManifestError("inventory metadata exceeds its bound")
        try:
            raw = json.loads(data)
        except (ValueError, UnicodeError) as error:
            raise ManifestError("invalid inventory JSON") from error
        if not isinstance(raw, dict) or type(raw.get("version")) is not int or raw["version"] not in (1, 2):
            raise ManifestError("expected a HALLOW Saved Messages inventory")
        owner = integer(raw.get("chat"))
        if owner == 0:
            raise ManifestError("a Saved Messages account ID is required")
        manifest = parse(raw)                # paths, collisions, coverage, hashes
        if manifest.total > MAX_INT64:
            raise ManifestError("inventory total exceeds Int64")
        indexes, messages, entries, sources = set(), set(), [], []
        for file, entry in zip(manifest.files, raw["files"]):
            index = integer(entry.get("index"), (1 << 32) - 1)
            if index in indexes or "\\" in entry["path"] or entry.get("extract", False) is not False:
                raise ManifestError("duplicate index, noncanonical path or archive extraction request")
            indexes.add(index)
            file_sources = []
            for number, (part, source) in enumerate(zip(file.parts, entry.get("parts", [])), 1):
                td_id = integer(source.get("message"))
                if td_id == 0 or td_id % TDLIB_MESSAGE_UNIT or td_id in messages:
                    raise ManifestError("each part needs a unique, exact TDLib message ID")
                message = td_id // TDLIB_MESSAGE_UNIT
                if message >= 1 << 31 or len(entries) >= MAX_PARTS:
                    raise ManifestError("Saved Messages ID or part count exceeds its bound")
                messages.add(td_id)
                entries.append(SavedPart(file.path, part.offset, part.size, message,
                    f"PC Games {manifest.game} {file.path} part {number} bytes {part.offset}-{part.offset + part.size}"))
                file_sources.append({"offset": part.offset, "size": part.size,
                                     "message": td_id, "sha256": part.sha256})
            sources.append({"index": index, "path": file.path, "size": file.size, "parts": file_sources})
        canonical = {"version": raw["version"], "chat": owner, "game": manifest.game,
                     "files": sorted(sources, key=lambda f: f["path"])}
        digest = hashlib.sha256(json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        return cls(owner, manifest, tuple(entries), digest)

    def summary(self):
        hashed = sum(part.sha256 is not None for file in self.manifest.files for part in file.parts)
        return {"game": self.manifest.game, "files": len(self.manifest.files), "parts": len(self.parts),
                "bytes": self.manifest.total, "sourceSHA256": self.source_sha256,
                "partsWithUploadHash": hashed, "allPartsHaveUploadHashes": hashed == len(self.parts),
                "gameExecuted": False, "gameplayQualified": False}


class SavedMessagesGateway:
    """Read-only Telethon adapter; no start/login, send, forward or delete calls."""
    def __init__(self, client, upload: SavedUpload):
        self.client, self.upload = client, upload
        self.sources = {part.message: part for part in upload.parts}
        self.validated = False
        self.downloaded_bytes = 0

    async def account(self):
        me = await self.client.get_me()
        if me is None or getattr(me, "id", None) != self.upload.owner or getattr(me, "bot", True):
            raise PartUnavailable("the existing Telegram session does not own this Saved Messages inventory")

    async def document(self, part: SavedPart):
        message = await self.client.get_messages(self.upload.owner, ids=part.message)
        return self.checked_document(part, message)

    def checked_document(self, part: SavedPart, message):
        document = getattr(message, "document", None)
        if (message is None or getattr(message, "id", None) != part.message
                or getattr(message, "chat_id", None) != self.upload.owner
                or getattr(message, "out", False) is not True
                or getattr(message, "message", None) != part.caption
                or document is None or getattr(document, "size", None) != part.size):
            raise PartUnavailable("a saved document does not match its exact inventory reference")
        return document

    async def validate_documents(self):
        self.validated = False
        await self.account()
        for start in range(0, len(self.upload.parts), 100):
            batch = self.upload.parts[start:start + 100]
            messages = await self.client.get_messages(self.upload.owner, ids=[part.message for part in batch])
            if not isinstance(messages, (list, tuple)) or len(messages) != len(batch):
                raise PartUnavailable("saved document metadata batch is incomplete")
            for part, message in zip(batch, messages):
                self.checked_document(part, message)
        await self.account()
        self.validated = True

    async def download(self, user: int, message_id: int, output: BinaryIO, size: int,
                       on_bytes: Callable[[int], None] | None = None) -> str:
        part = self.sources.get(message_id)
        if not self.validated or user != self.upload.owner or part is None or size != part.size:
            raise PartUnavailable("download is not bound to a validated inventory")
        document = await self.document(part)       # recheck after metadata preflight
        written, digest = 0, hashlib.sha256()
        async for chunk in self.client.iter_download(document, request_size=REQUEST_BYTES):
            if len(chunk) > size - written:
                raise IntegrityError("document exceeds its declared range")
            output.write(chunk)                  # Preparer independently bounds and hashes this writer
            digest.update(chunk)
            written += len(chunk)
            self.downloaded_bytes += len(chunk)
            if on_bytes:
                on_bytes(len(chunk))
        if written != size:
            raise IntegrityError("document ended before its declared range")
        return digest.hexdigest()


def _no_links(root: Path, target: Path):
    current = target
    while current != root.parent:
        if current.is_symlink():
            raise IntegrityError("restore workspace contains a symbolic link")
        if current.exists():
            info = current.stat()
            if stat.S_ISREG(info.st_mode) and info.st_nlink != 1:
                raise IntegrityError("restore workspace contains a multiply linked file")
        current = current.parent


def _binding(control: Path, upload: SavedUpload):
    marker = control / "source.json"
    _no_links(control.parent, marker)
    if not marker.is_file() or marker.stat().st_size > 4096:
        raise IntegrityError("existing output is not an owned restore workspace")
    try:
        saved = json.loads(marker.read_bytes())
    except (ValueError, OSError) as error:
        raise IntegrityError("restore binding cannot be read") from error
    if saved != {"version": 1, "sourceSHA256": upload.source_sha256}:
        raise IntegrityError("existing restore workspace belongs to a different inventory")


async def restore(upload: SavedUpload, gateway: SavedMessagesGateway, destination: Path,
                  *, reserve_bytes: int = 1024 ** 3, parallel: int = 2):
    """Downloads only after complete remote metadata validation. Does not launch."""
    if gateway.upload != upload or not 1 <= parallel <= 8 or reserve_bytes < 0:
        raise ValueError("invalid restore parameters")
    if destination.is_symlink():
        raise IntegrityError("restore destination must not be a symbolic link")
    destination = destination.resolve()
    control = destination / ".hallow-restore"
    existing = destination.exists() and any(destination.iterdir())
    if existing:
        _binding(control, upload)             # never adopt a user's existing installation
        if {p.name for p in destination.iterdir()} - {".hallow-restore", "cache"}:
            raise IntegrityError("restore workspace contains unowned files")
    await gateway.validate_documents()         # no disk/game writes on source mismatch
    downloaded_before = gateway.downloaded_bytes
    destination.mkdir(parents=True, exist_ok=True, mode=0o700)
    _no_links(destination, control / "worker.lock")
    with WorkerLock(control):
        if existing:
            _binding(control, upload)
        elif any(p.name != ".hallow-restore" for p in destination.iterdir()):
            raise IntegrityError("destination changed before restore started")
        marker = control / "source.json"
        if marker.exists():
            _binding(control, upload)
        else:
            atomic_receipt(marker, {"version": 1, "sourceSHA256": upload.source_sha256})
        for name in ("index.sqlite3", "index.sqlite3-wal", "index.sqlite3-shm"):
            _no_links(destination, control / name)
        host = HostConfig("saved-upload", "", destination / "cache", cache_reserve_bytes=reserve_bytes)
        root = game_root(host, upload.owner, upload.manifest.game)
        for file in upload.manifest.files:
            _no_links(destination, root / file.path)
        _no_links(destination, root / ".hallow" / "prepared.json")
        store = Store(control / "index.sqlite3")
        try:
            if not store.register_upload(upload.owner, upload.manifest, upload.source_sha256):
                raise IntegrityError("restore database is bound to a different inventory")
            received = store.telegram_parts(upload.owner, upload.manifest.game)
            for part in upload.parts:
                old = received.get((part.path, part.offset))
                if old and (old.size != part.size or old.message_id != part.message):
                    raise IntegrityError("stored source identity differs from the inventory")
                if old is None:              # retain first-download hashes on resume
                    store.put_telegram_part(upload.owner, upload.manifest.game, part.path,
                                            part.offset, part.size, part.message)
            for file in upload.manifest.files:
                target = root / file.path
                if file.size == 0 and not target.exists():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.touch(exist_ok=False)
            profile = Profile(upload.manifest.game, "Saved upload files", (upload.manifest.files[0].path,),
                              required=tuple(file.path for file in upload.manifest.files))
            preparer = Preparer(store, gateway, {profile.game: profile}, parallel=parallel,
                                protected=lambda: {(g.host, g.user, g.game) for g in store.host_games()})
            restored = await preparer.ensure(host, upload.owner, profile.game)
            return {**upload.summary(), "status": "FILES_RESTORED_GAME_UNTESTED",
                    "downloadedBytes": gateway.downloaded_bytes - downloaded_before, "gameRoot": str(restored),
                    "telegramExecutionObserved": False, "phoneUsed": False}
        finally:
            store.close()
