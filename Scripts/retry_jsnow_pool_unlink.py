#!/usr/bin/env python3
"""Retry the sealed pool-unlink binary after the recorded lid-sleep timeout.

No rebuild, new code, checkpoint or increased native allowance. Compilation
commands remain explicit reused provenance; executedCommands lists this run.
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
from compare_jsnow_pool_unlink_progress import BASE, ROOT, load_inputs, compare, read, sha


def stamp():
    return datetime.now(timezone.utc).isoformat()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    inputs = load_inputs()
    evidence = inputs['evidence']
    prior = BASE / 'gta-pool-unlink-startup-v1'
    old = read(prior / 'receipt.json')
    core.verify_files(prior, old)
    assert old['status'] == 'ORIGINAL_GTA_POOL_UNLINK_WALL_BOUND_NOT_GAMEPLAY'
    assert old['result'] == read(prior / 'reentry.stdout')
    assert old['result']['observationWallLimitReached']
    assert not old['result']['observationTargetReached']
    assert old['preparedReceiptSHA256'] == evidence['recipeSHA256']
    assert old['manifestSHA256'] == evidence['manifestSHA256']
    assert old['poolUnlinkQualificationSHA256'] == inputs['checksSHA256']
    checks_path = BASE / 'pool-unlink-qualified-v2/receipt.json'
    checks = read(checks_path)
    core.verify_files(checks_path.parent, checks)
    assert len(checks['alteredEvidenceRejected']) == 20
    assert len(checks['checks']) == 2
    assert all(c['result'] == dict(routeCases=12702, groups=26, ownedStubsOnly=True)
               for c in checks['checks'])
    for name, digest in checks['nativeInputSHA256'].items():
        assert sha(ROOT / name) == digest
    diagnosis_path = BASE / 'pool-unlink-wall-investigation-v2/receipt.json'
    diagnosis = read(diagnosis_path)
    assert diagnosis['startupReceiptSHA256'] == sha(prior / 'receipt.json')
    assert diagnosis['clamshellSleepSecondsFromOSLog'] == 5809
    assert sha(diagnosis_path.parent / 'pmset-selected.log') == diagnosis['artifactSHA256']['pmset-selected.log']
    assert 'AC Power' in subprocess.check_output(['pmset', '-g', 'batt'], text=True)
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc',
            'swift-frontend', 'owned-startup'}
    assert not any(Path(row.strip()).name in busy
                   for row in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    original = Path(old['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == old['gameSHA256']
    assert sha(prior / 'owned-startup') == old['hostSHA256']
    assert (old['instructionCeiling'], old['nativeWallSeconds'],
            old['processDeadlineSeconds'], old['targetFollowupInstructions']) == (18000000000, 1485, 1500, 1000000)
    out = args.output.resolve()
    out.relative_to(BASE)
    out.mkdir(parents=True, exist_ok=False)
    r = copy.deepcopy(old)
    for key in list(r):
        if key.endswith('ElapsedSeconds') or key in ('result', 'artifactSHA256', 'comparison',
                'failure', 'finishedUTC', 'nativeBudgetDelta', 'apiDispatchDelta', 'additionalBackendRecords'):
            del r[key]
    previous_command = next(c for c in old['commands'] if Path(c[0]).name == 'caffeinate')
    command = [*previous_command[:2], str(out / 'owned-startup'), *previous_command[3:]]
    assert command[1] == '-i' and command[3:] == previous_command[3:]
    reused = [c for c in old['commands'] if Path(c[0]).name != 'caffeinate']
    r.update(status='REUSING_SEALED_POOL_UNLINK_BINARY', startedUTC=stamp(),
             stage='reuse', buildReusedNotRerun=True,
             reusedBuildReceiptSHA256=sha(prior / 'receipt.json'),
             wallInvestigationSHA256=sha(diagnosis_path),
             reusedBuildElapsedSeconds=old['host-buildElapsedSeconds'],
             commandRecordMeaning='commands includes these sealed reused build/proof commands plus the new native invocation; only executedCommands are performed here',
             reusedCommandProvenance=reused, commands=[*reused, command], executedCommands=[],
             componentQualificationReusedNotRerun=True,
             builtTranslationObjectsSHA256={},
             reusedTranslationObjectsSHA256={**old['reusedTranslationObjectsSHA256'], **old['builtTranslationObjectsSHA256']})
    r['sourceSHA256']['Scripts/retry_jsnow_pool_unlink.py'] = sha(__file__)
    lane = ROOT / 'Reports/local/wine-pipeline.log'

    def store():
        (out / 'receipt.json').write_text(json.dumps(r, indent=2) + '\n')

    awake = None
    with lane.open('a') as stream:
        stream.write('\nJSNOW GTA POOL UNLINK sealed-binary retry lane ' + out.name + '\n')
    try:
        for name in ('owned-startup', 'OwnedStartupConsumer.c', 'reference-profile.h'):
            subprocess.run(['cp', '-c', prior / name, out / name], check=True)
        subprocess.run(['cp', '-cR', prior / 'sources', out / 'sources'], check=True)
        dest = out / 'sources/Scripts/retry_jsnow_pool_unlink.py'
        dest.write_bytes(Path(__file__).read_bytes())
        assert sha(out / 'owned-startup') == r['hostSHA256']
        assert sha(out / 'OwnedStartupConsumer.c') == r['harnessSHA256'] == inputs['expectedHarnessSHA256']
        assert all(sha(out / 'sources' / n) == digest
                   for n, digest in r['compiledRuntimeSourceSHA256'].items())
        assert all(sha(ROOT / n) == digest for n, digest in r['sourceSHA256'].items())
        power_command = ['/usr/bin/caffeinate', '-s', '-w', str(os.getpid())]
        awake = subprocess.Popen(power_command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        r.update(hostPowerAssertionCommand=power_command, hostPowerAssertionPID=awake.pid,
                 hostPowerAssertionScope='temporary system-sleep assertion on AC; lid-close can still suspend this Mac',
                 status='RUNNING_ORIGINAL_GTA_POOL_UNLINK', stage='reentry')
        r['executedCommands'].append(power_command)
        r['executedCommands'].append(command)
        store()
        started = time.monotonic()
        with (out / 'reentry.stdout').open('w') as stdout, (out / 'reentry.stderr').open('w') as stderr:
            subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, check=True,
                           timeout=r['processDeadlineSeconds'])
        r['reentryElapsedSeconds'] = time.monotonic() - started
        native = read(out / 'reentry.stdout')
        r.update(result=native, finishedUTC=stamp())
        assert native['nativeInstructions'] <= r['instructionCeiling']
        assert not native['interpreterInstructions'] and not native['apiTraceTruncated']
        if native['observationWallLimitReached']:
            r['status'] = 'ORIGINAL_GTA_POOL_UNLINK_WALL_BOUND_NOT_GAMEPLAY'
        else:
            r['comparison'] = compare(inputs, r, evidence['manifest'], (out / 'OwnedStartupConsumer.c').read_text())
            r['nativeBudgetDelta'] = native['nativeInstructions'] - evidence['before']['result']['nativeInstructions']
            r['apiDispatchDelta'] = native['apiCalls'] - evidence['before']['result']['apiCalls']
            r['additionalBackendRecords'] = native['apiTrace'][337:]
            r['status'] = 'ORIGINAL_GTA_POOL_UNLINK_OBSERVED_NOT_GAMEPLAY'
        assert sha(original) == r['gameSHA256'] and sha(out / 'owned-startup') == r['hostSHA256']
        assert all(sha(ROOT / n) == digest for n, digest in r['sourceSHA256'].items())
        r['stage'] = 'complete'
    except BaseException as error:
        r['status'] = 'INCOMPLETE'
        r['failure'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        if awake is not None and awake.poll() is None:
            awake.terminate()
            awake.wait(timeout=10)
        r['hostPowerAssertionReleased'] = True
        r['finishedUTC'] = stamp()
        r['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*')
                               if p.is_file() and p.name != 'receipt.json'}
        store()
        with lane.open('a') as stream:
            stream.write('JSNOW GTA POOL UNLINK RETRY DONE ' + r['status'] + ' lane released\n')
    print(json.dumps({k: r.get(k) for k in ('status', 'nativeBudgetDelta', 'apiDispatchDelta', 'reentryElapsedSeconds')}))


if __name__ == '__main__':
    main()
