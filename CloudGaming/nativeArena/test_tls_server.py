import asyncio
import json
import os
from pathlib import Path
import ssl
import stat
import struct
import subprocess
import sys
import tempfile
import unittest

from tls_server import ArenaServer, create_identity, receive


class WireTests(unittest.IsolatedAsyncioTestCase):
    @unittest.skipUnless(sys.platform == "darwin", "Uses Apple's TLS server trust policy")
    async def test_apple_server_trust_and_wrong_host_rejection(self):
        with tempfile.TemporaryDirectory() as folder:
            cert, _, _ = create_identity(Path(folder), "127.0.0.1")
            command = ["/usr/bin/security", "verify-cert", "-c", str(cert), "-r", str(cert), "-p", "ssl", "-L", "-N", "-q"]
            good = subprocess.run(command + ["-n", "127.0.0.1"], capture_output=True)
            self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
            bad = subprocess.run(command + ["-n", "192.0.2.1"], capture_output=True)
            self.assertNotEqual(bad.returncode, 0)

    async def test_fragmented_frame_and_invalid_lengths(self):
        encoded = json.dumps({"kind": "input", "sequence": 42}).encode()
        reader = asyncio.StreamReader()
        task = asyncio.create_task(receive(reader))
        packet = struct.pack(">I", len(encoded)) + encoded
        for byte in packet:
            reader.feed_data(bytes([byte]))
        raw, parsed = await task
        self.assertEqual(raw, packet); self.assertEqual(parsed["sequence"], 42)
        for size in [0, 3_000_001, 2**32 - 1]:
            reader = asyncio.StreamReader(); reader.feed_data(struct.pack(">I", size))
            with self.assertRaises(ValueError): await receive(reader)

    async def test_real_tls_trust_and_unauthorized_session_rejection(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            cert, key, pin = create_identity(directory, "127.0.0.1")
            self.assertEqual(stat.S_IMODE(key.stat().st_mode), 0o600)
            self.assertEqual(len(pin), 64)
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.load_cert_chain(cert, key)
            service = ArenaServer(directory / "must-not-start", directory, "a" * 64)
            server = await asyncio.start_server(service.connection, "127.0.0.1", 0, ssl=context)
            port = server.sockets[0].getsockname()[1]
            try:
                loop = asyncio.get_running_loop()
                expected_tls_errors = []
                old_handler = loop.get_exception_handler()
                def expected_rejection(loop, context):
                    if isinstance(context.get("exception"), (ConnectionResetError, ssl.SSLError)):
                        expected_tls_errors.append(context)
                    elif old_handler: old_handler(loop, context)
                    else: loop.default_exception_handler(context)
                loop.set_exception_handler(expected_rejection)
                try:
                    with self.assertRaises(ssl.SSLCertVerificationError):
                        await asyncio.open_connection("127.0.0.1", port, ssl=ssl.create_default_context())
                    await asyncio.sleep(0.01)
                finally:
                    loop.set_exception_handler(old_handler)
                trusted = ssl.create_default_context(cafile=str(cert))
                reader, writer = await asyncio.open_connection("127.0.0.1", port, ssl=trusted)
                payload = json.dumps({"kind": "hello", "token": "b" * 64}).encode()
                writer.write(struct.pack(">I", len(payload)) + payload); await writer.drain()
                self.assertEqual(await asyncio.wait_for(reader.read(1), 5), b"")
                writer.close(); await writer.wait_closed()
                self.assertEqual(service.stats["authorizedSessions"], 0)
                self.assertEqual(service.stats["rejectedSessions"], 1)
                self.assertTrue((directory / "server-report.json").is_file())
            finally:
                server.close(); await server.wait_closed()


if __name__ == "__main__":
    unittest.main()
