#!/usr/bin/env python3
"""Detect isolated PE admission/backing defects without editing live sources."""
import argparse
import datetime
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE_DIR = Path('PCGameRuntime/WebKitGuestEngine')
RUNTIME = ENGINE_DIR/'WindowsRuntime.js'
PROCESS = ENGINE_DIR/'WindowsProcess.js'
TEST = Path('Tests/WebKitLargeImageAdmissionTests.js')
SOURCES = [ENGINE_DIR/name for name in
           ['X64Wasm.js', 'WindowsRuntime.js', 'WindowsProcess.js', 'WindowsThreads.js']] + [TEST]
CONTROLS = [
    ('unchecked-raw-image-length', RUNTIME, 'length > limit', 'false',
     'raw admission is checked before copying or consuming an iterator',
     'Oversized inputs are never indexed or iterated'),
    ('unchecked-virtual-image-length', RUNTIME, 'this.size > this.maximumImageBytes', 'false',
     'default admission remains unchanged and explicit budgets are bounded',
     'One page beyond default virtual limit is rejected'),
    ('unchecked-process-backing', PROCESS, 'requiredBacking>this.memory.maximumBytes', 'false',
     'aggregate process backing preflight rejects before mapping or growth',
     'Per-image admission cannot override the 8 MiB process VM budget'),
]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def clone_resource(source, destination):
    """APFS copy-on-write clone first; verified ordinary copy if unavailable."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(['/bin/cp', '-cp', str(source), str(destination)], capture_output=True)
    if result.returncode:
        shutil.copyfile(source, destination)
    if digest(source) != digest(destination):
        raise RuntimeError('Immutable source clone mismatch: '+str(source))


def run_suite(directory):
    command = ['node', str(directory/TEST), str(directory/ENGINE_DIR)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=30)
    (directory/'execution.stdout').write_text(result.stdout)
    (directory/'execution.stderr').write_text(result.stderr)
    try:
        report = json.loads(result.stdout)
    except (json.JSONDecodeError, TypeError) as error:
        raise RuntimeError('Authored suite did not return its JSON result') from error
    if not isinstance(report, dict):
        raise RuntimeError('Authored suite result is not an object')
    path = directory/'result.json'
    path.write_text(json.dumps(report, indent=2)+'\n')
    return result, report, path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', '--qualification', dest='output', type=Path, required=True,
                        help='Qualification directory; preserves all baseline and injected artifacts.')
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    evidence = out/'large-image-negative-controls'
    # Never replace an earlier run's original or injected evidence.
    evidence.mkdir()
    report_path = out/'large-image-negative-controls.json'
    report = {'passed': False, 'status': 'STARTED',
              'startedUTC': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'scope': 'Authored PE admission/backing defect detection only',
              'originalSourceHashes': {str(path): digest(ROOT/path) for path in SOURCES},
              'helperSHA256': digest(Path(__file__)), 'controls': [],
              'guestCPUExecuted': False, 'nativeExecutableAllocation': False,
              'physicalIPhoneTested': False, 'gtaVTested': False, 'fpsMeasured': False}
    try:
        snapshot = evidence/'original'
        snapshot.mkdir()
        for source in SOURCES:
            clone_resource(ROOT/source, snapshot/source)
        snapshot_hashes = {str(path): digest(snapshot/path) for path in SOURCES}
        if snapshot_hashes != report['originalSourceHashes']:
            raise RuntimeError('Live sources changed while taking immutable snapshot')
        baseline = evidence/'baseline'
        baseline.mkdir()
        for source in SOURCES:
            clone_resource(snapshot/source, baseline/source)
        result, normal, normal_path = run_suite(baseline)
        report['baseline'] = {'passed': normal.get('passed'), 'checks': normal.get('checks'),
                              'exitCode': result.returncode, 'evidence': str(normal_path),
                              'resultSHA256': digest(normal_path),
                              'artifactHashes': {str(path): digest(baseline/path) for path in SOURCES}}
        if result.returncode != 0 or normal.get('passed') is not True or normal.get('checks') != 80 or normal.get('failures') != []:
            raise RuntimeError('Original authored PE admission baseline did not pass all 80 checks')
        for name, source, before, after, expected_group, expected_error in CONTROLS:
            directory = evidence/name
            directory.mkdir()
            for dependency in SOURCES:
                clone_resource(snapshot/dependency, directory/dependency)
            original = (snapshot/source).read_text()
            if original.count(before) != 1:
                raise RuntimeError('Exact single-occurrence defect site missing: '+name)
            (directory/source).write_text(original.replace(before, after))
            result, failed, failed_path = run_suite(directory)
            failures = failed.get('failures', [])
            targeted = [item for item in failures if isinstance(item, dict) and
                        item.get('group') == expected_group and expected_error in item.get('error', '')]
            control = {'name': name, 'source': str(source), 'before': before, 'after': after,
                       'expectedGroup': expected_group, 'expectedError': expected_error,
                       'exitCode': result.returncode, 'passed': failed.get('passed'),
                       'checks': failed.get('checks'), 'failures': failures,
                       'evidence': str(failed_path), 'resultSHA256': digest(failed_path),
                       'artifactHashes': {str(path): digest(directory/path) for path in SOURCES},
                       'detected': result.returncode == 1 and failed.get('passed') is False and bool(targeted)}
            report['controls'].append(control)
            if not control['detected']:
                raise RuntimeError('Injected PE defect was not detected by its targeted assertion: '+name)
            # All dependencies except the one exact mutated file stay byte-identical.
            if any(control['artifactHashes'][str(path)] != snapshot_hashes[str(path)]
                   for path in SOURCES if path != source):
                raise RuntimeError('Injected control changed an unrelated dependency: '+name)
        if {str(path): digest(ROOT/path) for path in SOURCES} != report['originalSourceHashes']:
            raise RuntimeError('Live source closure changed during isolated controls')
        report['detected'] = len(report['controls'])
        report['passed'] = report['detected'] == 3
        report['status'] = 'CONTROLS_QUALIFIED'
    except Exception as error:
        report['status'] = 'FAILED'
        report['error'] = str(error)
        raise
    finally:
        report['finishedUTC'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        report_path.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({'passed': report['passed'], 'baselineChecks': 80,
                      'detected': report['detected'], 'evidence': str(report_path)}))


if __name__ == '__main__':
    main()
