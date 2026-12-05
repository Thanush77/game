#!/usr/bin/env python3
"""Audit the actual593-call tail using an isolated qualified signature model."""
from collections import Counter
import copy
import json
import types

import check_jsnow_constructor_batch_model as core
import check_jsnow_virtual_range_api_tail as retained

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
CAPTURE = BASE/'gta-record-array-startup-v1'
FIRST, COUNT = 29963, 593
EXPECTED = dict(EnterCriticalSection=85, LeaveCriticalSection=85, EncodePointer=168, DecodePointer=168, HeapSize=84, InitializeCriticalSectionAndSpinCount=3)
# Private globals retain the exact existing validator code without changing
# any module used by the 29,907-record historical comparison.
environment = dict(retained.__dict__, FIRST=FIRST, COUNT=COUNT, EXPECTED=EXPECTED)
validate = types.FunctionType(retained.validate.__code__, environment)
environment['validate'] = validate
records = types.FunctionType(retained.records.__code__, environment)


def main():
    output = BASE/'record-array-api-tail-qualified-v1.json'
    assert not output.exists()
    receipt = read(CAPTURE/'receipt.json')
    core.verify_files(CAPTURE, receipt)
    assert receipt['comparison']['all29963PriorAPIRecordsCompared']
    raw = receipt['result']
    assert raw == read(CAPTURE/'reentry.stdout') and len(raw['apiTrace']) == FIRST+COUNT
    assert not raw['apiTraceTruncated']
    manifest = read(BASE/'gta-record-array-code-v1/prepared/manifest.json')
    assert sha(BASE/'gta-record-array-code-v1/prepared/manifest.json') == receipt['manifestSHA256']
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
    for field in ('spinCount','outputBytes'):
        broken=dict(raw,apiTrace=raw['apiTrace'][:FIRST]+copy.deepcopy(raw['apiTrace'][FIRST:]))
        call=next(item for item in broken['apiTrace'][FIRST:] if item['function']=='InitializeCriticalSectionAndSpinCount')
        if field=='spinCount':call['arguments'][1]='0x0'
        else:call['outputAfter']['hex']='00'*40
        try:records(raw,broken,manifest)
        except (AssertionError,KeyError,ValueError):changes.append(field)
        else:raise AssertionError('corrupt initialization accepted')
    result = dict(status='RECORD_ARRAY_NEXT_593_HANDLED_API_RECORDS_QUALIFIED_NOT_GAMEPLAY',
        sourceSHA256={name:sha(ROOT/name) for name in ('Scripts/check_jsnow_record_array_api_tail.py',
            'Scripts/check_jsnow_virtual_range_api_tail.py', 'Scripts/compare_jsnow_pointer_encoding.py')},
        captureReceiptSHA256=sha(CAPTURE/'receipt.json'), manifestSHA256=receipt['manifestSHA256'],
        proof=proof, corruptedRecordsRejected=changes, newClockRecords=0,
        globalHistoricalValidatorMutated=False, originalGameRerun=False, gameFrameProduced=False)
    output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(dict(status=result['status'], records=COUNT, rejected=len(changes))))


if __name__ == '__main__':
    main()
