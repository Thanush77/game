# SPDX-License-Identifier: GPL-3.0-or-later
"""What the service's Telegram bot does with incoming messages.

Linking: HALLOW sends "/hallow <nonce>" from the user's own Telegram session.
The reply carries the API address, its certificate fingerprint and a device
token, so the app needs no password and no typed server address: being able
to message from that Telegram account is the proof of identity.

Game parts: HALLOW forwards its uploaded parts from Saved Messages; their
captions say which file and byte range each one holds.
"""
from __future__ import annotations

import json
import logging
import re
import secrets
from typing import Callable

from .manifest import GAME_RE, ManifestError, clean_path
from .store import Store
from .telegram import Gateway, parse_caption

log = logging.getLogger(__name__)
LINK_RE = re.compile(r"^/hallow(?:@\w+)?\s+([A-Za-z0-9_-]{8,64})$")
LINK_PREFIX = "HALLOW-LINK "


class Bot:
    def __init__(self, store: Store, link_info: Callable[[], dict]):
        self.store = store
        self.link_info = link_info                 # {"api": url, "cert_sha256": hex or None}
        self.telegram: Gateway | None = None

    async def on_text(self, user: int, text: str) -> None:
        text = text.strip()
        if match := LINK_RE.match(text):
            token = secrets.token_urlsafe(32)
            self.store.add_token(token, user)
            reply = {"v": 1, "nonce": match[1], "token": token, **self.link_info()}
            await self.telegram.send_text(user, LINK_PREFIX + json.dumps(reply, separators=(",", ":")))
        elif text.startswith("/start"):
            await self.telegram.send_text(user, "This bot runs your HALLOW cloud games. Open HALLOW and tap "
                                                "Connect; it links this chat automatically.")

    async def on_document(self, user: int, message_id: int, caption: str, size: int) -> None:
        part = parse_caption(caption)
        try:
            valid = part is not None and GAME_RE.match(part.game) and part.size == size and clean_path(part.path)
        except ManifestError:
            valid = False
        if not valid:
            log.info("ignoring document %s from %s: %r (%d bytes)", message_id, user, caption[:80], size)
            return
        self.store.put_telegram_part(user, part.game, clean_path(part.path), part.start, size, message_id)
