#!/usr/bin/env python3
"""Restart original GTA entry with only qualified post-stop dependency reads.

Same-stop capture is evidence acquisition, not additional gameplay execution.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import time
from jsnow_initializer_decision_capture import ROOT, BASE, BUILD, PRIOR, read, sha, plan, plan_sha, derive, validate
from jsnow_virtual_range_prefix import compare
import check_jsnow_constructor_batch_model as core


def stamp(): return datetime.now(timezone.utc).isoformat()


def main():
    p = argparse.ArgumentParser(description=__doc__);p.add_argument('--output', type=Path, required=True)
    out = p.parse_args().output.resolve();out.relative_to(BASE)
    before = read(PRIOR/'receipt.json');core.verify_files(PRIOR, before)
    assert before['status'] == 'ORIGINAL_GTA_INITIALIZER_DEPENDENCIES_CAPTURED_SAME_STOP_NOT_GAMEPLAY'
    assert before['result']['status'] == 10 and before['result']['resumeAddress'] == '0x140d9f92c'
    qp = BASE/'initializer-decision-qualified-v1/receipt.json';q = read(qp);core.verify_files(qp.parent, q)
    assert q['status'] == 'EXACT_INITIALIZER_DECISION_READS_AND_INTERNAL_CORE_STATE_QUALIFIED_NOT_GAMEPLAY'
    assert q['planSHA256'] == plan_sha() and q['plan'] == plan()
    assert len(q['checks']) == 2 and len(q['rejectedControls']) == 9
    source = derive((PRIOR/'OwnedStartupConsumer.c').read_text())
    assert sha(PRIOR/'OwnedStartupConsumer.c') == before['harnessSHA256']
    folder = BASE/'gta-virtual-range-code-v1'
    manifest = read(folder/'prepared/manifest.json');assert sha(folder/'prepared/manifest.json') == before['manifestSHA256']
    tp = BASE/'virtual-range-api-tail-qualified-v1/receipt.json';tail = read(tp);core.verify_files(tp.parent, tail)
    assert tail['captureReceiptSHA256'] == before['previousStartupReceiptSHA256']
    for n, digest in before['compiledRuntimeSourceSHA256'].items(): assert sha(BUILD/'sources'/n) == digest
    busy = {'clang', 'clang++', 'ld', 'make', 'cmake', 'xcodebuild', 'swiftc', 'swift-frontend', 'owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps', '-Ao', 'comm='], text=True).splitlines())
    out.mkdir(exist_ok=False)
    excluded = {'result', 'commands', 'comparison', 'sourceSHA256', 'artifactSHA256', 'failure', 'additionalBackendRecords',
                'nativeBudgetDelta', 'apiDispatchDelta', 'startupAdvancementObserved', 'startupCountersRegressed'}
    r = {k: v for k, v in before.items() if k not in excluded and not k.endswith('ElapsedSeconds')}
    names = ('Scripts/capture_jsnow_initializer_decision_dependencies.py', 'Scripts/jsnow_initializer_decision_capture.py',
             'Scripts/jsnow_virtual_range_prefix.py', 'Scripts/check_jsnow_virtual_range_api_tail.py')
    r.update(status='BUILDING_ORIGINAL_GTA_INITIALIZER_DECISION_DEPENDENCY_CAPTURE', startedUTC=stamp(), finishedUTC=None,
        previousStartupReceiptSHA256=sha(PRIOR/'receipt.json'), observationQualificationSHA256=sha(qp),
        apiTailQualificationSHA256=sha(tp), qualifiedReadPlan=plan(), qualifiedReadPlanSHA256=plan_sha(),
        commands=[], sourceSHA256={n: sha(ROOT/n) for n in names},
        harnessUnchanged=False, harnessUnchangedFromPrevious=False,
        harnessChange=dict(kind='five-paired-post-stop-checked-image-reads',
                           previousHarnessSHA256=before['harnessSHA256'], insideExistingFullCPUResultSnapshotCheck=True),
        hostBuildExecuted=True, buildReusedWithoutRecompilation=False, guestExecutionCoverageChanged=False,
        preparedCodeChanged=False, compiledRuntimeChanged=False, activeRuntimeChanged=False,
        originalEntryRestarted=True, originalGuestInstructionsSkipped=0, guestCheckpointRestored=False,
        originalGamePatched=False, additionalNativeExecutionObserved=False, newExecutionProgress=False,
        onlyNewEntryRootsAdded=[], entryRootsUnchangedFromPrevious=True, sameStopEvidenceAcquisitionOnly=True,
        historicalObserverSourceHashesUnchanged=True, wholeWindowsOracle=False,
        priorContinuationAddedNoAPICalls=True,
        startupComplete=False, graphicsInitialized=False, gameFrameProduced=False, gameplayQualified=False,
        phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    lane = ROOT/'Reports/local/wine-pipeline.log';awake = None
    def store(): (out/'receipt.json').write_text(json.dumps(r, indent=2)+'\n')
    def run(command, label, timeout):
        command = list(map(str, command));r['commands'].append(command);r['stage'] = label;store();start = time.monotonic()
        with (out/(label+'.stdout')).open('w') as so, (out/(label+'.stderr')).open('w') as se:
            subprocess.run(command, cwd=ROOT, stdout=so, stderr=se, check=True, timeout=timeout)
        r[label+'ElapsedSeconds'] = time.monotonic()-start;store()
    with lane.open('a') as log: log.write('\nJSNOW INITIALIZER DECISION DEPENDENCIES sole build/run lane '+out.name+'\n')
    try:
        power = subprocess.check_output(['pmset', '-g', 'batt'], text=True);r['hostPowerSourceObservation'] = power
        command = ['/usr/bin/caffeinate', '-d', '-i', *(['-s'] if 'AC Power' in power else []), '-w', str(os.getpid())]
        awake = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL);r['hostPowerAssertionCommand'] = command
        (out/'OwnedStartupConsumer.c').write_text(source);r['harnessSHA256'] = sha(out/'OwnedStartupConsumer.c')
        assert r['harnessSHA256'] == q['expectedHarnessSHA256']
        objects = {**before['builtTranslationObjectsSHA256'], **before['reusedTranslationObjectsSHA256']}
        for name, digest in objects.items(): assert sha(name) == digest
        r['builtTranslationObjectsSHA256'] = {};r['reusedTranslationObjectsSHA256'] = objects
        assert sha(before['backendObjectPath']) == before['backendObjectSHA256']
        old_command = next(c for c in before['commands'] if '-o' in c and Path(c[c.index('-o')+1]).name == 'owned-startup')
        command = list(old_command)
        command[command.index(str(PRIOR/'OwnedStartupConsumer.c'))] = str(out/'OwnedStartupConsumer.c')
        command[command.index('-o')+1] = str(out/'owned-startup')
        assert [(a,b) for a,b in zip(old_command,command,strict=True) if a != b] == [
            (str(PRIOR/'OwnedStartupConsumer.c'), str(out/'OwnedStartupConsumer.c')),
            (str(PRIOR/'owned-startup'), str(out/'owned-startup'))]
        run(command, 'host-build', r['hostBuildDeadlineSeconds']);r['hostSHA256'] = sha(out/'owned-startup')
        r['status'] = 'RUNNING_ORIGINAL_GTA_INITIALIZER_DECISION_DEPENDENCY_CAPTURE';store()
        command = list(before['commands'][-1]);assert Path(command[0]).name == 'caffeinate'
        command[2] = str(out/'owned-startup');run(command, 'reentry', r['processDeadlineSeconds'])
        raw = read(out/'reentry.stdout');r['result'] = raw;store()
        assert not raw['observationWallLimitReached'] and not raw['apiTraceTruncated']
        for key in ('status', 'nativeInstructions', 'interpreterInstructions', 'apiCalls', 'resumeAddress',
                    'stopAddress', 'stopTarget', 'missingLibrary', 'missingFunction', 'exited', 'exitCode',
                    'instructionCeiling', 'apiTraceTruncated', 'targetInstructions', 'prefixTargetInstructions'):
            assert raw[key] == before['result'][key], key
        assert raw['postStopCodeBandCPUResultAndSnapshotUnchanged']
        r['matchedDependencyRanges'] = validate(raw['initializerDecisionDependenciesAtStop'])
        r['comparison'] = compare(before['result'], raw, manifest)
        a,b = (x['sliceSamples'][-1] for x in (before['result'],raw))
        for key in ('registers', 'flags', 'xmm', 'instructions', 'apiCalls', 'ip'):
            if key in a: assert a[key] == b[key], key
        r['finalRegistersFlagsXmmCompared'] = True
        r['crossRunAllCapturedMemoryComparisonClaimed'] = False
        r.update(status='ORIGINAL_GTA_INITIALIZER_DECISION_DEPENDENCIES_CAPTURED_SAME_STOP_NOT_GAMEPLAY',
                 nativeBudgetDelta=0, apiDispatchDelta=0, stage='complete')
        original = Path(r['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original) == r['gameSHA256']
        for n, digest in r['compiledRuntimeSourceSHA256'].items(): assert sha(BUILD/'sources'/n) == digest
        for n, digest in r['sourceSHA256'].items(): assert sha(ROOT/n) == digest
    except BaseException as error:
        r['status'] = 'INCOMPLETE';r['failure'] = type(error).__name__+': '+str(error);raise
    finally:
        if awake is not None and awake.poll() is None: awake.terminate();awake.wait(timeout=10)
        r['hostPowerAssertionReleased'] = True;r['finishedUTC'] = stamp()
        r['artifactSHA256'] = {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name != 'receipt.json'}
        store()
        with lane.open('a') as log: log.write('JSNOW INITIALIZER DECISION DEPENDENCIES DONE '+r['status']+' lane released\n')
    print(json.dumps({k: r.get(k) for k in ('status', 'matchedDependencyRanges', 'host-buildElapsedSeconds', 'reentryElapsedSeconds')}), flush=True)


if __name__ == '__main__':
    main()
    import sys
    sys.stdout.flush();sys.stderr.flush();os._exit(0)
