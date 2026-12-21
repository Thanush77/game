#!/usr/bin/env python3
"""Read the existing GTA upload through the new stored-view HALLOW account.

Requires an installed build containing -gta-intake. It preserves account/game
data and sends no Telegram messages. This is asset intake, not gameplay.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / 'Reports/local/hallow-gameplay-restart-20261201/phone-intake-v1/gta-manifest.json'
ARCHIVES = {
    'common.rpf': '211bc36d03c0039c67e63b81d523b55345678cc09d48e24f8545311b10d89453',
    'x64a.rpf': '1738c8481fb46c31439ca112e937953de69bbd135c1a50baea04b1d1a5f3dd31',
}

def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(65_536), b''):
            h.update(block)
    return h.hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--manifest', type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument('--device', default='BAF81B3E-0311-477E-A0E2-057C31D013BA')
    args = parser.parse_args()
    out = args.output.resolve(); out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False); out.chmod(0o700)
    run_id = 'gta-' + uuid.uuid4().hex
    stage = out / 'GTAIntake'; stage.mkdir()
    raw = args.manifest.read_bytes()
    if len(raw) > 1_048_576:
        raise ValueError('Manifest exceeds intake bound')
    (stage / 'manifest.json').write_bytes(raw); (stage / 'manifest.json').chmod(0o600)
    (stage / 'request.json').write_text(json.dumps(dict(schema=1, runID=run_id,
        manifestSHA256=hashlib.sha256(raw).hexdigest(), selectedArchiveSHA256=ARCHIVES), indent=2) + '\n')
    receipt = dict(status='INCOMPLETE', runID=run_id, startedUTC=datetime.now(timezone.utc).isoformat(),
        manifestSHA256=hashlib.sha256(raw).hexdigest(), phoneUsed=False, liveTelegram=False,
        existingAccountsPreserved=True, gameExecuted=False, gameplayQualified=False, commands=[])
    bundle = 'local.drive.uitests.xctrunner'
    def run(arguments, label, timeout=30, required=True):
        cmd = ['xcrun', 'devicectl', '--timeout', str(timeout), '--json-output', str(out / (label + '.json')), *map(str, arguments)]
        receipt['commands'].append(cmd)
        with (out / (label + '.log')).open('w') as log:
            result = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, timeout=timeout + 10)
        if required and result.returncode:
            raise RuntimeError('Device command failed: ' + label + '; see its log')
        return result.returncode == 0
    def copy_from(source, target, label, timeout=30, required=True):
        return run(['device', 'copy', 'from', '--device', args.device, '--domain-type', 'appDataContainer',
            '--domain-identifier', bundle, '--source', source, '--destination', target], label, timeout, required)
    try:
        run(['device', 'info', 'lockState', '--device', args.device], 'lock-state')
        receipt['phoneUsed'] = True
        lock = json.loads((out / 'lock-state.json').read_text()).get('result', {})
        if lock.get('passcodeRequired') is not False:
            raise RuntimeError('Unlock the connected iPhone before intake')
        run(['device', 'copy', 'to', '--device', args.device, '--domain-type', 'appDataContainer',
             '--domain-identifier', bundle, '--source', stage, '--destination', 'Documents/GTAIntake'], 'request')
        run(['device', 'process', 'launch', '--device', args.device, '--terminate-existing', bundle,
             '--', '-hallow2', '-gta-intake'], 'launch')
        deadline = time.monotonic() + 420; last = None; device = None
        for index in range(150):
            if time.monotonic() > deadline:
                raise TimeoutError('No completed read-only GTA intake within seven minutes')
            target = out / ('observed-' + str(index) + '.json')
            if copy_from('Documents/GTAIntakeOutput/result.json', target, 'observe-' + str(index), required=False):
                candidate = json.loads(target.read_text())
                if not candidate.get('runID') and candidate.get('error') and candidate.get('startedUTC', '') >= receipt['startedUTC'][:19]:
                    raise RuntimeError('Device rejected the intake request: ' + candidate['error'])
                if candidate.get('runID') == run_id:
                    device = candidate
                    summary = {k: device.get(k) for k in ['status', 'declaredFiles', 'resolvedParts', 'error']}
                    if summary != last:
                        print(json.dumps(summary), flush=True); last = summary
                    if device.get('error'):
                        raise RuntimeError(device['error'])
                    if device['status'] == 'EXISTING_GTA_TELEGRAM_INPUT_VERIFIED_IN_NEW_HALLOW':
                        break
            time.sleep(3)
        if not device or device['status'] != 'EXISTING_GTA_TELEGRAM_INPUT_VERIFIED_IN_NEW_HALLOW':
            raise RuntimeError('GTA intake did not complete')
        if device.get('messagesSent') != 0 or device.get('gameExecuted') is not False or device.get('manifestSHA256') != receipt['manifestSHA256']:
            raise ValueError('Device intake scope or manifest binding differs')
        files = device.get('recoveredArchives', [])
        if {f['path'] for f in files} != set(ARCHIVES) or len(files) != 2:
            raise ValueError('Unexpected recovered archive set')
        source = out / 'Source'; source.mkdir()
        for item in files:
            name = item['path']; target = source / name
            copy_from('Documents/GTAIntakeOutput/' + run_id + '/' + name, target, 'recover-' + name, timeout=90)
            if target.stat().st_size != item['bytes'] or sha(target) != item['sha256'] or item['sha256'] != ARCHIVES[name]:
                raise ValueError('USB recovery differs from the bound GTA archive')
        (out / 'device-result.json').write_text(json.dumps(device, indent=2) + '\n')
        receipt.update(status='NEW_HALLOW_GTA_TELEGRAM_ARCHIVES_RECOVERED_NOT_GAMEPLAY',
            liveTelegram=True, files=files, declaredFiles=device['declaredFiles'], resolvedParts=device['resolvedParts'])
        print(receipt['status'], flush=True)
    except BaseException as error:
        receipt['error'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        receipt['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (out / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')

if __name__ == '__main__':
    main()
