# SPDX-License-Identifier: GPL-3.0-or-later
import collections
import hashlib
import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from hallow_cloud.bot import Bot
from hallow_cloud.config import HostConfig
from hallow_cloud.manifest import parse
from hallow_cloud.preparation import IntegrityError, MissingParts, NoSpace, Preparer, game_root
from hallow_cloud.profiles import load_profiles
from hallow_cloud.store import Store

from .fakes import FakeTelegram
from .helpers import SMALL_FILES, forward, game_files, upload

PROFILES = load_profiles(Path(__file__).resolve().parent.parent / "profiles")
USER, OTHER = 5001, 5002


class PreparationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.host = HostConfig("gpu-1", "203.0.113.10", Path(self.folder.name) / "cache", cache_reserve_bytes=0)
        self.store = Store(":memory:")
        self.telegram = FakeTelegram()
        self.bot = Bot(self.store, dict)
        self.bot.telegram = self.telegram
        self.preparer = Preparer(self.store, self.telegram, PROFILES, parallel=3)

    def tearDown(self):
        self.store.close()
        self.folder.cleanup()

    async def uploaded(self, user=USER, files=None, hashes=False, skip=0):
        files = files or game_files()
        raw, documents = upload(self.telegram, user, files, hashes=hashes)
        self.store.put_manifest(user, parse(raw))
        forwarded = await forward(self.bot, self.telegram, user, documents, skip)
        return files, documents, forwarded

    async def test_prepares_resumes_and_extracts(self):
        files, documents, _ = await self.uploaded()
        root = await self.preparer.ensure(self.host, USER, "GTA5")
        self.assertEqual(root, game_root(self.host, USER, "GTA5"))
        for path, data in files.items():
            self.assertEqual((root / path).read_bytes(), data, path)
        for path, data in SMALL_FILES.items():
            self.assertEqual((root / path).read_bytes(), data, path)
        self.assertEqual(self.telegram.downloads, len(documents))
        self.assertEqual(self.store.host_game("gpu-1", USER, "GTA5").state, "ready")

        await self.preparer.ensure(self.host, USER, "GTA5")
        self.assertEqual(self.telegram.downloads, len(documents), "a prepared game downloads nothing again")

        (root / "x64a.rpf").unlink()                       # damaged working copy: only that file comes back
        await self.preparer.ensure(self.host, USER, "GTA5")
        x64a_parts = sum(1 for _, caption, _ in documents if " x64a.rpf " in caption)
        self.assertEqual(self.telegram.downloads, len(documents) + x64a_parts)
        self.assertEqual((root / "x64a.rpf").read_bytes(), files["x64a.rpf"])

    async def test_reports_parts_not_forwarded_yet(self):
        _, documents, _ = await self.uploaded(skip=2)
        with self.assertRaises(MissingParts) as caught:
            await self.preparer.ensure(self.host, USER, "GTA5")
        self.assertEqual(len(caught.exception.parts), 2)
        self.assertEqual(self.store.host_game("gpu-1", USER, "GTA5").state, "waiting_for_parts")

    async def test_manifest_hash_mismatch_is_refused(self):
        _, _, forwarded = await self.uploaded(hashes=True)
        self.telegram.corrupt.add(forwarded[1])
        with self.assertRaises(IntegrityError):
            await self.preparer.ensure(self.host, USER, "GTA5")
        self.assertEqual(self.store.host_game("gpu-1", USER, "GTA5").state, "failed")

    async def test_first_download_fixes_the_hash(self):
        files, _, forwarded = await self.uploaded()
        root = await self.preparer.ensure(self.host, USER, "GTA5")
        first = self.store.telegram_parts(USER, "GTA5")[("PlayGTAV.exe", 0)]
        self.assertEqual(first.sha256, hashlib.sha256(files["PlayGTAV.exe"][:300]).hexdigest())
        (root / "PlayGTAV.exe").unlink()
        self.telegram.corrupt.add(first.message_id)
        with self.assertRaises(IntegrityError):
            await self.preparer.ensure(self.host, USER, "GTA5")

    async def test_same_size_cache_corruption_repairs_only_affected_part(self):
        files, _, _ = await self.uploaded(hashes=True)
        root = await self.preparer.ensure(self.host, USER, "GTA5")
        before = self.telegram.downloads
        target = root / "common.rpf"
        damaged = bytearray(target.read_bytes()); damaged[350] ^= 1; target.write_bytes(damaged)
        await self.preparer.ensure(self.host, USER, "GTA5")
        self.assertEqual(target.read_bytes(), files["common.rpf"])
        self.assertEqual(self.telegram.downloads, before + 1)

    async def test_same_size_extracted_asset_corruption_is_repaired(self):
        await self.uploaded(hashes=True)
        root = await self.preparer.ensure(self.host, USER, "GTA5")
        before = self.telegram.downloads
        target = root / "bink2w64.dll"
        target.write_bytes(b"X" * len(SMALL_FILES["bink2w64.dll"]))
        await self.preparer.ensure(self.host, USER, "GTA5")
        self.assertEqual(target.read_bytes(), SMALL_FILES["bink2w64.dll"])
        self.assertEqual(self.telegram.downloads, before, "re-extract the verified cached ZIP")

    async def test_downloader_cannot_claim_good_hash_for_wrong_written_bytes(self):
        await self.uploaded(hashes=True)
        original = self.telegram.download
        async def dishonest(user, message, output, size, on_bytes=None):
            if size == 300:
                data, _ = self.telegram.messages[(user, message)]
                output.write(bytes([data[0] ^ 1]) + data[1:])
                return hashlib.sha256(data).hexdigest()
            return await original(user, message, output, size, on_bytes)
        self.telegram.download = dishonest
        with self.assertRaises(IntegrityError): await self.preparer.ensure(self.host, USER, "GTA5")
        self.assertEqual(self.store.host_game("gpu-1", USER, "GTA5").state, "failed")
        self.assertFalse((game_root(self.host, USER, "GTA5") / ".hallow/prepared.json").exists())

    async def test_truncated_or_excess_download_is_never_committed(self):
        for excess in (False, True):
            with self.subTest(excess=excess):
                await self.uploaded(hashes=True)
                async def broken(user, message, output, size, on_bytes=None):
                    data, _ = self.telegram.messages[(user, message)]
                    output.write(data + b"overflow" if excess else data[:-1])
                    return hashlib.sha256(data).hexdigest()
                self.telegram.download = broken
                with self.assertRaises(IntegrityError): await self.preparer.ensure(self.host, USER, "GTA5")
                self.assertEqual(self.store.host_parts("gpu-1", USER, "GTA5"), {})

    async def test_unsafe_archive_cannot_become_ready_or_change_metadata(self):
        files = game_files()
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            archive.writestr(".hallow/prepared.json", b"fake ready")
        files["_hallow/small-files.zip"] = data.getvalue()
        await self.uploaded(files=files, hashes=True)
        with self.assertRaises(IntegrityError): await self.preparer.ensure(self.host, USER, "GTA5")
        self.assertEqual(self.store.host_game("gpu-1", USER, "GTA5").state, "failed")
        self.assertFalse((game_root(self.host, USER, "GTA5") / ".hallow/prepared.json").exists())

    async def test_reforwarded_part_is_fetched_again(self):
        _, documents, _ = await self.uploaded()
        await self.preparer.ensure(self.host, USER, "GTA5")
        before = self.telegram.downloads
        await forward(self.bot, self.telegram, USER, documents[:1])
        await self.preparer.ensure(self.host, USER, "GTA5")
        self.assertEqual(self.telegram.downloads, before + 1)

    async def test_evicts_idle_games_when_the_disk_is_full(self):
        await self.uploaded(USER)
        await self.uploaded(OTHER, game_files(b"other"))
        await self.preparer.ensure(self.host, USER, "GTA5")
        usage = collections.namedtuple("usage", "total used free")
        first = game_root(self.host, USER, "GTA5")
        disk = "hallow_cloud.preparation.shutil.disk_usage"
        with mock.patch(disk, side_effect=lambda _: usage(0, 0, 100 if first.exists() else 10 ** 9)):
            await self.preparer.ensure(self.host, OTHER, "GTA5")
        self.assertIsNone(self.store.host_game("gpu-1", USER, "GTA5"))
        self.assertFalse(first.exists())

        # A game in use by a session is never evicted.
        self.preparer.protected = lambda: {("gpu-1", OTHER, "GTA5")}
        await self.uploaded(USER, game_files(b"again"))
        with mock.patch(disk, return_value=usage(0, 0, 100)), self.assertRaises(NoSpace):
            await self.preparer.ensure(self.host, USER, "GTA5")
        self.assertTrue(game_root(self.host, OTHER, "GTA5").exists())


if __name__ == "__main__":
    unittest.main()
