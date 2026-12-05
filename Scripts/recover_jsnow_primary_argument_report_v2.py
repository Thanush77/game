#!/usr/bin/env python3
"""Analyze a completed GTA run whose old reporting check used a retired frame.

Raw receipts, sources and native output stay unchanged. The replacement condition
checks the actual global against independently derived cookie arithmetic, and
the literal metadata prologue against RAX at call119. It does not ignore RAX.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import traceback

from compare_jsnow_stack_text_startup import compare_prefix as historical_compare
from compare_jsnow_global_cookie_startup import compare_prefix

ROOT = Path(__file__).resolve().parents[1]


def read(p): return json.loads(Path(p).read_bytes())
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def analyze(before, capture, manifest):
    assert capture['status'] == 'INCOMPLETE' and capture['failure'] == 'AssertionError: '
    assert capture['stage'] == 'reentry' and capture['runtimeCSourcesUnchanged']
    assert before['status'] == 'LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY'
    for name in ('gameSHA256', 'ownerPrimaryModulePath', 'ownerRawCommandLine', 'ownerEnvironment',
                 'ownerEnvironmentUTF16Hex', 'ownerAnsiCodePage', 'explicitOwnerNlsProfile',
                 'instructionCeiling', 'nativeWallSeconds', 'processDeadlineSeconds'):
        assert before[name] == capture[name], name
    assert capture['originalEntryRestarted'] and not capture['guestCheckpointRestored']
    assert not capture['originalGuestInstructionsSkipped'] and not capture['originalGamePatched']
    assert capture['liveByteGuardsRequired'] and manifest['preparedInstructionGuardVersion'] == 2
    assert not manifest['runtimeCodeGeneration']
    a, b = before['result'], capture['result']
    assert a['status'] == b['status'] == 10 and a['resumeAddress'] == '0x1418133b0'
    assert not b['interpreterInstructions'] and not b['apiTraceTruncated'] and not b['observationWallLimitReached']
    assert len(a['apiTrace']) == 144 and len(b['apiTrace']) == 171
    rva = int(a['resumeAddress'], 16) - 0x140000000
    view = a['finalCodeObservation']['imageProbes'][-1]
    op = manifest['operations'][str(rva)]
    assert view['readable'] and view['bytes'] == 32
    assert op['guardExpectedBytes'] == view['hex'][:op['length'] * 2] and op.get('control') != 'unsupported'
    prefix = compare_prefix(before, capture, manifest)
    # The now-retired stack cell contains 4, agreeing with its most recent
    # actual API shadow-space observation. It is not a permanent cookie slot.
    cells = b['textCookieWitnessesAtStop']
    old_slot = next(c for c in cells if c['address'] == '0x7000fe60')
    assert old_slot['readable'] and old_slot['bytes'] == 8
    value = int.from_bytes(bytes.fromhex(old_slot['hex']), 'little')
    latest = next(s for call in reversed(b['apiTrace']) for s in call['stackArgumentSlots']
                  if s['address'] == old_slot['address'] and s['readable'])
    assert value == int(latest['value'], 16) == 4
    new_calls = b['apiTrace'][len(a['apiTrace']):]
    assert len(new_calls) == b['apiCalls'] - a['apiCalls'] == 27 and all(c['handled'] == 1 for c in new_calls)
    assert b['nativeInstructions'] - a['nativeInstructions'] == 997
    assert b['resumeAddress'] == b['stopTarget'] == '0x141809277'
    assert b['finalCodeObservation']['imageProbes'][-1]['address'] == b['resumeAddress']
    return dict(status='ACTUAL_ORIGINAL_GTA_HELPER_PROGRESS_VERIFIED_WITH_RETIRED_FRAME_REPORT_FIX_NOT_GAMEPLAY',
        **prefix, rawReceiptRemainsIncomplete=True, rawReceiptAndOutputModified=False,
        nativeProcessCompleted=True, oldRetiredSlotAddress=old_slot['address'],
        actualReusedSlotValue=hex(value), latestShadowSlotValue=latest['value'],
        metadataCookieUsesActualGlobalAndIndependentArithmetic=True,
        nativeBudgetDelta=997, apiDispatchDelta=27, actualNewBackendRecords=new_calls,
        nextAddress=b['resumeAddress'], nextMissingFunction=b['missingFunction'], finalStatus=b['status'],
        finalRepresentativeState=b['sliceSamples'][-1], finalCodeObservation=b['finalCodeObservation'],
        originalEntryRestarted=True, originalInstructionsSkipped=0, liveByteGuardsRetained=True,
        independentWindowsGameOracle=False, completeFinalStateEquivalenceProven=False,
        startupComplete=False, graphicsInitialized=False, gameplayQualified=False, phoneUsed=False,
        fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('before', 'capture', 'prepared', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args(); before, capture = read(args.before), read(args.capture)
    assert sha(args.before) == capture['previousStartupReceiptSHA256']
    for path, record in ((args.before, before), (args.capture, capture)):
        for name, digest in record['artifactSHA256'].items(): assert sha(path.parent / name) == digest, name
    for name, digest in capture['sourceSHA256'].items(): assert sha(ROOT / name) == digest, name
    assert read(args.capture.parent / 'reentry.stdout') == capture['result']
    recipe = read(args.prepared / 'receipt.json'); manifest = read(args.prepared / 'prepared/manifest.json')
    assert sha(args.prepared / 'receipt.json') == capture['preparedReceiptSHA256']
    assert sha(args.prepared / 'prepared/manifest.json') == capture['manifestSHA256'] == recipe['manifestSHA256']
    for name, digest in recipe['artifactSHA256'].items(): assert sha(args.prepared / name) == digest, name
    assert sha(capture['localInputBinding']['files'][0]['localPreparationFile']) == capture['gameSHA256']
    try: historical_compare(before, capture, manifest)
    except AssertionError as error:
        frames = traceback.extract_tb(error.__traceback__)
        last = frames[-1]
        assert Path(last.filename).name == 'compare_jsnow_stack_text_startup.py'
        assert last.line == 'assert saved==cookie^rsp'
        assert last.lineno == 123
        original_failure = dict(source=str(Path(last.filename).relative_to(ROOT)), line=last.lineno, assertion=last.line)
    else: raise AssertionError('Expected exact retired metadata-frame check did not fail')
    report = analyze(before, capture, manifest); rejected = []
    for label in ('skippedInstruction', 'wrongRax119', 'wrongGlobal', 'changedPrefix', 'changedLimit', 'changedRetiredSlot'):
        view = copy.deepcopy(capture)
        if label == 'skippedInstruction': view['originalGuestInstructionsSkipped'] = 1
        elif label == 'wrongRax119': view['result']['apiTrace'][118]['raxBefore'] = '0xbad'
        elif label == 'wrongGlobal': view['result']['textCookieWitnessesAtStop'][0]['hex'] = '00' * 8
        elif label == 'changedPrefix': view['result']['apiTrace'][0]['raxAfter'] = '0xbad'
        elif label == 'changedLimit': view['nativeWallSeconds'] = 1500
        else: view['result']['textCookieWitnessesAtStop'][2]['hex'] = '00' * 8
        try: analyze(before, view, manifest)
        except AssertionError: rejected.append(label)
        else: raise AssertionError('Altered evidence admitted: ' + label)
    retired=copy.deepcopy(capture)
    retired['result']['textCookieWitnessesAtStop'][1]['hex']='00'*8
    # This is a comparison-condition fixture, not an edited native receipt.
    # A retired stack slot is not required to retain a historical frame word.
    analyze(before,retired,manifest)
    report['retiredOuterSlotNotUsedAsHistoricalCookie']=True
    sources = [Path(__file__), ROOT / 'Scripts/compare_jsnow_global_cookie_startup.py',
               ROOT / 'Scripts/compare_jsnow_stack_text_startup.py', ROOT / 'Scripts/analyze_jsnow_spin_transition.py',
               ROOT / 'Scripts/replay_jsnow_startup_window.py']
    report.update(beforeReceiptSHA256=sha(args.before), captureReceiptSHA256=sha(args.capture),
                  manifestSHA256=sha(args.prepared / 'prepared/manifest.json'), historicalReportingFailure=original_failure,
                  changedEvidenceRejected=rejected, nativeElapsedSeconds=capture['reentryElapsedSeconds'],
                  sourceSHA256={str(p.relative_to(ROOT)): sha(p) for p in sources})
    args.output.open('x').write(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ('status', 'nativeBudgetDelta', 'apiDispatchDelta', 'nextAddress', 'changedEvidenceRejected')}))


if __name__ == '__main__': main()
