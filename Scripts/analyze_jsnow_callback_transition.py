#!/usr/bin/env python3
"""Explain observed startup differences without discarding clock-derived state.

Read-only, trace-conditioned arithmetic. This is not an independent Windows
oracle, a replay, a clock measurement or a whole-program equivalence proof.
"""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def rol17(value):
    return ((value << 17) | (value >> 47)) & 0xffffffffffffffff


def inspect(record, operations):
    calls = record['result']['apiTrace']
    expected = {26: 'GetSystemTimeAsFileTime', 27: 'GetCurrentThreadId', 28: 'GetCurrentProcessId',
                29: 'QueryPerformanceCounter', 31: 'EncodePointer', 32: 'EncodePointer', 33: 'GetModuleHandleW'}
    for index, name in expected.items():
        assert calls[index - 1]['call'] == index and calls[index - 1]['function'] == name and calls[index - 1]['handled'] == 1
    filetime_call, tid, pid, counter_call = calls[25:29]
    assert filetime_call['outputAfter']['readable'] and filetime_call['outputAfter']['bytes'] == 8
    assert counter_call['outputAfter']['readable'] and counter_call['outputAfter']['bytes'] == 8
    filetime = int.from_bytes(bytes.fromhex(filetime_call['outputAfter']['hex']), 'little')
    counter = int.from_bytes(bytes.fromhex(counter_call['outputAfter']['hex']), 'little')
    wall = (filetime - 116444736000000000) / 10000000
    started = datetime.fromisoformat(record['startedUTC']).timestamp()
    finished = datetime.fromisoformat(record['finishedUTC']).timestamp()
    assert started <= wall <= finished and 0 < counter < 0x8000000000000000
    assert int(tid['raxBefore'], 16) == filetime
    # The guarded original instructions use RBP+18 for FILETIME, RBP+20 for
    # QPC, and RBP+10 for the local seed. Match exact admitted instruction bytes.
    anchors = {
        0x1809448: '488d4d18', 0x1809452: '488b4518', 0x1809456: '48894510',
        0x1809460: '8bc0', 0x1809462: '48314510', 0x180946c: '488d4d20',
        0x1809470: '8bc0', 0x1809472: '48314510', 0x180947c: '8b4520',
        0x180947f: '48c1e020', 0x1809483: '488d4d10', 0x1809487: '48334520',
        0x180948b: '48334510', 0x180948f: '4833c1', 0x1809492: '48b9ffffffffffff0000',
        0x180949c: '4823c1', 0x180949f: '48b933a2df2d992b0000', 0x18094a9: '483bc3',
        0x18094ac: '480f44c1',
    }
    for rva, data in anchors.items():
        op = operations[str(rva)]
        assert op['bytes'] == op['guardExpectedBytes'] == data
    seed_address = int(filetime_call['arguments'][0], 16) - 8
    assert int(counter_call['arguments'][0], 16) == seed_address + 16
    cookie = (((counter & 0xffffffff) << 32) ^ counter ^ filetime ^
              (int(tid['raxAfter'], 16) & 0xffffffff) ^ (int(pid['raxAfter'], 16) & 0xffffffff) ^ seed_address) & 0xffffffffffff
    if cookie == 0x2b992ddfa232:
        cookie += 1
    encode_zero, encode_function = calls[30:32]
    assert int(encode_zero['arguments'][0], 16) == 0
    assert int(encode_function['raxBefore'], 16) == int(encode_zero['raxAfter'], 16)
    assert int(encode_function['raxAfter'], 16) == (int(encode_zero['raxAfter'], 16) ^ rol17(int(encode_function['arguments'][0], 16)))
    assert calls[32]['raxBefore'] == encode_function['raxAfter']
    # A successful lookup is XOR-encoded with this cookie before the next call.
    # Verify the actual guarded XOR and the complete available lookup chain.
    lookups = 0
    for previous, current in zip(calls[33:], calls[34:]):
        assert previous['function'] == current['function'] == 'GetProcAddress'
        assert previous['handled'] == 1
        next_rva = int(previous['ip'], 16) - 0x140000000 + 6
        end_rva = int(current['ip'], 16) - 0x140000000
        xors = 0
        while next_rva < end_rva:
            op = operations[str(next_rva)]
            assert op['bytes'] == op['guardExpectedBytes'] and op['kind'] in (1, 3, 12)
            assert op['successors'] == [next_rva + op['length']]
            if op['bytes'].startswith('483305'):
                assert next_rva + op['length'] + op['displacement'] == 0x1e7d680
                xors += 1
            else:
                assert op['kind'] != 3
            next_rva += op['length']
        assert next_rva == end_rva and xors == 1
        assert int(current['raxBefore'], 16) == (int(previous['raxAfter'], 16) ^ cookie)
        lookups += 1
    return {'filetimeWithinRecordedRun': True, 'counterInputConditionedNotIndependentlyMeasured': True,
            'cookie': hex(cookie), 'cookieDerivedFromCapturedClockIdsAndStack': True,
            'twoPointerEncodingsConsistent': True, 'lookupEncodingTransitionsChecked': lookups}



def final_lookup_state(record, arithmetic):
    result = record['result']
    previous, last = result['apiTrace'][-2:]
    sample = result['sliceSamples'][-1]
    expected = int(previous['raxAfter'], 16) ^ int(arithmetic['cookie'], 16)
    assert sample['instructions'] == result['nativeInstructions']
    assert sample['apiCalls'] == result['apiCalls'] == last['call']
    assert sample['ip'] == result['resumeAddress'] == last['ip']
    assert int(sample['registers'][0], 16) == expected == int(last['raxBefore'], 16) == int(last['raxAfter'], 16)
    # x64 XOR clears CF/OF and sets SF/ZF/PF. AF is undefined and deliberately
    # excluded. Following LEA/MOV/CALL instructions preserve the defined bits.
    defined = (0x80 if expected >> 63 else 0) | (0x40 if not expected else 0)
    defined |= 4 if (expected & 255).bit_count() % 2 == 0 else 0
    assert sample['flags'] & 0x8c5 == defined
    assert sample['registers'][1:3] == last['arguments'][:2]
    assert sample['registers'][4] == last['stackPointer']
    stack = sample['stackMemory'];offset = int(last['stackPointer'], 16) - int(stack['address'], 16)
    assert stack['readable'] and offset >= 0 and offset + 8 <= stack['bytes']
    pushed = int.from_bytes(bytes.fromhex(stack['hex'])[offset:offset + 8], 'little')
    assert pushed == int(last['ip'], 16) + 6
    return {'encodedRAXFromCapturedCookieAndResolvedEntry': True,
            'definedXorFlagsMatchIndependentParitySignZeroCalculation': True,
            'undefinedAuxiliaryCarryNotAssumed': True,
            'moduleNameAndStackArgumentsMatchFinalRegisters': True,
            'realCallReturnAddressOnGuestStack': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--before', type=Path, required=True)
    parser.add_argument('--after', type=Path, required=True)
    parser.add_argument('--prepared', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--transition', choices=('callback', 'processor', 'topology', 'filesystem', 'dll-search', 'locale', 'comparison', 'date', 'locale-info', 'time', 'user-locale-name', 'valid-locale-name'), default='callback')
    args = parser.parse_args()
    old, new = read(args.before), read(args.after)
    assert not old.get('failure') and not new.get('failure')
    manifest = read(args.prepared / 'manifest.json')
    assert sha(args.prepared / 'manifest.json') == new['manifestSHA256']
    assert old['gameSHA256'] == new['gameSHA256'] == manifest['inputSHA256']
    a, b = old['result'], new['result']
    assert a['targetInstructions'] == b['targetInstructions'] == 14500559494
    assert a['sliceSamples'][:-1] == b['sliceSamples'][:-1]
    old_math, new_math = inspect(old, manifest['operations']), inspect(new, manifest['operations'])
    allowed = {26: {'outputAfter'}, 27: {'raxBefore'}, 29: {'outputAfter'},
               31: {'raxAfter'}, 32: {'raxBefore', 'raxAfter'}, 33: {'raxBefore'}}
    changed = []
    prefix_count = {'callback': 48, 'processor': 49, 'topology': 50, 'filesystem': 51, 'dll-search': 52, 'locale': 53, 'comparison': 54, 'date': 55, 'locale-info': 56, 'time': 57, 'user-locale-name': 58, 'valid-locale-name': 59}[args.transition]
    for before, after in zip(a['apiTrace'][:prefix_count], b['apiTrace'][:prefix_count]):
        index = before['call']
        assert index == after['call']
        fields = [k for k in before.keys() | after.keys() if before.get(k) != after.get(k)]
        permitted = allowed.get(index, {'raxBefore'} if 35 <= index <= prefix_count else set())
        assert set(fields) <= permitted
        for key in fields:
            if key == 'outputAfter':
                assert {k: v for k, v in before[key].items() if k != 'hex'} == {k: v for k, v in after[key].items() if k != 'hex'}
        if fields:
            changed.append({'call': index, 'fields': sorted(fields)})
    prior_stop, passed, next_stop = a['apiTrace'][-1], b['apiTrace'][-2], b['apiTrace'][-1]
    assert len(a['apiTrace']) == prefix_count + 1 and len(b['apiTrace']) == prefix_count + 2
    stop_ip, returned, name, next_ip, next_name = {
        'callback': ('0x141816c2a', '0x76001330', b'FreeLibraryWhenCallbackReturns\0', '0x141816c48', b'GetCurrentProcessorNumber\0'),
        'processor': ('0x141816c48', '0x76001340', b'GetCurrentProcessorNumber\0', '0x141816c66', b'GetLogicalProcessorInformation\0'),
        'topology': ('0x141816c66', '0x76001350', b'GetLogicalProcessorInformation\0', '0x141816c84', b'CreateSymbolicLinkW\0'),
        'filesystem': ('0x141816c84', '0x76001360', b'CreateSymbolicLinkW\0', '0x141816ca2', b'SetDefaultDllDirectories\0'),
        'dll-search': ('0x141816ca2', '0x76001370', b'SetDefaultDllDirectories\0', '0x141816cc0', b'EnumSystemLocalesEx\0'),
        'locale': ('0x141816cc0', '0x76001380', b'EnumSystemLocalesEx\0', '0x141816cde', b'CompareStringEx\0'),
        'comparison': ('0x141816cde', '0x76001390', b'CompareStringEx\0', '0x141816cfc', b'GetDateFormatEx\0'),
        'date': ('0x141816cfc', '0x760013a0', b'GetDateFormatEx\0', '0x141816d1a', b'GetLocaleInfoEx\0'),
        'locale-info': ('0x141816d1a', '0x760013b0', b'GetLocaleInfoEx\0', '0x141816d38', b'GetTimeFormatEx\0'),
        'time': ('0x141816d38', '0x760013c0', b'GetTimeFormatEx\0', '0x141816d56', b'GetUserDefaultLocaleName\0'),
        'user-locale-name': ('0x141816d56', '0x760013d0', b'GetUserDefaultLocaleName\0', '0x141816d74', b'IsValidLocaleName\0'),
        'valid-locale-name': ('0x141816d74', '0x760013e0', b'IsValidLocaleName\0', '0x141816d92', b'LCMapStringEx\0'),
    }[args.transition]
    assert prior_stop['ip'] == passed['ip'] == stop_ip and prior_stop['handled'] == 0 and passed['handled'] == 1
    assert passed['raxAfter'] == returned and passed['lastErrorBefore'] == passed['lastErrorAfter'] == 0
    assert bytes.fromhex(passed['inputString']['hex']) == name
    assert next_stop['ip'] == next_ip and not next_stop['handled']
    assert bytes.fromhex(next_stop['inputString']['hex']) == next_name
    status = ('ACTUAL_' + args.transition.upper() +
              '_LOOKUP_PASSED_AND_CLOCK_DERIVED_TRACE_DIFFERENCES_EXPLAINED_NOT_WINDOWS_OR_GAMEPLAY')
    proof = {'status': status, 'transition': args.transition,
             'sourceSHA256': sha(Path(__file__)), 'beforeReceiptSHA256': sha(args.before), 'afterReceiptSHA256': sha(args.after),
             'manifestSHA256': sha(args.prepared / 'manifest.json'), 'allPreFinalRecordedSnapshotsIdentical': True,
             'apiPrefixRecordsCompared': prefix_count,
             'rawAPIPrefixIdentical': a['apiTrace'][:prefix_count] == b['apiTrace'][:prefix_count],
             'beforeArithmetic': old_math, 'afterArithmetic': new_math,
             'beforeFinalState': final_lookup_state(old, old_math),
             'afterFinalState': final_lookup_state(new, new_math),
             'explainedRawAPIDifferences': changed, 'allOtherAPIPrefixFieldsIdentical': True,
             'newResolvedLookupIsGenuineStartupProgress': True, 'callbackBodyInvokedByGTA': False,
             'processorNumberBodyInvokedByGTA': False,
             'processorTopologyBodyInvokedByGTA': False,
             'symbolicLinkBodyInvokedByGTA': False,
             'dllSearchBodyInvokedByGTA': False,
             'localeEnumerationBodyInvokedByGTA': False,
             'comparisonBodyInvokedByGTA': False,
             'dateFormattingBodyInvokedByGTA': False,
             'localeInformationBodyInvokedByGTA': False,
             'timeFormattingBodyInvokedByGTA': False,
             'userLocaleNameBodyInvokedByGTA': False,
             'validLocaleNameBodyInvokedByGTA': False,
             'nativeInstructionDelta': b['nativeInstructions'] - a['nativeInstructions'],
             'phoneUsed': False, 'gameplayQualified': False, 'independentWindowsOracle': False}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x') as f:
        f.write(json.dumps(proof, indent=2) + '\n')
    print(json.dumps({'status': proof['status'], 'nativeInstructionDelta': proof['nativeInstructionDelta']}))


if __name__ == '__main__':
    main()
