#!/usr/bin/env python3
"""One-session TLS research bridge for the native Arena producer.

The Mac runs simulation/Metal/H264; the phone is a client. No Telegram compute,
production hosting, Windows game support or affordable service is implied.
"""
import argparse
import asyncio
import datetime
import hashlib
import hmac
import ipaddress
import json
import math
import os
from pathlib import Path
import secrets
import ssl
import struct
import time

MAX_PACKET = 3_000_000


def create_identity(directory, host):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
    directory.mkdir(parents=True, exist_ok=True)
    key = ec.generate_private_key(ec.SECP256R1())
    now = datetime.datetime.now(datetime.timezone.utc)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "HALLOW local research")])
    certificate = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(key.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=1))
        .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(host)), x509.DNSName("localhost")]), critical=False)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.KeyUsage(digital_signature=True, content_commitment=False, key_encipherment=False,
            data_encipherment=False, key_agreement=False, key_cert_sign=False, crl_sign=False,
            encipher_only=False, decipher_only=False), critical=True)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .sign(key, hashes.SHA256()))
    key_path, cert_path = directory / "server-key.pem", directory / "server-cert.pem"
    descriptor = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "wb") as output:
        os.fchmod(output.fileno(), 0o600)
        output.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    cert_path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    return cert_path, key_path, certificate.fingerprint(hashes.SHA256()).hex()


async def receive(reader, maximum=MAX_PACKET):
    header = await reader.readexactly(4)
    size, = struct.unpack(">I", header)
    if not 1 <= size <= maximum:
        raise ValueError("Invalid bounded packet length")
    data = await reader.readexactly(size)
    value = json.loads(data)
    if not isinstance(value, dict):
        raise ValueError("Expected message object")
    return header + data, value


class ArenaServer:
    def __init__(self, producer, directory, token, width=1280, fps=60, duration=20):
        self.producer, self.directory, self.token = producer, directory, token
        self.width, self.fps, self.duration = width, fps, duration
        self.active = False
        self.stats = {"authorizedSessions": 0, "rejectedSessions": 0, "forwardedPackets": 0,
                      "forwardedBytes": 0, "inputMessages": 0, "rejectedInputs": 0}

    async def connection(self, reader, writer):
        process = None
        tasks = []
        owns_session = False
        try:
            _, hello = await asyncio.wait_for(receive(reader, maximum=4096), timeout=5)
            if hello.get("kind") != "hello" or not isinstance(hello.get("token"), str) or not hmac.compare_digest(hello["token"], self.token) or self.active:
                self.stats["rejectedSessions"] += 1
                return
            self.active = owns_session = True
            self.stats["authorizedSessions"] += 1
            self.stats["tlsVersion"] = writer.get_extra_info("ssl_object").version()
            self.stats["cipher"] = writer.get_extra_info("ssl_object").cipher()[0]
            report = self.directory / f"host-session-{self.stats['authorizedSessions']}.json"
            process = await asyncio.create_subprocess_exec(str(self.producer), str(self.width), str(self.fps), str(self.duration), str(report),
                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                limit=MAX_PACKET + 4)

            async def frames():
                while True:
                    packet, message = await receive(process.stdout)
                    if message.get("kind") not in {"frame", "audio", "bye"}:
                        raise ValueError("Unexpected producer packet")
                    writer.write(packet)
                    await writer.drain()  # bounded TCP backpressure propagates to the three-frame producer
                    self.stats["forwardedPackets"] += 1; self.stats["forwardedBytes"] += len(packet)
                    if message["kind"] == "bye":
                        return

            async def inputs():
                sequence = 0
                window_start = time.monotonic(); window_count = 0
                while True:
                    packet, message = await receive(reader, maximum=4096)
                    if message.get("kind") == "bye":
                        return
                    window_count += 1
                    if time.monotonic() - window_start >= 1:
                        window_start = time.monotonic(); window_count = 1
                    if (message.get("kind") not in {"input", "pause", "resume"} or type(message.get("sequence")) is not int
                            or not sequence < message["sequence"] <= 2**64 - 1 or window_count > 120
                            or type(message.get("sentAt")) not in {int, float} or not math.isfinite(message["sentAt"]) or message["sentAt"] < 0
                            or any(type(message.get(axis)) is not int or not -1000 <= message[axis] <= 1000 for axis in ("x", "y"))):
                        self.stats["rejectedInputs"] += 1
                        continue
                    sequence = message["sequence"]
                    process.stdin.write(packet); await process.stdin.drain()
                    self.stats["inputMessages"] += 1

            tasks = [asyncio.create_task(frames()), asyncio.create_task(inputs())]
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
            # Producer emits bye after writing its final host report.
            if tasks[0] in done:
                await asyncio.wait_for(process.wait(), timeout=5)
        except (asyncio.IncompleteReadError, asyncio.TimeoutError, ConnectionError, ValueError, BrokenPipeError):
            self.stats["closedOrInvalidConnections"] = self.stats.get("closedOrInvalidConnections", 0) + 1
        finally:
            for task in tasks:
                if not task.done(): task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            if process and process.returncode is None:
                # EOF requests orderly simulation/encoder teardown and a final
                # host receipt. Drain pending frames after the client has left.
                process.stdin.close()
                async def discard_frames():
                    while await process.stdout.read(65_536): pass
                drain = asyncio.create_task(discard_frames())
                try: await asyncio.wait_for(process.wait(), timeout=5)
                except asyncio.TimeoutError:
                    process.kill(); await process.wait()
                finally:
                    drain.cancel(); await asyncio.gather(drain, return_exceptions=True)
            if process:
                stderr = await process.stderr.read()
                if stderr: (self.directory / "producer-stderr.log").write_bytes(stderr[:65_536])
            if owns_session: self.active = False
            # Persist before closing: EOF lets a caller retire its session scope.
            (self.directory / "server-report.json").write_text(json.dumps(self.stats, indent=2) + "\n")
            writer.close()
            try: await writer.wait_closed()
            except (ConnectionError, ssl.SSLError): pass


async def serve(args):
    args.directory.mkdir(parents=True, exist_ok=True)
    cert, key, fingerprint = create_identity(args.directory, args.host)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(cert, key)
    token = secrets.token_hex(32)
    service = ArenaServer(args.producer.resolve(), args.directory, token, args.width, args.fps, args.duration)
    server = await asyncio.start_server(service.connection, args.host, args.port, ssl=context, limit=MAX_PACKET + 4)
    port = server.sockets[0].getsockname()[1]
    configuration = {"host": args.host, "port": port, "certificateSHA256": fingerprint, "token": token}
    config_path = args.directory / "client-config.json"
    descriptor = os.open(config_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w") as output:
        os.fchmod(output.fileno(), 0o600); json.dump(configuration, output)
    print(json.dumps({"listening": True, "port": port, "configuration": str(config_path)}), flush=True)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--producer", type=Path, required=True)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--width", type=int, choices=(320, 640, 1280, 1920), default=1280)
    parser.add_argument("--fps", type=int, choices=(30, 60), default=60)
    parser.add_argument("--duration", type=float, default=20)
    asyncio.run(serve(parser.parse_args()))
