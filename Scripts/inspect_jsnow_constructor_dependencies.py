#!/usr/bin/env python3
"""Inspect captured direct dependencies without inferring their execution."""
import argparse
import json
from pathlib import Path

from compare_jsnow_constructor_dependencies import ROOT, BASE, compare, load_dependencies, read, sha
from inspect_jsnow_constructor_intake import first_edges
from jsnow_btr_provenance import verify


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    args.output.resolve().relative_to(ROOT / 'Reports/local')
    assert not args.output.exists()
    path = BASE / 'gta-constructor-dependencies-startup-v1/receipt.json'
    record = read(path)
    verify(path.parent, record)
    assert record['status'] == 'ORIGINAL_GTA_CONSTRUCTOR_DEPENDENCIES_CAPTURED_SAME_EXECUTION_BOUNDARY_NOT_GAMEPLAY'
    assert not record.get('failure')
    assert record['result'] == read(path.parent / 'reentry.stdout')
    evidence = load_dependencies()
    comparison = compare(evidence, record, (path.parent / 'OwnedStartupConsumer.c').read_text())
    assert comparison == record['comparison']
    previous = read(BASE / 'constructor-bulk-intake-investigation-v1.json')
    assert previous['captureReceiptSHA256'] == evidence['beforeSHA256']
    verify(BASE, previous)
    windows = []
    for batch in record['result']['constructorDependencyIntakeAtStop']['batches']:
        windows.extend(batch['constructorIntakeAtStop']['windows'])
    readable = [w['window'] for w in windows if w['requestAdmitted'] and w['window']['readable']]
    denied = [w['window']['address'] for w in windows if not w['window']['readable']]
    edges = previous['prefixInvestigation']['rankedMissingDirectEdges']
    coverage = []
    for edge in edges:
        target = int(edge['target'], 16)
        captured = [w for w in readable if int(w['address'], 16) <= target < int(w['address'], 16) + w['bytes']]
        assert len(captured) <= 1
        available = 0 if not captured else int(captured[0]['address'], 16) + captured[0]['bytes'] - target
        coverage.append(dict(target=edge['target'], capturedEntryBytes=available,
            prefixExtentAvailableNotCompleteFunction=bool(captured), originalReferringTableIndices=edge['referringTableIndices']))
    full_pages = {int(w['address'], 16): bytes.fromhex(w['hex']) for w in readable if w['bytes'] == 4096}
    full_pages.update({int(w['window']['address'], 16): bytes.fromhex(w['window']['hex'])
        for w in record['result']['constructorIntakeAtStop']['windows'] if w['window']['readable']})
    decoder = ROOT / 'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    manifest = evidence['inputs']['evidence']['manifest']
    assert sha(decoder) == manifest['decoderSHA256']
    next_prefix = first_edges((0x1415fa074,), full_pages, manifest, decoder)[0]
    next_prefix.update(actualCallObserved=False, entryReachedAsRejectedCall=False,
        staticFirstCalleeOfActuallyReachedInitializer=True)
    section_tails = [dict(address=w['address'], bytes=w['bytes'],
                         prefix=bytes.fromhex(w['hex'])[:32].hex(), readable=True)
        for w in readable if w['address'] in ('0x1419ad000', '0x1419ae000', '0x1419af000')]
    result = dict(status='ORIGINAL_CONSTRUCTOR_DIRECT_DEPENDENCY_CAPTURE_INSPECTED_NOT_EXECUTED_OR_GAMEPLAY',
        captureReceiptSHA256=sha(path), planSHA256=evidence['planSHA256'],
        priorIntakeInspectionSHA256=sha(BASE / 'constructor-bulk-intake-investigation-v1.json'),
        readableRequests=len(readable), requestedRequests=191,
        capturedBytes=sum(w['bytes'] for w in readable), deniedAddresses=denied,
        missingDirectEdgeTargetsBefore=809,
        directEdgeTargetsWithCapturedEntryBytes=sum(bool(w['capturedEntryBytes']) for w in coverage),
        directEdgeCoverage=coverage, recoveredExactSectionTails=section_tails,
        nextInitializerFirstCalleePrefix=next_prefix,
        originalExecutionBoundary=record['result']['resumeAddress'],
        originalExecutionTarget=record['result']['stopTarget'],
        nativeBudgetDelta=0, apiDispatchDelta=0,
        fullFunctionExtentsOrTransitiveClosureEstablished=False,
        rawEvidenceModified=False, nativeExecutionPerformed=False, codeAdmitted=False,
        runtimeChanged=False, originalGamePatched=False, startupComplete=False,
        graphicsInitialized=False, gameFrameProduced=False, gameplayQualified=False,
        phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False,
        sourceSHA256={**record['sourceSHA256'],
            'Scripts/inspect_jsnow_constructor_dependencies.py': sha(__file__),
            'Scripts/inspect_jsnow_constructor_intake.py': sha(ROOT / 'Scripts/inspect_jsnow_constructor_intake.py')})
    with args.output.open('x') as dest:
        dest.write(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: result[k] for k in ('status', 'readableRequests', 'capturedBytes',
        'directEdgeTargetsWithCapturedEntryBytes', 'deniedAddresses', 'recoveredExactSectionTails',
        'nextInitializerFirstCalleePrefix')}))


if __name__ == '__main__':
    main()
