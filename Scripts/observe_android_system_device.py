#!/usr/bin/env python3
"""Collect an existing isolated Android trial; never installs or starts it."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import time


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--device', required=True)
    p.add_argument('--build', required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--timeout-seconds', type=int, default=1050)
    a = p.parse_args()
    if not 30 <= a.timeout_seconds <= 1200:
        raise ValueError('Bounded observation required')
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)

    def fetch(source, name):
        try:
            r = subprocess.run(['xcrun', 'devicectl', '--timeout', '10', 'device', 'copy', 'from',
                '--device', a.device, '--source', 'Documents/'+source, '--destination', str(out/name),
                '--domain-type', 'appDataContainer', '--domain-identifier', 'local.RuntimeDeviceProbe'],
                capture_output=True, text=True, timeout=15)
            return r.returncode == 0
        except subprocess.TimeoutExpired:
            return False

    def record(source, name):
        if fetch(source, name):
            try:
                return json.loads((out/name).read_text())
            except (ValueError, OSError):
                pass
        return {}

    start = time.monotonic()
    sample = 0
    complete = False
    while time.monotonic()-start < a.timeout_seconds:
        sample += 1
        progress = record('android-system-progress.json', 'progress.json')
        result = record('android-system-result.json', 'result.json')
        fresh = progress.get('buildID') == a.build
        complete = result.get('buildID') == a.build and result.get('stage') == 'finished'
        terminal_error = (result.get('buildID') == a.build and
                          result.get('stage') not in [None, 'kernelStarting', 'finished'])
        entry = {'observedUTC': datetime.now(timezone.utc).isoformat(),
                 'observerElapsedSeconds': round(time.monotonic()-start, 1),
                 'freshProgress': fresh, 'progress': progress if fresh else {},
                 'resultStage': result.get('stage') if result.get('buildID') == a.build else 'stale'}
        if result.get('buildID') == a.build and (sample % 2 == 1 or complete or terminal_error):
            if fetch('android-kernel-serial.log', 'serial.log'):
                serial = (out/'serial.log').read_text(errors='replace')
                entry['milestones'] = [s for s in serial.splitlines() if any(k in s for k in
                    ['boot_progress_', 'HALLOW_WINLATOR_', 'HALLOW_ANDROID_BOOT_COMPLETED',
                     'HALLOW_ABI_CONFIG', 'FATAL EXCEPTION IN SYSTEM PROCESS', 'Fatal signal'])][-12:]
            fetch('android-qemu-console.log', 'console.log')
        with (out/'timeline.jsonl').open('a') as f:
            f.write(json.dumps(entry)+'\n')
        print(json.dumps({'elapsed': entry['observerElapsedSeconds'], 'fresh': fresh,
            'foreground': progress.get('foreground') if fresh else None,
            'thermal': progress.get('thermalState') if fresh else None,
            'paused': progress.get('virtualCPUsPausedForCooling') if fresh else None,
            'stage': entry['resultStage'], 'milestones': entry.get('milestones', [])[-3:]}), flush=True)
        if complete or terminal_error:
            break
        time.sleep(30)
    for name in ['android-display-result.json', 'android-thermal-control.json',
                 'AndroidDisplayBridge/frame.raw', 'AndroidDisplayBridge/capture-error.txt']:
        fetch(name, Path(name).name)
    (out/'observer-result.json').write_text(json.dumps({'buildID': a.build,
        'observedFreshCompletion': complete, 'elapsedSeconds': time.monotonic()-start,
        'gameplayQualified': False, 'fpsQualified': False}, indent=2)+'\n')


if __name__ == '__main__':
    main()
