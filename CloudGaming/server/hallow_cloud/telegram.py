# SPDX-License-Identifier: GPL-3.0-or-later
"""Telegram access, used only by the service's own bot.

Users never hand their Telegram login to the server. HALLOW forwards the game
parts from the user's Saved Messages to the bot, server side and without
re-uploading, and the bot downloads its copies. The bot token stays in this
service, outside the game's execution environment.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Awaitable, BinaryIO, Callable, Protocol

# Written by TelegramGameStore.swift: "PC Games GTA5 x64a.rpf part 1 bytes 0-123".
CAPTION_RE = re.compile(r"^PC Games (?P<game>\S+) (?P<path>.+) part (?P<part>\d+) bytes (?P<start>\d+)-(?P<end>\d+)$")
REQUEST_BYTES = 512 * 1024


class PartUnavailable(Exception):
    pass


@dataclass(frozen=True)
class PartCaption:
    game: str
    path: str
    start: int
    end: int

    @property
    def size(self) -> int:
        return self.end - self.start


def parse_caption(text: str) -> PartCaption | None:
    match = CAPTION_RE.match(text.strip())
    if not match:
        return None
    start, end = int(match["start"]), int(match["end"])
    return PartCaption(match["game"], match["path"], start, end) if end > start else None


class Gateway(Protocol):
    async def send_text(self, user: int, text: str) -> int: ...

    async def send_file(self, user: int, path: Path, caption: str) -> int: ...

    async def download(self, user: int, message_id: int, out: BinaryIO, size: int,
                       on_bytes: Callable[[int], None] | None = None) -> str:
        """Writes the document's bytes to `out`; returns their SHA-256."""


TextHandler = Callable[[int, str], Awaitable[None]]
DocumentHandler = Callable[[int, int, str, int], Awaitable[None]]


class TelethonGateway:
    """The bot, through Telethon (MTProto: 2000 MiB documents, unlike the 20 MB Bot API limit)."""

    def __init__(self, api_id: int, api_hash: str, bot_token: str, session: Path,
                 on_text: TextHandler, on_document: DocumentHandler):
        from telethon import TelegramClient, events

        session.parent.mkdir(parents=True, exist_ok=True)
        self._token = bot_token
        self.client = TelegramClient(str(session), api_id, api_hash)

        @self.client.on(events.NewMessage(incoming=True))
        async def _incoming(event):
            if not event.is_private:
                return
            message = event.message
            if message.document is not None:
                await on_document(event.sender_id, message.id, message.message or "", message.document.size)
            elif message.message:
                await on_text(event.sender_id, message.message)

    async def start(self) -> None:
        await self.client.start(bot_token=self._token)

    async def stop(self) -> None:
        await self.client.disconnect()

    async def send_text(self, user: int, text: str) -> int:
        return (await self.client.send_message(user, text)).id

    async def send_file(self, user: int, path: Path, caption: str) -> int:
        return (await self.client.send_file(user, str(path), caption=caption, force_document=True)).id

    async def download(self, user: int, message_id: int, out: BinaryIO, size: int,
                       on_bytes: Callable[[int], None] | None = None) -> str:
        message = await self.client.get_messages(user, ids=message_id)
        if message is None or message.document is None or message.document.size != size:
            raise PartUnavailable(f"message {message_id} is missing or has a different size")
        digest, written = hashlib.sha256(), 0
        async for chunk in self.client.iter_download(message.document, request_size=REQUEST_BYTES):
            out.write(chunk)
            digest.update(chunk)
            written += len(chunk)
            if on_bytes:
                on_bytes(len(chunk))
        if written != size:
            raise PartUnavailable(f"message {message_id}: received {written} of {size} bytes")
        return digest.hexdigest()
