#!/usr/bin/env python3
"""Retry a sealed qualified startup host after the build's timing preflight.

No compilation, patched inputs, restored guest state or raised limits. A parent
receipt with successful current qualifications/identical complete prefix states
and exactly the timing-projection stop is required. Preserve that failed run.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
B5 = ROOT / 'Reports/local/jsnow-m6-20261105'


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
    return h.hexdigest()


def read(path):
    return json.loads(path.read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    build = args.build.resolve();parent_path = build / 'receipt.json';parent = read(parent_path)
    if (parent['status'] != 'INCOMPLETE' or parent.get('failure') != 'ValueError: Measured timing does not fit the unchanged investigation deadline' or
            not parent['baselineEntireRecordedStateMatches'] or not parent['first-writeEntireRecordedStateMatches'] or
            not parent.get('exactFilesystemBackendAndHeaderAdditionDeltaVerified') or 'result' in parent):
        raise ValueError('Only the sealed timing-preflight stop can be retried by this observer')
    for name, digest in parent['sourceSHA256'].items():
        if sha(ROOT / name) != digest or sha(build / 'sources' / name) != digest:
            raise ValueError('Qualified source changed: ' + name)
    for name, digest in parent['artifactsSHA256'].items():
        if sha(build / name) != digest:
            raise ValueError('Sealed build artifact changed: ' + name)
    qualification = ROOT / 'Reports/local/jsnow-m6-20261107/symbolic-links-v3/receipt.json'
    q = read(qualification)
    if sha(qualification) != parent['filesystemReceiptSHA256'] or q.get('failure'):
        raise ValueError('Current filesystem qualification differs')
    if any(sha(ROOT / n) != digest for n, digest in q['sourceSHA256'].items()):
        raise ValueError('Filesystem-qualified source changed')
    original = ROOT / 'Reports/local/gta-readiness/GTA5.exe'
    if sha(original) != parent['gameSHA256']:
        raise ValueError('Original input changed')
    busy = {'clang', 'clang++', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'ld', 'owned-startup'}
    if any(Path(p.strip()).name in busy for p in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines()):
        raise ValueError('Sole lane busy')
    host = build / 'owned-startup'
    if sha(host) != parent['hostSHA256']:
        raise ValueError('Qualified native host differs')
    out = args.output.resolve();out.relative_to(ROOT / 'Reports/local');out.mkdir(parents=True, exist_ok=False)
    proof = {'status': 'INCOMPLETE', 'startedUTC': datetime.now(timezone.utc).isoformat(),
             'observerSourceSHA256': sha(Path(__file__)), 'sourceSHA256': parent['sourceSHA256'],
             'parentBuildReceiptSHA256': sha(parent_path), 'reusedHostPath': str(host.relative_to(ROOT)),
             'hostSHA256': sha(host), 'gameSHA256': parent['gameSHA256'], 'manifestSHA256': parent['manifestSHA256'],
             'filesystemReceiptSHA256': parent['filesystemReceiptSHA256'],
             'commands': [], 'instructionCeiling': 18000000000, 'processDeadlineSeconds': 1500,
             'targetFollowupInstructions': 100000, 'parentBuildFailurePreserved': True,
             'originalEntryRestartedEachRun': True, 'originalImagePatched': False, 'guestCheckpointRestored': False,
             'originalGuestInstructionsSkipped': 0, 'runtimeJITAdded': False, 'phoneUsed': False,
             'readsLiveTelegram': False, 'startupComplete': False, 'graphicsInitialized': False,
             'gameplayQualified': False, 'fpsQualified': False, 'longSessionHeatQualified': False,
             'optimizedRunSanitized': False}
    lane = ROOT / 'Reports/local/wine-pipeline.log'
    with lane.open('a') as stream:
        stream.write('\nJSNOW SEALED STARTUP RETRY sole sequential lane ' + out.name + '\n')

    def save():
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')

    def run(command, label, timeout):
        command = list(map(str, command));proof['commands'].append(command);save()
        with (out / (label + '.log')).open('w') as stdout, (out / (label + '-stderr.log')).open('w') as stderr:
            p = subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, timeout=timeout)
        p.check_returncode()
        return read(out / (label + '.log'))

    try:
        proof['optimizedFunctionChecks'] = run([build / 'phase-checks', B5 / 'startup-phase-fixtures-v1/cases.bin'], 'phase-checks', 60)
        assert proof['optimizedFunctionChecks'] == parent['optimizedFunctionChecks']
        proof['optimizedGuardChecks'] = run([build / 'memory-guards'], 'memory-guards', 60)
        assert proof['optimizedGuardChecks'] == parent['optimizedGuardChecks']
        for label, arguments, timeout in (
                ('baseline', ['64000000', '62667186'], 60),
                ('first-write', ['1600000000', '4096', '58072301', '585', '0'], 600)):
            start = time.monotonic();result = run([host, 'GTA5.exe', *arguments], label, timeout)
            proof[label + 'ElapsedSeconds'] = time.monotonic() - start
            assert result == parent[label + 'Result']
            proof[label + 'EntireRecordedStateMatches'] = True;proof[label + 'Result'] = result;save()
        first = proof['first-writeResult']
        proof['linearTimeProjectionForCapSeconds'] = proof['first-writeElapsedSeconds'] * 18000000000 / first['nativeInstructions']
        if proof['linearTimeProjectionForCapSeconds'] > 1440:
            raise ValueError('Measured timing still does not fit the unchanged investigation deadline')
        start = time.monotonic()
        result = run([host, 'GTA5.exe', '18000000000', '58895291', '58895291', '1485', '100000'], 'reentry', 1500)
        proof['result'] = result;proof['reentryElapsedSeconds'] = time.monotonic() - start
        assert result['nativeInstructions'] <= 18000000000 and not result['interpreterInstructions']
        if result['observationTargetReached']:
            assert result['targetInstructions'] == 14500559494
        proof['postEntryNativeInstructions'] = (result['nativeInstructions'] - result['targetInstructions']
                                               if result['observationTargetReached'] else None)
        assert all(sha(ROOT / n) == digest for n, digest in proof['sourceSHA256'].items())
        assert sha(host) == proof['hostSHA256'] and sha(original) == proof['gameSHA256']
        proof['status'] = ('ORIGINAL_DIAGNOSTIC_WALL_LIMIT_BEFORE_REENTRY_NOT_COMPATIBILITY_RESULT'
                           if result['observationWallLimitReached'] and not result['observationTargetReached'] else
                           'CURRENT_CALLBACK_BACKEND_ORIGINAL_NATIVE_STARTUP_OBSERVED_FOR_INVESTIGATION_NOT_GAMEPLAY')
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        proof['finishedUTC'] = datetime.now(timezone.utc).isoformat()
        proof['artifactsSHA256'] = {p.name: sha(p) for p in out.iterdir() if p.is_file() and p.name != 'receipt.json'}
        save()
        with lane.open('a') as stream:
            stream.write('JSNOW SEALED STARTUP RETRY DONE ' + proof['status'] + ' lane released\n')
    print(json.dumps({k: proof[k] for k in ('status', 'postEntryNativeInstructions', 'reentryElapsedSeconds')}))


if __name__ == '__main__':
    main()
