#!/usr/bin/env python3
"""Unattended continuation: resumable transfer, device verification, launch log.

Runs locally without an AI session or repeated chat/tool polling. Owns the
phone until its status becomes COMPLETE or FAILED. Never deletes user files.
"""
import datetime as dt
import argparse
import fcntl
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / 'Reports/local'
DEVICE = 'BAF81B3E-0311-477E-A0E2-057C31D013BA'
ARCHIVE = Path('/Users/syedkhaja/Downloads/GTA V LITE V13.2 OptiJuegos.zip')
STATUS = LOCAL / 'usb-unattended-status.json'


def status(phase, **fields):
    record = {'phase': phase, 'updatedAt': dt.datetime.now(dt.timezone.utc).isoformat(),
              'gameplayVerified': False, **fields}
    temporary = STATUS.with_suffix('.tmp')
    temporary.write_text(json.dumps(record, indent=2) + '\n')
    temporary.replace(STATUS)
    print(json.dumps(record), flush=True)


def run(name, command, timeout):
    with (LOCAL / name).open('a') as output:
        return subprocess.run(command, stdout=output, stderr=subprocess.STDOUT,
                              stdin=subprocess.DEVNULL, cwd=ROOT, timeout=timeout).returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--skip-transfer', action='store_true', help='Retry verification of files already copied')
    parser.add_argument('--build-log', type=Path, default=LOCAL / 'usb-final-app-build.log')
    parser.add_argument('--wait-build', action='store_true', help='Wait locally for the specified in-progress build')
    args = parser.parse_args()
    LOCAL.mkdir(parents=True, exist_ok=True)
    with (LOCAL / 'usb-unattended.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        transfer = [sys.executable, str(ROOT / 'Scripts/transfer_game_usb.py'), str(ARCHIVE),
                    '--prefix', 'GTA V LITE V13.2 OptiJuegos/gta_data/', '--device', DEVICE, '--execute']
        if args.wait_build:
            status('WAITING_FOR_BUILD')
            deadline = time.monotonic() + 1800
            while time.monotonic() < deadline:
                build_text = args.build_log.read_text() if args.build_log.exists() else ''
                if '** BUILD FAILED **' in build_text:
                    raise RuntimeError('Build failed; existing game files are unchanged.')
                if '** BUILD SUCCEEDED **' in build_text:
                    break
                time.sleep(5)
            else:
                raise RuntimeError('Timed out waiting for the build; existing game files are unchanged.')
        for attempt in ([] if args.skip_transfer else range(1, 7)):
            status('TRANSFERRING', attempt=attempt)
            launch = ['xcrun', 'devicectl', 'device', 'process', 'launch', '--device', DEVICE,
                      '--terminate-existing', '--timeout', '45', '--json-output',
                      str(LOCAL / 'usb-unattended-launch.json'), 'local.PCGameRuntime', '--', '--usb-transfer-session']
            code = run('usb-unattended-device.log', launch, 60)
            if code == 0:
                time.sleep(3)
                code = run('usb-game-transfer-continued.log', transfer, 4 * 3600)
            if code == 0:
                break
            if attempt == 6:
                raise RuntimeError('Transfer could not finish after six attempts; checkpoint preserved.')
            status('RETRYING_CONNECTION', attempt=attempt, returnCode=code)
            time.sleep(30)
        status('TRANSFER_COMPLETE', expandedBytes=48944475157)
        # The Mac debugger must use the binary matching the installed app.
        # Only upgrade from our successfully signed build, retaining Documents.
        build_log = args.build_log
        app = ROOT / 'DerivedData/Build/Products/Debug-iphoneos/PCGameRuntime.app'
        if not build_log.exists() or '** BUILD SUCCEEDED **' not in build_log.read_text():
            raise RuntimeError('Transfer complete, but no successful final build is available for the launch test.')
        status('INSTALLING_BUILT_APP')
        if run('usb-unattended-device.log', ['xcrun', 'devicectl', 'device', 'install', 'app',
                '--device', DEVICE, str(app), '--json-output', str(LOCAL / 'usb-unattended-install.json'),
                '--timeout', '180'], 200):
            raise RuntimeError('Transfer complete; app upgrade failed. Game data remains in Documents/Incoming.')
        status('VERIFYING_IMPORT_AND_CAPTURING_LAUNCH')
        code = run('usb-unattended-game-launch.log', [sys.executable,
                    str(ROOT / 'Scripts/run_imported_game_device.py'), '--device', DEVICE], 4200)
        if code:
            raise RuntimeError('Transfer complete; verification or game launch needs review. See usb-unattended-game-launch.log.')
        status('COMPLETE', note='Transfer verified and real launch captured. Gameplay has not been verified.')


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        status('FAILED', error=str(error))
        raise
