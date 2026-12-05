# SPDX-License-Identifier: GPL-3.0-or-later
import copy
import json
from types import SimpleNamespace as Object
import unittest

from hallow_cloud.catalog import CatalogCommit, FILENAME
from hallow_cloud.catalog_telegram import OwnSavedCatalog
from hallow_cloud.manifest import ManifestError
from hallow_cloud.telegram import PartUnavailable
from .test_saved_upload import fixture


class Remote:
    def __init__(self):
        raw, self.parts, _ = fixture(hashes=False)
        self.commit = CatalogCommit.create(json.dumps(raw).encode(), 42)
        self.catalogs = {}
        self.sends = 0


class Client:
    def __init__(self, remote):
        self.remote, self.owner, self.downloads = remote, 42, []
        self.excess = False

    async def get_me(self):
        return Object(id=self.owner, bot=False)

    async def get_messages(self, owner, ids=None, search=None, limit=None, offset_id=0):
        if owner != self.owner:
            raise AssertionError("wrong account scope")
        if isinstance(ids, list):
            return [self.remote.parts.get(i) for i in ids]
        if ids is not None:
            return self.remote.catalogs.get(ids, self.remote.parts.get(ids))
        rows = sorted(self.remote.catalogs.values(), key=lambda m: m.id, reverse=True)
        return [m for m in rows if (not offset_id or m.id < offset_id)
                and (search == "HALLOW-CATALOG" or search.split()[-1] in m.message)][:limit]

    async def send_file(self, recipient, file, **kwargs):
        if recipient != "me" or file.name != FILENAME or kwargs["parse_mode"] is not None:
            raise AssertionError("publication escaped Saved Messages")
        self.remote.sends += 1
        data = file.read()
        message = Object(id=1000+self.remote.sends, chat_id=self.owner, sender_id=self.owner,
            out=True, fwd_from=None, message=kwargs["caption"],
            document=Object(size=len(data), data=data, attributes=[Object(file_name=file.name)]))
        self.remote.catalogs[message.id] = message
        return message

    async def iter_download(self, document, request_size):
        if not any(m.document is document for m in self.remote.catalogs.values()):
            raise AssertionError("game bytes were requested")
        self.downloads.append(document)
        data = document.data + (b"extra" if self.excess else b"")
        for start in range(0, len(data), request_size):
            yield data[start:start+request_size]


class CatalogTelegramTests(unittest.IsolatedAsyncioTestCase):
    async def test_publication_readback_and_fresh_recovery_need_no_game_bytes(self):
        remote = Remote()
        publisher = OwnSavedCatalog(Client(remote), 42)
        message, reused = await publisher.publish(remote.commit)
        self.assertFalse(reused)
        self.assertGreater(message, 0)
        fresh_client = Client(remote)
        fresh = OwnSavedCatalog(fresh_client, 42)
        recovered = await fresh.recover()
        self.assertEqual([c.digest for c in recovered.commits], [remote.commit.digest])
        self.assertFalse(recovered.truncated)
        again, reused = await fresh.publish(remote.commit)
        self.assertTrue(reused)
        self.assertEqual(again, message)
        self.assertEqual(remote.sends, 1)
        self.assertEqual(publisher.uploaded_bytes, len(remote.commit.data))

    async def test_wrong_account_or_missing_source_cannot_send(self):
        for mode in ["account", "source"]:
            remote = Remote()
            client = Client(remote)
            if mode == "account":
                client.owner = 99
            else:
                remote.parts.pop(next(iter(remote.parts)))
            with self.assertRaises(PartUnavailable):
                await OwnSavedCatalog(client, 42).publish(remote.commit)
            self.assertEqual(remote.sends, 0)
            self.assertFalse(client.downloads)

    async def test_corrupt_server_document_never_becomes_retry_acknowledgement(self):
        remote = Remote()
        api = OwnSavedCatalog(Client(remote), 42)
        await api.publish(remote.commit)
        message = next(iter(remote.catalogs.values()))
        message.document.data = b"x" * message.document.size
        with self.assertRaises(ManifestError):
            await api.publish(remote.commit)
        self.assertEqual(remote.sends, 1)

    async def test_recovery_rejects_wrong_sender_forwarded_and_missing_source(self):
        for mode in ["sender", "forward", "source", "caption"]:
            remote = Remote()
            await OwnSavedCatalog(Client(remote), 42).publish(remote.commit)
            message = next(iter(remote.catalogs.values()))
            if mode == "sender": message.sender_id = 99
            if mode == "forward": message.fwd_from = Object()
            if mode == "source": remote.parts.pop(next(iter(remote.parts)))
            if mode == "caption": message.message += " changed"
            result = await OwnSavedCatalog(Client(remote), 42).recover()
            self.assertFalse(result.commits)
            self.assertEqual(result.rejected, 1)

    async def test_catalog_download_bound_and_conflicting_ids(self):
        remote = Remote()
        client = Client(remote)
        await OwnSavedCatalog(client, 42).publish(remote.commit)
        client.excess = True
        with self.assertRaises(ManifestError):
            await OwnSavedCatalog(client, 42).publish(remote.commit)
        client.excess = False
        raw, _, _ = fixture(hashes=False)
        raw["files"][0]["parts"][0]["message"] = 99*(1 << 20)
        other = CatalogCommit.create(json.dumps(raw).encode(), 42, remote.commit.upload_id)
        changed = copy.deepcopy(next(iter(remote.catalogs.values())))
        changed.id += 1
        changed.message = other.caption
        changed.document.data = other.data
        changed.document.size = len(other.data)
        remote.catalogs[changed.id] = changed
        with self.assertRaises(ManifestError):
            await OwnSavedCatalog(client, 42).find(remote.commit)
        self.assertEqual(remote.sends, 1)

    async def test_many_catalogs_paginate_and_identical_retries_collapse(self):
        remote = Remote()
        await OwnSavedCatalog(Client(remote), 42).publish(remote.commit)
        original = next(iter(remote.catalogs.values()))
        for i in range(1, 25):
            extra = copy.deepcopy(original)
            extra.id += i
            remote.catalogs[extra.id] = extra
        result = await OwnSavedCatalog(Client(remote), 42).recover()
        self.assertEqual(len(result.commits), 1)
        self.assertFalse(result.truncated)
        self.assertEqual(result.rejected, 0)


if __name__ == "__main__":
    unittest.main()
