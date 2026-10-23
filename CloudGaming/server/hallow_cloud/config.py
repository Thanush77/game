# SPDX-License-Identifier: GPL-3.0-or-later
"""Service configuration, read from a TOML file.

Secrets can stay out of the file: the bot token comes from HALLOW_BOT_TOKEN
and each host's Sunshine password from HALLOW_SUNSHINE_PASSWORD_<HOST ID>.
Relative paths are resolved against the configuration file's folder.
"""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

GIB = 1024 ** 3


@dataclass(frozen=True)
class TelegramConfig:
    api_id: int
    api_hash: str
    bot_token: str
    session: Path


@dataclass(frozen=True)
class HostConfig:
    id: str
    address: str                           # what HALLOW connects to for the stream
    cache_root: Path
    sunshine_url: str = "https://127.0.0.1:47990"
    sunshine_user: str = "hallow"
    sunshine_password: str = ""
    sunshine_cert_sha256: str | None = None
    player_home: Path | None = None        # profile folder of the account the game runs in
    start_command: tuple[str, ...] = ()    # optional: powers on a cloud machine
    stop_command: tuple[str, ...] = ()
    idle_stop_seconds: float = 600.0      # run stop_command after this long without a session
    cache_reserve_bytes: int = 20 * GIB


@dataclass(frozen=True)
class ApiConfig:
    bind: str = "0.0.0.0"
    port: int = 8443
    public_url: str = ""
    tls_cert: Path | None = None
    tls_key: Path | None = None


@dataclass(frozen=True)
class Config:
    data_dir: Path
    api: ApiConfig
    telegram: TelegramConfig | None
    hosts: tuple[HostConfig, ...]
    profiles_dir: Path
    prepare_parallel: int = 4
    heartbeat_timeout: float = 20.0
    reconnect_grace: float = 120.0
    pairing_timeout: float = 60.0


def _path(base: Path, value: str | None) -> Path | None:
    if not value:
        return None
    path = Path(os.path.expandvars(value)).expanduser()
    return path if path.is_absolute() else base / path


def load(file: Path) -> Config:
    base = file.resolve().parent
    raw = tomllib.loads(file.read_text(encoding="utf-8"))
    service = raw.get("service", {})

    api_raw = raw.get("api", {})
    api = ApiConfig(
        bind=api_raw.get("bind", "0.0.0.0"),
        port=int(api_raw.get("port", 8443)),
        public_url=api_raw.get("public_url", ""),
        tls_cert=_path(base, api_raw.get("tls_cert")),
        tls_key=_path(base, api_raw.get("tls_key")),
    )

    telegram = None
    if tg := raw.get("telegram"):
        token = os.environ.get("HALLOW_BOT_TOKEN") or tg.get("bot_token", "")
        if not token:
            raise ValueError("telegram.bot_token or HALLOW_BOT_TOKEN is required")
        telegram = TelegramConfig(int(tg["api_id"]), tg["api_hash"], token,
                                  _path(base, tg.get("session", "data/bot.session")))

    hosts = []
    for entry in raw.get("hosts", []):
        host_id = entry["id"]
        password = (os.environ.get(f"HALLOW_SUNSHINE_PASSWORD_{host_id.upper().replace('-', '_')}")
                    or entry.get("sunshine_password", ""))
        hosts.append(HostConfig(
            id=host_id,
            address=entry["address"],
            cache_root=_path(base, entry["cache_root"]),
            sunshine_url=entry.get("sunshine_url", "https://127.0.0.1:47990"),
            sunshine_user=entry.get("sunshine_user", "hallow"),
            sunshine_password=password,
            sunshine_cert_sha256=entry.get("sunshine_cert_sha256"),
            player_home=_path(base, entry.get("player_home")),
            start_command=tuple(entry.get("start_command", ())),
            stop_command=tuple(entry.get("stop_command", ())),
            idle_stop_seconds=float(entry.get("idle_stop_minutes", 10) * 60),
            cache_reserve_bytes=int(entry.get("cache_reserve_gib", 20) * GIB),
        ))
    if len({h.id for h in hosts}) != len(hosts):
        raise ValueError("host ids must be unique")

    return Config(
        data_dir=_path(base, service.get("data_dir", "data")),
        api=api,
        telegram=telegram,
        hosts=tuple(hosts),
        profiles_dir=_path(base, service.get("profiles_dir")) or Path(__file__).resolve().parent.parent / "profiles",
        prepare_parallel=int(service.get("prepare_parallel", 4)),
        heartbeat_timeout=float(service.get("heartbeat_timeout", 20)),
        reconnect_grace=float(service.get("reconnect_grace", 120)),
        pairing_timeout=float(service.get("pairing_timeout", 60)),
    )
