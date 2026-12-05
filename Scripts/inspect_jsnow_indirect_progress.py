#!/usr/bin/env python3
"""Verify actual progress after an explicitly prepared original indirect target."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from compare_jsnow_global_cookie_startup import compare_prefix

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def analyze(before, after, manifest):
    assert before['status'] in {'ORIGINAL_GTA_BOUNDED_HEAP_WORD_READ_REPLAY_OBSERVED_NOT_GAMEPLAY','LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY'}
    assert after['status'] == 'LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY'
    assert after['stage'] == 'complete' and not after.get('failure')
    for name in ['gameSHA256', 'ownerPrimaryModulePath', 'ownerRawCommandLine', 'ownerEnvironment',
                 'ownerEnvironmentUTF16Hex', 'ownerAnsiCodePage', 'explicitOwnerNlsProfile',
                 'instructionCeiling', 'nativeWallSeconds', 'processDeadlineSeconds', 'targetFollowupInstructions']:
        assert before[name] == after[name], name
    assert before['ownerHeapWordReads'] and after['ownerHeapWordReads']
    assert not after['boundedReadPolicyChangedExplicitly'] and after['runtimeCSourcesUnchanged']
    assert after['originalEntryRestarted'] and not after['originalGuestInstructionsSkipped'] and not after['guestCheckpointRestored']
    assert not after['originalGamePatched'] and after['liveByteGuardsRequired']
    assert manifest['preparedInstructionGuardVersion'] == 2 and not manifest['runtimeCodeGeneration']
    old, new = before['result'], after['result']
    assert old['status']==6 and old['resumeAddress']!=new['resumeAddress']
    assert after['compilerDiscoveryChangedExplicitly'] and not after['targetInstructionBytesNewlyCaptured']
    assert any(0x140000000+root['rva']==int(old['stopTarget'],16) for root in manifest['executionEntryRoots'])
    assert not new['observationWallLimitReached'] and not new['apiTraceTruncated'] and not new['interpreterInstructions']
    assert new['nativeInstructions'] <= before['instructionCeiling']
    comparison = compare_prefix(before, after, manifest)
    assert comparison['backendPrefixRecordsCompared'] == len(old['apiTrace'])
    assert after['nativeBudgetDelta'] == new['nativeInstructions'] - old['nativeInstructions'] > 0
    assert after['apiDispatchDelta'] == new['apiCalls'] - old['apiCalls'] >= 0
    assert after['previousCodeBoundaryAdvanced'] and new['resumeAddress'] != old['resumeAddress']
    extra = new['apiTrace'][len(old['apiTrace']):]
    assert extra == after['newBackendRecords']
    final = new['sliceSamples'][-1]
    assert final['instructions'] == new['nativeInstructions'] and final['ip'] == new['resumeAddress']
    assert len(final['registers']) == 16
    if new['status'] == 10:
        actual = new['finalCodeObservation']['imageProbes'][-1]
        assert actual['readable'] and actual['bytes'] == 32 and actual['address'] == new['resumeAddress']
        assert len(bytes.fromhex(actual['hex'])) == 32
    return dict(status='ACTUAL_GTA_REACHED_CONTEXT_PROGRESS_VERIFIED_NOT_GAMEPLAY',
        prefixComparison=comparison, nativeBudgetDelta=after['nativeBudgetDelta'], apiDispatchDelta=after['apiDispatchDelta'],
        nextStatus=new['status'], nextAddress=new['resumeAddress'], nextMissingFunction=new['missingFunction'],
        newBackendRecords=extra, finalRepresentativeState=final,
        finalCodeObservation=new.get('finalCodeObservation'), actualPriorCodeBoundaryPassed=True,
        explicitReadPolicyChanged=False, originalCodeAndExecuteGuardsPreserved=True, instructionCeilingIncreased=False,
        startupComplete=False, graphicsInitialized=False, gameplayQualified=False, phoneUsed=False,
        fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['before', 'capture', 'checks', 'root-checks', 'prepared', 'output']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    before, after, checks = map(read, [args.before, args.capture, args.checks])
    assert after['previousStartupReceiptSHA256'] == sha(args.before)
    roots=read(args.root_checks)
    assert roots['status']=='EXPLICIT_GUARDED_INDIRECT_PREPARATION_ROOTS_QUALIFIED_DEFAULT_GRAPH_AND_RUNTIME_UNCHANGED_NOT_GAMEPLAY'
    assert roots['priorCaptureSHA256']==sha(args.before) and len(roots['checks'])==10
    assert after['compilerChangeChecksSHA256']==sha(args.root_checks)
    for name,digest in roots['artifactSHA256'].items():assert sha(args.root_checks.parent/name)==digest,name
    for name,digest in roots['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    for name in ['jsnow/Windows/PreparedWin32.c','jsnow/Windows/PreparedWin32.h']:
        assert before['sourceSHA256'][name] == after['sourceSHA256'][name] == checks['sourceSHA256'][name] == sha(ROOT/name)
    for name, digest in checks['artifactSHA256'].items():assert sha(args.checks.parent/name)==digest,name
    assert checks['status'] == 'EXPLICIT_BOUNDED_ALIGNED_PROCESS_HEAP_WORD_READS_QUALIFIED_WITH_STRICT_DEFAULT_NOT_GAMEPLAY'
    assert len(checks['peChecks']) == 20
    for path, record in [(args.before, before), (args.capture, after), (args.checks, checks)]:
        for name, digest in record['artifactSHA256'].items():
            assert sha(path.parent / name) == digest, name
    for name, digest in after['sourceSHA256'].items():
        assert sha(ROOT / name) == digest, name
    assert read(args.capture.parent / 'reentry.stdout') == after['result']
    assert sha(args.prepared / 'receipt.json') == after['preparedReceiptSHA256']
    recipe = read(args.prepared / 'receipt.json')
    assert recipe['captureReceiptSHA256'] == sha(args.before)
    assert recipe['previousPreparationReceiptSHA256'] == before['preparedReceiptSHA256']
    assert recipe['manifestSHA256'] == after['manifestSHA256']
    assert recipe['originalBinaryAssetsUnchanged'] and recipe['priorOutsideWindowInstructionSemanticsIdentical']
    assert before['manifestSHA256'] != after['manifestSHA256']
    for name, digest in recipe['artifactSHA256'].items():assert sha(args.prepared/name)==digest,name
    assert sha(args.prepared / 'prepared/manifest.json') == after['manifestSHA256']
    assert sha(after['localInputBinding']['files'][0]['localPreparationFile']) == after['gameSHA256']
    manifest = read(args.prepared / 'prepared/manifest.json')
    assert manifest['inputSHA256'] == before['gameSHA256'] == after['gameSHA256']
    code = before['result']['finalCodeObservation']['imageProbes'][-1]
    assert recipe['checksReceiptSHA256']==sha(args.root_checks)
    assert recipe['actualCapturedBytes']==0 and recipe['actualCallerBytes']==code['bytes']==32
    assert recipe['actualCallerRVA']==int(before['result']['resumeAddress'],16)-0x140000000
    assert recipe['actualIndirectTarget']==int(before['result']['stopTarget'],16)
    assert recipe['capturedRVA']==recipe['actualIndirectTarget']-0x140000000
    caller=manifest['operations'][str(recipe['actualCallerRVA'])]
    assert caller['control']=='indirect-call' and caller['guardExpectedBytes']==bytes.fromhex(code['hex'])[:caller['length']].hex()
    window=next(w for w in read(args.prepared/'execution-windows.json') if w['rva']<=recipe['capturedRVA']<w['rva']+len(bytes.fromhex(w['hex'])))
    op=manifest['operations'][str(recipe['capturedRVA'])];offset=recipe['capturedRVA']-window['rva']
    assert op['guardExpectedBytes']==bytes.fromhex(window['hex'])[offset:offset+op['length']].hex()
    report = analyze(before, after, manifest)
    rejected = []
    for name in ['wrongPolicy', 'changedPrefix', 'changedLimit', 'noProgress', 'changedExecuteGuard', 'fakeAdvanceFlag']:
        record, code = copy.deepcopy(after), copy.deepcopy(manifest)
        if name == 'wrongPolicy':
            record['ownerHeapWordReads'] = False
        elif name == 'changedPrefix':
            record['result']['apiTrace'][98]['raxAfter'] = '0xbad'
        elif name == 'changedLimit':
            record['instructionCeiling'] += 1
        elif name == 'noProgress':
            record['nativeBudgetDelta'] = 0
        elif name == 'changedExecuteGuard':
            code['preparedInstructionGuardVersion'] = 1
        else:
            record['previousCodeBoundaryAdvanced'] = False
        try:
            analyze(before, record, code)
        except AssertionError:
            rejected.append(name)
        else:
            raise AssertionError('Altered evidence admitted: ' + name)
    report.update(preparedCodeManifestChangedAsDeclared=True, originalImageHashAndOutsideWindowSemanticsPreserved=True,
        beforeReceiptSHA256=sha(args.before), captureReceiptSHA256=sha(args.capture),
        checksReceiptSHA256=sha(args.checks), manifestSHA256=after['manifestSHA256'],
        changedEvidenceRejected=rejected, nativeElapsedSeconds=after['reentryElapsedSeconds'], rawEvidenceModified=False,
        sourceSHA256={str(path.relative_to(ROOT)): sha(path) for path in [Path(__file__).resolve(), ROOT / 'Scripts/compare_jsnow_global_cookie_startup.py']})
    with args.output.open('x') as output:
        output.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps({key: report[key] for key in ['status', 'nativeBudgetDelta', 'apiDispatchDelta', 'nextStatus', 'nextAddress', 'nextMissingFunction']}))


if __name__ == '__main__':
    main()
