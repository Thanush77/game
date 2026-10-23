# SPDX-License-Identifier: GPL-3.0-or-later
"""In-memory stand-ins for Telegram and Sunshine."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import secrets
from pathlib import Path

from aiohttp import web
from aiohttp.test_utils import TestServer


class FakeTelegram:
    """Messages in each user's chat with the bot."""

    def __init__(self):
        self.messages: dict[tuple[int, int], tuple[bytes, str]] = {}
        self.texts: list[tuple[int, str]] = []
        self.next_id = 100
        self.downloads = 0
        self.fail_sends = False
        self.corrupt: set[int] = set()

    def add(self, user: int, data: bytes, caption: str = "") -> int:
        self.next_id += 1
        self.messages[(user, self.next_id)] = (data, caption)
        return self.next_id

    async def send_text(self, user: int, text: str) -> int:
        self.texts.append((user, text))
        return self.add(user, b"", text)

    async def send_file(self, user: int, path: Path, caption: str) -> int:
        if self.fail_sends:
            raise ConnectionError("Telegram unreachable")
        return self.add(user, path.read_bytes(), caption)

    async def download(self, user, message_id, out, size, on_bytes=None) -> str:
        from hallow_cloud.telegram import PartUnavailable
        data, _ = self.messages.get((user, message_id), (None, ""))
        if data is None or len(data) != size:
            raise PartUnavailable(f"message {message_id} missing")
        if message_id in self.corrupt:
            data = bytes([data[0] ^ 1]) + data[1:]
        self.downloads += 1
        for start in range(0, len(data), 7):          # several chunks, like real downloads
            out.write(data[start:start + 7])
            if on_bytes:
                on_bytes(len(data[start:start + 7]))
            await asyncio.sleep(0)
        return hashlib.sha256(data).hexdigest()


class FakeSunshine:
    """The parts of Sunshine's configuration API the service uses."""

    def __init__(self, user: str = "hallow", password: str = "secret"):
        self.auth = "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()
        self.apps: list[dict] = []
        self.pending: list[dict] = []
        self.clients: list[dict] = []
        self.closed = 0
        self.unpaired = 0
        app = web.Application(middlewares=[self._check])
        app.add_routes([
            web.get("/api/apps", self._apps), web.post("/api/apps", self._save_app),
            web.post("/api/apps/close", self._close), web.get("/api/pin", self._pending),
            web.post("/api/pin", self._pin), web.get("/api/clients/list", self._clients),
            web.post("/api/clients/unpair-all", self._unpair_all)])
        self.server = TestServer(app)

    @property
    def url(self) -> str:
        return str(self.server.make_url("")).rstrip("/")

    def request_pairing(self, device_name: str) -> None:
        """What a Moonlight-protocol client's getservercert request causes."""
        self.pending.append({"id": secrets.token_hex(16), "name": device_name, "address": "198.51.100.7"})

    @web.middleware
    async def _check(self, request, handler):
        if request.headers.get("Authorization") != self.auth:
            return web.Response(status=401)
        return await handler(request)

    async def _apps(self, _):
        return web.json_response({"apps": self.apps, "env": {}})

    async def _save_app(self, request):
        app = await request.json()
        index = app.pop("index")
        if index == -1:
            self.apps.append(app)
        else:
            self.apps[index] = app
        self.apps.sort(key=lambda a: a["name"])
        return web.json_response({"status": True})

    async def _close(self, _):
        self.closed += 1
        return web.json_response({"status": True})

    async def _pending(self, _):
        return web.json_response({"pairings": self.pending})

    async def _pin(self, request):
        body = await request.json()
        match = next((p for p in self.pending if p["id"] == body["pairing_id"]), None)
        if match is None or len(body["pin"]) != 4:
            return web.json_response({"status": False})
        self.pending.remove(match)
        self.clients.append({"name": body["name"], "uuid": secrets.token_hex(8)})
        return web.json_response({"status": True})

    async def _clients(self, _):
        return web.json_response({"named_certs": self.clients, "status": True})

    async def _unpair_all(self, _):
        self.unpaired += 1
        self.clients.clear()
        return web.json_response({"status": True})
