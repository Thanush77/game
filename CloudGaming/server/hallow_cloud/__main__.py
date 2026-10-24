# SPDX-License-Identifier: GPL-3.0-or-later
"""python -m hallow_cloud [--config FILE] serve | gencert --name HOST | fingerprint"""
from __future__ import annotations

import argparse
import asyncio
import datetime
import hashlib
import ipaddress
import logging
import os
import ssl
from pathlib import Path

from aiohttp import web

from . import config as config_module
from .api import build_app
from .bot import Bot
from .hosts import HostPool
from .preparation import Preparer
from .profiles import load_profiles
from .saves import Saves
from .sessions import SessionManager
from .store import Store
from .telegram import TelethonGateway
from .worker_lock import WorkerLock

log = logging.getLogger("hallow_cloud")


def cert_fingerprint(cert: Path) -> str:
    return hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest()


def generate_certificate(cert: Path, key: Path, name: str) -> None:
    """Self-signed P-256 certificate; HALLOW pins its SHA-256, delivered by the bot."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

    private = ec.generate_private_key(ec.SECP256R1())
    try:
        alt = x509.IPAddress(ipaddress.ip_address(name))
    except ValueError:
        alt = x509.DNSName(name)
    now = datetime.datetime.now(datetime.timezone.utc)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
    certificate = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject)
                   .public_key(private.public_key()).serial_number(x509.random_serial_number())
                   .not_valid_before(now - datetime.timedelta(minutes=5))
                   .not_valid_after(now + datetime.timedelta(days=825))
                   .add_extension(x509.SubjectAlternativeName([alt]), critical=False)
                   .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
                   .add_extension(x509.KeyUsage(digital_signature=True, content_commitment=False, key_encipherment=False,
                       data_encipherment=False, key_agreement=False, key_cert_sign=False, crl_sign=False,
                       encipher_only=False, decipher_only=False), critical=True)
                   .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
                   .sign(private, hashes.SHA256()))
    cert.parent.mkdir(parents=True, exist_ok=True)
    key.parent.mkdir(parents=True, exist_ok=True)
    if cert.exists(): raise FileExistsError("preserve the existing identity; choose new certificate/key paths")
    descriptor = os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as output:
        output.write(private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                          serialization.NoEncryption()))
    cert.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))


async def serve(cfg: config_module.Config) -> None:
    if cfg.telegram is None:
        raise SystemExit("the [telegram] section is required to serve")
    with WorkerLock(cfg.data_dir):
        await serve_exclusive(cfg)


async def serve_exclusive(cfg: config_module.Config) -> None:
    store = Store(cfg.data_dir / "hallow.db")
    profiles = load_profiles(cfg.profiles_dir)
    fingerprint = cert_fingerprint(cfg.api.tls_cert) if cfg.api.tls_cert else None
    bot = Bot(store, lambda: {"api": cfg.api.public_url, "cert_sha256": fingerprint})
    gateway = TelethonGateway(cfg.telegram.api_id, cfg.telegram.api_hash, cfg.telegram.bot_token,
                              cfg.telegram.session, bot.on_text, bot.on_document)
    bot.telegram = gateway
    pool = HostPool(cfg.hosts, store)
    manager: SessionManager | None = None
    preparer = Preparer(store, gateway, profiles, cfg.prepare_parallel,
                        protected=lambda: manager.protected() if manager else set())
    manager = SessionManager(cfg, store, pool, preparer, Saves(store, gateway, profiles), profiles)

    tls = None
    if cfg.api.tls_cert and cfg.api.tls_key:
        tls = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        tls.load_cert_chain(cfg.api.tls_cert, cfg.api.tls_key)
    else:
        log.warning("serving plain HTTP: put the API behind TLS before exposing it")

    await gateway.start()
    runner = web.AppRunner(build_app(store, pool, preparer, manager))
    await runner.setup()
    await web.TCPSite(runner, cfg.api.bind, cfg.api.port, ssl_context=tls).start()
    manager.start_watchdog()
    log.info("HALLOW cloud service on %s:%d, %d host(s), games: %s", cfg.api.bind, cfg.api.port,
             len(cfg.hosts), ", ".join(profiles) or "none")
    try:
        await asyncio.Event().wait()
    finally:
        await manager.stop()
        await runner.cleanup()
        await gateway.stop()
        await pool.close()
        store.close()


def main() -> None:
    parser = argparse.ArgumentParser(prog="hallow_cloud")
    parser.add_argument("--config", type=Path, default=Path("hallow-cloud.toml"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve")
    gencert = commands.add_parser("gencert", help="create the API's TLS certificate")
    gencert.add_argument("--name", required=True, help="public IP address or DNS name of the API")
    commands.add_parser("fingerprint", help="print the API certificate's SHA-256")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    cfg = config_module.load(args.config)
    if args.command == "serve":
        asyncio.run(serve(cfg))
    elif args.command == "gencert":
        if not (cfg.api.tls_cert and cfg.api.tls_key):
            raise SystemExit("set api.tls_cert and api.tls_key in the configuration first")
        generate_certificate(cfg.api.tls_cert, cfg.api.tls_key, args.name)
        print(cert_fingerprint(cfg.api.tls_cert))
    elif args.command == "fingerprint":
        print(cert_fingerprint(cfg.api.tls_cert))


if __name__ == "__main__":
    main()
