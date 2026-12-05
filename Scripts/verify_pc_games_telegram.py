#!/usr/bin/env python3
"""Verify the signed product, embedded client/crypto and resources without login."""
import argparse
import hashlib
import json
import plistlib
import subprocess
from pathlib import Path
from isolate_telegram_crypto import RENAMES
from telegram_build_inputs import load_telegram_inputs

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--build', required=True, type=Path)
parser.add_argument('--config', type=Path, default=ROOT / 'Reports/local/TelegramConfig.plist')
args = parser.parse_args()
build = args.build.resolve()
app = build / 'PCGames.app'
manifest = json.loads((build / 'manifest.json').read_text())
binary = app / 'PCGames'
archive, values, licenses, native = load_telegram_inputs(args.config)
assert manifest['telegramClientEmbedded'] is True
assert manifest['telegramArchiveSHA256'] == native['archiveSHA256']
assert manifest['executableSHA256'] == hashlib.sha256(binary.read_bytes()).hexdigest()
assert plistlib.loads((app / 'Info.plist').read_bytes())['CFBundleIdentifier'] == 'local.PCGameRuntime'
assert plistlib.loads((app / 'TelegramConfig.plist').read_bytes()) == values
assert not (app / 'gta-startup-root/game').exists(), 'No game files may be bundled in this product'
for source, name in licenses:
    assert (app / 'Telegram-Licenses' / name).read_bytes() == source.read_bytes()
subprocess.run(['codesign', '--verify', '--deep', '--strict', str(app)], check=True)
symbols = subprocess.check_output(['xcrun', 'nm', '-aU', str(binary)], text=True, stderr=subprocess.DEVNULL)
addresses = {}
for line in symbols.splitlines():
    parts = line.split()
    if len(parts) == 3:
        addresses[parts[2]] = parts[0]
for name in ('_td_create_client_id', '_td_send', '_td_receive', '_td_execute',
             '_pcgr_telegram_create', '_pcgr_telegram_receive', '_pcgr_telegram_send'):
    assert name in addresses, 'Missing embedded client symbol: ' + name
for original, isolated in RENAMES.items():
    assert original in addresses and isolated in addresses
    assert addresses[original] != addresses[isolated], 'Native crypto implementations must remain separate'
for name, digest in manifest['sourceSHA256'].items():
    assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, 'Source changed: ' + name
report = dict(status='SIGNED_PRODUCT_VERIFIED_NOT_INSTALLED',
              buildID=manifest['diagnosticBuildID'], executableSHA256=manifest['executableSHA256'],
              embeddedOfficialTDLib=True, cryptoSymbolsIsolated=True,
              credentialsBundled=True, libraryNoticesBundled=True, gameFilesBundled=False,
              installed=False, accountAuthenticated=False, physicalDownloadTested=False,
              onDemandGameFilesIntegrated=False, startupPerformanceMeasured=False)
(build / 'telegram-verification.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
