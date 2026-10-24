# SPDX-License-Identifier: GPL-3.0-or-later
import base64
import hashlib
from pathlib import Path
import ssl
import tempfile
import unittest

from aiohttp import web
from cryptography import x509
from cryptography.hazmat.primitives.serialization import Encoding

from hallow_cloud.__main__ import generate_certificate
from hallow_cloud.sunshine import Sunshine, SunshineError


class SunshineTransportTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.folder = tempfile.TemporaryDirectory(); root = Path(self.folder.name)
        certificate, key = root / "cert.pem", root / "key.pem"
        generate_certificate(certificate, key, "127.0.0.1")
        der = x509.load_pem_x509_certificate(certificate.read_bytes()).public_bytes(Encoding.DER)
        self.pin = hashlib.sha256(der).hexdigest()
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2; context.load_cert_chain(certificate, key)
        self.requests = 0; self.mode = "normal"; self.target_requests = 0
        app = web.Application(); app.router.add_route("*", "/api/apps", self.reply)
        self.runner = web.AppRunner(app); await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", 0, ssl_context=context); await site.start()
        self.url = f"https://127.0.0.1:{site._server.sockets[0].getsockname()[1]}"
        target = web.Application(); target.router.add_get("/", self.redirect_target)
        self.target = web.AppRunner(target); await self.target.setup()
        target_site = web.TCPSite(self.target, "127.0.0.1", 0); await target_site.start()
        self.target_url = f"http://127.0.0.1:{target_site._server.sockets[0].getsockname()[1]}/"
    async def asyncTearDown(self):
        await self.runner.cleanup(); await self.target.cleanup(); self.folder.cleanup()
    async def redirect_target(self, request):
        self.target_requests += 1; return web.json_response({"apps": []})
    async def reply(self, request):
        self.requests += 1
        expected = "Basic " + base64.b64encode(b"operator:synthetic-test-password").decode()
        self.assertEqual(request.headers.get("Authorization"), expected)
        if self.mode == "redirect": return web.Response(status=302, headers={"Location": self.target_url})
        if self.mode == "oversize": return web.Response(body=b"x" * 1_048_577)
        if self.mode == "array": return web.json_response([])
        if self.mode == "error": return web.Response(status=500, text=expected)
        return web.json_response({"apps": [{"name": "Original probe"}]})
    def client(self, pin=None): return Sunshine(self.url, "operator", "synthetic-test-password", pin)

    async def test_self_signed_worker_without_pin_is_rejected_before_auth_request(self):
        client = self.client()
        try:
            self.assertFalse(await client.reachable()); self.assertEqual(self.requests, 0)
        finally: await client.close()
    async def test_exact_pin_accepts_and_wrong_pin_blocks_auth_request(self):
        client = self.client(self.pin)
        try: self.assertEqual(await client.apps(), [{"name": "Original probe"}])
        finally: await client.close()
        self.assertEqual(self.requests, 1)
        bad = self.client("00" * 32)
        try: self.assertFalse(await bad.reachable())
        finally: await bad.close()
        self.assertEqual(self.requests, 1)
    async def test_redirect_cannot_forward_worker_credentials(self):
        self.mode = "redirect"; client = self.client(self.pin)
        try:
            with self.assertRaises(SunshineError): await client.apps()
        finally: await client.close()
        self.assertEqual(self.target_requests, 0)
    async def test_response_size_and_object_shape_are_bounded(self):
        client = self.client(self.pin)
        try:
            for mode in ("oversize", "array"):
                self.mode = mode
                with self.assertRaises(SunshineError): await client.apps()
        finally: await client.close()
    async def test_server_error_body_is_not_exposed(self):
        self.mode = "error"; client = self.client(self.pin)
        try:
            with self.assertRaises(SunshineError) as failure: await client.apps()
            self.assertNotIn("synthetic-test-password", str(failure.exception)); self.assertNotIn("Basic", str(failure.exception))
        finally: await client.close()
    def test_remote_plaintext_and_embedded_credentials_are_rejected(self):
        for url in ("http://203.0.113.1:47990", "https://user:password@127.0.0.1:47990", "https://127.0.0.1/api", "https://127.0.0.1?key=value"):
            with self.assertRaises(ValueError): Sunshine(url, "operator", "synthetic-test-password")
        with self.assertRaises(ValueError): Sunshine("https://127.0.0.1", "operator", "synthetic-test-password", "ab")
