#!/usr/bin/env python3
"""Validate preserved native output after a post-run timestamp reporting error.

Never edit or relabel the original INCOMPLETE receipt. Its finally block saved
the completion timestamp which the historical comparator expected too early.
This independent validation uses that saved record, source and raw stdout.
"""
import argparse
import json
from pathlib import Path
import sys

from compare_jsnow_constructor_intake import ROOT, BASE, compare, load_inputs, read, sha
from jsnow_btr_provenance import verify


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    args.output.resolve().relative_to(ROOT / 'Reports/local')
    assert not args.output.exists()
    path = BASE / 'gta-constructor-intake-startup-v1/receipt.json'
    record = read(path)
    assert record['status'] == 'INCOMPLETE' and record['stage'] == 'reentry'
    assert record['failure'] == "KeyError: 'finishedUTC'"
    assert isinstance(record['finishedUTC'], str) and record['finishedUTC'] > record['startedUTC']
    assert 0 < record['reentryElapsedSeconds'] < record['processDeadlineSeconds']
    verify(path.parent, record)
    assert read(path.parent / 'reentry.stdout') == record['result']
    inputs = load_inputs()
    comparison = compare(inputs, record, (path.parent / 'OwnedStartupConsumer.c').read_text())
    assert comparison['nativeBudgetDelta'] == comparison['apiDispatchDelta'] == 0
    assert comparison['all283APIRecordsCompared']
    sources = dict(record['sourceSHA256'])
    sources['Scripts/resolve_jsnow_constructor_capture.py'] = sha(__file__)
    for module in tuple(sys.modules.values()):
        name = getattr(module, '__file__', None)
        if name and Path(name).resolve().parent == ROOT / 'Scripts':
            key = str(Path(name).resolve().relative_to(ROOT))
            assert key in sources and sha(ROOT / key) == sources[key], key
    result = dict(status='PRESERVED_CONSTRUCTOR_CAPTURE_VALIDATED_AFTER_TIMESTAMP_REPORTING_ERROR_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(path), rawNativeOutputSHA256=sha(path.parent / 'reentry.stdout'),
        originalStatusPreserved=record['status'], originalFailurePreserved=record['failure'],
        completionTimestampFromOriginalFinallyBlock=True,
        comparison=comparison, sourceSHA256=sources,
        nativeExecutionRepeated=False, rawReceiptOrSourceEdited=False,
        validationOnly=True, newExecutionProgress=False, startupComplete=False,
        graphicsInitialized=False, gameFrameProduced=False, gameplayQualified=False,
        phoneUsed=False, fps120Qualified=False, phone10PercentQualified=False, fiveHourHeatQualified=False)
    with args.output.open('x') as destination:
        destination.write(json.dumps(result, indent=2) + '\n')
    print(json.dumps(dict(status=result['status'], **comparison['constructorReads'])))


if __name__ == '__main__':
    main()
