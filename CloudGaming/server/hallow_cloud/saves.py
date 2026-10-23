# SPDX-License-Identifier: GPL-3.0-or-later
"""Save games: Telegram is the source of truth, the GPU host only borrows them.

Every user plays in the same Windows account on a host, so a session starts by
clearing that account's save files and restoring the user's latest backup, and
ends by bundling the saves, sending the bundle to the user's chat with the bot,
and clearing them again. A bundle that could not be sent stays on the host as
"pending" and wins over Telegram's copy at the next restore.
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import shutil
import tempfile
import time
import zipfile
from pathlib import Path

from .config import HostConfig
from .manifest import safe_join
from .profiles import Profile
from .store import SaveRecord, Store
from .telegram import Gateway
from .verified_io import BoundedHashWriter, IntegrityError, hash_range

log = logging.getLogger(__name__)
FIXED_TIME = (1980, 1, 1, 0, 0, 0)          # identical saves give identical bundles


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class Saves:
    def __init__(self, store: Store, telegram: Gateway, profiles: dict[str, Profile]):
        self.store = store
        self.telegram = telegram
        self.profiles = profiles

    @staticmethod
    def _work(host: HostConfig) -> Path:
        folder = host.cache_root / ".hallow-saves"
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def pending(self, host: HostConfig, user: int, game: str) -> Path:
        return self._work(host) / f"pending-{user}-{game}.zip"

    def _files(self, home: Path, profile: Profile) -> list[tuple[str, Path]]:
        found = []
        for save_dir in profile.save_dirs:
            base = home.joinpath(*save_dir.split("/"))
            if base.is_dir():
                for path in sorted(base.rglob("*")):
                    inside = path.relative_to(base).as_posix()
                    if path.is_file() and profile.is_save(inside):
                        found.append((f"{save_dir}/{inside}", path))
        return found

    def _clear(self, home: Path, profile: Profile) -> None:
        for _, path in self._files(home, profile):
            path.unlink()

    def _bundle(self, files: list[tuple[str, Path]], out: Path) -> str:
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as bundle:
            for name, path in files:
                bundle.writestr(zipfile.ZipInfo(name, FIXED_TIME), path.read_bytes(), zipfile.ZIP_DEFLATED)
        return _sha256(out)

    def _unpack(self, bundle_path: Path, home: Path, profile: Profile) -> int:
        count = 0; total = 0; seen = set()
        with zipfile.ZipFile(bundle_path) as bundle:
            if len(bundle.infolist()) > 10_000: raise IntegrityError("too many save entries")
            for info in bundle.infolist():
                save_dir = next((d for d in profile.save_dirs if info.filename.startswith(d + "/")), None)
                if info.is_dir() or save_dir is None or not profile.is_save(info.filename[len(save_dir) + 1:]):
                    log.warning("ignoring %s in a save bundle", info.filename)
                    continue
                target = safe_join(home, info.filename)
                if info.filename.lower() in seen or info.file_size > 64 * 1024 * 1024:
                    raise IntegrityError("duplicate or oversized save entry")
                seen.add(info.filename.lower()); total += info.file_size
                if total > 512 * 1024 * 1024: raise IntegrityError("save restore exceeds its byte budget")
                target.parent.mkdir(parents=True, exist_ok=True)
                with bundle.open(info) as source, target.open("wb") as output:
                    shutil.copyfileobj(source, output, 1024 * 1024)
                count += 1
        return count

    def _install(self, bundle: Path, home: Path, profile: Profile) -> None:
        # Decode and CRC-check the entire incoming backup before removing any
        # live saves. Staging on this volume also permits per-file replacement.
        home.mkdir(parents=True, exist_ok=True)
        folder = Path(tempfile.mkdtemp(prefix=".hallow-restore-", dir=home))
        stage, rollback = folder / "incoming", folder / "previous"
        stage.mkdir(); rollback.mkdir()
        moved = []; installed = []; retain = False
        try:
            self._unpack(bundle, stage, profile)
            for relative, source in self._files(home, profile):
                previous = safe_join(rollback, relative); previous.parent.mkdir(parents=True, exist_ok=True)
                os.replace(source, previous); moved.append((relative, previous))
            for relative, source in self._files(stage, profile):
                target = safe_join(home, relative); target.parent.mkdir(parents=True, exist_ok=True)
                os.replace(source, target); installed.append(target)
        except BaseException:
            recovery_errors = []
            for target in installed:
                try: target.unlink(missing_ok=True)
                except OSError as error: recovery_errors.append(error)
            for relative, previous in moved:
                try: os.replace(previous, safe_join(home, relative))
                except OSError as error: recovery_errors.append(error)
            if recovery_errors:
                retain = True
                log.error("save recovery files retained at %s", folder)
                raise IntegrityError("save restore failed; recovery files were retained on the worker")
            raise
        finally:
            if not retain: shutil.rmtree(folder)

    async def restore(self, host: HostConfig, user: int, game: str) -> str:
        """Gives the host this user's saves only. Returns where they came from."""
        profile, home = self.profiles[game], host.player_home
        if home is None:
            return "none (host has no player_home)"
        pending = self.pending(host, user, game)
        if pending.exists():
            await asyncio.to_thread(self._install, pending, home, profile)
            await self._send(host, user, game, pending)        # retry the upload that failed earlier
            return "host (pending upload)"
        latest = self.store.latest_save(user, game)
        if latest is None:
            await asyncio.to_thread(self._clear, home, profile)
            return "none (first session)"
        download = self._work(host) / f"restore-{user}-{game}.zip"
        with open(download, "wb") as out:
            verified = BoundedHashWriter(out, latest.size)
            reported = await self.telegram.download(user, latest.message_id, verified, latest.size)
            digest = verified.finish(reported)
            out.flush(); await asyncio.to_thread(os.fsync, out.fileno())
        actual = await asyncio.to_thread(hash_range, download, 0, latest.size, latest.size)
        if digest != latest.sha256 or actual != digest:
            raise ValueError(f"save backup {latest.message_id} does not match its recorded SHA-256")
        await asyncio.to_thread(self._install, download, home, profile)
        download.unlink()
        return "telegram"

    async def backup(self, host: HostConfig, user: int, game: str) -> SaveRecord | None:
        """Sends the current saves to Telegram (unless unchanged), then clears them from the host."""
        profile, home = self.profiles[game], host.player_home
        if home is None:
            return None
        files = await asyncio.to_thread(self._files, home, profile)
        if not files:
            return self.store.latest_save(user, game)
        pending = self.pending(host, user, game)
        digest = await asyncio.to_thread(self._bundle, files, pending)
        await asyncio.to_thread(self._clear, home, profile)
        latest = self.store.latest_save(user, game)
        if latest is not None and latest.sha256 == digest:
            pending.unlink()
            return latest
        await self._send(host, user, game, pending)
        return self.store.latest_save(user, game)

    async def _send(self, host: HostConfig, user: int, game: str, bundle: Path) -> None:
        digest = _sha256(bundle)
        stamp = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
        try:
            message_id = await self.telegram.send_file(user, bundle, f"HALLOW save {game} {stamp} sha256 {digest}")
        except Exception as error:                           # kept as pending; retried at next restore
            log.warning("save upload for %s/%s failed, kept on %s: %s", user, game, host.id, error)
            return
        self.store.add_save(user, game, message_id, digest, bundle.stat().st_size)
        bundle.unlink()
