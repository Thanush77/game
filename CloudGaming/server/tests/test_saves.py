# SPDX-License-Identifier: GPL-3.0-or-later
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from hallow_cloud.config import HostConfig
from hallow_cloud.profiles import load_profiles
from hallow_cloud.saves import Saves
from hallow_cloud.store import Store
from hallow_cloud.verified_io import IntegrityError

from .fakes import FakeTelegram

PROFILES = load_profiles(Path(__file__).resolve().parent.parent / "profiles")
PROFILE_DIR = "Documents/Rockstar Games/GTA V/Profiles/ABC123"
ALICE, BOB = 1, 2


class SaveTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        base = Path(self.folder.name)
        self.home = base / "player"
        self.host = HostConfig("gpu-1", "203.0.113.10", base / "cache", player_home=self.home)
        self.store = Store(":memory:")
        self.telegram = FakeTelegram()
        self.saves = Saves(self.store, self.telegram, PROFILES)

    def tearDown(self):
        self.store.close()
        self.folder.cleanup()

    def write(self, name: str, data: bytes) -> Path:
        path = self.home / PROFILE_DIR / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def saved(self) -> dict[str, bytes]:
        folder = self.home / PROFILE_DIR
        return {p.name: p.read_bytes() for p in folder.iterdir()} if folder.exists() else {}

    async def test_saves_follow_the_user_between_sessions(self):
        self.assertEqual(await self.saves.restore(self.host, ALICE, "GTA5"), "none (first session)")
        self.write("SGTA50000", b"alice slot 0")
        self.write("pc_settings.bin", b"alice settings")
        log = self.write("crash.log", b"not a save")

        record = await self.saves.backup(self.host, ALICE, "GTA5")
        self.assertIsNotNone(record)
        self.assertEqual(self.saved(), {"crash.log": b"not a save"}, "saves leave the host, other files stay")
        self.assertTrue(self.telegram.messages[(ALICE, record.message_id)][1].startswith("HALLOW save GTA5"))

        self.assertEqual(await self.saves.restore(self.host, BOB, "GTA5"), "none (first session)")
        self.assertNotIn("SGTA50000", self.saved(), "another user never sees Alice's saves")

        self.assertEqual(await self.saves.restore(self.host, ALICE, "GTA5"), "telegram")
        self.assertEqual(self.saved()["SGTA50000"], b"alice slot 0")
        self.assertEqual(self.saved()["pc_settings.bin"], b"alice settings")
        log.unlink()

        sent = len(self.telegram.messages)
        self.assertEqual((await self.saves.backup(self.host, ALICE, "GTA5")).message_id, record.message_id)
        self.assertEqual(len(self.telegram.messages), sent, "unchanged saves are not sent again")

    async def test_failed_upload_is_kept_and_retried(self):
        self.write("SGTA50001", b"progress")
        self.telegram.fail_sends = True
        await self.saves.backup(self.host, ALICE, "GTA5")
        self.assertIsNone(self.store.latest_save(ALICE, "GTA5"))
        self.assertTrue(self.saves.pending(self.host, ALICE, "GTA5").exists())
        self.assertEqual(self.saved(), {})

        self.telegram.fail_sends = False
        self.assertEqual(await self.saves.restore(self.host, ALICE, "GTA5"), "host (pending upload)")
        self.assertEqual(self.saved()["SGTA50001"], b"progress")
        self.assertIsNotNone(self.store.latest_save(ALICE, "GTA5"))
        self.assertFalse(self.saves.pending(self.host, ALICE, "GTA5").exists())

    async def test_bundle_cannot_write_outside_save_folders(self):
        import zipfile
        evil = Path(self.folder.name) / "evil.zip"
        with zipfile.ZipFile(evil, "w") as bundle:
            bundle.writestr("Documents/Startup/run.bat", b"bad")
            bundle.writestr(f"{PROFILE_DIR}/SGTA50002", b"fine")
        restored = self.saves._unpack(evil, self.home, PROFILES["GTA5"])
        self.assertEqual(restored, 1)
        self.assertFalse((self.home / "Documents/Startup/run.bat").exists())

    async def test_bad_remote_backup_does_not_clear_live_progress(self):
        self.write("SGTA50000", b"previous cloud progress")
        backup = await self.saves.backup(self.host, ALICE, "GTA5")
        self.write("SGTA50000", b"newer live progress")
        self.telegram.corrupt.add(backup.message_id)
        with self.assertRaises(ValueError): await self.saves.restore(self.host, ALICE, "GTA5")
        self.assertEqual(self.saved()["SGTA50000"], b"newer live progress")

    async def test_invalid_pending_zip_does_not_clear_live_progress(self):
        import zipfile
        self.write("SGTA50000", b"live progress")
        pending = self.saves.pending(self.host, ALICE, "GTA5")
        pending.write_bytes(b"broken ZIP")
        with self.assertRaises(zipfile.BadZipFile): await self.saves.restore(self.host, ALICE, "GTA5")
        self.assertEqual(self.saved()["SGTA50000"], b"live progress")
        self.assertTrue(pending.exists())

    async def test_truncated_restore_is_rejected_before_clearing_live_progress(self):
        self.write("SGTA50000", b"old cloud progress")
        backup = await self.saves.backup(self.host, ALICE, "GTA5")
        self.write("SGTA50000", b"live progress")
        async def truncated(user, message_id, output, size, on_bytes=None):
            output.write(b"short")
            return backup.sha256
        self.telegram.download = truncated
        with self.assertRaises(IntegrityError): await self.saves.restore(self.host, ALICE, "GTA5")
        self.assertEqual(self.saved()["SGTA50000"], b"live progress")

    async def test_restore_commit_failure_rolls_back_live_progress(self):
        import os
        self.write("SGTA50000", b"cloud progress")
        await self.saves.backup(self.host, ALICE, "GTA5")
        self.write("SGTA50000", b"live progress")
        self.write("SGTA50001", b"another live slot")
        original = os.replace
        def fail_install(source, destination):
            if "incoming" in Path(source).parts: raise OSError("injected replacement failure")
            return original(source, destination)
        with mock.patch("hallow_cloud.saves.os.replace", side_effect=fail_install):
            with self.assertRaises(OSError): await self.saves.restore(self.host, ALICE, "GTA5")
        self.assertEqual(self.saved(), {"SGTA50000": b"live progress", "SGTA50001": b"another live slot"})

    async def test_recovery_failure_keeps_a_readable_copy_of_live_progress(self):
        import os
        self.write("SGTA50000", b"cloud progress")
        await self.saves.backup(self.host, ALICE, "GTA5")
        self.write("SGTA50000", b"live progress to preserve")
        original = os.replace
        def fail_install_and_recovery(source, destination):
            if {"incoming", "previous"}.intersection(Path(source).parts): raise OSError("injected failure")
            return original(source, destination)
        with mock.patch("hallow_cloud.saves.os.replace", side_effect=fail_install_and_recovery):
            with self.assertRaises(IntegrityError): await self.saves.restore(self.host, ALICE, "GTA5")
        recovery = list(self.home.glob(".hallow-restore-*/previous/**/SGTA50000"))
        self.assertEqual(len(recovery), 1)
        self.assertEqual(recovery[0].read_bytes(), b"live progress to preserve")


if __name__ == "__main__":
    unittest.main()
