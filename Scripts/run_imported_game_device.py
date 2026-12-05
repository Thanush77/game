#!/usr/bin/env python3
"""Verify/import a completed USB transfer, prepare Wine, and capture a launch.

A running process or exit code zero is never labelled successful gameplay.
No test fixture is substituted for the imported game.
"""
import argparse
import atexit
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]


def diagnostic_records(path):
    # FEX and Wine can write native startup banners into the child's stdout.
    # Only our JSON records are evidence; malformed JSON records still fail.
    return [json.loads(line) for line in path.read_text().splitlines()
            if line.lstrip().startswith('{')]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--device', default='BAF81B3E-0311-477E-A0E2-057C31D013BA')
    parser.add_argument('--observe-seconds', type=int, default=120)
    parser.add_argument('--existing-container', action='store_true')
    parser.add_argument('--app-binary', type=Path, help='Exact local executable for an already-installed comparison build.')
    parser.add_argument('--game-launcher', choices=['PlayGTAV.exe'])
    parser.add_argument('--diagnose-exit', action='store_true',
                        help='Keep LLDB attached for a bounded native-exit capture; not a gameplay acceptance test.')
    parser.add_argument('--services-only', action='store_true', help='Run SCM/RPC/WMI validation without starting the game.')
    parser.add_argument('--direct-launch', action='store_true', help='Use the pre-services launcher path for controlled comparison.')
    parser.add_argument('--gta-nullwrite-experiment', action='store_true', help='Opt in to one exact, hash-gated crash suppression. Does not establish gameplay.')
    parser.add_argument('--startup-diagnostics', action='store_true', help='Enable intrusive thread sampling and module tracing for an explicit diagnostic run.')
    parser.add_argument('--network-diagnostics', action='store_true',
                        help='Record bounded NSI requests and network warnings; no thread sampling or HTTP header traces.')
    parser.add_argument('--cooperative-context', action='store_true',
                        help='Test cooperative Wine/FEX thread suspension at translated block boundaries.')
    parser.add_argument('--context-single-instruction', action='store_true',
                        help='Explicit FEX_MAXINST=1 correctness comparison; not a gameplay performance preset.')
    parser.add_argument('--pool-mib', type=int, choices=(256, 512), default=512,
                        help='Use 512 for GTA; 256 can shorten preparation of the services-only diagnostic.')
    parser.add_argument('--priming', choices=('full', 'page-touch'), default='full',
                        help='Opt-in comparison of debugger page preparation; full remains the default.')
    args = parser.parse_args()
    if args.context_single_instruction and not args.cooperative_context:
        parser.error('--context-single-instruction requires --cooperative-context')
    if args.services_only and (args.direct_launch or args.gta_nullwrite_experiment):
        parser.error('A services-only test cannot run the game or the crash-suppression experiment.')
    if args.pool_mib != 512 and not args.services_only:
        parser.error('Smaller executable pools are only supported for services-only diagnostics.')
    if args.observe_seconds < 1 or args.observe_seconds > 3600:
        parser.error('--observe-seconds must be between 1 and 3600')
    stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    output = ROOT / 'Reports/local' / ('gta-launch-' + stamp)
    output.mkdir(parents=True, exist_ok=False)

    def device(name, command, timeout=60):
        result_path = output / (name + '-command.json')
        result_path.unlink(missing_ok=True)
        split = command.index('--') if '--' in command else len(command)
        full = [*command[:split], '--json-output', str(result_path), *command[split:]]
        result = subprocess.run(['xcrun', 'devicectl', 'device', *full],
                                capture_output=True, text=True, timeout=timeout)
        (output / (name + '-command.log')).write_text(result.stdout + result.stderr)
        record = json.loads(result_path.read_text()) if result_path.exists() else {}
        if result.returncode or record.get('info', {}).get('outcome') != 'success':
            raise RuntimeError(f'Device operation {name} failed; see {output}')
        return record['result']

    def pull(source, name):
        destination = output / name
        destination.unlink(missing_ok=True)
        device(name, ['copy', 'from', '--device', args.device, '--domain-type', 'appDataContainer',
                      '--domain-identifier', 'local.PCGameRuntime', '--source', source,
                      '--destination', str(destination), '--timeout', '30'])
        return destination

    previous = None
    has_container = False
    try:
        previous_status = json.loads(pull('Documents/transfer-status.json', 'previous-status.json').read_text())
        previous = previous_status.get('runID')
        has_container = previous_status.get('hasContainer') is True
    except RuntimeError:
        pass
    app_args = ['--usb-transfer-session', '--play-imported-game']
    app_args.append('--wine-pool-mib=' + str(args.pool_mib))
    if args.startup_diagnostics:
        app_args.append('--wine-startup-diagnostics')
    if args.network_diagnostics:
        app_args.append('--wine-network-diagnostics')
    if args.cooperative_context:
        app_args.append('--wine-cooperative-context')
    if args.context_single_instruction:
        app_args.append('--wine-context-single-instruction')
    if args.game_launcher:
        app_args.append('--wine-launcher=' + args.game_launcher)
    if args.diagnose_exit:
        app_args.append('--wine-diagnose-exit')
    if args.services_only:
        app_args.append('--wine-services-only')
    if args.direct_launch:
        app_args.append('--wine-direct-launch')
    if args.gta_nullwrite_experiment:
        app_args.append('--wine-gta-nullwrite-experiment')
    if not args.existing_container and not has_container:
        app_args.append('--import-usb-game')
    os.environ['DEVICECTL_CHILD_PCGR_TEST_AUTOPLAY'] = '1'
    if args.game_launcher:
        os.environ['DEVICECTL_CHILD_PCGR_TEST_LAUNCHER'] = args.game_launcher
    launch = device('launch', ['process', 'launch', '--device', args.device, '--terminate-existing',
                              '--timeout', '30', 'local.PCGameRuntime', '--', *app_args])
    pid = launch.get('process', {}).get('processIdentifier')
    if not pid:
        raise RuntimeError('Launch returned no process identifier')
    # Attach the public console monitor to the already-running app so an iOS
    # termination can be distinguished from a stale RUNNING JSON. Do not send
    # a catchable signal to devicectl: it would forward that signal to the app.
    console_log = (output / 'process-exit-monitor.log').open('w')
    console = subprocess.Popen(['xcrun', 'devicectl', 'device', 'process', 'launch',
        '--device', args.device, '--console', '--timeout', '2100', 'local.PCGameRuntime'],
        stdin=subprocess.DEVNULL, stdout=console_log, stderr=subprocess.STDOUT)
    def close_console_monitor():
        if console.poll() is None:
            console.kill()
        console.wait(timeout=10)
        console_log.close()
    atexit.register(close_console_monitor)
    print(f'Launched main app pid {pid}; awaiting on-phone hashes and import. Reports: {output}', flush=True)
    ready, last_phase = None, None
    deadline = time.monotonic() + 1800
    service_passed = False
    while time.monotonic() < deadline:
        time.sleep(3)
        report = json.loads(pull('Documents/transfer-status.json', 'transfer-status.json').read_text())
        if report.get('runID') == previous:
            continue
        if report.get('phase') != last_phase:
            last_phase = report.get('phase')
            print('Phone phase:', last_phase, flush=True)
        if last_phase in ('failed', 'cancelled'):
            raise RuntimeError(f'Import failed: {report.get("error", last_phase)}')
        if last_phase == 'ready' and report.get('playRequested') is False:
            raise RuntimeError('App opened without receiving the game-start request; no game launch attempted.')
        if last_phase == 'waitingForPool' and report.get('hasContainer'):
            ready = report
            break
    if not ready:
        raise RuntimeError('Fresh import/placement did not become ready within 30 minutes')
    wine = json.loads(pull('Documents/last-wine-probe.json', 'wine-before-pool.json').read_text())
    if wine.get('fixture') != 'game' or not any(e.get('stage') == 'placementPrepared' for e in wine.get('events', [])):
        raise RuntimeError('Wine did not prepare a game-mode launch')
    wine_id = wine['runID']
    print('Imported container ready. Preparing executable pool for',
          'SCM/RPC/WMI diagnostics' if args.services_only else wine.get('guestPath'), flush=True)
    with (output / 'pool-preparation.log').open('w') as log:
        pool_args = [sys.executable, str(ROOT / 'Scripts/prepare_wine_pool.py'), '--device', args.device,
                     '--pool-mib', str(args.pool_mib), '--priming', args.priming]
        if args.app_binary:
            pool_args += ['--binary', str(args.app_binary.resolve())]
        if args.diagnose_exit:
            pool_args += ['--diagnose-exit', '--diagnostic-output', str(output / 'native-exit.json')]
        pool = subprocess.run(pool_args,
                              stdout=log, stderr=subprocess.STDOUT, cwd=ROOT, timeout=1900)
    if pool.returncode:
        raise RuntimeError(f'Executable-pool preparation failed; see {output}')
    print('Native-exit diagnostic finished.' if args.diagnose_exit else
          'Debugger detached; running SCM/RPC/WMI diagnostics.' if args.services_only else
          'Debugger detached; observing the real game launch.', flush=True)
    deadline = time.monotonic() + args.observe_seconds
    while time.monotonic() < deadline:
        time.sleep(5)
        wine = json.loads(pull('Documents/last-wine-probe.json', 'wine-report.json').read_text())
        if wine.get('runID') != wine_id:
            raise RuntimeError('Wine report belongs to another process launch')
        if args.diagnose_exit or wine.get('status') != 'RUNNING':
            break
        if args.services_only:
            try:
                bootstrap = [json.loads(line) for line in pull('Documents/wine-probe/runtime-bootstrap.jsonl',
                              'runtime-bootstrap.jsonl').read_text().splitlines()]
                if any(row.get('stage') == 'bootstrap-finished' for row in bootstrap):
                    probe = diagnostic_records(pull('Documents/wine-probe/services-wmi.jsonl',
                                                    'services-wmi.jsonl'))
                    service_passed = (bootstrap[-1].get('stage') == 'bootstrap-finished' and
                        bootstrap[-1].get('value') == 0 and any(row.get('workload') == 'services-wmi' and
                        row.get('scope') == 'services-and-wmi' and row.get('passed') is True for row in probe))
                    break
                if any(row.get('stage') in ('services-exited', 'services-wait-failed', 'services-create-failed')
                       for row in bootstrap):
                    break
            except (RuntimeError, ValueError):
                pass
    for name in ('wine-stderr-tail.log', 'wine-stderr-key.log', 'runtime-bootstrap.jsonl', 'services-wmi.jsonl',
                 'guest-stdout.txt', 'wineserver.log'):
        try:
            pull('Documents/wine-probe/' + name, name)
        except RuntimeError:
            print('No captured', name, flush=True)
    processes = device('processes', ['info', 'processes', '--device', args.device])
    alive = any(p.get('processIdentifier') == pid for p in processes.get('runningProcesses', []))
    summary = {'schemaVersion': 1, 'wineRunID': wine_id, 'processIdentifier': pid,
               'processStillRunning': alive, 'wineStatus': wine.get('status'),
               'guestPath': wine.get('guestPath'), 'gameplayVerified': False,
               'diagnosticAttachedRun': args.diagnose_exit,
               'runtimeDiagnostics': wine.get('runtimeDiagnostics'),
               'poolMiB': args.pool_mib,
               'priming': args.priming,
               'gtaNullWriteExperiment': wine.get('gtaNullWriteExperiment'),
               'gtaNullWriteSuppressionCount': wine.get('gtaNullWriteSuppressionCount', 0),
               'result': 'LAUNCH_CAPTURED_GAMEPLAY_UNVERIFIED' if alive else 'APP_TERMINATED_BEFORE_GAMEPLAY_VERIFICATION'}
    if args.services_only:
        summary.update(servicesOnly=True, servicesProbePassed=service_passed,
                       result='SERVICES_WMI_PASS' if service_passed else 'SERVICES_WMI_FAILED_OR_INCOMPLETE')
    (output / 'result.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary), flush=True)
    if not alive or wine.get('status', '').startswith('FAILED') or (args.services_only and not service_passed):
        return 1
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        sys.exit(str(error))
