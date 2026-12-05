#!/usr/bin/env python3
"""Reconcile a sealed binary replay with its actual, separately recorded build."""
import argparse
import copy
import json
from pathlib import Path
import check_jsnow_constructor_batch_model as core

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
CAPTURE = BASE / 'gta-object-init-startup-v2'
BUILD = BASE / 'gta-object-init-startup-v1'


def project(raw, build):
    """Metadata view only: a reused executable still has original build provenance."""
    assert raw['status'] == 'INCOMPLETE' and raw['failure'] == 'StopIteration: '
    assert raw['buildReusedWithoutRecompilation'] is True
    assert raw['hostBuildExecuted'] is False
    assert raw['previousHostSleepRunReceiptSHA256'] == sha(BUILD / 'receipt.json')
    assert raw['hostSHA256'] == build['hostSHA256'] == sha(CAPTURE / 'owned-startup') == sha(BUILD / 'owned-startup')
    assert raw['artifactSHA256']['owned-startup'] == raw['hostSHA256']
    assert raw['harnessSHA256'] == build['harnessSHA256'] == sha(CAPTURE / 'OwnedStartupConsumer.c')
    assert raw['compiledRuntimeSourceSHA256'] == build['compiledRuntimeSourceSHA256']
    for key in ('instructionCeiling', 'nativeWallSeconds', 'processDeadlineSeconds',
                'targetFollowupInstructions', 'guestVMProfile', 'compiledObserverSourceSHA256',
                'candidateStageHeaderSHA256'):
        assert raw[key] == build[key], key
    assert raw['originalGuestInstructionsSkipped'] == 0 and raw['guestCheckpointRestored'] is False
    assert raw['originalEntryRestarted'] is True
    assert len(raw['commands']) == 1
    run = raw['commands'][0]
    old_run = next(c for c in build['commands'] if Path(c[0]).name == 'caffeinate')
    assert run[:2] == old_run[:2] and run[2] == str(CAPTURE / 'owned-startup') and run[3:] == old_run[3:]
    commands = [c for c in build['commands'] if '-o' in c and Path(c[c.index('-o') + 1]).name == 'owned-startup']
    assert len(commands) == 1
    link = commands[0]
    assert link[:2] == ['xcrun', 'clang'] and link.count('-DJN_PREPARED_MAC_STARTUP_VM_2G=1') == 1
    assert link[link.index('-o') + 1] == str(BUILD / 'owned-startup')
    view = dict(raw, commands=[*raw['commands'], list(link)])
    assert view['result'] is raw['result']
    return view


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    out = args.output.resolve(); out.relative_to(BASE); out.mkdir(exist_ok=False)
    raw = read(CAPTURE / 'receipt.json'); core.verify_files(CAPTURE, raw)
    build = read(BUILD / 'receipt.json'); core.verify_files(BUILD, build)
    assert raw['result'] == read(CAPTURE / 'reentry.stdout')
    proof = dict(status='INCOMPLETE', captureReceiptSHA256=sha(CAPTURE / 'receipt.json'),
        buildReceiptSHA256=sha(BUILD / 'receipt.json'), sourceSHA256={'Scripts/reconcile_jsnow_object_binary.py': sha(__file__)},
        rawFailurePreserved=True, rawReceiptModified=False, gameRerun=False,
        comparisonViewUsesVerifiedOriginalLinkCommand=True, linkCommandExecutedAgain=False,
        guestStateOrAPIRecordsChanged=False, alteredEvidenceRejected=[])
    try:
        view = project(raw, build)
        cases = {
            'wrong-binary': lambda a, b: a.update(hostSHA256='0'*64),
            'wrong-artifact': lambda a, b: a['artifactSHA256'].update({'owned-startup': '0'*64}),
            'wrong-build-receipt': lambda a, b: a.update(previousHostSleepRunReceiptSHA256='0'*64),
            'wrong-runtime': lambda a, b: a['compiledRuntimeSourceSHA256'].update({'jsnow/Windows/PreparedWin32.c': '0'*64}),
            'wrong-harness': lambda a, b: a.update(harnessSHA256='0'*64),
            'skipped-instructions': lambda a, b: a.update(originalGuestInstructionsSkipped=1),
            'restored-checkpoint': lambda a, b: a.update(guestCheckpointRestored=True),
            'wrong-binary-command': lambda a, b: a['commands'][0].__setitem__(2, '/tmp/unverified-binary'),
            'missing-vm-build-flag': lambda a, b: next(c for c in b['commands'] if '-DJN_PREPARED_MAC_STARTUP_VM_2G=1' in c).remove('-DJN_PREPARED_MAC_STARTUP_VM_2G=1'),
            'changed-wall-bound': lambda a, b: a.update(nativeWallSeconds=1486),
        }
        for name, mutate in cases.items():
            a, b = copy.deepcopy(raw), copy.deepcopy(build); mutate(a, b)
            try: project(a, b)
            except (AssertionError, ValueError, KeyError, StopIteration): proof['alteredEvidenceRejected'].append(name)
            else: raise AssertionError('Accepted altered build provenance: ' + name)
        from compare_jsnow_object_init_progress import load_inputs, compare
        inputs = load_inputs()
        proof['comparison'] = compare(inputs, view, inputs['manifest'], (CAPTURE / 'OwnedStartupConsumer.c').read_text())
        assert raw['commands'] == [view['commands'][0]]
        result, prior = raw['result'], inputs['before']['result']
        proof.update(status='ORIGINAL_GTA_OBJECT_INIT_REUSED_BUILD_RECONCILED_NOT_GAMEPLAY',
            nativeInstructions=result['nativeInstructions'], apiDispatches=result['apiCalls'], traceRecords=len(result['apiTrace']),
            nativeBudgetDelta=result['nativeInstructions']-prior['nativeInstructions'],
            apiDispatchDelta=result['apiCalls']-prior['apiCalls'], finalAddress=result['resumeAddress'],
            finalStatus=result['status'], missingFunction=result['missingFunction'],
            completeInitialization=False, graphicsInitialized=False, gameFrameProduced=False,
            phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    except BaseException as error:
        proof['failure'] = type(error).__name__ + ': ' + str(error); raise
    finally:
        target = out / 'sources/Scripts/reconcile_jsnow_object_binary.py'; target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(Path(__file__).read_bytes())
        proof['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        (out / 'receipt.json').write_text(json.dumps(proof, indent=2)+'\n')
    print(json.dumps({k:proof[k] for k in ('status', 'nativeBudgetDelta', 'apiDispatchDelta', 'finalAddress', 'missingFunction')}))


if __name__ == '__main__': main()
