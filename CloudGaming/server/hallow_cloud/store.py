# SPDX-License-Identifier: GPL-3.0-or-later
"""Durable service state in one SQLite file."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from .manifest import Manifest, parse

SCHEMA = """
CREATE TABLE IF NOT EXISTS tokens(token_sha256 TEXT PRIMARY KEY, user INTEGER NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS telegram_parts(
    user INTEGER, game TEXT, path TEXT, offset INTEGER, size INTEGER, message_id INTEGER, sha256 TEXT, received REAL,
    PRIMARY KEY(user, game, path, offset));
CREATE TABLE IF NOT EXISTS games(user INTEGER, game TEXT, manifest TEXT, digest TEXT, updated REAL,
    PRIMARY KEY(user, game));
CREATE TABLE IF NOT EXISTS upload_sources(user INTEGER, game TEXT, source_sha256 TEXT,
    PRIMARY KEY(user, game));
CREATE TABLE IF NOT EXISTS host_games(
    host TEXT, user INTEGER, game TEXT, digest TEXT, state TEXT, detail TEXT,
    bytes_done INTEGER, bytes_total INTEGER, updated REAL, last_used REAL,
    PRIMARY KEY(host, user, game));
CREATE TABLE IF NOT EXISTS host_parts(
    host TEXT, user INTEGER, game TEXT, path TEXT, offset INTEGER, size INTEGER, message_id INTEGER, sha256 TEXT,
    PRIMARY KEY(host, user, game, path, offset));
CREATE TABLE IF NOT EXISTS saves(user INTEGER, game TEXT, message_id INTEGER, sha256 TEXT, size INTEGER, created REAL);
CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, user INTEGER, game TEXT, host TEXT, state TEXT,
    created REAL, record TEXT);
"""


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@dataclass(frozen=True)
class TelegramPart:
    size: int
    message_id: int
    sha256: str | None


@dataclass(frozen=True)
class HostPart:
    size: int
    message_id: int
    sha256: str


@dataclass(frozen=True)
class HostGame:
    host: str
    user: int
    game: str
    digest: str
    state: str
    detail: str
    bytes_done: int
    bytes_total: int
    last_used: float


@dataclass(frozen=True)
class SaveRecord:
    message_id: int
    sha256: str
    size: int
    created: float


class Store:
    def __init__(self, file: Path | str):
        if file != ":memory:":
            Path(file).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(file), check_same_thread=False, isolation_level=None)
        self._lock = threading.Lock()
        with self._lock:
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.executescript(SCHEMA)

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def _run(self, sql: str, args=()) -> list[tuple]:
        with self._lock:
            return self._db.execute(sql, args).fetchall()

    # Users are Telegram user ids; a token is issued per linked device.
    def add_token(self, token: str, user: int) -> None:
        self._run("INSERT INTO tokens VALUES(?,?,?)", (token_hash(token), user, time.time()))

    def user_for_token(self, token: str) -> int | None:
        rows = self._run("SELECT user FROM tokens WHERE token_sha256=?", (token_hash(token),))
        return rows[0][0] if rows else None

    # Parts the bot has received (forwarded from the user's Saved Messages).
    def put_telegram_part(self, user: int, game: str, path: str, offset: int, size: int, message_id: int) -> None:
        self._run("INSERT OR REPLACE INTO telegram_parts VALUES(?,?,?,?,?,?,NULL,?)",
                  (user, game, path, offset, size, message_id, time.time()))

    def telegram_parts(self, user: int, game: str) -> dict[tuple[str, int], TelegramPart]:
        rows = self._run("SELECT path, offset, size, message_id, sha256 FROM telegram_parts WHERE user=? AND game=?",
                         (user, game))
        return {(r[0], r[1]): TelegramPart(r[2], r[3], r[4]) for r in rows}

    def set_part_hash(self, user: int, game: str, path: str, offset: int, message_id: int, sha256: str) -> None:
        """First download of a part fixes its hash; later downloads must match it."""
        self._run("UPDATE telegram_parts SET sha256=? WHERE user=? AND game=? AND path=? AND offset=? "
                  "AND message_id=? AND sha256 IS NULL", (sha256, user, game, path, offset, message_id))

    # Manifests.
    def upload_source(self, user: int, game: str) -> str | None:
        rows = self._run("SELECT source_sha256 FROM upload_sources WHERE user=? AND game=?", (user, game))
        return rows[0][0] if rows else None

    def register_upload(self, user: int, manifest: Manifest, source_sha256: str) -> bool:
        """Bind one exact Saved Messages inventory, or resume that same inventory.

        Refuse ambiguous legacy entries instead of adopting same-sized documents
        from a different upload. No original Telegram messages are changed.
        """
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                previous = self._db.execute("SELECT digest FROM games WHERE user=? AND game=?",
                                            (user, manifest.game)).fetchone()
                source = self._db.execute("SELECT source_sha256 FROM upload_sources WHERE user=? AND game=?",
                                          (user, manifest.game)).fetchone()
                parts = self._db.execute("SELECT 1 FROM telegram_parts WHERE user=? AND game=? LIMIT 1",
                                         (user, manifest.game)).fetchone()
                if previous:
                    accepted = previous[0] == manifest.digest and source is not None and source[0] == source_sha256
                elif source or parts:
                    accepted = False
                else:
                    self._db.execute("INSERT INTO games VALUES(?,?,?,?,?)",
                                     (user, manifest.game, json.dumps(manifest.canonical()), manifest.digest, time.time()))
                    self._db.execute("INSERT INTO upload_sources VALUES(?,?,?)", (user, manifest.game, source_sha256))
                    accepted = True
                self._db.execute("COMMIT")
                return accepted
            except BaseException:
                self._db.execute("ROLLBACK")
                raise

    def put_manifest(self, user: int, manifest: Manifest) -> None:
        self._run("INSERT OR REPLACE INTO games VALUES(?,?,?,?,?)",
                  (user, manifest.game, json.dumps(manifest.canonical()), manifest.digest, time.time()))

    def manifest(self, user: int, game: str) -> Manifest | None:
        rows = self._run("SELECT manifest FROM games WHERE user=? AND game=?", (user, game))
        return parse(json.loads(rows[0][0])) if rows else None

    def games(self, user: int) -> list[str]:
        return [r[0] for r in self._run("SELECT game FROM games WHERE user=? ORDER BY game", (user,))]

    # Prepared copies on GPU hosts.
    def set_host_game(self, host: str, user: int, game: str, digest: str, state: str, detail: str = "",
                      bytes_done: int = 0, bytes_total: int = 0) -> None:
        now = time.time()
        self._run("INSERT INTO host_games VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(host, user, game) DO UPDATE SET "
                  "digest=excluded.digest, state=excluded.state, detail=excluded.detail, "
                  "bytes_done=excluded.bytes_done, bytes_total=excluded.bytes_total, updated=excluded.updated",
                  (host, user, game, digest, state, detail, bytes_done, bytes_total, now, now))

    def set_host_progress(self, host: str, user: int, game: str, bytes_done: int) -> None:
        self._run("UPDATE host_games SET bytes_done=?, updated=? WHERE host=? AND user=? AND game=?",
                  (bytes_done, time.time(), host, user, game))

    def touch_host_game(self, host: str, user: int, game: str) -> None:
        self._run("UPDATE host_games SET last_used=? WHERE host=? AND user=? AND game=?",
                  (time.time(), host, user, game))

    def host_game(self, host: str, user: int, game: str) -> HostGame | None:
        rows = self._run("SELECT host, user, game, digest, state, detail, bytes_done, bytes_total, last_used "
                         "FROM host_games WHERE host=? AND user=? AND game=?", (host, user, game))
        return HostGame(*rows[0]) if rows else None

    def host_games(self, host: str | None = None, user: int | None = None) -> list[HostGame]:
        rows = self._run("SELECT host, user, game, digest, state, detail, bytes_done, bytes_total, last_used "
                         "FROM host_games WHERE (?1 IS NULL OR host=?1) AND (?2 IS NULL OR user=?2) "
                         "ORDER BY last_used", (host, user))
        return [HostGame(*r) for r in rows]

    def drop_host_game(self, host: str, user: int, game: str) -> None:
        self._run("DELETE FROM host_games WHERE host=? AND user=? AND game=?", (host, user, game))
        self._run("DELETE FROM host_parts WHERE host=? AND user=? AND game=?", (host, user, game))

    def host_parts(self, host: str, user: int, game: str) -> dict[tuple[str, int], HostPart]:
        rows = self._run("SELECT path, offset, size, message_id, sha256 FROM host_parts "
                         "WHERE host=? AND user=? AND game=?", (host, user, game))
        return {(r[0], r[1]): HostPart(r[2], r[3], r[4]) for r in rows}

    def put_host_part(self, host: str, user: int, game: str, path: str, offset: int, size: int,
                      message_id: int, sha256: str) -> None:
        self._run("INSERT OR REPLACE INTO host_parts VALUES(?,?,?,?,?,?,?,?)",
                  (host, user, game, path, offset, size, message_id, sha256))

    # Save backups the bot has sent to the user.
    def add_save(self, user: int, game: str, message_id: int, sha256: str, size: int) -> None:
        self._run("INSERT INTO saves VALUES(?,?,?,?,?,?)", (user, game, message_id, sha256, size, time.time()))

    def latest_save(self, user: int, game: str) -> SaveRecord | None:
        rows = self._run("SELECT message_id, sha256, size, created FROM saves WHERE user=? AND game=? "
                         "ORDER BY created DESC, rowid DESC LIMIT 1", (user, game))
        return SaveRecord(*rows[0]) if rows else None

    # Session records, kept for measurement after a session ends.
    def put_session(self, session_id: str, user: int, game: str, host: str | None, state: str, created: float,
                    record: dict) -> None:
        self._run("INSERT OR REPLACE INTO sessions VALUES(?,?,?,?,?,?,?)",
                  (session_id, user, game, host, state, created, json.dumps(record)))

    def sessions(self, user: int | None = None) -> list[dict]:
        rows = self._run("SELECT record FROM sessions WHERE ?1 IS NULL OR user=?1 ORDER BY created", (user,))
        return [json.loads(r[0]) for r in rows]
