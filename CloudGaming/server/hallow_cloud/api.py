# SPDX-License-Identifier: GPL-3.0-or-later
"""HTTPS JSON API for HALLOW. Every call except /v1/health needs the device
token the bot issued: `Authorization: Bearer <token>`."""
from __future__ import annotations

import json

from aiohttp import web

from .hosts import HostPool
from .manifest import ManifestError, SHA256_RE, parse
from .preparation import Preparer, missing_parts
from .sessions import SessionError, SessionManager
from .store import Store

VERSION = "0.1.0"
MAX_MANIFEST_BYTES = 32 * 1024 * 1024
USER = web.RequestKey("user", int)


def _error(status: int, code: str, message: str, **extra) -> web.Response:
    return web.json_response({"error": {"code": code, "message": message, **extra}}, status=status)


def build_app(store: Store, pool: HostPool, preparer: Preparer, sessions: SessionManager) -> web.Application:
    @web.middleware
    async def guard(request: web.Request, handler):
        if request.path != "/v1/health":
            header = request.headers.get("Authorization", "")
            user = store.user_for_token(header[7:]) if header.startswith("Bearer ") else None
            if user is None:
                return _error(401, "unauthorized", "link HALLOW with the Telegram bot first")
            request[USER] = user
        try:
            return await handler(request)
        except SessionError as error:
            return _error(error.status, error.code, str(error))
        except (ManifestError, json.JSONDecodeError) as error:
            return _error(400, "bad_request", str(error))

    async def body(request: web.Request) -> dict:
        if request.content_length and request.content_length > MAX_MANIFEST_BYTES:
            raise ManifestError("request body too large")
        data = await request.json() if request.can_read_body else {}
        if not isinstance(data, dict):
            raise ManifestError("request body must be a JSON object")
        return data

    def game_status(user: int, game: str) -> dict:
        manifest = store.manifest(user, game)
        if manifest is None:
            raise SessionError("not_uploaded", f"{game} has not been uploaded", 404)
        missing = missing_parts(manifest, store.telegram_parts(user, game))
        hosts = [{"host": cached.host, "state": cached.state if cached.digest == manifest.digest else "outdated",
                  "detail": cached.detail, "bytes_done": cached.bytes_done, "bytes_total": cached.bytes_total}
                 for cached in store.host_games(user=user) if cached.game == game]
        return {"game": game, "digest": manifest.digest, "bytes": manifest.total,
                "source_sha256": store.upload_source(user, game),
                "parts_missing": missing, "hosts": hosts,
                "ready": any(h["state"] == "ready" for h in hosts)}

    routes = web.RouteTableDef()

    @routes.get("/v1/health")
    async def health(_: web.Request):
        return web.json_response({"ok": True, "version": VERSION})

    @routes.get("/v1/me")
    async def me(request: web.Request):
        user = request[USER]
        active = sessions.active_for(user)
        return web.json_response({"user": user, "games": store.games(user),
                                  "session": sessions.public(active) if active else None})

    @routes.get("/v1/capabilities")
    async def capabilities(_: web.Request):
        # Configuration is not physical game qualification. In particular the
        # original Arena TLS client cannot consume a Sunshine GameStream session.
        return web.json_response({"version": VERSION, "storage": "telegram-mtproto-bot",
            "configured_workers": len(pool.hosts), "transport": "sunshine-gamestream",
            "profiles": sorted(sessions.profiles), "iphone_game_execution": False,
            "readiness_scope": "Configured profiles/workers only; actual title/hardware/client qualification is separate"})

    @routes.get("/v1/library")
    async def library(request: web.Request):
        user = request[USER]
        games = []
        for game in store.games(user):
            status = game_status(user, game)
            profile = sessions.profiles.get(game)
            games.append({"game": game, "title": profile.title if profile else game,
                          "supported": profile is not None, "ready": status["ready"],
                          "parts_missing": len(status["parts_missing"])})
        # Configuration/readiness is not a per-title FPS/thermal qualification.
        return web.json_response({"user": user, "configured_workers": len(pool.hosts), "games": games})

    @routes.put("/v1/games/{game}/manifest")
    async def put_manifest(request: web.Request):
        manifest = parse(await body(request))
        if manifest.game != request.match_info["game"]:
            raise ManifestError("manifest is for a different game")
        user = request[USER]
        previous = store.manifest(user, manifest.game)
        if previous and previous.digest != manifest.digest:
            active = sessions.active_for(user)
            if (active and active.game == manifest.game) or any(
                    preparer.running(host, user, manifest.game) for host in pool.hosts):
                return _error(409, "game_busy", "wait for game preparation or play to finish")
            if store.upload_source(user, manifest.game):
                return _error(409, "upload_conflict", "this game is bound to another upload inventory")
        store.put_manifest(user, manifest)
        return web.json_response(game_status(user, manifest.game))

    @routes.post("/v1/games/{game}/handoff")
    async def handoff(request: web.Request):
        data = await body(request)
        source = data.get("source_sha256")
        if not isinstance(source, str) or SHA256_RE.fullmatch(source) is None:
            raise ManifestError("invalid upload source fingerprint")
        manifest = parse(data.get("manifest"))
        if manifest.game != request.match_info["game"]:
            raise ManifestError("manifest is for a different game")
        if not store.register_upload(request[USER], manifest, source):
            return _error(409, "upload_conflict", "an existing game must keep its original upload inventory")
        return web.json_response(game_status(request[USER], manifest.game))

    @routes.get("/v1/games/{game}")
    async def get_game(request: web.Request):
        return web.json_response(game_status(request[USER], request.match_info["game"]))

    @routes.post("/v1/games/{game}/prepare")
    async def prepare(request: web.Request):
        user, game = request[USER], request.match_info["game"]
        status = game_status(user, game)
        if status["parts_missing"]:
            return _error(409, "missing_parts", "forward the missing parts to the bot first",
                          parts=status["parts_missing"])
        host = pool.preferred(user, game)
        if host is None:
            return _error(503, "no_hosts", "no GPU hosts are configured")
        try:
            await pool.power_on(host)
        except Exception as error:
            return _error(503, "host_unavailable", str(error))
        preparer.ensure(host, user, game)
        return web.json_response(game_status(user, game), status=202)

    @routes.post("/v1/sessions")
    async def start(request: web.Request):
        data = await body(request)
        session = await sessions.start(request[USER], str(data.get("game", "")), str(data.get("device", "")))
        return web.json_response(sessions.public(session), status=201)

    @routes.get("/v1/sessions/{id}")
    async def get_session(request: web.Request):
        return web.json_response(sessions.public(sessions.get(request[USER], request.match_info["id"])))

    @routes.post("/v1/sessions/{id}/pair")
    async def pair(request: web.Request):
        session = sessions.get(request[USER], request.match_info["id"])
        await sessions.pair(session, str((await body(request)).get("pin", "")))
        return web.json_response(sessions.public(session))

    @routes.post("/v1/sessions/{id}/events")
    async def event(request: web.Request):
        session = sessions.get(request[USER], request.match_info["id"])
        data = await body(request)
        sessions.event(session, str(data.pop("event", "")), data)
        return web.json_response(sessions.public(session))

    @routes.post("/v1/sessions/{id}/heartbeat")
    async def heartbeat(request: web.Request):
        session = sessions.get(request[USER], request.match_info["id"])
        sessions.heartbeat(session, (await body(request)).get("stats"))
        return web.json_response({"state": session.state})

    @routes.post("/v1/sessions/{id}/end")
    async def end(request: web.Request):
        session = sessions.get(request[USER], request.match_info["id"])
        await sessions.end(session, str((await body(request)).get("reason", "ended by player"))[:200])
        return web.json_response(sessions.public(session))

    app = web.Application(middlewares=[guard], client_max_size=MAX_MANIFEST_BYTES)
    app.add_routes(routes)
    return app
