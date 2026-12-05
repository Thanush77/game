# SPDX-License-Identifier: GPL-3.0-or-later
"""Own-Saved-Messages catalog qualification over an existing MTProto client.

Engineering transport only; it does not replace the app's TDLib transport.
Game originals are only queried for metadata. Only small catalog documents are
downloaded, and publication always addresses the client's own ``me`` peer.
"""
from __future__ import annotations

from dataclasses import dataclass
import io

from .catalog import CatalogCommit, FILENAME, MAX_COMMIT, select_commits
from .manifest import ManifestError
from .saved_upload import SavedMessagesGateway
from .telegram import PartUnavailable


@dataclass(frozen=True)
class CatalogRecovery:
    commits: list[CatalogCommit]
    rejected: int
    conflicts: int
    truncated: bool


class OwnSavedCatalog:
    def __init__(self, client, owner: int):
        self.client, self.owner = client, owner
        self.sent = self.uploaded_bytes = self.metadata_downloaded_bytes = 0

    async def account(self):
        me = await self.client.get_me()
        if (type(self.owner) is not int or self.owner <= 0 or me is None
                or getattr(me, "id", None) != self.owner or getattr(me, "bot", True)):
            raise PartUnavailable("catalog session does not own Saved Messages")

    def candidate(self, message):
        if (message is None or type(getattr(message, "id", None)) is not int
                or not 0 < message.id < 1 << 31
                or getattr(message, "chat_id", None) != self.owner
                or getattr(message, "sender_id", None) != self.owner
                or getattr(message, "out", False) is not True
                or getattr(message, "fwd_from", None) is not None):
            return None
        text = getattr(message, "message", None)
        doc = getattr(message, "document", None)
        if (not isinstance(text, str) or not text.startswith("HALLOW-CATALOG v1 ")
                or doc is None or type(getattr(doc, "size", None)) is not int
                or not 0 < doc.size <= MAX_COMMIT):
            return None
        names = [getattr(a, "file_name", None) for a in getattr(doc, "attributes", [])
                 if getattr(a, "file_name", None) is not None]
        return doc if names == [FILENAME] else None

    async def read(self, message):
        await self.account()
        document = self.candidate(message)
        if document is None:
            raise ManifestError("not an owned catalog document")
        body = bytearray()
        async for chunk in self.client.iter_download(document, request_size=65_536):
            if not isinstance(chunk, bytes) or len(chunk) > document.size - len(body):
                raise ManifestError("catalog download exceeds declared size")
            body.extend(chunk)
            self.metadata_downloaded_bytes += len(chunk)
        if len(body) != document.size:
            raise ManifestError("catalog download is incomplete")
        result = CatalogCommit.read(bytes(body), self.owner)
        if message.message != result.caption:
            raise ManifestError("catalog caption/body disagreement")
        await self.account()
        return result

    async def find(self, commit: CatalogCommit):
        await self.account()
        if commit.owner != self.owner:
            raise PartUnavailable("catalog belongs to another account")
        messages = await self.client.get_messages(self.owner,
            search="HALLOW-CATALOG " + commit.upload_id, limit=20)
        if not isinstance(messages, (list, tuple)) or len(messages) > 20:
            raise ManifestError("invalid catalog search page")
        match = None
        for message in messages:
            if self.candidate(message) is None:
                continue
            found = await self.read(message)
            if found.upload_id == commit.upload_id:
                if found.data != commit.data:
                    raise ManifestError("conflicting catalog upload identity")
                match = message.id
        await self.account()
        return match

    async def publish(self, commit: CatalogCommit):
        if commit.owner != self.owner:
            raise PartUnavailable("catalog belongs to another account")
        await SavedMessagesGateway(self.client, commit.saved).validate_documents()
        existing = await self.find(commit)
        if existing is not None:
            return existing, True
        await self.account()
        file = io.BytesIO(commit.data)
        file.name = FILENAME
        # Never accepts a recipient from an inventory or command-line argument.
        message = await self.client.send_file("me", file, caption=commit.caption,
            force_document=True, mime_type="application/json", parse_mode=None, silent=True)
        self.sent += 1
        self.uploaded_bytes += len(commit.data)
        await self.account()
        if message is None or type(getattr(message, "id", None)) is not int or message.id <= 0:
            raise ManifestError("no final catalog message acknowledgement")
        final = await self.client.get_messages(self.owner, ids=message.id)
        found = await self.read(final)
        if found.data != commit.data:
            raise ManifestError("catalog server readback disagrees")
        return final.id, False

    async def recover(self):
        """Fresh-client discovery needs only the signed-in account, not a manifest."""
        await self.account()
        values, seen, offset, rejected, bytes_read, source_count = [], set(), 0, 0, 0, 0
        truncated = True
        for _ in range(10):
            await self.account()
            page = await self.client.get_messages(self.owner, search="HALLOW-CATALOG",
                                                  limit=20, offset_id=offset)
            if not isinstance(page, (list, tuple)) or len(page) > 20:
                raise ManifestError("invalid catalog recovery page")
            for message in page:
                message_id = getattr(message, "id", None)
                if (type(message_id) is not int or not 0 < message_id < 1 << 31
                        or message_id in seen or offset and message_id >= offset):
                    raise ManifestError("catalog recovery cursor did not progress")
                seen.add(message_id)
                document = self.candidate(message)
                if document is None:
                    rejected += 1
                    continue
                if bytes_read + document.size > 16_777_216:
                    return await self.snapshot(values, rejected, True)
                bytes_read += document.size
                try:
                    commit = await self.read(message)
                    if source_count + len(commit.saved.parts) > 4096:
                        return await self.snapshot(values, rejected, True)
                    source_count += len(commit.saved.parts)
                    await SavedMessagesGateway(self.client, commit.saved).validate_documents()
                    values.append(commit)
                except (ManifestError, PartUnavailable):
                    await self.account()
                    rejected += 1
            if len(page) < 20:
                truncated = False
                break
            next_offset = min(m.id for m in page)
            if offset and next_offset >= offset:
                raise ManifestError("catalog recovery cursor did not progress")
            offset = next_offset
        return await self.snapshot(values, rejected, truncated)

    async def snapshot(self, values, rejected, truncated):
        await self.account()
        selected, conflicts = select_commits(values)
        return CatalogRecovery(selected, rejected, conflicts, truncated)
