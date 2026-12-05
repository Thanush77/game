#!/usr/bin/env python3
"""Qualify sparse priming with our detached native all-page fixture.

Never launches a game or changes game files. Does not demonstrate standalone
preparation: this developer qualification still uses the connected Mac.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'DerivedData/Build/Products/Debug-iphoneos/RuntimeDeviceProbe.app'
BUNDLE = 'local.RuntimeDeviceProbe'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--device', default='BAF81B3E-0311-477E-A0E2-057C31D013BA')
parser.add_argument('--pool-mib', type=int, choices=(32, 128, 512), default=32)
parser.add_argument('--priming', choices=('full', 'page-touch', 'none'), default='page-touch',
                    help='none tests whether untouched pages remain executable after detach; never a game default.')
args = parser.parse_args()
output = ROOT / 'Reports/local' / ('pool-pages-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
output.mkdir(parents=True)
pool_bytes = args.pool_mib << 20


def device(name, command):
    result_file = output / (name + '.json')
    split = command.index('--') if '--' in command else len(command)
    full = [*command[:split], '--json-output', str(result_file), '--timeout', '60', *command[split:]]
    result = subprocess.run(['xcrun', 'devicectl', 'device', *full],
                            capture_output=True, text=True, timeout=70)
    (output / (name + '.log')).write_text(result.stdout + result.stderr)
    if result.returncode or not result_file.exists():
        raise RuntimeError('Device operation failed: ' + name)
    data = json.loads(result_file.read_text())
    if data.get('info', {}).get('outcome') != 'success':
        raise RuntimeError('Device rejected: ' + name)
    return data['result']


def pull_report():
    destination = output / 'last-probe.json'
    destination.unlink(missing_ok=True)
    device('copy', ['copy', 'from', '--device', args.device, '--domain-type', 'appDataContainer',
                    '--domain-identifier', BUNDLE, '--source', 'Documents/last-probe.json',
                    '--destination', str(destination)])
    return json.loads(destination.read_text())


try:
    subprocess.run(['codesign', '--verify', '--deep', '--strict', str(APP)], check=True)
    device('install', ['install', 'app', '--device', args.device, str(APP)])
    try:
        previous = pull_report().get('runID')
    except RuntimeError:
        previous = None
    launched_at = datetime.now(timezone.utc).replace(microsecond=0)
    launch = device('launch', ['process', 'launch', '--device', args.device,
                              '--terminate-existing', BUNDLE, '--', '--run-pool-page-check'])
    pid = launch['process']['processIdentifier']
    preparation = output / 'preparation.json'
    commands = output / 'prepare.lldb'
    commands.write_text('\n'.join([
        'script lldb.debugger.SetAsync(False)',
        'settings set target.preload-symbols false',
        'settings set symbols.enable-external-lookup false',
        f'device select {args.device}',
        f'target create "{APP / "RuntimeDeviceProbe"}"',
        f'device process attach --pid {pid}',
        f'script import sys; sys.path.insert(0, "{ROOT / "Scripts"}"); import lldb_allocation_probe as p; '
        f'p.prepare_pool_qualification(lldb.debugger, {str(preparation)!r}, pool_bytes={pool_bytes}, prime_mode={args.priming!r})',
        'process detach', 'quit',
    ]) + '\n')
    began = time.monotonic()
    result = subprocess.run(['xcrun', 'lldb', '-b', '-s', str(commands)], capture_output=True, text=True, timeout=900)
    (output / 'lldb.log').write_text(result.stdout + result.stderr)
    prepared = json.loads(preparation.read_text()) if preparation.exists() else {}
    if (result.returncode or prepared.get('status') != 'PREPARED_NOT_EXECUTED' or
        prepared.get('processIdentifier') != pid or f'Process {pid} detached' not in result.stdout):
        raise RuntimeError('Preparation failed; inspect lldb.log')
    print('Prepared and detached. Waiting for original native page execution.', flush=True)
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        time.sleep(2)
        report = pull_report()
        if report.get('runID') != previous and report.get('status') != 'RUNNING':
            break
    else:
        raise RuntimeError('Fresh detached fixture result unavailable')
    pages = pool_bytes // 16384
    events = report.get('events', [])
    def current_event(event):
        try:
            return datetime.fromisoformat(event['time'].replace('Z', '+00:00')) >= launched_at
        except (KeyError, ValueError):
            return False
    passed = (report.get('status', '').startswith('PASS — every pool page') and
              report.get('debuggerAttached') is False and
              any(current_event(e) and e['stage'] == 'allPagesExecutionPending' and e['value'] == pages for e in events) and
              any(current_event(e) and e['stage'] == 'poolAllCodeReturned' and e['value'] == pages * 4 for e in events) and
              any(current_event(e) and e['stage'] == 'poolReleased' for e in events))
    assessment = dict(passed=passed, scope='Original native fixture only; not gameplay or standalone launch',
                      appSHA256=hashlib.sha256((APP / 'RuntimeDeviceProbe').read_bytes()).hexdigest(),
                      poolBytes=pool_bytes, priming=args.priming, debuggerAttached=report.get('debuggerAttached'),
                      launchedAtUTC=launched_at.isoformat(),
                      runID=report.get('runID'), preparation=prepared,
                      elapsedSeconds=time.monotonic() - began, verifiedPages=pages if passed else 0,
                      verifiedCalls=pages * 4 if passed else 0)
    (output / 'assessment.json').write_text(json.dumps(assessment, indent=2) + '\n')
    print('PASS' if passed else 'FAIL', output)
    sys.exit(0 if passed else 1)
except (RuntimeError, subprocess.SubprocessError) as error:
    print(str(error), 'Evidence:', output, file=sys.stderr)
    sys.exit(1)
