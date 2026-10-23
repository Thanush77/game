# SPDX-License-Identifier: GPL-3.0-or-later
"""Prepares a working copy of a user's game on a GPU host's SSD.

Telegram stays the original storage. Each part is downloaded straight into its
place in the game file, hashed, checked, and recorded, so an interrupted
preparation resumes where it stopped. Archives marked `extract` are unpacked
into the game folder afterwards, then the game profile's required files are
checked. When the disk is short, the least recently used games of idle users
are evicted; Telegram still holds them.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import shutil
import time
from pathlib import Path
from typing import Callable

from .config import HostConfig
from .archives import atomic_receipt, extract_archive, receipt_valid
from .manifest import File, Manifest, ManifestError, Part, safe_join
from .profiles import Profile
from .store import Store, TelegramPart
from .telegram import Gateway, PartUnavailable
from .verified_io import BoundedHashWriter, IntegrityError, NoSpace, PreparationError, hash_range

log = logging.getLogger(__name__)


class MissingParts(PreparationError):
    code = "missing_parts"

    def __init__(self, parts: list[dict]):
        super().__init__(f"{len(parts)} part(s) have not been forwarded to the bot yet")
        self.parts = parts


def game_root(host: HostConfig, user: int, game: str) -> Path:
    return host.cache_root / str(user) / game


def missing_parts(manifest: Manifest, received: dict[tuple[str, int], TelegramPart]) -> list[dict]:
    return [{"path": f.path, "offset": p.offset, "size": p.size}
            for f in manifest.files for p in f.parts
            if (got := received.get((f.path, p.offset))) is None or got.size != p.size]


class Preparer:
    def __init__(self, store: Store, telegram: Gateway, profiles: dict[str, Profile], parallel: int = 4,
                 protected: Callable[[], set[tuple[str, int, str]]] = set):
        self.store = store
        self.telegram = telegram
        self.profiles = profiles
        self.parallel = parallel
        self.protected = protected            # (host, user, game) in use by sessions
        self._tasks: dict[tuple[str, int, str], asyncio.Task[Path]] = {}

    def ensure(self, host: HostConfig, user: int, game: str) -> asyncio.Task[Path]:
        """Starts preparation, or joins the one already running for this host, user and game."""
        key = (host.id, user, game)
        task = self._tasks.get(key)
        if task is None or task.done():
            task = asyncio.create_task(self._prepare(host, user, game))
            task.add_done_callback(lambda t: t.cancelled() or t.exception())   # retrieved by waiters
            self._tasks[key] = task
        return task

    def running(self, host: str, user: int, game: str) -> bool:
        task = self._tasks.get((host, user, game))
        return task is not None and not task.done()

    async def _prepare(self, host: HostConfig, user: int, game: str) -> Path:
        manifest = self.store.manifest(user, game)
        if manifest is None:
            raise PreparationError(f"{game} has not been uploaded")
        profile = self.profiles.get(game)
        if profile is None:
            raise PreparationError(f"no game profile for {game}")
        try:
            return await self._run(host, user, manifest, profile)
        except (PreparationError, PartUnavailable, OSError, ManifestError) as error:
            state = "waiting_for_parts" if isinstance(error, MissingParts) else "failed"
            current = self.store.host_game(host.id, user, game)
            self.store.set_host_game(host.id, user, game, manifest.digest, state, str(error),
                                     current.bytes_done if current else 0, manifest.total)
            log.warning("prepare %s/%s/%s: %s", host.id, user, game, error)
            if isinstance(error, PreparationError):
                raise
            if isinstance(error, ManifestError): raise IntegrityError(str(error)) from error
            raise PreparationError(str(error)) from error

    async def _run(self, host: HostConfig, user: int, manifest: Manifest, profile: Profile) -> Path:
        game = manifest.game
        root = game_root(host, user, game)
        marker = root / ".hallow" / "prepared.json"
        received = self.store.telegram_parts(user, game)
        if missing := missing_parts(manifest, received):
            raise MissingParts(missing)

        # A previous ready marker does not establish that the SSD copy is still
        # intact. Retract readiness before rechecking cached bytes.
        self.store.set_host_game(host.id, user, game, manifest.digest, "preparing", "verifying cache", 0, manifest.total)
        marker.unlink(missing_ok=True)

        done = self.store.host_parts(host.id, user, game)
        todo: list[tuple[File, Part, TelegramPart, Path]] = []
        for file in manifest.files:
            target = safe_join(root, file.path)
            intact = target.is_file() and target.stat().st_size == file.size
            for part in file.parts:
                have, source = done.get((file.path, part.offset)), received[(file.path, part.offset)]
                reusable = (intact and have and have.size == part.size and have.message_id == source.message_id
                            and all(expected is None or have.sha256 == expected for expected in (part.sha256, source.sha256)))
                if reusable:
                    try:
                        reusable = await asyncio.to_thread(hash_range, target, part.offset, part.size, file.size) == have.sha256
                    except (OSError, IntegrityError):
                        reusable = False
                if not reusable:
                    todo.append((file, part, source, target))

        remaining = sum(part.size for _, part, _, _ in todo)
        self.store.set_host_game(host.id, user, game, manifest.digest, "preparing", "downloading",
                                 manifest.total - remaining, manifest.total)
        if todo:
            marker.unlink(missing_ok=True)
            self._ensure_space(host, user, game, remaining)
            for file in manifest.files:
                target = safe_join(root, file.path)
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.is_file() or target.stat().st_size != file.size:
                    with open(target, "ab"):
                        pass
                    os.truncate(target, file.size)
            await self._download(host, user, game, manifest.total - remaining, todo)

        for file in manifest.files:
            target = safe_join(root, file.path)
            if not target.is_file() or target.stat().st_size != file.size:
                raise IntegrityError(f"{file.path} is not {file.size} bytes after download")
            if file.extract:
                await self._extract(host, user, manifest, file, target, root)

        if missing := profile.missing(root):
            raise PreparationError("the game folder is missing: " + ", ".join(missing))
        marker.parent.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(atomic_receipt, marker, {"digest": manifest.digest, "prepared_at": time.time()})
        self.store.set_host_game(host.id, user, game, manifest.digest, "ready", "", manifest.total, manifest.total)
        self.store.touch_host_game(host.id, user, game)
        return root

    async def _download(self, host: HostConfig, user: int, game: str, already: int,
                        todo: list[tuple[File, Part, TelegramPart, Path]]) -> None:
        progress, flushed = already, time.monotonic()
        gate = asyncio.Semaphore(self.parallel)

        def on_bytes(count: int) -> None:
            nonlocal progress, flushed
            progress += count
            if time.monotonic() - flushed >= 1:
                flushed = time.monotonic()
                self.store.set_host_progress(host.id, user, game, progress)

        async def fetch(file: File, part: Part, source: TelegramPart, target: Path) -> None:
            async with gate:
                with open(target, "r+b") as out:
                    out.seek(part.offset)
                    verified = BoundedHashWriter(out, part.size)
                    reported = await self.telegram.download(user, source.message_id, verified, part.size, on_bytes)
                    digest = verified.finish(reported)
                    out.flush()
                    await asyncio.to_thread(os.fsync, out.fileno())
                actual = await asyncio.to_thread(hash_range, target, part.offset, part.size, file.size)
            if actual != digest or any(expected is not None and digest != expected for expected in (part.sha256, source.sha256)):
                raise IntegrityError(f"{file.path} bytes {part.offset}-{part.offset + part.size}: "
                                     "stored bytes do not match their verified identity")
            if source.sha256 is None:
                self.store.set_part_hash(user, game, file.path, part.offset, source.message_id, digest)
            self.store.put_host_part(host.id, user, game, file.path, part.offset, part.size,
                                     source.message_id, digest)

        tasks = [asyncio.create_task(fetch(*item)) for item in todo]
        try:
            await asyncio.gather(*tasks)
        except BaseException:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            raise
        self.store.set_host_progress(host.id, user, game, progress)

    async def _extract(self, host: HostConfig, user: int, manifest: Manifest, file: File, archive: Path,
                       root: Path) -> None:
        parts = self.store.host_parts(host.id, user, manifest.game)
        identity = hashlib.sha256(json.dumps([file.path, [parts[(file.path, p.offset)].sha256 for p in file.parts]]).encode()).hexdigest()
        stamp = root / ".hallow" / f"extracted-{identity}"
        if await asyncio.to_thread(receipt_valid, stamp, root):
            return
        self.store.set_host_game(host.id, user, manifest.game, manifest.digest, "preparing",
                                 f"extracting {file.path}", manifest.total, manifest.total)
        receipt = await asyncio.to_thread(extract_archive, archive, root, {entry.path for entry in manifest.files}, host.cache_reserve_bytes)
        await asyncio.to_thread(atomic_receipt, stamp, receipt)

    def _ensure_space(self, host: HostConfig, user: int, game: str, need: int) -> None:
        host.cache_root.mkdir(parents=True, exist_ok=True)

        def free() -> int:
            return shutil.disk_usage(host.cache_root).free - host.cache_reserve_bytes

        if free() >= need:
            return
        busy = self.protected()
        for cached in self.store.host_games(host.id):            # least recently used first
            key = (host.id, cached.user, cached.game)
            if (cached.user, cached.game) == (user, game) or key in busy or self.running(*key):
                continue
            log.info("evicting %s/%s from %s to free space", cached.user, cached.game, host.id)
            shutil.rmtree(game_root(host, cached.user, cached.game), ignore_errors=True)
            self.store.drop_host_game(*key)
            if free() >= need:
                return
        raise NoSpace(f"host {host.id} needs {(need - free()) / 1024 ** 3:.1f} GiB more free space")
