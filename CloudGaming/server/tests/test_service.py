# SPDX-License-Identifier: GPL-3.0-or-later
import asyncio
import json
import tempfile
import unittest
from pathlib import Path

from aiohttp.test_utils import TestClient, TestServer

from hallow_cloud.api import build_app
from hallow_cloud.bot import LINK_PREFIX, Bot
from hallow_cloud.config import ApiConfig, Config, HostConfig
from hallow_cloud.hosts import HostPool
from hallow_cloud.preparation import Preparer
from hallow_cloud.profiles import load_profiles
from hallow_cloud.saves import Saves
from hallow_cloud.sessions import SessionManager
from hallow_cloud.store import Store

from .fakes import FakeSunshine, FakeTelegram
from .helpers import forward, game_files, upload

PROFILES_DIR = Path(__file__).resolve().parent.parent / "profiles"
SAVE_DIR = "Documents/Rockstar Games/GTA V/Profiles/ABC123"
ALICE, BOB = 7001, 7002


async def until(predicate, timeout=5.0):
    deadline = asyncio.get_running_loop().time() + timeout
    while not await predicate():
        if asyncio.get_running_loop().time() > deadline:
            raise AssertionError("condition not reached")
        await asyncio.sleep(0.02)


class ServiceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.folder = tempfile.TemporaryDirectory()
        base = Path(self.folder.name)
        self.sunshine = FakeSunshine()
        await self.sunshine.server.start_server()
        self.home = base / "player"
        host = HostConfig("gpu-1", "203.0.113.10", base / "cache", sunshine_url=self.sunshine.url,
                          sunshine_password="secret", player_home=self.home, cache_reserve_bytes=0)
        self.config = Config(base / "data", ApiConfig(public_url="https://203.0.113.10:8443"), None, (host,),
                             PROFILES_DIR, heartbeat_timeout=0.2, reconnect_grace=0.2, pairing_timeout=2)
        self.store = Store(self.config.data_dir / "hallow.db")
        self.telegram = FakeTelegram()
        profiles = load_profiles(PROFILES_DIR)
        self.bot = Bot(self.store, lambda: {"api": self.config.api.public_url, "cert_sha256": "ab" * 32})
        self.bot.telegram = self.telegram
        self.pool = HostPool(self.config.hosts, self.store)
        self.manager = None
        self.preparer = Preparer(self.store, self.telegram, profiles,
                                 protected=lambda: self.manager.protected() if self.manager else set())
        self.manager = SessionManager(self.config, self.store, self.pool, self.preparer,
                                      Saves(self.store, self.telegram, profiles), profiles)
        self.manager.exit_wait = 0
        self.client = TestClient(TestServer(build_app(self.store, self.pool, self.preparer, self.manager)))
        await self.client.start_server()

    async def asyncTearDown(self):
        await self.client.close()
        await self.pool.close()
        await self.sunshine.server.close()
        self.store.close()
        self.folder.cleanup()

    async def link(self, user: int) -> dict:
        await self.bot.on_text(user, "/hallow nonce-12345")
        reply = self.telegram.texts[-1][1]
        self.assertTrue(reply.startswith(LINK_PREFIX))
        info = json.loads(reply[len(LINK_PREFIX):])
        self.assertEqual((info["nonce"], info["api"], info["cert_sha256"]),
                         ("nonce-12345", "https://203.0.113.10:8443", "ab" * 32))
        return {"Authorization": f"Bearer {info['token']}"}

    async def call(self, method, path, auth, body=None, status=200):
        reply = await self.client.request(method, path, json=body, headers=auth)
        data = await reply.json()
        self.assertEqual(reply.status, status, data)
        return data

    async def upload_game(self, user, auth):
        raw, documents = upload(self.telegram, user, game_files(str(user).encode()))
        status = await self.call("PUT", "/v1/games/GTA5/manifest", auth, raw)
        self.assertEqual(len(status["parts_missing"]), len(documents))
        await forward(self.bot, self.telegram, user, documents)
        self.assertEqual((await self.call("GET", "/v1/games/GTA5", auth))["parts_missing"], [])

    async def play(self, auth, device="Syed iPhone"):
        session = await self.call("POST", "/v1/sessions", auth, {"game": "GTA5", "device": device}, 201)

        async def ready():
            nonlocal session
            session = await self.call("GET", f"/v1/sessions/{session['id']}", auth)
            self.assertNotEqual(session["state"], "failed", session)
            return session["state"] == "waiting_for_client"
        await until(ready)
        return session

    async def test_native_library_is_authenticated_and_keeps_users_separate(self):
        self.assertEqual((await self.client.get("/v1/library")).status, 401)
        alice = await self.link(ALICE)
        bob = await self.link(BOB)
        raw, documents = upload(self.telegram, ALICE, game_files(b"native-library"))
        await self.call("PUT", "/v1/games/GTA5/manifest", alice, raw)
        before = await self.call("GET", "/v1/library", alice)
        self.assertEqual(before["user"], ALICE)
        self.assertEqual(before["configured_workers"], 1)
        self.assertEqual(before["games"][0]["title"], "Grand Theft Auto V")
        self.assertEqual(before["games"][0]["parts_missing"], len(documents))
        self.assertTrue(before["games"][0]["supported"])
        self.assertFalse(before["games"][0]["ready"])
        self.assertEqual((await self.call("GET", "/v1/library", bob))["games"], [])
        await forward(self.bot, self.telegram, ALICE, documents)
        after = await self.call("GET", "/v1/library", alice)
        self.assertEqual(after["games"][0]["parts_missing"], 0)
        self.assertFalse(after["games"][0]["ready"])  # forwarding is not a prepared game
        self.assertFalse((self.config.hosts[0].cache_root / str(ALICE)).exists())

    async def test_existing_upload_handoff_binds_one_inventory_and_resumes(self):
        alice, bob = await self.link(ALICE), await self.link(BOB)
        raw, documents = upload(self.telegram, ALICE, game_files(b"existing upload"))
        body = {"manifest": raw, "source_sha256": "a" * 64}
        first = await self.call("POST", "/v1/games/GTA5/handoff", alice, body)
        self.assertEqual(first["source_sha256"], "a" * 64)
        self.assertEqual(len(first["parts_missing"]), len(documents))
        await forward(self.bot, self.telegram, ALICE, documents[:1])
        retry = await self.call("POST", "/v1/games/GTA5/handoff", alice, body)
        self.assertEqual(len(retry["parts_missing"]), len(documents) - 1)
        self.assertEqual(retry["digest"], first["digest"])
        self.assertEqual((await self.call("GET", "/v1/library", bob))["games"], [])
        conflict = await self.call("POST", "/v1/games/GTA5/handoff", alice,
                                   {**body, "source_sha256": "b" * 64}, status=409)
        self.assertEqual(conflict["error"]["code"], "upload_conflict")
        self.assertEqual(self.store.upload_source(ALICE, "GTA5"), "a" * 64)
        self.assertFalse((self.config.hosts[0].cache_root / str(ALICE)).exists())
        changed = {**raw, "files": raw["files"][:-1]}
        await self.call("PUT", "/v1/games/GTA5/manifest", alice, changed, status=409)
        self.assertEqual(self.store.manifest(ALICE, "GTA5").digest, first["digest"])
        await self.call("POST", "/v1/games/GTA5/handoff", alice,
                        {"manifest": changed, "source_sha256": "a" * 64}, status=409)

    async def test_handoff_does_not_adopt_parts_from_an_unregistered_inventory(self):
        auth = await self.link(ALICE)
        raw, documents = upload(self.telegram, ALICE, game_files(b"unbound"))
        await forward(self.bot, self.telegram, ALICE, documents[:1])
        before = self.store.telegram_parts(ALICE, "GTA5")
        await self.call("POST", "/v1/games/GTA5/handoff", auth,
                        {"manifest": raw, "source_sha256": "a" * 64}, status=409)
        self.assertEqual(self.store.telegram_parts(ALICE, "GTA5"), before)
        self.assertIsNone(self.store.manifest(ALICE, "GTA5"))
        self.assertIsNone(self.store.upload_source(ALICE, "GTA5"))

    async def test_handoff_rejects_invalid_fingerprints_without_registration(self):
        auth = await self.link(ALICE)
        raw, _ = upload(self.telegram, ALICE, game_files())
        for fingerprint in (True, "a" * 63, "a" * 64 + "\n"):
            await self.call("POST", "/v1/games/GTA5/handoff", auth,
                            {"manifest": raw, "source_sha256": fingerprint}, status=400)
        self.assertIsNone(self.store.manifest(ALICE, "GTA5"))

    async def test_handoff_refuses_ambiguous_legacy_registration_without_changes(self):
        auth = await self.link(ALICE)
        raw, _ = upload(self.telegram, ALICE, game_files(b"legacy"))
        original = await self.call("PUT", "/v1/games/GTA5/manifest", auth, raw)
        await self.call("POST", "/v1/games/GTA5/handoff", auth,
                        {"manifest": raw, "source_sha256": "a" * 64}, status=409)
        self.assertEqual(self.store.manifest(ALICE, "GTA5").digest, original["digest"])
        self.assertIsNone(self.store.upload_source(ALICE, "GTA5"))
        self.assertEqual(self.store.telegram_parts(ALICE, "GTA5"), {})

    async def test_manifest_cannot_change_during_play_or_preparation(self):
        auth = await self.link(ALICE)
        await self.upload_game(ALICE, auth)
        original = await self.call("GET", "/v1/games/GTA5", auth)
        raw, _ = upload(self.telegram, ALICE, game_files(b"changed"))
        session = await self.play(auth)
        denied = await self.call("PUT", "/v1/games/GTA5/manifest", auth, raw, status=409)
        self.assertEqual(denied["error"]["code"], "game_busy")
        self.assertEqual(self.store.manifest(ALICE, "GTA5").digest, original["digest"])
        await self.call("POST", f"/v1/sessions/{session['id']}/end", auth, {})
        self.preparer.running = lambda host, user, game: True
        denied = await self.call("PUT", "/v1/games/GTA5/manifest", auth, raw, status=409)
        self.assertEqual(denied["error"]["code"], "game_busy")

    async def test_login_upload_prepare_play(self):
        self.assertEqual((await self.client.get("/v1/me")).status, 401)
        auth = await self.link(ALICE)
        await self.upload_game(ALICE, auth)

        await self.call("POST", "/v1/games/GTA5/prepare", auth, status=202)

        async def prepared():
            return (await self.call("GET", "/v1/games/GTA5", auth))["ready"]
        await until(prepared)

        session = await self.play(auth)
        sid = session["id"]
        self.assertEqual(session["stream"], {"address": "203.0.113.10"})
        self.assertEqual(session["app"], "HALLOW GTA5")
        app = self.sunshine.apps[0]
        self.assertEqual(app["name"], "HALLOW GTA5")
        self.assertIn("PlayGTAV.exe", app["cmd"])
        self.assertTrue(app["wait-all"])
        self.assertGreaterEqual(self.sunshine.unpaired, 1, "other devices are removed before a session")

        # HALLOW starts Moonlight-protocol pairing with the session's name and hands its PIN to the service.
        self.sunshine.request_pairing(session["pairing_name"])
        await self.call("POST", f"/v1/sessions/{sid}/pair", auth, {"pin": "4821"})
        self.assertEqual([c["name"] for c in self.sunshine.clients], [session["pairing_name"]])

        streaming = await self.call("POST", f"/v1/sessions/{sid}/events", auth,
                                    {"event": "first_frame", "client_play_to_frame_ms": 21450})
        self.assertEqual(streaming["state"], "streaming")
        self.assertTrue(streaming["readiness"]["counts_for_fast_start"])
        self.assertTrue(streaming["readiness"]["meets_fast_start"])
        await self.call("POST", f"/v1/sessions/{sid}/heartbeat", auth,
                        {"stats": {"decoded_fps": 59.9, "displayed_fps": 59.8, "rtt_ms": 31}})

        save = self.home / SAVE_DIR / "SGTA50000"
        save.parent.mkdir(parents=True)
        save.write_bytes(b"mission 12 complete")
        ended = await self.call("POST", f"/v1/sessions/{sid}/end", auth, {})
        self.assertEqual(ended["state"], "ended")
        self.assertEqual(self.sunshine.closed, 1)
        self.assertEqual(self.sunshine.clients, [], "the device is unpaired after the session")
        self.assertFalse(save.exists(), "saves leave the host")
        backup = self.store.latest_save(ALICE, "GTA5")
        self.assertTrue(self.telegram.messages[(ALICE, backup.message_id)][1].startswith("HALLOW save GTA5"))
        record = self.store.sessions(ALICE)[-1]
        self.assertEqual(record["stats"][0]["decoded_fps"], 59.9)
        self.assertLess(record["marks"]["play"], record["marks"]["app_ready"])

    async def test_unprepared_play_is_excluded_from_fast_start(self):
        auth = await self.link(ALICE)
        await self.upload_game(ALICE, auth)
        session = await self.play(auth)
        streaming = await self.call("POST", f"/v1/sessions/{session['id']}/events", auth, {"event": "first_frame"})
        self.assertFalse(streaming["readiness"]["counts_for_fast_start"])
        self.assertEqual(streaming["readiness"]["excluded_because"], ["game was not prepared before Play"])

    async def test_missing_parts_fail_with_the_list(self):
        auth = await self.link(ALICE)
        raw, _ = upload(self.telegram, ALICE, game_files())
        await self.call("PUT", "/v1/games/GTA5/manifest", auth, raw)
        refused = await self.call("POST", "/v1/games/GTA5/prepare", auth, status=409)
        self.assertEqual(refused["error"]["code"], "missing_parts")
        session = await self.call("POST", "/v1/sessions", auth, {"game": "GTA5", "device": "x"}, 201)

        async def failed():
            return (await self.call("GET", f"/v1/sessions/{session['id']}", auth))["state"] == "failed"
        await until(failed)
        error = (await self.call("GET", f"/v1/sessions/{session['id']}", auth))["error"]
        self.assertEqual(error["code"], "missing_parts")
        self.assertTrue(error["parts"])

    async def test_no_worker_is_reported_immediately_without_an_endless_queue(self):
        auth = await self.link(ALICE)
        await self.upload_game(ALICE, auth)
        self.pool.hosts.clear()
        refused = await self.call("POST", "/v1/sessions", auth, {"game": "GTA5", "device": "iPhone"}, 503)
        self.assertEqual(refused["error"]["code"], "no_hosts")
        self.assertEqual(self.manager.sessions, {})
        self.assertEqual(self.pool.busy, {})

    async def test_capabilities_disclose_transport_without_claiming_gpu_qualification(self):
        self.assertEqual((await self.client.get("/v1/capabilities")).status, 401)
        auth = await self.link(ALICE)
        info = await self.call("GET", "/v1/capabilities", auth)
        self.assertEqual(info["transport"], "sunshine-gamestream")
        self.assertEqual(info["configured_workers"], 1)
        self.assertFalse(info["iphone_game_execution"])
        self.pool.hosts.clear()
        self.assertEqual((await self.call("GET", "/v1/capabilities", auth))["configured_workers"], 0)

    async def test_lost_client_gets_a_grace_period_then_the_session_ends(self):
        auth = await self.link(ALICE)
        await self.upload_game(ALICE, auth)
        session = await self.play(auth)
        await self.call("POST", f"/v1/sessions/{session['id']}/events", auth, {"event": "first_frame"})
        live = self.manager.sessions[session["id"]]
        await asyncio.sleep(0.25)
        await self.manager.check()
        self.assertEqual(live.state, "reconnecting")
        await self.call("POST", f"/v1/sessions/{session['id']}/events", auth, {"event": "stream_resumed"})
        self.assertEqual(live.state, "streaming")
        await asyncio.sleep(0.25)
        await self.manager.check()
        await asyncio.sleep(0.25)
        await self.manager.check()
        self.assertEqual(live.state, "ended")
        self.assertEqual(live.detail, "client did not come back")

    async def test_second_user_queues_for_the_only_host(self):
        alice, bob = await self.link(ALICE), await self.link(BOB)
        await self.upload_game(ALICE, alice)
        await self.upload_game(BOB, bob)
        first = await self.play(alice)
        waiting = await self.call("POST", "/v1/sessions", bob, {"game": "GTA5", "device": "Bob"}, 201)

        async def queued():
            return (await self.call("GET", f"/v1/sessions/{waiting['id']}", bob))["state"] == "queued"
        await until(queued)
        self.assertEqual((await self.call("GET", f"/v1/sessions/{waiting['id']}", bob))["queue_position"], 1)
        await self.call("GET", f"/v1/sessions/{first['id']}", bob, status=404)   # users only see their own

        await self.call("POST", f"/v1/sessions/{first['id']}/end", alice, {})

        async def bob_ready():
            return (await self.call("GET", f"/v1/sessions/{waiting['id']}", bob))["state"] == "waiting_for_client"
        await until(bob_ready)
        self.assertIn(str(BOB), self.sunshine.apps[0]["working-dir"], "the app now points at Bob's copy")


if __name__ == "__main__":
    unittest.main()
