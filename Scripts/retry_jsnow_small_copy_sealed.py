#!/usr/bin/env python3
"""Replay the sealed small-copy binary after an interrupted chat command.

No rebuild or checkpoint. Keep the original entry, source closure and execution
limits. The interrupted receipt remains untouched; its separate observation
seals the files that survived, without inventing an exit code or stop result.
"""
import argparse
import copy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import time

import check_jsnow_constructor_batch_model as core
from compare_jsnow_small_copy_progress import BASE, ROOT, load_inputs, compare, read, sha


def stamp():
    return datetime.now(timezone.utc).isoformat()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    inputs = load_inputs()
    e = inputs['evidence']
    prior = BASE / 'gta-small-copy-startup-v1'
    old = read(prior / 'receipt.json')
    observation_path = BASE / 'small-copy-interruption-v1/observation.json'
    observation = read(observation_path)
    assert observation['status'] == 'PROCESS_ABSENT_WITHOUT_FINAL_RESULT_NOT_GAMEPLAY'
    assert observation['priorReceiptSHA256'] == sha(prior / 'receipt.json')
    assert old['status'] == 'RUNNING_ORIGINAL_GTA_SMALL_COPY' and not old.get('result')
    assert not (prior / 'reentry.stdout').read_bytes()
    for name, digest in observation['artifacts'].items():
        assert sha(prior / name) == digest
    core.verify_files(prior, old)
    assert old['preparedReceiptSHA256'] == e['recipeSHA256']
    assert old['manifestSHA256'] == e['manifestSHA256']
    assert old['smallCopyQualificationSHA256'] == inputs['checksSHA256']
    assert sha(prior / 'owned-startup') == old['hostSHA256'] == observation['buildBinarySHA256']
    assert (old['instructionCeiling'], old['nativeWallSeconds'],
            old['processDeadlineSeconds'], old['targetFollowupInstructions']) == (18000000000, 1485, 1500, 1000000)
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild',
            'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(row.strip()).name in busy for row in
                   subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    original = Path(old['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == old['gameSHA256']
    out = args.output.resolve()
    out.relative_to(BASE)
    out.mkdir(parents=True, exist_ok=False)
    r = copy.deepcopy(old)
    for key in list(r):
        if key.endswith('ElapsedSeconds') or key in ('artifactSHA256', 'result',
                'failure', 'finishedUTC', 'comparison', 'nativeBudgetDelta',
                'apiDispatchDelta', 'additionalBackendRecords'):
            del r[key]
    previous = next(c for c in old['commands'] if Path(c[0]).name == 'caffeinate')
    command = [*previous[:2], str(out / 'owned-startup'), *previous[3:]]
    reused = [c for c in old['commands'] if Path(c[0]).name != 'caffeinate']
    r.update(status='REUSING_SEALED_SMALL_COPY_BINARY', stage='reuse', startedUTC=stamp(),
             buildReusedNotRerun=True, reusedBuildReceiptSHA256=sha(prior / 'receipt.json'),
             interruptionObservationSHA256=sha(observation_path),
             reusedBuildElapsedSeconds=old['host-buildElapsedSeconds'],
             commandRecordMeaning='commands contains sealed reused provenance and the new native command; only executedCommands run here',
             reusedCommandProvenance=reused, commands=[*reused, command], executedCommands=[],
             componentQualificationReusedNotRerun=True, builtTranslationObjectsSHA256={},
             reusedTranslationObjectsSHA256={**old['reusedTranslationObjectsSHA256'], **old['builtTranslationObjectsSHA256']})
    r['sourceSHA256']['Scripts/retry_jsnow_small_copy_sealed.py'] = sha(__file__)
    lane = ROOT / 'Reports/local/wine-pipeline.log'

    def store():
        (out / 'receipt.json').write_text(json.dumps(r, indent=2) + '\n')

    awake = None
    with lane.open('a') as stream:
        stream.write('\nJSNOW SMALL COPY prior process absent without result; sealed retry lane ' + out.name + '\n')
    try:
        for name in ('owned-startup', 'OwnedStartupConsumer.c', 'reference-profile.h'):
            subprocess.run(['cp', '-c', prior / name, out / name], check=True)
        subprocess.run(['cp', '-cR', prior / 'sources', out / 'sources'], check=True)
        (out / 'sources/Scripts/retry_jsnow_small_copy_sealed.py').write_bytes(Path(__file__).read_bytes())
        assert sha(out / 'owned-startup') == r['hostSHA256']
        assert sha(out / 'OwnedStartupConsumer.c') == r['harnessSHA256'] == inputs['expectedHarnessSHA256']
        assert all(sha(out / 'sources' / n) == d for n, d in r['compiledRuntimeSourceSHA256'].items())
        assert all(sha(ROOT / n) == d for n, d in r['sourceSHA256'].items())
        power = subprocess.check_output(['pmset', '-g', 'batt'], text=True)
        assertion = ['/usr/bin/caffeinate', '-i', *(['-s'] if 'AC Power' in power else []), '-w', str(os.getpid())]
        awake = subprocess.Popen(assertion, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        r.update(hostPowerSourceObservation=power, hostPowerAssertionCommand=assertion,
                 hostPowerAssertionPID=awake.pid, hostPowerAssertionReleased=False,
                 status='RUNNING_ORIGINAL_GTA_SMALL_COPY', stage='reentry')
        r['executedCommands'].extend([assertion, command])
        store()
        start = time.monotonic()
        with (out / 'reentry.stdout').open('w') as so, (out / 'reentry.stderr').open('w') as se:
            subprocess.run(command, cwd=ROOT, stdout=so, stderr=se, check=True,
                           timeout=r['processDeadlineSeconds'])
        r['reentryElapsedSeconds'] = time.monotonic() - start
        native = read(out / 'reentry.stdout')
        r.update(result=native, finishedUTC=stamp())
        assert native['nativeInstructions'] <= r['instructionCeiling']
        assert not native['interpreterInstructions'] and not native['apiTraceTruncated']
        if native['observationWallLimitReached']:
            r['status'] = 'ORIGINAL_GTA_SMALL_COPY_WALL_BOUND_NOT_GAMEPLAY'
        else:
            r['comparison'] = compare(inputs, r, e['manifest'], (out / 'OwnedStartupConsumer.c').read_text())
            r['nativeBudgetDelta'] = native['nativeInstructions'] - e['before']['result']['nativeInstructions']
            r['apiDispatchDelta'] = native['apiCalls'] - e['before']['result']['apiCalls']
            r['additionalBackendRecords'] = native['apiTrace'][351:]
            r['status'] = 'ORIGINAL_GTA_SMALL_COPY_OBSERVED_NOT_GAMEPLAY'
        assert sha(original) == r['gameSHA256'] and sha(out / 'owned-startup') == r['hostSHA256']
        assert all(sha(ROOT / n) == d for n, d in r['sourceSHA256'].items())
        r['stage'] = 'complete'
    except BaseException as error:
        r.update(status='INCOMPLETE', failure=type(error).__name__ + ': ' + str(error))
        raise
    finally:
        if awake is not None and awake.poll() is None:
            awake.terminate()
            awake.wait(timeout=10)
        r.update(hostPowerAssertionReleased=True, finishedUTC=stamp())
        r['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*')
                               if p.is_file() and p.name != 'receipt.json'}
        store()
        with lane.open('a') as stream:
            stream.write('JSNOW SMALL COPY SEALED RETRY DONE ' + r['status'] + ' lane released\n')
    print(json.dumps({k: r.get(k) for k in ('status', 'nativeBudgetDelta', 'apiDispatchDelta', 'reentryElapsedSeconds')}))


if __name__ == '__main__':
    main()
