#!/usr/bin/env python3
"""Assess actual original startup across the reached process-heap boundary.

Read-only evidence comparison, not a Windows execution oracle or game benchmark.
The preserved prior driver's failed receipt is accepted only with its separate
source-bound assessment; it is never rewritten or relabelled here.
"""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prior', type=Path, required=True)
    p.add_argument('--prior-assessment', type=Path, required=True)
    p.add_argument('--current', type=Path, required=True)
    p.add_argument('--heap-checks', type=Path, required=True)
    p.add_argument('--pointer-encoding-checks', type=Path)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    old, assessment, now, heap = [json.loads(path.read_text()) for path in
                                [a.prior, a.prior_assessment, a.current, a.heap_checks]]
    pointer = None
    if a.pointer_encoding_checks:
        pointer=json.loads(a.pointer_encoding_checks.read_text())
        if pointer.get('failure') or pointer['status']!='PROCESS_SECRET_POINTER_ENCODING_ROUNDTRIP_AND_GUEST_MEMORY_VERIFIED_NOT_GAMEPLAY' or now.get('pointerEncodingChecksReceiptSHA256')!=sha(a.pointer_encoding_checks):
            raise ValueError('Matching qualified pointer encoding required')
        for n,h in pointer['sourceSHA256'].items():
            if now['sourceSHA256'].get(n)!=h:raise ValueError('Pointer proof source differs from actual run: '+n)
        for n,h in pointer['artifactsSHA256'].items():
            if sha(a.pointer_encoding_checks.parent/n)!=h:raise ValueError('Pointer proof artifact changed: '+n)
    elif now.get('pointerEncodingChecksReceiptSHA256'):
        raise ValueError('Actual run requires its pointer proof')
    if assessment['status'] != 'ACTUAL_ORIGINAL_GTA_ENTRY_HOME_FIX_PASSES_TO_PROCESS_HEAP_IMPORT_NOT_GAMEPLAY' or assessment['nativeReceiptSHA256'] != sha(a.prior):
        raise ValueError('Qualified retained prior guest observation required')
    if now.get('failure') or now['status'] not in {
            'OPTIMIZED_ORIGINAL_NATIVE_STARTUP_STOPPED_FOR_INVESTIGATION',
            'ACTUAL_ORIGINAL_NATIVE_CODE_VERSION_EXECUTED_TO_EXPLICIT_BOUNDARY_NOT_GAMEPLAY'}:
        raise ValueError('Complete bounded original native observation required')
    if heap.get('failure') or heap['status'] != 'BOUNDED_PROCESS_HEAP_DATA_SIZE_OWNERSHIP_AND_REJECTIONS_VERIFIED_NOT_GAMEPLAY' or now['processHeapChecksReceiptSHA256'] != sha(a.heap_checks):
        raise ValueError('Matching qualified process heap required')
    for n, h in now['sourceSHA256'].items():
        if sha(ROOT / n) != h or sha(a.current.parent / 'sources' / n) != h:
            raise ValueError('Actual source changed: ' + n)
    for n, h in heap['artifactsSHA256'].items():
        if sha(a.heap_checks.parent / n) != h:
            raise ValueError('Heap qualification artifact changed: ' + n)
    for n, h in now['artifactsSHA256'].items():
        if sha(a.current.parent / n) != h:
            raise ValueError('Actual observation artifact changed: ' + n)
    for n, h in now.get('reusedTranslationObjectsSHA256', {}).items():
        if sha(Path(n)) != h:
            raise ValueError('Reused object changed: ' + n)
    if old['gameSHA256'] != now['gameSHA256'] or now['gameSHA256'] != sha(ROOT / 'Reports/local/gta-readiness/GTA5.exe'):
        raise ValueError('Original game bytes changed')
    if json.loads((a.current.parent / 'reentry.log').read_text()) != now['result']:
        raise ValueError('Recorded result differs from actual raw output')
    before, after = old['result'], now['result']
    if before['resumeAddress'] != '0x141808ca0' or before['missingFunction'] != 'GetProcessHeap' or before['status'] != 9:
        raise ValueError('Wrong old boundary')
    if before['instructionCeiling'] != after['instructionCeiling'] or old['profileDeadlineSeconds'] != now['profileDeadlineSeconds']:
        raise ValueError('Execution safety limits changed')
    if now['gameFilePatched'] or now['guestCheckpointRestored'] or now['originalGuestInstructionsSkipped'] or after['interpreterInstructions']:
        raise ValueError('Original execution requirements changed')
    if not now['all41NativeBaselineStatesAndAPIsMatch'] or not now['correctedEntryFirstWriteMeaningfulStateMatches'] or after['targetInstructions'] != before['targetInstructions']:
        raise ValueError('Original checked prefix changed')
    if after['apiTraceTruncated'] or len(after['apiTrace']) > after['apiCalls']:
        raise ValueError('API observation incomplete')
    calls = [c for c in after['apiTrace'] if c['function'] == 'GetProcessHeap']
    if len(calls) != 1 or calls[0]['ip'] != '0x141808ca0' or not calls[0]['handled'] or not int(calls[0]['raxAfter'], 16) or calls[0]['lastErrorBefore'] != calls[0]['lastErrorAfter']:
        raise ValueError('Actual default-heap request did not pass')
    pointer_calls=[c for c in after['apiTrace'] if c['function'] in {'EncodePointer','DecodePointer'}]
    if pointer and (not pointer_calls or any(not c['handled'] or c['lastErrorBefore']!=c['lastErrorAfter'] for c in pointer_calls)):
        raise ValueError('Pointer helper did not actually execute successfully')
    if after['nativeInstructions'] <= before['nativeInstructions']:
        raise ValueError('No execution after the old boundary')
    previous_sample, current_sample = before['sliceSamples'][-1], after['sliceSamples'][-1]
    registers = ['rax', 'rcx', 'rdx', 'rbx', 'rsp', 'rbp', 'rsi', 'rdi', *['r' + str(n) for n in range(8, 16)]]
    changes = {name: {'before': b, 'after': c} for name, b, c in zip(
        registers, previous_sample['registers'], current_sample['registers']) if b != c}
    prepared_receipt = next(path for path in (ROOT / 'Reports/local/jsnow-m6-20261105').glob('*/receipt.json')
                            if sha(path) == now['preparedVersionReceiptSHA256'])
    manifest_path = prepared_receipt.parent / 'prepared/manifest.json'
    if sha(manifest_path) != now['manifestSHA256']:
        raise ValueError('Prepared source manifest changed')
    manifest = json.loads(manifest_path.read_text())
    operation = manifest['operations'].get(str(int(after['resumeAddress'], 16) - 0x140000000), {})
    captured = after['finalCodeObservation']['imageProbes'][7]
    coverage = bool(operation.get('codeWindowRequired') and after['status'] in (9, 10))
    out = a.output.resolve()
    out.relative_to(ROOT / 'Reports/local')
    out.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).resolve()
    (out / source.name).write_bytes(source.read_bytes())
    proof = {
        'status': 'ACTUAL_ORIGINAL_GTA_PROCESS_HEAP_REQUEST_PASSES_NOT_GAMEPLAY',
        'assessmentSourceSHA256': sha(source),
        'inputReceiptsSHA256': {str(path.resolve()): sha(path) for path in
                               [a.prior, a.prior_assessment, a.current, a.heap_checks, prepared_receipt,
                                *([a.pointer_encoding_checks] if pointer else [])]},
        'priorFailedReceiptPreserved': True, 'gameSHA256': now['gameSHA256'],
        'before': {'nativeInstructions': before['nativeInstructions'], 'apiCalls': before['apiCalls'],
                   'handledAPIs': sum(c['handled'] for c in before['apiTrace']), 'pc': before['resumeAddress'], 'status': before['status']},
        'after': {'nativeInstructions': after['nativeInstructions'], 'apiCalls': after['apiCalls'],
                  'handledAPIs': sum(c['handled'] for c in after['apiTrace']), 'pc': after['resumeAddress'], 'status': after['status']},
        'processHeapCall': calls[0], 'originalPrefixUnchanged': True,
        'actualPointerHelperCalls': pointer_calls,
        'nextMissingFunction': after['missingFunction'], 'nextMissingLibrary': after['missingLibrary'],
        'originalRewriteEntryCounter': after['targetInstructions'],
        'postRewriteEntryInstructions': after['nativeInstructions'] - after['targetInstructions'],
        'additionalInstructionsBeyondOldBoundary': after['nativeInstructions'] - before['nativeInstructions'],
        'registerChangesAtDifferentBoundaries': changes,
        'finalFlags': {'before': previous_sample['flags'], 'after': current_sample['flags']},
        'stackSnapshots': {'before': previous_sample['stackMemory'], 'after': current_sample['stackMemory']},
        'finalCapturedCode': captured, 'preparedOperationAtStop': operation,
        'nextBoundaryNeedsBoundedCodeCoverage': coverage,
        'remainingStaticUnsupportedNodes': sum(o.get('control') == 'unsupported' for o in manifest['operations'].values()),
        'allStaticStopsWereExecuted': False, 'reentryElapsedSeconds': now['reentryElapsedSeconds'],
        'unchangedInstructionCeiling': after['instructionCeiling'], 'unchangedProcessDeadlineSeconds': now['profileDeadlineSeconds'],
        'independentWindowsLoaderOrAPIOracle': False, 'gameFilePatched': False,
        'startupComplete': False, 'gameInitialized': False, 'graphicsInitialized': False,
        'gameplayQualified': False, 'extendedGameplayQualified': False, 'phoneUsed': False,
        'fpsQualified': False, 'longSessionHeatQualified': False}
    (out / 'receipt.json').write_text(json.dumps(proof, indent=2) + '\n')
    print(json.dumps({k: proof[k] for k in ['status', 'after', 'nextBoundaryNeedsBoundedCodeCoverage']}))


if __name__ == '__main__':
    main()
