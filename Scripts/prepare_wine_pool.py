#!/usr/bin/env python3
"""Prepare the executable pool for a Wine-enabled app already running on the iPhone.

Use after tapping PLAY (main app) or launching RuntimeDeviceProbe yourself.
Finds the running process by bundle ID, waits until it has shaped its
address space, has public LLDB allocate and zero the requested RX pool, and
detaches. The app then starts Wine on its own. Uses no private APIs.
"""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / 'Reports/local'
BINARIES = {
    'local.PCGameRuntime': ROOT / 'DerivedData/Build/Products/Debug-iphoneos/PCGameRuntime.app/PCGameRuntime',
    'local.RuntimeDeviceProbe': ROOT / 'DerivedData/Build/Products/Debug-iphoneos/RuntimeDeviceProbe.app/RuntimeDeviceProbe',
}

parser = argparse.ArgumentParser()
parser.add_argument('--device', default='BAF81B3E-0311-477E-A0E2-057C31D013BA')
parser.add_argument('--bundle', choices=sorted(BINARIES), default='local.PCGameRuntime')
parser.add_argument('--pool-mib', type=int, choices=[128, 256, 512], default=512)
parser.add_argument('--priming', choices=['full', 'page-touch'], default='full',
                    help='Page-touch is an opt-in physical comparison; full remains the default.')
parser.add_argument('--binary', type=Path, help='Exact local executable of an installed comparison build.')
parser.add_argument('--diagnose-exit', action='store_true')
parser.add_argument('--diagnostic-output', type=Path, default=LOCAL / 'wine-native-exit.json')
args = parser.parse_args()
if args.binary:
    if not args.binary.is_file() or args.binary.name != BINARIES[args.bundle].name:
        parser.error('--binary must point to the installed app executable, with the expected name.')
    BINARIES[args.bundle] = args.binary.resolve()

def running_pid():
    output = LOCAL / 'wine-pool-processes.json'
    output.unlink(missing_ok=True)
    subprocess.run(['xcrun', 'devicectl', 'device', 'info', 'processes', '--device', args.device,
                    '--json-output', str(output)], capture_output=True, text=True, timeout=60)
    if not output.exists():
        return None
    processes = json.loads(output.read_text()).get('result', {}).get('runningProcesses', [])
    name = BINARIES[args.bundle].name
    for process in processes:
        if str(process.get('executable', '')).rstrip('/').endswith(f'/{name}.app/{name}'):
            return process.get('processIdentifier')
    return None

pid = None
for _ in range(60):
    pid = running_pid()
    if pid:
        break
    time.sleep(2)
if not pid:
    sys.exit(f'{args.bundle} is not running on the device; open it and tap PLAY first.')
print(f'Found {args.bundle} pid {pid}', flush=True)

preparation = LOCAL / 'wine-pool-preparation.json'
preparation.unlink(missing_ok=True)
commands = LOCAL / 'wine-pool-attach.lldb'
lines = [
    'script lldb.debugger.SetAsync(False)',
    'settings set target.preload-symbols false',
    'settings set symbols.enable-external-lookup false',
    f'device select {args.device}',
    f'target create "{BINARIES[args.bundle]}"',
    f'device process attach --pid {pid}',
    f'script import sys; sys.path.insert(0, "{ROOT / "Scripts"}"); import lldb_allocation_probe as p; '
    f'p.prepare_compiled(lldb.debugger, "{preparation}", prime=True, '
    f'pool_bytes={args.pool_mib * 1024 * 1024}, wait_seconds=240, prime_mode={args.priming!r})',
]
if args.diagnose_exit:
    lines.append(f'script import lldb_game_exit as diagnostic; diagnostic.capture(lldb.debugger, {str(args.diagnostic_output)!r})')
else:
    lines.append('process detach')
lines.append('quit')
commands.write_text('\n'.join(lines) + '\n')
lldb = subprocess.run(['xcrun', 'lldb', '-b', '-s', str(commands)], capture_output=True, text=True, timeout=1800)
log = lldb.stdout + lldb.stderr
(LOCAL / 'wine-pool-lldb.log').write_text(log)
record = json.loads(preparation.read_text()) if preparation.exists() else {}
if args.diagnose_exit:
    captured = json.loads(args.diagnostic_output.read_text()) if args.diagnostic_output.exists() else {}
    if lldb.returncode or record.get('status') != 'PREPARED_NOT_EXECUTED' or not captured.get('captureCompleted'):
        sys.exit('Native-exit capture failed; see Reports/local/wine-pool-lldb.log')
    print(f'Diagnostic with debugger attached saved to {args.diagnostic_output}. Gameplay is not verified.')
    sys.exit(0)
if lldb.returncode or record.get('status') != 'PREPARED_NOT_EXECUTED' or f'Process {pid} detached' not in log:
    sys.exit('Pool preparation failed; see Reports/local/wine-pool-lldb.log')
print(f"{args.pool_mib} MiB pool prepared at {record.get('rxAddress')}; debugger detached. The app continues on its own.")
