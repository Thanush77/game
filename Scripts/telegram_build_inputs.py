"""Validate the pinned client without exposing account/application credentials."""
import hashlib
import json
import plistlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_telegram_inputs(config):
    report = json.loads((ROOT / 'Reports/local/telegram-ios-20261004/build.json').read_text())
    archive = ROOT / report.get('archivePath', '')
    digest = hashlib.sha256()
    if archive.is_file():
        with archive.open('rb') as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(block)
    if (report.get('status') != 'BUILT_NOT_AUTHENTICATED' or
            report.get('tdlibSourceCommit') != '42e6a5259551178d1dab54a22ad96d14bd906e20' or
            report.get('opensslSourceCommit') != '45e844fa2a14ec92d146bd8f5778ac130b6625fb' or
            report.get('cryptoSymbolsVerified') is not True or not archive.is_file() or
            digest.hexdigest() != report.get('archiveSHA256')):
        raise RuntimeError('Build the pinned, crypto-isolated Telegram client first')
    try:
        values = plistlib.loads(Path(config).read_bytes())
        identifier, api_hash = values.get('api_id'), values.get('api_hash')
        valid = (type(identifier) is int and 0 < identifier <= 2147483647 and
                 isinstance(api_hash, str) and len(api_hash) == 32 and
                 all(c in '0123456789abcdefABCDEF' for c in api_hash))
    except Exception:
        valid = False
    if not valid:
        raise RuntimeError('Provide valid Telegram application credentials in the local plist')
    licenses = [(ROOT / path, name) for path, name in (
        ('ThirdParty/downloads/tdlib/LICENSE_1_0.txt', 'TDLib.txt'),
        ('ThirdParty/downloads/openssl/LICENSE.txt', 'OpenSSL.txt'),
        ('ThirdParty/downloads/tdlib/sqlite/sqlite/LICENSE', 'SQLite.txt'))]
    if not all(path.is_file() for path, _ in licenses):
        raise RuntimeError('The Telegram library notices are missing')
    return archive, values, licenses, report
