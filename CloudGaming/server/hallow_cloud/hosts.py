# SPDX-License-Identifier: GPL-3.0-or-later
"""GPU hosts: exclusive allocation, power, and their Sunshine clients.

Sunshine streams one session per machine, so a host belongs to one session at a
time. Allocation prefers a host where the user's current game is already
prepared, then one with the most of it downloaded.
"""
from __future__ import annotations

import asyncio
import logging
import time

from .config import HostConfig
from .store import Store
from .sunshine import Sunshine

log = logging.getLogger(__name__)
BOOT_TIMEOUT = 600.0


class HostPool:
    def __init__(self, hosts: tuple[HostConfig, ...], store: Store):
        self.hosts = {host.id: host for host in hosts}
        self.store = store
        self.busy: dict[str, str] = {}                    # host id -> session id
        self.idle_since: dict[str, float] = {host.id: time.monotonic() for host in hosts}
        self.powered_off: set[str] = set()
        self._sunshine: dict[str, Sunshine] = {}

    def sunshine(self, host: HostConfig) -> Sunshine:
        if host.id not in self._sunshine:
            self._sunshine[host.id] = Sunshine(host.sunshine_url, host.sunshine_user, host.sunshine_password,
                                               host.sunshine_cert_sha256)
        return self._sunshine[host.id]

    async def close(self) -> None:
        for client in self._sunshine.values():
            await client.close()

    def _rank(self, host: HostConfig, user: int, game: str) -> tuple[int, int]:
        manifest = self.store.manifest(user, game)
        cached = self.store.host_game(host.id, user, game)
        if manifest is None or cached is None or cached.digest != manifest.digest:
            return (2, 0)
        return (0, 0) if cached.state == "ready" else (1, -cached.bytes_done)

    def preferred(self, user: int, game: str) -> HostConfig | None:
        """Where this user's game should be prepared ahead of Play (busy hosts allowed)."""
        return min(self.hosts.values(), key=lambda h: self._rank(h, user, game), default=None)

    def acquire(self, session_id: str, user: int, game: str) -> HostConfig | None:
        free = [host for host in self.hosts.values() if host.id not in self.busy]
        if not free:
            return None
        host = min(free, key=lambda h: self._rank(h, user, game))
        self.busy[host.id] = session_id
        return host

    def release(self, host_id: str, session_id: str) -> None:
        if self.busy.get(host_id) == session_id:
            del self.busy[host_id]
            self.idle_since[host_id] = time.monotonic()

    async def _command(self, host: HostConfig, command: tuple[str, ...]) -> None:
        process = await asyncio.create_subprocess_exec(*command, stdout=asyncio.subprocess.PIPE,
                                                       stderr=asyncio.subprocess.STDOUT)
        output, _ = await process.communicate()
        if process.returncode != 0:
            raise RuntimeError(f"{host.id}: {command[0]} exited {process.returncode}: {output.decode()[-300:]}")

    async def power_on(self, host: HostConfig) -> bool:
        """Makes sure the host's Sunshine answers. Returns True for a cold start."""
        sunshine = self.sunshine(host)
        if await sunshine.reachable():
            self.powered_off.discard(host.id)
            return False
        if host.start_command:
            log.info("starting host %s", host.id)
            await self._command(host, host.start_command)
        await sunshine.wait_reachable(BOOT_TIMEOUT if host.start_command else 30)
        self.powered_off.discard(host.id)
        return True

    async def stop_idle(self) -> None:
        """Powers off hosts that can be powered on again and have sat unused for long enough."""
        now = time.monotonic()
        for host in self.hosts.values():
            if (host.stop_command and host.id not in self.busy and host.id not in self.powered_off
                    and now - self.idle_since[host.id] >= host.idle_stop_seconds):
                try:
                    await self._command(host, host.stop_command)
                    self.powered_off.add(host.id)
                    log.info("stopped idle host %s", host.id)
                except Exception as error:
                    log.warning("could not stop idle host %s: %s", host.id, error)
