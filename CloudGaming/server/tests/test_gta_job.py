# SPDX-License-Identifier: GPL-3.0-or-later
"""Worker orchestration controls; small explicit fixtures never represent GTA execution."""
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "Scripts"))
import run_hallow_telegram_gta as job
from hallow_cloud.config import ApiConfig, Config, HostConfig, TelegramConfig
from hallow_cloud.manifest import parse
from hallow_cloud.store import Store
from hallow_cloud.worker_lock import WorkerBusy, WorkerLock
from .fakes import FakeTelegram


class JobTelegram(FakeTelegram):
    def __init__(self):
        super().__init__()
        self.started = self.stopped = False

    async def start(self):
        self.started = True

    async def stop(self):
        self.stopped = True


class GTAJobTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        self.host = HostConfig("existing-worker", "127.0.0.1", self.root / "cache", cache_reserve_bytes=0)
        self.cfg = Config(self.root / "data", ApiConfig(),
                          TelegramConfig(1, "fixture-api-hash", "fixture-token", self.root / "bot.session"),
                          (self.host,), self.root / "profiles")
        self.store = Store(self.cfg.data_dir / "hallow.db")
        self.store.add_token("fixture-device-token", 123)
        self.gateway = JobTelegram()
        # Tiny non-executable fixture for restore/hash controls only.
        self.data = {"GTA5.exe": b"not-a-game", "PlayGTAV.exe": b"not-a-launcher"}
        self.target = {"schema": "hallow.gta-worker-target/1", "game": "GTA5", "architecture": "x86-64",
                       "launchExecutable": "PlayGTAV.exe", "gameExecutable": "GTA5.exe",
                       "files": [{"path": n, "size": len(b)} for n, b in self.data.items()],
                       "executableIntegrity": {n: {"sha256": hashlib.sha256(b).hexdigest()}
                                               for n, b in self.data.items()}}
        self.target_path = self.root / "target.json"
        self.target_path.write_text(json.dumps(self.target))
        manifest = {"game": "GTA5", "files": [
            {"path": n, "size": len(b), "parts": [{"offset": 0, "size": len(b)}]} for n, b in self.data.items()]}
        self.store.put_manifest(123, parse(manifest))
        for name, data in self.data.items():
            message = self.gateway.add(123, data)
            self.store.put_telegram_part(123, "GTA5", name, 0, len(data), message)
        self.args = job.parser().parse_args([
            "--config", str(self.root / "config.toml"), "--host", self.host.id,
            "--target", str(self.target_path), "--target-sha256", job.acceptance.sha(self.target_path),
            "--output", str(self.root / "output"), "--run"])
        self.args.output.mkdir()
        self.report = {"blockers": [], "gameLaunchAttempted": False, "gtaGameplay": False,
                       "preparationStarted": False, "workerPrepared": False}

    def tearDown(self):
        self.store.close()
        self.folder.cleanup()

    async def execute(self, *, token="fixture-device-token", runtime=None):
        if runtime is None:
            runtime = {"nativeWindows": False, "explicitLinuxWine": True, "blockers": []}
        with mock.patch.object(job.config, "load", return_value=self.cfg), \
             mock.patch.object(job.acceptance, "probe_runtime", return_value=runtime), \
             mock.patch.object(job.acceptance, "active_game_pids", return_value=[]), \
             mock.patch.dict(os.environ, {"HALLOW_DEVICE_TOKEN": token}):
            return await job.execute_job(self.args, self.report, gateway_factory=lambda *unused: self.gateway)

    async def test_unlinked_device_cannot_connect_or_modify_game_cache(self):
        with self.assertRaises(job.JobBlocked) as failure:
            await self.execute(token="unlinked-fixture-token")
        self.assertIn("DEVICE_NOT_LINKED_TO_THIS_SERVICE", failure.exception.codes)
        self.assertFalse(self.gateway.started)
        self.assertFalse(self.host.cache_root.exists())

    async def test_runtime_gate_precedes_connection_and_download(self):
        with self.assertRaises(job.JobBlocked) as failure:
            await self.execute(runtime={"blockers": ["WINDOWS_X64_OR_EXPLICIT_LINUX_WINE_RUNTIME_REQUIRED"]})
        self.assertIn("WINDOWS_X64_OR_EXPLICIT_LINUX_WINE_RUNTIME_REQUIRED", failure.exception.codes)
        self.assertFalse(self.gateway.started)
        self.assertEqual(self.gateway.downloads, 0)
        self.assertFalse(self.host.cache_root.exists())

    async def test_exact_real_target_manifest_rejects_changes_archives_and_extra_files(self):
        target = json.loads((REPO / "CloudGaming/gta/GTA-LEGACY-2845.target.json").read_text())
        raw = {"game": "GTA5", "files": [
            {"path": f["path"], "size": f["size"], "parts": [
                {"offset": o, "size": min(2000 * 1024**2, f["size"] - o)}
                for o in range(0, f["size"], 2000 * 1024**2)]} for f in target["files"]]}
        self.assertEqual(len(job.bind_manifest(target, parse(raw)).files), 199)
        mutations = [copy.deepcopy(raw) for _ in range(4)]
        mutations[0]["files"].pop()
        mutations[1]["files"][0]["extract"] = True
        mutations[2]["files"][0]["path"] = "GTA5_Enhanced.exe"
        mutations[3]["files"].append({"path": "unexpected.dll", "size": 1, "parts": [{"offset": 0, "size": 1}]})
        for changed in mutations:
            with self.assertRaises(job.JobBlocked): job.bind_manifest(target, parse(changed))

    async def test_missing_forwarded_parts_stop_before_bot_login(self):
        self.store._run("DELETE FROM telegram_parts WHERE path=?", ("GTA5.exe",))
        with self.assertRaises(job.JobBlocked) as failure: await self.execute()
        self.assertIn("GAME_PARTS_NOT_YET_AVAILABLE_TO_LINKED_BOT", failure.exception.codes)
        self.assertEqual(self.report["missingForwardedPartCount"], 1)
        self.assertFalse(self.gateway.started)

    async def test_active_session_and_process_preserve_existing_files(self):
        self.store.put_session("fixture", 123, "GTA5", self.host.id, "streaming", 0,
                               {"state": "streaming"})
        with self.assertRaises(job.JobBlocked) as failure: await self.execute()
        self.assertIn("EXISTING_SESSION_REQUIRES_OPERATOR_REVIEW", failure.exception.codes)
        self.store._run("DELETE FROM sessions")
        with mock.patch.object(job.config, "load", return_value=self.cfg), \
             mock.patch.object(job.acceptance, "probe_runtime", return_value={"blockers": []}), \
             mock.patch.object(job.acceptance, "active_game_pids", return_value=[4321]), \
             mock.patch.dict(os.environ, {"HALLOW_DEVICE_TOKEN": "fixture-device-token"}):
            with self.assertRaises(job.JobBlocked) as failure:
                await job.execute_job(self.args, self.report)
        self.assertIn("EXISTING_GTA_PROCESS_MUST_BE_PRESERVED", failure.exception.codes)
        self.assertFalse(self.host.cache_root.exists())

    async def test_preflight_never_connects_or_downloads(self):
        self.args.run = False
        self.assertEqual(await self.execute(), 0)
        self.assertEqual(self.report["status"], "GTA_WORKER_JOB_PREFLIGHT_PASSED_LIVE_ACCESS_UNTESTED")
        self.assertFalse(self.gateway.started)
        self.assertEqual(self.gateway.downloads, 0)

    async def test_fixture_restore_reaches_real_acceptance_but_cannot_claim_gameplay(self):
        if sys.platform != "darwin": self.skipTest("Actual unsupported-Mac runtime negative control")
        # Only the initial capability check is a double. The child runs the real
        # acceptance CLI, which must independently reject this Mac and never run
        # the fixture bytes. This exercises actual Store, Preparer and subprocess.
        self.assertEqual(await self.execute(), 2)
        self.assertTrue(self.gateway.started and self.gateway.stopped)
        self.assertEqual(self.gateway.downloads, 2)
        self.assertTrue(self.report["workerPrepared"])
        self.assertFalse(self.report["gameLaunchAttempted"])
        self.assertFalse(self.report["gtaGameplay"])
        self.assertEqual(self.report["launchStatus"], "GTA_LAUNCH_PREREQUISITES_NOT_MET")
        for name, data in self.data.items():
            self.assertEqual((self.host.cache_root / "123" / "GTA5" / name).read_bytes(), data)

    async def test_wrong_executable_bytes_stop_before_launch_even_when_gateway_hash_agrees(self):
        message = self.store.telegram_parts(123, "GTA5")[("GTA5.exe", 0)].message_id
        self.gateway.corrupt.add(message)
        with self.assertRaises(job.JobBlocked) as failure: await self.execute()
        self.assertIn("RESTORED_GAME_EXECUTABLE_IDENTITY_OR_LAYOUT_MISMATCH", failure.exception.codes)
        self.assertFalse(self.report["workerPrepared"])
        self.assertFalse((self.args.output / "launch").exists())
        self.assertTrue(self.gateway.stopped)
        self.assertEqual(self.store.host_game(self.host.id, 123, "GTA5").state, "failed")

    async def test_startup_deadline_and_process_observation_survive_worker_handoff(self):
        # Receipt transport only: no fixture executable or Windows API is run.
        self.args.startup_timeout = 7
        captured = []
        metrics = {"status": "GTA_PRESENTATION_METRICS_ONLY", "processID": 42, "gameplayVerified": False}
        async def child(*command, **unused):
            captured.extend(command)
            output = self.args.output / "launch"
            output.mkdir()
            (output / "receipt.json").write_text(json.dumps({
                "status": "GTA_CAPTURE_COMPLETED_GAMEPLAY_UNVERIFIED", "gameLaunchAttempted": True,
                "gameProcessObserved": True, "gameProcess": {"processID": 42},
                "startupWaitSeconds": 3, "gameLeftRunning": True, "launcherLeftRunning": False,
                "presentationMetrics": metrics, "blockers": []}))
            process = mock.Mock()
            process.wait = mock.AsyncMock(return_value=0)
            return process
        with mock.patch.object(job.asyncio, "create_subprocess_exec", side_effect=child):
            self.assertEqual(await self.execute(), 0)
        self.assertEqual(captured[captured.index("--startup-timeout") + 1], "7")
        self.assertTrue(self.report["gameProcessObserved"])
        self.assertEqual(self.report["presentationMetrics"], metrics)
        self.assertTrue(self.report["gameLeftRunning"])
        self.assertFalse(self.report["launcherLeftRunning"])
        self.assertFalse(self.report["gtaGameplay"])

    async def test_launcher_without_game_process_is_not_a_successful_worker_run(self):
        async def child(*unused, **kwargs):
            output = self.args.output / "launch"
            output.mkdir()
            (output / "receipt.json").write_text(json.dumps({
                "status": "GTA_PROCESS_NOT_OBSERVED", "gameLaunchAttempted": True,
                "gameProcessObserved": False, "gameLeftRunning": None, "launcherLeftRunning": False,
                "blockers": ["PREPARED_GTA_PROCESS_STARTUP_TIMEOUT"]}))
            process = mock.Mock()
            process.wait = mock.AsyncMock(return_value=2)
            return process
        with mock.patch.object(job.asyncio, "create_subprocess_exec", side_effect=child):
            self.assertEqual(await self.execute(), 2)
        self.assertTrue(self.report["gameLaunchAttempted"])
        self.assertFalse(self.report["gameProcessObserved"])
        self.assertIsNone(self.report["gameLeftRunning"])
        self.assertEqual(self.report["status"], "GTA_WORKER_ACCEPTANCE_DID_NOT_PASS")
        self.assertIn("PREPARED_GTA_PROCESS_STARTUP_TIMEOUT", self.report["blockers"])
        self.assertFalse(self.report["gtaGameplay"])


class WorkerLockTests(unittest.TestCase):
    def test_another_process_is_excluded_and_lock_releases_after_exit(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            code = ("from pathlib import Path; from hallow_cloud.worker_lock import WorkerLock,WorkerBusy; "
                    "import sys\ntry:\n with WorkerLock(Path(sys.argv[1])): pass\n"
                    "except WorkerBusy: sys.exit(23)\n")
            env = dict(os.environ, PYTHONPATH=str(REPO / "CloudGaming/server"))
            with WorkerLock(path):
                child = subprocess.run([sys.executable, "-c", code, folder], env=env, timeout=10)
                self.assertEqual(child.returncode, 23)
            child = subprocess.run([sys.executable, "-c", code, folder], env=env, timeout=10)
            self.assertEqual(child.returncode, 0)
            self.assertTrue((path / "worker.lock").is_file())
