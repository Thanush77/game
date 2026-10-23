# SPDX-License-Identifier: GPL-3.0-or-later
"""Play sessions: from the Play tap to a saved, released host.

Phases, each timestamped in seconds since Play:
  allocating -> starting_host -> preparing -> launching -> waiting_for_client
  -> streaming (<-> reconnecting) -> ending -> ended | failed

Readiness contract: Play to first real game frame under 60 s counts only for
sessions whose host was already running and whose game was already prepared.
Cold hosts and first preparations are reported separately, never hidden in it.
"""
from __future__ import annotations

import asyncio
import logging
import re
import secrets
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

from .config import Config, HostConfig
from .hosts import HostPool
from .preparation import MissingParts, PreparationError, Preparer
from .profiles import Profile
from .saves import Saves
from .store import Store
from .sunshine import SunshineError

log = logging.getLogger(__name__)
SETUP_STATES = {"queued", "allocating", "starting_host", "preparing", "launching"}
LIVE_STATES = {"waiting_for_client", "streaming", "reconnecting"}
ACTIVE_STATES = SETUP_STATES | LIVE_STATES | {"ending"}
CLIENT_EVENTS = {"pairing_started", "launch_requested", "first_frame", "stream_lost", "stream_resumed"}
FAST_START_SECONDS = 60.0
MAX_STAT_SAMPLES = 720                      # 60 minutes at one sample every 5 s
KEEP_ENDED_SECONDS = 3600.0


class SessionError(Exception):
    def __init__(self, code: str, message: str, status: int = 409):
        super().__init__(message)
        self.code = code
        self.status = status


@dataclass
class Session:
    id: str
    user: int
    game: str
    device: str
    created: float = field(default_factory=time.time)
    state: str = "allocating"
    host: str | None = None
    detail: str = ""
    error: dict | None = None
    marks: dict[str, float] = field(default_factory=dict)
    flags: dict = field(default_factory=dict)
    client: dict = field(default_factory=dict)
    stats: list[dict] = field(default_factory=list)
    last_seen: float = field(default_factory=time.monotonic)
    lost_at: float | None = None
    ended_at: float | None = None
    task: asyncio.Task | None = None

    @property
    def pairing_name(self) -> str:
        return f"hallow-{self.id}"

    def mark(self, name: str) -> None:
        self.marks.setdefault(name, round(time.time() - self.created, 3))

    def readiness(self) -> dict:
        first = self.marks.get("first_frame")
        excluded = []
        if self.flags.get("cold_host"):
            excluded.append("cold host start")
        if self.flags.get("prepared_before") is False:
            excluded.append("game was not prepared before Play")
        return {
            "play_to_first_frame_s": first,
            "counts_for_fast_start": first is not None and not excluded,
            "meets_fast_start": first is not None and not excluded and first < FAST_START_SECONDS,
            "excluded_because": excluded,
        }

    def record(self) -> dict:
        return {"id": self.id, "user": self.user, "game": self.game, "device": self.device, "created": self.created,
                "state": self.state, "host": self.host, "detail": self.detail, "error": self.error,
                "marks": self.marks, "flags": self.flags, "client": self.client, "stats": self.stats,
                "readiness": self.readiness()}


def app_definition(profile: Profile, root: Path, executable: Path) -> dict:
    return {"name": f"HALLOW {profile.game}", "cmd": subprocess.list2cmdline([str(executable), *profile.args]),
            "working-dir": str(executable.parent), "image-path": "", "output": "",
            "exclude-global-prep-cmd": False, **profile.sunshine}


class SessionManager:
    def __init__(self, config: Config, store: Store, pool: HostPool, preparer: Preparer, saves: Saves,
                 profiles: dict[str, Profile]):
        self.config = config
        self.store = store
        self.pool = pool
        self.preparer = preparer
        self.saves = saves
        self.profiles = profiles
        self.sessions: dict[str, Session] = {}
        self.exit_wait = 3.0
        self._watchdog: asyncio.Task | None = None

    # Lookups.
    def protected(self) -> set[tuple[str, int, str]]:
        return {(s.host, s.user, s.game) for s in self.sessions.values() if s.host and s.state in ACTIVE_STATES}

    def get(self, user: int, session_id: str) -> Session:
        session = self.sessions.get(session_id)
        if session is None or session.user != user:
            raise SessionError("not_found", "no such session", 404)
        return session

    def active_for(self, user: int) -> Session | None:
        return next((s for s in self.sessions.values() if s.user == user and s.state in ACTIVE_STATES), None)

    def public(self, session: Session) -> dict:
        view = {key: value for key, value in session.record().items() if key not in ("user", "stats")}
        view["pairing_name"] = session.pairing_name
        view["app"] = f"HALLOW {session.game}"
        if session.host and session.state in LIVE_STATES:
            view["stream"] = {"address": self.pool.hosts[session.host].address}
        if session.state == "queued":
            view["queue_position"] = 1 + sum(1 for s in self.sessions.values()
                                             if s.state == "queued" and s.created < session.created)
        return view

    def _save(self, session: Session) -> None:
        self.store.put_session(session.id, session.user, session.game, session.host, session.state,
                               session.created, session.record())

    # Play.
    async def start(self, user: int, game: str, device: str) -> Session:
        if game not in self.profiles:
            raise SessionError("unknown_game", f"no game profile for {game}", 404)
        if self.store.manifest(user, game) is None:
            raise SessionError("not_uploaded", f"{game} has not been uploaded", 404)
        if not re.fullmatch(r"[\w .'-]{1,64}", device):
            raise SessionError("bad_device", "device name must be 1-64 plain characters", 400)
        if not self.pool.hosts:
            raise SessionError("no_hosts", "no GPU game worker is configured; Telegram supplies storage", 503)
        current = self.active_for(user)
        if current is not None and current.game == game and current.state != "ending":
            return current                       # Play tapped again, or the app restarted
        if current is not None:
            await self.end(current, "replaced by a new Play")
        session = Session(secrets.token_hex(8), user, game, device)
        session.mark("play")
        self.sessions[session.id] = session
        session.task = asyncio.create_task(self._setup(session))
        self._save(session)
        return session

    async def _setup(self, session: Session) -> None:
        try:
            host = await self._allocate(session)
            session.state = "starting_host"
            session.flags["cold_host"] = await self.pool.power_on(host)
            session.mark("host_ready")

            manifest = self.store.manifest(session.user, session.game)
            cached = self.store.host_game(host.id, session.user, session.game)
            session.flags["prepared_before"] = bool(cached and cached.state == "ready"
                                                    and cached.digest == manifest.digest)
            session.state = "preparing"
            self._save(session)
            root = await self.preparer.ensure(host, session.user, session.game)
            session.mark("prepared")

            session.state = "launching"
            sunshine = self.pool.sunshine(host)
            await sunshine.unpair_all()           # only this session's device may connect
            session.flags["saves_from"] = await self.saves.restore(host, session.user, session.game)
            session.mark("saves_restored")
            profile = self.profiles[session.game]
            await sunshine.put_app(app_definition(profile, root, profile.executable(root)))
            self.store.touch_host_game(host.id, session.user, session.game)
            session.mark("app_ready")
            session.state = "waiting_for_client"
            session.last_seen = time.monotonic()
        except asyncio.CancelledError:
            raise
        except MissingParts as error:
            self._fail(session, error.code, str(error), parts=error.parts)
        except PreparationError as error:
            self._fail(session, error.code, str(error))
        except SunshineError as error:
            self._fail(session, "host_unavailable", str(error))
        except Exception as error:
            log.exception("session %s setup failed", session.id)
            self._fail(session, "internal", f"{type(error).__name__}: {error}")
        finally:
            self._save(session)

    async def _allocate(self, session: Session) -> HostConfig:
        while True:
            host = self.pool.acquire(session.id, session.user, session.game)
            if host is not None:
                session.host = host.id
                session.mark("allocated")
                return host
            session.state = "queued"
            await asyncio.sleep(2)

    def _fail(self, session: Session, code: str, message: str, **extra) -> None:
        session.state = "failed"
        session.error = {"code": code, "message": message, **extra}
        session.mark("failed")
        session.ended_at = time.monotonic()
        if session.host:
            self.pool.release(session.host, session.id)

    # Client calls.
    def _live(self, session: Session) -> None:
        if session.state not in LIVE_STATES:
            raise SessionError("not_ready", f"session is {session.state}")

    async def pair(self, session: Session, pin: str) -> None:
        self._live(session)
        if not re.fullmatch(r"\d{4}", pin):
            raise SessionError("bad_pin", "PIN must be 4 digits", 400)
        session.last_seen = time.monotonic()
        try:
            await self.pool.sunshine(self.pool.hosts[session.host]).approve_pairing(
                session.pairing_name, pin, self.config.pairing_timeout)
        except SunshineError as error:
            raise SessionError("pairing_failed", str(error), 502) from error
        session.mark("paired")
        self._save(session)

    def event(self, session: Session, name: str, data: dict) -> None:
        self._live(session)
        if name not in CLIENT_EVENTS:
            raise SessionError("bad_event", f"unknown event {name}", 400)
        session.last_seen = time.monotonic()
        session.mark(name)
        if name in ("first_frame", "stream_resumed"):
            session.state, session.lost_at = "streaming", None
        elif name == "stream_lost":
            session.state, session.lost_at = "reconnecting", time.monotonic()
        if data:
            session.client[name] = data
        self._save(session)

    def heartbeat(self, session: Session, stats: dict | None) -> None:
        self._live(session)
        session.last_seen = time.monotonic()
        if stats:
            session.stats.append({"t": round(time.time() - session.created, 1), **stats})
            del session.stats[:-MAX_STAT_SAMPLES]

    # End.
    async def end(self, session: Session, reason: str) -> None:
        if session.state not in ACTIVE_STATES or session.state == "ending":
            return
        setup_running = session.state in SETUP_STATES
        session.state = "ending"
        if setup_running and session.task and not session.task.done():
            session.task.cancel()
            await asyncio.gather(session.task, return_exceptions=True)
        if session.host:
            host = self.pool.hosts[session.host]
            sunshine = self.pool.sunshine(host)
            try:
                await sunshine.close_app()
                await asyncio.sleep(self.exit_wait)   # let the game finish writing before saves are collected
            except SunshineError as error:
                log.warning("session %s: closing the game failed: %s", session.id, error)
            if session.marks.get("saves_restored") is not None:
                try:
                    saved = await self.saves.backup(host, session.user, session.game)
                    session.flags["save_backup"] = saved.message_id if saved else None
                except Exception as error:
                    log.exception("session %s: save backup failed", session.id)
                    session.flags["save_backup_error"] = str(error)
            try:
                await sunshine.unpair_all()
            except SunshineError as error:
                log.warning("session %s: unpairing failed: %s", session.id, error)
            self.pool.release(session.host, session.id)
        session.state, session.detail = "ended", reason
        session.mark("ended")
        session.ended_at = time.monotonic()
        self._save(session)

    # Background supervision.
    def start_watchdog(self) -> None:
        self._watchdog = asyncio.create_task(self._watch())

    async def stop(self) -> None:
        if self._watchdog:
            self._watchdog.cancel()
        for session in list(self.sessions.values()):
            await self.end(session, "service stopping")

    async def _watch(self) -> None:
        while True:
            await asyncio.sleep(5)
            try:
                await self.check()
            except Exception:
                log.exception("watchdog")

    async def check(self) -> None:
        now = time.monotonic()
        never_connected = max(3 * self.config.pairing_timeout, 180.0)
        for session in list(self.sessions.values()):
            silent = now - session.last_seen
            if session.state == "streaming" and silent > self.config.heartbeat_timeout:
                session.state, session.lost_at = "reconnecting", now
                session.mark("stream_lost")
            elif session.state == "reconnecting" and now - (session.lost_at or now) > self.config.reconnect_grace:
                await self.end(session, "client did not come back")
            elif session.state == "waiting_for_client" and silent > never_connected:
                await self.end(session, "client never connected")
            elif session.ended_at is not None and now - session.ended_at > KEEP_ENDED_SECONDS:
                del self.sessions[session.id]
        await self.pool.stop_idle()
