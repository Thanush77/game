#!/usr/bin/env python3
"""Audit the actual 56-call tail using an isolated qualified signature model."""
from collections import Counter
import copy
import json
import types

import check_jsnow_constructor_batch_model as core
import check_jsnow_virtual_range_api_tail as retained

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
CAPTURE = BASE/'gta-field-reset-startup-v1'
FIRST, COUNT = 29907, 56
EXPECTED = dict(EnterCriticalSection=8, LeaveCriticalSection=8, EncodePointer=16, DecodePointer=16, HeapSize=8)
# Private globals retain the exact existing validator code without changing
# any module used by the 29,907-record historical comparison.
environment = dict(retained.__dict__, FIRST=FIRST, COUNT=COUNT, EXPECTED=EXPECTED)
validate = types.FunctionType(retained.validate.__code__, environment)
environment['validate'] = validate
records = types.FunctionType(retained.records.__code__, environment)


def main():
    output = BASE/'field-reset-api-tail-qualified-v1.json'
    assert not output.exists()
    receipt = read(CAPTURE/'receipt.json')
    core.verify_files(CAPTURE, receipt)
    assert receipt['comparison']['all29907PriorAPIRecordsCompared']
    raw = receipt['result']
    assert raw == read(CAPTURE/'reentry.stdout') and len(raw['apiTrace']) == FIRST+COUNT
    assert not raw['apiTraceTruncated']
    manifest = read(BASE/'gta-field-reset-code-v1/prepared/manifest.json')
    assert sha(BASE/'gta-field-reset-code-v1/prepared/manifest.json') == receipt['manifestSHA256']
    proof = records(raw, raw, manifest)
    for call in raw['apiTrace'][FIRST:]:
        operation = manifest['operations'][str(int(call['ip'], 16)-0x140000000)]
        entry = manifest['imports'][str(operation['importSlot'])]
        assert int(call['target'], 16) == 0x7fff00000000+entry['function']
        assert call['library'] == entry['library'] and call['nativeLookupCall'] == 0 and call['nativeModule'] == '0x0'
    changes = []
    for field in ('raxAfter', 'arguments', 'lastErrorAfter', 'handled'):
        broken = dict(raw, apiTrace=raw['apiTrace'][:FIRST]+copy.deepcopy(raw['apiTrace'][FIRST:]))
        call = next(item for item in broken['apiTrace'][FIRST:] if item['function'] == 'HeapSize')
        if field == 'arguments':
            call[field][2] = '0x0'
        else:
            call[field] = dict(raxAfter='0x0', lastErrorAfter=1, handled=0)[field]
        try:
            records(raw, broken, manifest)
        except (AssertionError, KeyError, ValueError):
            changes.append(field)
        else:
            raise AssertionError('corrupt API tail accepted')
    result = dict(status='FIELD_RESET_NEXT_56_HANDLED_API_RECORDS_QUALIFIED_NOT_GAMEPLAY',
        sourceSHA256={name:sha(ROOT/name) for name in ('Scripts/check_jsnow_field_reset_api_tail.py',
            'Scripts/check_jsnow_virtual_range_api_tail.py', 'Scripts/compare_jsnow_pointer_encoding.py')},
        captureReceiptSHA256=sha(CAPTURE/'receipt.json'), manifestSHA256=receipt['manifestSHA256'],
        proof=proof, corruptedRecordsRejected=changes, newClockRecords=0,
        globalHistoricalValidatorMutated=False, originalGameRerun=False, gameFrameProduced=False)
    output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(dict(status=result['status'], records=COUNT, rejected=len(changes))))


if __name__ == '__main__':
    main()
