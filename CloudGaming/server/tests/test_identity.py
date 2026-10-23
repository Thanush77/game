# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest

from hallow_cloud.__main__ import generate_certificate


class IdentityTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "darwin", "Requires Apple's certificate policy")
    def test_generated_identity_passes_apple_server_policy_and_rejects_wrong_host(self):
        with tempfile.TemporaryDirectory() as folder:
            cert, key = Path(folder) / "server.pem", Path(folder) / "key.pem"
            generate_certificate(cert, key, "127.0.0.1")
            self.assertEqual(stat.S_IMODE(key.stat().st_mode), 0o600)
            command = ["/usr/bin/security", "verify-cert", "-c", str(cert), "-r", str(cert), "-p", "ssl", "-L", "-N", "-q"]
            good = subprocess.run(command + ["-n", "127.0.0.1"], capture_output=True)
            self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
            self.assertNotEqual(subprocess.run(command + ["-n", "192.0.2.1"], capture_output=True).returncode, 0)

    def test_existing_identity_cannot_be_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            cert, key = Path(folder) / "server.pem", Path(folder) / "key.pem"
            generate_certificate(cert, key, "localhost")
            original = key.read_bytes()
            with self.assertRaises(FileExistsError): generate_certificate(cert, key, "localhost")
            self.assertEqual(key.read_bytes(), original)
