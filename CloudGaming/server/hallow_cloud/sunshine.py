# SPDX-License-Identifier: GPL-3.0-or-later
"""Client for a GPU host's Sunshine configuration API (port 47990).

Matches Sunshine v2026.914.233613 (src/confighttp.cpp): HTTP basic auth;
requests without Origin/Referer headers need no CSRF token; pairing is
approved per pending request (`pairing_id`), whose name is the client's
`devicename`.
"""
from __future__ import annotations

import asyncio
import base64
import ipaddress
import json
import time
from urllib.parse import urlsplit

import aiohttp


class SunshineError(Exception):
    pass


class Sunshine:
    def __init__(self, url: str, user: str, password: str, cert_sha256: str | None = None,
                 session: aiohttp.ClientSession | None = None):
        parsed = urlsplit(url)
        if (parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username is not None
                or parsed.password is not None or parsed.query or parsed.fragment or parsed.path not in {"", "/"}):
            raise ValueError("Sunshine URL must be an HTTP(S) host without credentials, path or query")
        if parsed.scheme == "http":
            try:
                loopback = ipaddress.ip_address(parsed.hostname).is_loopback
            except ValueError:
                loopback = parsed.hostname == "localhost"
            if not loopback:
                raise ValueError("Remote Sunshine configuration requires HTTPS")
        self.url = url.rstrip("/")
        self._auth = {"Authorization": "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()}
        # Self-signed workers require an operator-provisioned SHA256 pin.
        # Without a pin use normal CA/hostname validation, never ssl=False.
        self._ssl = aiohttp.Fingerprint(bytes.fromhex(cert_sha256.replace(":", ""))) if cert_sha256 else True
        self._session = session
        self._owned = session is None

    async def _http(self) -> aiohttp.ClientSession:
        if self._session is None:
            self._session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15))
        return self._session

    async def close(self) -> None:
        if self._owned and self._session is not None:
            await self._session.close()

    async def _call(self, method: str, path: str, body: dict | None = None) -> dict:
        http = await self._http()
        try:
            async with http.request(method, self.url + path, json=body, headers=self._auth,
                                    ssl=self._ssl, allow_redirects=False) as reply:
                if reply.status != 200:
                    raise SunshineError(f"{method} {path}: HTTP {reply.status}")
                data = bytearray()
                async for chunk in reply.content.iter_chunked(65536):
                    if len(data) + len(chunk) > 1_048_576:
                        raise SunshineError("Sunshine response exceeds size limit")
                    data.extend(chunk)
                value = json.loads(data) if data else {}
                if not isinstance(value, dict):
                    raise SunshineError("Sunshine returned an invalid response")
                return value
        except (aiohttp.ClientError, TimeoutError, ValueError) as error:
            # Never include remote error bodies, request URLs or auth material.
            raise SunshineError(f"{method} {path}: {type(error).__name__}") from error

    async def reachable(self) -> bool:
        try:
            await self._call("GET", "/api/apps")
            return True
        except SunshineError:
            return False

    async def wait_reachable(self, timeout: float) -> None:
        deadline = time.monotonic() + timeout
        while not await self.reachable():
            if time.monotonic() > deadline:
                raise SunshineError(f"Sunshine at {self.url} did not answer within {timeout:.0f} s")
            await asyncio.sleep(2)

    async def apps(self) -> list[dict]:
        return (await self._call("GET", "/api/apps")).get("apps", [])

    async def put_app(self, app: dict) -> None:
        """Adds the app, or replaces the existing one with the same name."""
        index = next((i for i, existing in enumerate(await self.apps()) if existing.get("name") == app["name"]), -1)
        await self._call("POST", "/api/apps", {"prep-cmd": [], "detached": [], **app, "index": index})

    async def close_app(self) -> None:
        await self._call("POST", "/api/apps/close")

    async def pending_pairings(self) -> list[dict]:
        return (await self._call("GET", "/api/pin")).get("pairings", [])

    async def approve_pairing(self, device_name: str, pin: str, timeout: float) -> None:
        """Waits for the named device's pairing request, then enters its PIN."""
        deadline = time.monotonic() + timeout
        while True:
            for pending in await self.pending_pairings():
                if pending.get("name") == device_name:
                    reply = await self._call("POST", "/api/pin",
                                             {"pairing_id": pending["id"], "pin": pin, "name": device_name})
                    if reply.get("status") is not True:
                        raise SunshineError(f"Sunshine refused the PIN for {device_name}")
                    return
            if time.monotonic() > deadline:
                raise SunshineError(f"no pairing request from {device_name} within {timeout:.0f} s")
            await asyncio.sleep(0.5)

    async def clients(self) -> list[dict]:
        return (await self._call("GET", "/api/clients/list")).get("named_certs", [])

    async def unpair_all(self) -> None:
        await self._call("POST", "/api/clients/unpair-all")
