#!/usr/bin/env python3
"""Install and run the Wine console probe on the connected, user-confirmed iPhone.

Sequence: install the signed RuntimeDeviceProbe, launch it with
--run-wine-probe, wait until it has shaped its address space, let public LLDB
allocate and zero a 128 MiB RX pool and detach, then collect the app's report
and logs. Only the project's own console fixture runs; no game code.
"""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import json
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / 'Reports/local'
APP = ROOT / 'DerivedData/Build/Products/Debug-iphoneos/RuntimeDeviceProbe.app'
BUNDLE_ID = 'local.RuntimeDeviceProbe'

parser = argparse.ArgumentParser()
parser.add_argument('--device', default='BAF81B3E-0311-477E-A0E2-057C31D013BA')
parser.add_argument('--priming', choices=['full', 'page-touch'], default='full', help='Page-touch is a physical qualification experiment, not the deployed game default.')
parser.add_argument('--skip-install', action='store_true')
parser.add_argument('--fixture', choices=['console', 'd3d11', 'present', 'geometry', 'exec-memory', 'network', 'thread-context', 'api-hooks'], default='console')
parser.add_argument('--pool-mib', type=int, choices=[128, 256, 512], default=128)
parser.add_argument('--cooperative-context', action='store_true',
                    help='Test cooperative Wine/FEX thread suspension at translated block boundaries.')
parser.add_argument('--context-single-instruction', action='store_true',
                    help='Diagnostic comparison with existing FEX_MAXINST=1; slower, not a gameplay preset.')
args = parser.parse_args()
if args.context_single_instruction and not args.cooperative_context:
    parser.error('--context-single-instruction requires --cooperative-context')
POOL_BYTES = args.pool_mib * 1024 * 1024

def devicectl(name, *command, timeout=120):
    output = LOCAL / f'wine-probe-{name}.json'
    output.unlink(missing_ok=True)
    # Options after "--" go to the launched app, so --json-output must precede it.
    split = command.index('--') if '--' in command else len(command)
    command = [*command[:split], '--json-output', str(output), *command[split:]]
    result = subprocess.run(['xcrun', 'devicectl', *command],
                            capture_output=True, text=True, timeout=timeout)
    (LOCAL / f'wine-probe-{name}.log').write_text(result.stdout + result.stderr)
    data = json.loads(output.read_text()) if output.exists() else {}
    return result.returncode, data

def copy_from_device(source, destination):
    code, _ = devicectl('copy', 'device', 'copy', 'from', '--device', args.device,
                        '--domain-type', 'appDataContainer', '--domain-identifier', BUNDLE_ID,
                        '--source', source, '--destination', str(destination), '--timeout', '30')
    return code == 0 and destination.exists()

def device_report():
    destination = LOCAL / 'wine-probe-device-report.json'
    destination.unlink(missing_ok=True)
    if not copy_from_device('Documents/last-wine-probe.json', destination):
        return None
    try:
        return json.loads(destination.read_text())
    except json.JSONDecodeError:
        return None

if not args.skip_install:
    code, _ = devicectl('install', 'device', 'install', 'app', '--device', args.device, str(APP), timeout=900)
    if code:
        sys.exit('Install failed; see Reports/local/wine-probe-install.log')
    print('Installed', APP.name)

# The container keeps earlier reports; only a run ID first seen after this
# launch counts as evidence for it.
previous = device_report()
stale_run = previous.get('runID') if previous else None

probe_args = [f'--wine-fixture={args.fixture}', f'--wine-pool-mib={args.pool_mib}']
if args.cooperative_context:
    probe_args.append('--wine-cooperative-context')
if args.context_single_instruction:
    probe_args.append('--wine-context-single-instruction')
code, launch = devicectl('launch', 'device', 'process', 'launch', '--device', args.device,
                         '--terminate-existing', '--timeout', '30', BUNDLE_ID, '--', '--run-wine-probe',
                         *probe_args)
pid = launch.get('result', {}).get('process', {}).get('processIdentifier')
if code or not pid:
    sys.exit('Launch failed; see Reports/local/wine-probe-launch.log')
print('Launched pid', pid)
launched_at = datetime.now(timezone.utc).isoformat()

run_id = None
for _ in range(30):
    time.sleep(2)
    report = device_report()
    if (report and report.get('runID') != stale_run and report.get('fixture') == args.fixture
            and any(e.get('stage') == 'placementPrepared' for e in report.get('events', []))):
        run_id = report['runID']
        break
if not run_id:
    sys.exit('The probe never reported placementPrepared.')
print('Placement prepared, run', run_id)

commands = LOCAL / 'wine-probe-attach.lldb'
commands.write_text('\n'.join([
    'script lldb.debugger.SetAsync(False)',
    'settings set target.preload-symbols false',
    'settings set symbols.enable-external-lookup false',
    f'device select {args.device}',
    f'target create "{APP / "RuntimeDeviceProbe"}"',
    f'device process attach --pid {pid}',
    f'script import sys; sys.path.insert(0, "{ROOT / "Scripts"}"); import lldb_allocation_probe as p; '
    f'p.prepare_compiled(lldb.debugger, "{LOCAL / "wine-probe-preparation.json"}", prime=True, '
    f'pool_bytes={POOL_BYTES}, wait_seconds=240, prime_mode={args.priming!r})',
    'process detach',
    'quit',
]) + '\n')
preparation_path = LOCAL / 'wine-probe-preparation.json'
preparation_path.unlink(missing_ok=True)
lldb = subprocess.run(['xcrun', 'lldb', '-b', '-s', str(commands)], capture_output=True, text=True, timeout=1200)
lldb_log = lldb.stdout + lldb.stderr
(LOCAL / 'wine-probe-lldb.log').write_text(lldb_log)
preparation = json.loads(preparation_path.read_text()) if preparation_path.exists() else {}
if lldb.returncode or preparation.get('status') != 'PREPARED_NOT_EXECUTED':
    sys.exit('Debugger preparation failed; see Reports/local/wine-probe-lldb.log')
if f'Process {pid} detached' not in lldb_log:
    sys.exit('The debugger did not report detaching; see Reports/local/wine-probe-lldb.log')
print('Pool prepared at', preparation.get('rxAddress'), 'and debugger detached')

report = None
for _ in range(60):
    time.sleep(5)
    report = device_report()
    if report and report.get('runID') == run_id and report.get('status') != 'RUNNING':
        break
if not report or report.get('runID') != run_id:
    sys.exit('No report for this run could be retrieved.')
for name in ['guest-stdout.txt', 'wine-stderr.log', 'wineserver.log']:
    copy_from_device(f'Documents/wine-probe/{name}', LOCAL / f'wine-probe-{args.fixture}-{name}')
report['hostRecord'] = dict(launchedAtUTC=launched_at, pid=pid, device=args.device,
                            preparation=preparation, lldbLog='Reports/local/wine-probe-lldb.log')
(ROOT / f'Reports/probe-iphone-wine-{args.fixture}.json').write_text(json.dumps(report, indent=2) + '\n')
print(report['status'])
result = report.get('result') or {}
passed = (report['status'].startswith('PASS') and result.get('exitCode') == 0
          and result.get('guestStdoutMatched') is True)
if passed and args.fixture in ('geometry', 'exec-memory', 'network', 'thread-context', 'api-hooks'):
    try:
        output = next(row for row in (json.loads(line) for line in result.get('guestStdout', '').splitlines()
                      if line.lstrip().startswith('{')) if row.get('workload'))
    except (StopIteration, json.JSONDecodeError):
        passed = False
    else:
        if args.fixture == 'api-hooks':
            passed = (output.get('workload') == 'api-hooks' and output.get('cleanupStatus') == 0
                      and all(output.get(key) is True for key in ('ownHookVerified',
                          'fileHookVerified', 'processHookVerified', 'passed')))
        elif args.fixture == 'thread-context':
            passed = (output.get('workload') == 'thread-context' and output.get('samples') == 24
                      and all(output.get(key) is True for key in ('guestRegistersVerified',
                              'guestAddressesVerified', 'suspendCountsVerified',
                              'contextWritesVerified', 'workerValueVerified',
                              'blockedGuestAddressesVerified')) and output.get('blockedSamples') == 4)
        elif args.fixture == 'network':
            passed = (output.get('workload') == 'network' and output.get('adapterError') == 0
                      and output.get('activeAdapters', 0) > 0 and output.get('gateways', 0) > 0
                      and output.get('connected') is True and output.get('internetError') == 0
                      and output.get('httpStatus') == 200 and output.get('bodyBytes', 0) > 0
                      and output.get('httpsVerified') is True and output.get('badHostError') == 12038
                      and output.get('untrustedRootError') == 12045
                      and output.get('certificateRejectionVerified') is True and output.get('passed') is True)
        elif args.fixture == 'geometry':
            passed = (output.get('workload') == 'd3d11-geometry'
                      and output.get('featureLevel') == 45056
                      and output.get('pixelsVerified') is True)
        else:
            passed = (output.get('workload') == 'exec-memory'
                      and output.get('heapRewrites') == 64 and output.get('imageRewrites') == 64
                      and output.get('heapRWXAtomicRewrites') == 64
                      and output.get('imageRWXAtomicRewrites') == 64
                      and output.get('heapRWXByteRewrites') == 64
                      and output.get('imageRWXByteRewrites') == 64
                      and output.get('heapRWXAtomicByteRewrites') == 64
                      and output.get('imageRWXAtomicByteRewrites') == 64
                      and output.get('workerCalls') == 512 and output.get('valuesVerified') is True
                      and output.get('writtenBytesVerified') is True
                      and output.get('protectionVerified') is True)
sys.exit(0 if passed else 1)
