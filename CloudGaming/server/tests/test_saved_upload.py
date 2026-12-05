# SPDX-License-Identifier: GPL-3.0-or-later
"""Storage integrity controls using small inert bytes, never a game benchmark."""
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

from hallow_cloud.manifest import ManifestError
from hallow_cloud.saved_upload import SavedMessagesGateway, SavedUpload, restore
from hallow_cloud.telegram import PartUnavailable
from hallow_cloud.verified_io import IntegrityError, PreparationError

REPO = Path(__file__).resolve().parents[3]
UNIT = 1 << 20


def fixture(hashes=True):
    data = {"Game.exe": b"inert-fixture", "update/a.rpf": b"abcdefghi", "empty": b""}
    files, documents, message = [], {}, 10
    for index, (path, payload) in enumerate(data.items()):
        parts = []
        for number, offset in enumerate(range(0, len(payload), 5), 1):
            chunk = payload[offset:offset + 5]
            part = {"offset": offset, "size": len(chunk), "message": message * UNIT}
            if hashes:
                part["sha256"] = hashlib.sha256(chunk).hexdigest()
            parts.append(part)
            caption = f"PC Games Fixture {path} part {number} bytes {offset}-{offset + len(chunk)}"
            documents[message] = SimpleNamespace(id=message, chat_id=42, out=True, message=caption,
                document=SimpleNamespace(size=len(chunk), data=chunk))
            message += 1
        files.append({"index": index, "path": path, "size": len(payload), "parts": parts})
    return {"version": 1, "game": "Fixture", "chat": 42, "files": files}, documents, data


class Client:
    def __init__(self, documents):
        self.documents = documents
        self.owner = 42
        self.bot = False
        self.downloads = []
        self.fail = None
        self.extra = b""
        self.truncate = False
        self.reorder_metadata = False

    async def get_me(self):
        return SimpleNamespace(id=self.owner, bot=self.bot)

    async def get_messages(self, owner, ids):
        if owner != self.owner:
            raise AssertionError("cross-account lookup")
        if isinstance(ids, list):
            replies = [self.documents.get(message) for message in ids]
            return list(reversed(replies)) if self.reorder_metadata else replies
        return self.documents.get(ids)

    async def iter_download(self, document, request_size):
        message = next(k for k, m in self.documents.items() if m.document is document)
        self.downloads.append(message)
        if message == self.fail:
            raise OSError("fixture interruption")
        payload = document.data[:-1] if self.truncate else document.data + self.extra
        # Small chunks exercise the bounded writer independently of document boundaries.
        for start in range(0, len(payload), 2):
            yield payload[start:start + 2]


class SavedUploadParsingTests(unittest.TestCase):
    def test_tdlib_ids_convert_once_and_fingerprint_binds_account_and_messages(self):
        raw, _, _ = fixture()
        upload = SavedUpload.read(json.dumps(raw).encode())
        self.assertEqual(upload.parts[0].message, 10)
        self.assertTrue(upload.summary()["allPartsHaveUploadHashes"])
        for mutate in (lambda r: r.update(chat=43),
                       lambda r: r["files"][0]["parts"][0].update(message=99 * UNIT)):
            other = copy.deepcopy(raw); mutate(other)
            self.assertNotEqual(SavedUpload.read(json.dumps(other).encode()).source_sha256, upload.source_sha256)
        raw["files"].reverse()
        self.assertEqual(SavedUpload.read(json.dumps(raw).encode()).source_sha256, upload.source_sha256)

    def test_bad_geometry_aliases_indexes_ids_and_paths_are_rejected(self):
        mutations = [lambda r: r.update(version=True), lambda r: r.update(chat=True),
            lambda r: r["files"][0].update(path="../escape"),
            lambda r: r["files"][0].update(path=".hallow/source.json"),
            lambda r: r["files"][0].update(path="update\\other"),
            lambda r: r["files"][0].update(extract=True),
            lambda r: r["files"][1].update(path="GAME.EXE"),
            lambda r: r["files"][1].update(index=0),
            lambda r: r["files"][0]["parts"][0].update(offset=1),
            lambda r: r["files"][0]["parts"][0].update(message=10),
            lambda r: r["files"][0]["parts"][0].update(message=True),
            lambda r: r["files"][0]["parts"][0].update(message=(1 << 31) * UNIT),
            lambda r: r["files"][1]["parts"][0].update(message=10 * UNIT),
            lambda r: r["files"][0]["parts"][0].update(sha256="not-a-hash")]
        for i, mutate in enumerate(mutations):
            raw, _, _ = fixture(); mutate(raw)
            with self.subTest(case=i), self.assertRaises((ManifestError, TypeError)):
                SavedUpload.read(json.dumps(raw).encode())

    def test_offline_cli_and_release_entrypoint_do_not_connect_or_create_output(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder); manifest = base / "source.json"; out = base / "absent"
            manifest.write_text(json.dumps(fixture(hashes=False)[0]))
            entries = [REPO / "Scripts/restore_hallow_saved_game.py",
                REPO / "Reports/local/webkit-memory-20261014/game 2/halo-release-20261028/host/fetch_game_from_telegram.py"]
            for entry in entries:
                result = subprocess.run([sys.executable, str(entry), "--manifest", str(manifest), "--out", str(out)],
                                        text=True, capture_output=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)
                report = json.loads(result.stdout)
                self.assertEqual(report["status"], "OFFLINE_RESTORE_PLAN")
                self.assertFalse(report["diskWrites"] or report["telegramConnected"] or report["gameplayQualified"])
                self.assertFalse(report["allPartsHaveUploadHashes"])
                self.assertFalse(out.exists())
            strict = subprocess.run([sys.executable, str(entries[0]), "--manifest", str(manifest),
                                     "--require-content-hashes"], capture_output=True, timeout=10)
            self.assertEqual(strict.returncode, 2)


class SavedUploadRestoreTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.base = Path(self.folder.name)
        self.raw, documents, self.data = fixture()
        self.upload = SavedUpload.read(json.dumps(self.raw).encode())
        self.client = Client(documents)
        self.gateway = SavedMessagesGateway(self.client, self.upload)
        self.out = self.base / "restore"

    def tearDown(self):
        self.folder.cleanup()

    async def run_restore(self, **kwargs):
        return await restore(self.upload, self.gateway, self.out, reserve_bytes=0, parallel=1, **kwargs)

    async def test_exact_nested_multipart_restore_and_hash_verified_resume(self):
        report = await self.run_restore()
        root = Path(report["gameRoot"])
        for path, data in self.data.items():
            self.assertEqual((root / path).read_bytes(), data)
        self.assertEqual(len(self.client.downloads), len(self.upload.parts))
        self.assertFalse(report["gameExecuted"] or report["gameplayQualified"] or report["telegramExecutionObserved"])
        self.assertEqual(report["status"], "FILES_RESTORED_GAME_UNTESTED")
        self.client.downloads.clear()
        resumed = await self.run_restore()
        self.assertEqual(self.client.downloads, [])
        self.assertEqual(resumed["downloadedBytes"], 0)
        damaged = root / "update/a.rpf"; damaged.write_bytes(b"Xbcdefghi")
        await self.run_restore()
        self.assertEqual(damaged.read_bytes(), self.data["update/a.rpf"])
        self.assertEqual(self.client.downloads, [self.upload.parts[3].message])

    async def test_interruption_resumes_completed_parts(self):
        self.client.fail = self.upload.parts[1].message
        with self.assertRaises(PreparationError):
            await self.run_restore()
        self.client.fail = None; self.client.downloads.clear()
        report = await self.run_restore()
        self.assertNotIn(self.upload.parts[0].message, self.client.downloads)
        self.assertEqual((Path(report["gameRoot"]) / "Game.exe").read_bytes(), self.data["Game.exe"])

    async def test_wrong_owner_bot_caption_chat_and_size_fail_before_disk_or_bytes(self):
        for mode in range(6):
            raw, docs, _ = fixture()
            client = Client(docs)
            if mode == 0: client.owner = 43
            elif mode == 1: client.bot = True
            elif mode == 2: docs[10].message = "unrelated document"
            elif mode == 3: docs[10].chat_id = 43
            elif mode == 4: docs[10].document.size += 1
            else: docs[10].out = False
            upload = SavedUpload.read(json.dumps(raw).encode())
            gateway = SavedMessagesGateway(client, upload)
            with self.subTest(mode=mode), self.assertRaises(PartUnavailable):
                await restore(upload, gateway, self.out, reserve_bytes=0)
            self.assertFalse(self.out.exists())
            self.assertEqual(client.downloads, [])

    async def test_changed_document_is_rechecked_at_download(self):
        await self.gateway.validate_documents()
        self.client.documents[10].message = "changed after preflight"
        import io
        with self.assertRaises(PartUnavailable):
            await self.gateway.download(42, 10, io.BytesIO(), self.upload.parts[0].size)
        self.assertEqual(self.client.downloads, [])

    async def test_batched_metadata_keeps_exact_reference_binding(self):
        self.client.reorder_metadata = True
        with self.assertRaises(PartUnavailable):
            await self.gateway.validate_documents()
        self.assertFalse(self.gateway.validated)
        self.assertEqual(self.client.downloads, [])
        self.client.reorder_metadata = False
        await self.gateway.validate_documents()
        self.assertTrue(self.gateway.validated)

    async def test_upload_hash_mismatch_excess_and_truncation_never_become_ready(self):
        for mode in range(3):
            with tempfile.TemporaryDirectory() as folder:
                raw, docs, _ = fixture(); upload = SavedUpload.read(json.dumps(raw).encode())
                client = Client(docs); gateway = SavedMessagesGateway(client, upload)
                if mode == 0: docs[10].document.data = b"XXXXX"
                elif mode == 1: client.extra = b"overflow"
                else: client.truncate = True
                with self.subTest(mode=mode), self.assertRaises(IntegrityError):
                    await restore(upload, gateway, Path(folder) / "out", reserve_bytes=0, parallel=1)
                self.assertFalse(any(Path(folder).rglob("prepared.json")))

    async def test_version_one_first_download_hash_is_retained_on_resume(self):
        raw, docs, _ = fixture(hashes=False)
        upload = SavedUpload.read(json.dumps(raw).encode()); client = Client(docs)
        gateway = SavedMessagesGateway(client, upload)
        report = await restore(upload, gateway, self.out, reserve_bytes=0, parallel=1)
        self.assertFalse(report["allPartsHaveUploadHashes"])
        (Path(report["gameRoot"]) / "Game.exe").unlink()
        docs[10].document.data = b"XXXXX"
        with self.assertRaises(IntegrityError):
            await restore(upload, gateway, self.out, reserve_bytes=0, parallel=1)
        self.assertFalse((Path(report["gameRoot"]) / ".hallow/prepared.json").exists())

    async def test_existing_user_files_other_inventory_and_links_are_preserved(self):
        self.out.mkdir(); original = self.out / "Game.exe"; original.write_bytes(b"user-original")
        with self.assertRaises(IntegrityError): await self.run_restore()
        self.assertEqual(original.read_bytes(), b"user-original")
        original.unlink(); self.out.rmdir()
        report = await self.run_restore()
        other = copy.deepcopy(self.raw); other["chat"] = 43
        upload = SavedUpload.read(json.dumps(other).encode())
        with self.assertRaises(IntegrityError):
            await restore(upload, SavedMessagesGateway(self.client, upload), self.out, reserve_bytes=0)
        root = Path(report["gameRoot"]); target = root / "update/a.rpf"
        outside = self.base / "outside"; outside.write_bytes(b"outside-original")
        target.unlink(); target.symlink_to(outside)
        with self.assertRaises(IntegrityError): await self.run_restore()
        self.assertEqual(outside.read_bytes(), b"outside-original")
        target.unlink(); os.link(outside, target)
        with self.assertRaises(IntegrityError): await self.run_restore()
        self.assertEqual(outside.read_bytes(), b"outside-original")

    async def test_removed_empty_file_is_recreated_without_redownloading(self):
        report = await self.run_restore()
        target = Path(report["gameRoot"]) / "empty"
        target.unlink(); self.client.downloads.clear()
        await self.run_restore()
        self.assertEqual(target.read_bytes(), b"")
        self.assertEqual(self.client.downloads, [])


if __name__ == "__main__":
    unittest.main()
