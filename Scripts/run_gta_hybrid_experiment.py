#!/usr/bin/env python3
"""Run a separately signed, bounded real GTA loader experiment without LLDB.

USB is used only to install/observe this development experiment. The report
never turns a loader result into disconnected whole-game startup qualification.
"""
import argparse
import hashlib
import json
import subprocess
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = 'local.RuntimeDeviceProbe'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--device', default='BAF81B3E-0311-477E-A0E2-057C31D013BA')
    parser.add_argument('--deadline', type=int, default=75)
    parser.add_argument('--output', type=Path, help='Fresh observation folder; preserves earlier installation/launch evidence.')
    parser.add_argument('--observe-existing-run',type=str,help='Observe this exact already running UUID; skip install/launch.')
    args = parser.parse_args()
    if args.observe_existing_run:
        args.observe_existing_run=str(uuid.UUID(args.observe_existing_run)).upper()
    if not 1 <= args.deadline <= 210:
        raise RuntimeError('Bounded observation deadline required')
    build = args.build.resolve()
    manifest = json.loads((build / 'manifest.json').read_text())
    app = build / 'RuntimeDeviceProbe.app'
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    if sha(app / 'RuntimeDeviceProbe') != manifest['executableSHA256']:
        raise RuntimeError('Signed diagnostic executable changed')
    for name, digest in manifest['sourceSHA256'].items():
        if sha(ROOT / name) != digest:
            raise RuntimeError('Compiled diagnostic source changed: ' + name)
    out = args.output.resolve() if args.output else build / 'device-result'
    if out.exists():
        raise RuntimeError('Use a fresh build/run directory to preserve prior evidence')
    out.mkdir()
    sequence = 0

    def device(name, command, timeout=30, tolerate=False):
        nonlocal sequence
        sequence += 1
        stem = f'{sequence:03d}-{name}'
        # launch treats everything after its bundle argument as guest arguments.
        # Place device/global options before all positional path/bundle inputs.
        cmd = ['xcrun', 'devicectl', 'device', *command[:2], '--device', args.device,
               '--timeout', str(timeout), '--json-output', str(out / (stem + '.json')),
               *command[2:]]
        with (out / (stem + '.log')).open('w') as log:
            try:
                result = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, timeout=timeout + 5)
                returncode = result.returncode
            except subprocess.TimeoutExpired:
                # An observation transport timeout is not a guest failure.
                # Preserve the live run and retry only inside the existing
                # outer deadline; never reinstall/relaunch to hide the fault.
                log.write('\nHost device command exceeded its bounded timeout.\n')
                returncode = 124
        if returncode and not tolerate:
            raise RuntimeError((out / (stem + '.log')).read_text()[-2000:])
        return returncode

    def copy(name, relative, destination):
        return device(name, ['copy', 'from', '--domain-type', 'appDataContainer',
                             '--domain-identifier', BUNDLE, '--source', relative,
                             '--destination', str(destination)], timeout=10, tolerate=True)

    previous = out / 'previous-check.json'
    copy('previous-check', 'Documents/gta-startup-check.json', previous)
    previous_id = None
    if previous.exists():
        previous_id = json.loads(previous.read_text()).get('runID')
    if not args.observe_existing_run:
        device('install', ['install', 'app', str(app)], timeout=90)
        device('launch', ['process', 'launch', '--terminate-existing', BUNDLE])
    def matches_run(report):
        matches=report.get('runID')==args.observe_existing_run if args.observe_existing_run else report.get('runID')!=previous_id
        build_id=manifest.get('diagnosticBuildID')
        return matches and (not build_id or report.get('diagnosticBuildID')==build_id)
    began = time.monotonic()
    complete = None
    current_run_id = None
    background_abort = False
    next_lifecycle_check = 0
    while time.monotonic() - began < args.deadline:
        recent = out / 'current-check.json'
        if copy('observe', 'Documents/gta-startup-check.json', recent) == 0 and recent.exists():
            report = json.loads(recent.read_text())
            if matches_run(report):
                current_run_id = report.get('runID')
            if matches_run(report) and report.get('status') != 'RUNNING':
                complete = report
                break
        # A backgrounded run cannot qualify foreground startup. Stop wasting
        # the whole observation deadline on a suspended diagnostic and retain
        # its real run identity, traces and lifecycle evidence.
        if current_run_id and time.monotonic() >= next_lifecycle_check:
            lifecycle_progress = out / 'observed-lifecycle.json'
            if copy('observe-lifecycle','Documents/gta-startup-lifecycle.json',lifecycle_progress)==0 and lifecycle_progress.exists():
                activity = json.loads(lifecycle_progress.read_text())
                if activity.get('runID') == current_run_id and activity.get('backgroundObserved'):
                    background_abort = True
                    break
            next_lifecycle_check = time.monotonic()+10
        time.sleep(2)
    if complete is None:
        # Stop only this diagnostic process, including native-provider hangs.
        # Never kill the separately installed gameplay app or any system service.
        info = out / 'processes.json'
        device('processes', ['info', 'processes'], tolerate=True)
        for item in out.glob('*-processes.json'):
            info = item
        if info.exists():
            data = json.loads(info.read_text())
            for process in data.get('result', {}).get('runningProcesses', []):
                path = process.get('executable', '')
                if isinstance(path, dict):
                    path = path.get('path', '')
                pid = process.get('processIdentifier')
                if pid and str(path).endswith('/RuntimeDeviceProbe.app/RuntimeDeviceProbe'):
                    device('stop-diagnostic', ['process', 'terminate', '--pid', str(pid)], tolerate=True)
        result = {'status': 'BACKGROUND_SUSPENDED_DIAGNOSTIC_ABORTED' if background_abort else 'OUTER_DEADLINE_NO_COMPLETED_DIAGNOSTIC',
                  'runID':current_run_id,'observationSeconds': time.monotonic() - began}
    else:
        (out / 'device-check.json').write_text(json.dumps(complete, indent=2) + '\n')
        result = {'status': 'REAL_GTA_STARTUP_DIAGNOSTIC_RECORDED', 'runID': complete['runID'],
                  'deviceStatus': complete.get('status'), 'runMilliseconds': complete.get('runMilliseconds'),
                  'diagnosticBuildID':complete.get('diagnosticBuildID'),
                  'selectedGameFolderOpenedInPlace':complete.get('selectedGameFolderOpenedInPlace'),
                  'debuggerState': complete.get('debuggerState'), 'debuggerStateAfter': complete.get('debuggerStateAfter'),
                  'gameExecutableSHA256': complete.get('gameExecutableSHA256')}
    # A timeout is precisely when the last guest file/NT operation matters.
    # Preserve partial reports and traces after stopping the diagnostic too.
    for relative, name in [('gta-startup-runtime.json', 'runtime.json'),
                           ('gta-startup-runtime.json.nttrace', 'nttrace.log'),
                           ('gta-startup-lifecycle.json', 'lifecycle.json')]:
        copy('copy-' + name, 'Documents/' + relative, out / name)
    if manifest.get('experimentalBlockProfileEnabled'):
        copy('copy-block-profile','Documents/gta-startup-runtime.json.cpu-profile.json',out/'cpu-profile.json')
    lifecycle = out / 'lifecycle.json'
    if lifecycle.exists():
        activity = json.loads(lifecycle.read_text())
        result['lifecycleRunMatches'] = activity.get('runID') == result.get('runID')
        result['backgroundObserved'] = activity.get('backgroundObserved')
    result.update({'recordedAt': datetime.now(timezone.utc).isoformat(),
                   'existingRunObserved': bool(args.observe_existing_run),
                   'diagnosticTimeoutMilliseconds': manifest.get('diagnosticTimeoutMilliseconds',60000),
                   'extendedDiagnostic': manifest.get('diagnosticTimeoutMilliseconds',60000)>60000,
                   'completeGameAssetsPresent': False, 'gtaGameplayQualified': False,
                   'requestedStartScreenDeadlineMilliseconds':manifest.get('requestedStartScreenDeadlineMilliseconds',10000),
                   'standaloneGta10SecondsQualified':False,
                   'standaloneGta60SecondsQualified': False, 'offlineDisconnectedTested': False,
                   'executableSHA256': manifest['executableSHA256']})
    (out / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
