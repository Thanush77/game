#!/usr/bin/env python3
"""Read bounded original game ranges through the new HALLOW's Telegram session.

Developer preparation helper, not a user gameplay step. No remote message writes,
account resets or whole-game downloads. Range hashes describe recovered bytes;
they do not certify the remainder of an archive.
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
MANIFEST = ROOT / 'Reports/local/hallow-gameplay-restart-20261201/phone-intake-v1/gta-manifest.json'
BUNDLE = 'local.drive.uitests.xctrunner'
DEVICE = 'BAF81B3E-0311-477E-A0E2-057C31D013BA'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def validate_ranges(ranges, manifest):
    if not isinstance(ranges, list) or not 1 <= len(ranges) <= 128:
        raise ValueError('Expected 1..128 ranges')
    files = {f['path']: f for f in manifest['files']}
    ids, total = set(), 0
    for r in ranges:
        rid = r.get('id')
        if not isinstance(rid, str) or not 1 <= len(rid) <= 64 or not all(c.isascii() and (c.isalnum() or c in '-_') for c in rid) or rid in ids:
            raise ValueError('Invalid or duplicated range ID')
        ids.add(rid)
        path, offset, length = (r.get(k) for k in ('path', 'offset', 'length'))
        if path not in files or type(offset) is not int or type(length) is not int or offset < 0 or not 0 < length <= 8 * 1_048_576 or offset + length > files[path]['size']:
            raise ValueError('Invalid range or unknown source')
        total += length
    if total > 32 * 1_048_576:
        raise ValueError('Request exceeds 32 MiB')
    return total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ranges', required=True, type=Path, help='JSON array of id/path/offset/length')
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--manifest', type=Path, default=MANIFEST)
    parser.add_argument('--device', default=DEVICE)
    args = parser.parse_args()
    raw = args.manifest.read_bytes()
    if len(raw) > 1_048_576 or args.ranges.stat().st_size > 1_048_576:
        raise ValueError('Oversized request metadata')
    ranges = json.loads(args.ranges.read_text())
    total = validate_ranges(ranges, json.loads(raw))
    out = args.output.resolve(); out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False); out.chmod(0o700)
    stage = out / 'GTAIntake'; stage.mkdir()
    run_id = 'ranges-' + uuid.uuid4().hex
    (stage / 'manifest.json').write_bytes(raw)
    request = dict(schema=1, mode='ranges', runID=run_id, manifestSHA256=digest(raw), ranges=ranges)
    (stage / 'request.json').write_text(json.dumps(request, indent=2) + '\n')
    receipt = dict(status='INCOMPLETE', runID=run_id, startedUTC=datetime.now(timezone.utc).isoformat(),
        manifestSHA256=digest(raw), requestedBytes=total, ranges=ranges, messagesSent=0,
        gameExecuted=False, gameplayQualified=False, commands=[])

    def run(arguments, label, timeout=30, required=True):
        cmd = ['xcrun', 'devicectl', '--timeout', str(timeout), '--json-output', str(out / (label + '.json')), *map(str, arguments)]
        receipt['commands'].append(cmd)
        with (out / (label + '.log')).open('w') as log:
            result = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, timeout=timeout + 10)
        if required and result.returncode:
            raise RuntimeError('Device command failed: ' + label)
        return result.returncode == 0

    def copy_from(source, target, label, required=True):
        return run(['device', 'copy', 'from', '--device', args.device, '--domain-type', 'appDataContainer',
            '--domain-identifier', BUNDLE, '--source', source, '--destination', target], label, required=required)

    try:
        run(['device', 'info', 'lockState', '--device', args.device], 'lock-state')
        if json.loads((out / 'lock-state.json').read_text()).get('result', {}).get('passcodeRequired') is not False:
            raise RuntimeError('The iPhone needs to be unlocked for this read')
        run(['device', 'copy', 'to', '--device', args.device, '--domain-type', 'appDataContainer',
            '--domain-identifier', BUNDLE, '--source', stage, '--destination', 'Documents/GTAIntake'], 'request')
        run(['device', 'process', 'launch', '--device', args.device, '--terminate-existing', BUNDLE,
            '--', '-hallow2', '-gta-intake'], 'launch')
        deadline = time.monotonic() + 420
        device = None
        for index in range(150):
            if time.monotonic() > deadline:
                raise TimeoutError('No completed source-range receipt within seven minutes')
            target = out / ('observed-' + str(index) + '.json')
            if copy_from('Documents/GTAIntakeOutput/result.json', target, 'observe-' + str(index), required=False):
                candidate = json.loads(target.read_text())
                if candidate.get('runID') == run_id:
                    device = candidate
                    if device.get('error'):
                        raise RuntimeError(device['error'])
                    if device['status'] == 'EXISTING_GTA_TELEGRAM_RANGES_RECOVERED_IN_NEW_HALLOW':
                        break
            time.sleep(3)
        if not device or device.get('status') != 'EXISTING_GTA_TELEGRAM_RANGES_RECOVERED_IN_NEW_HALLOW':
            raise RuntimeError('Source range read did not complete')
        if device.get('manifestSHA256') != digest(raw) or device.get('accountMatchesManifest') is not True or device.get('messagesSent') != 0 or device.get('gameExecuted') is not False:
            raise ValueError('Device source binding or operation scope differs')
        recovered = device.get('recoveredRanges', [])
        if len(recovered) != len(ranges) or len({r['id'] for r in recovered}) != len(ranges):
            raise ValueError('Unexpected result set')
        expected = {r['id']: r for r in ranges}
        folder = out / 'Ranges'; folder.mkdir()
        for r in recovered:
            if {k: r.get(k) for k in ('id', 'path', 'offset', 'length')} != expected.get(r['id']):
                raise ValueError('Returned source range differs')
            target = folder / (r['id'] + '.bin')
            copy_from('Documents/GTAIntakeOutput/' + run_id + '/' + target.name, target, 'recover-' + r['id'])
            data = target.read_bytes()
            if len(data) != r['length'] or digest(data) != r['sha256']:
                raise ValueError('Recovered source range hash/length differs')
            print(f"{r['path']} offset={r['offset']} bytes={len(data)}", flush=True)
        (out / 'device-result.json').write_text(json.dumps(device, indent=2) + '\n')
        receipt.update(status='NEW_HALLOW_TELEGRAM_GTA_SOURCE_RANGES_RECOVERED', recoveredRanges=recovered)
    except BaseException as error:
        receipt['error'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        receipt['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        (out / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')


if __name__ == '__main__':
    main()
