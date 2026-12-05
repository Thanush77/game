"""Exact source-specific RET transfer for the captured primary-image trampoline.

Offline compiler adapter only: no core edits, new global return tokens, native
loader, code execution or guest-memory patching. Existing RET/gate handling is
delegated to the unchanged core. Target permission/byte guards execute AFTER
the RET commits, at normal dispatch, just as for an ordinary admitted return.
"""
import copy
import hashlib
import json

BASE = 0x140000000
STUB, RET, TARGET = 0x140cf50bc, 0x140cf50c0, 0x1417f80e0
PRODUCER, JUMP = 0x143afa71c, 0x143afa723
INPUT_SHA = 'e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7'


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def _window(windows, address, code):
    expected = bytes.fromhex(code)
    matches = []
    for row in windows:
        rva = int(row['rva'], 0) if isinstance(row['rva'], str) else row['rva']
        raw = bytes.fromhex(row['hex']);offset = address - BASE - rva
        if 0 <= offset and offset + len(expected) <= len(raw):
            assert raw[offset:offset+len(expected)] == expected
            matches.append(dict(rva=rva, sha256=hashlib.sha256(raw).hexdigest(),
                                provenanceSHA256=row['provenanceSHA256']))
    assert len(matches) == 1
    return matches[0]


def bind_title(manifest, windows, raw):
    """Validate actual parent/capture operands; caller also binds file receipts.

    Returned canonical data is immutable build evidence, never a runtime target
    supplier. Installation rechecks its exact schema/sites and self digest.
    """
    before = copy.deepcopy((manifest, windows, raw))
    assert manifest['inputSHA256'] == INPUT_SHA
    assert raw['status'] == 10 and all(int(raw[key], 0) == STUB for key in
                                     ('stopAddress', 'stopTarget', 'resumeAddress'))
    sample = raw['sliceSamples'][-1]
    assert int(sample['ip'], 0) == STUB and int(sample['registers'][5], 0) == TARGET
    rsp = int(sample['registers'][4], 0)
    assert 0x70000000 <= rsp <= 0x70010000 - 8
    stack = sample['stackMemory'];offset = rsp - int(stack['address'], 0)
    stack_bytes = bytes.fromhex(stack['hex'])
    assert stack['readable'] and 0 <= offset <= len(stack_bytes)-8
    old_stack = int.from_bytes(stack_bytes[offset:offset+8], 'little')
    ops = manifest['operations']
    get = lambda address: ops[str(address-BASE)]
    placeholder = get(STUB)
    assert placeholder == dict(opcode=0, kind=0, length=1, bytes='6c',
                               control='unsupported', successors=[], codeWindowRequired=True)
    producer, jump, target = get(PRODUCER), get(JUMP), get(TARGET)
    assert producer['bytes'] == producer['guardExpectedBytes'] == '488d2dbdd9cffd'
    assert producer['opcode'] == 0x8d and producer['reg'] == 5 and producer['width'] == 8
    assert producer['ripRelative'] and producer['length'] == 7
    assert PRODUCER + producer['length'] + producer['displacement'] == TARGET
    assert producer['successors'] == [JUMP-BASE]
    assert jump['bytes'] == jump['guardExpectedBytes'] == 'e994a91ffd'
    assert jump['opcode'] == 0xe9 and jump['length'] == 5 and jump['successors'] == [STUB-BASE]
    assert JUMP + jump['length'] + jump['displacement'] == STUB
    assert target['bytes'] == target['guardExpectedBytes'] == '4883ec28'
    assert target.get('control') != 'unsupported' and target['length'] == 4
    assert TARGET not in manifest['returnSites']
    producer_window = _window(windows, PRODUCER, producer['bytes']+jump['bytes'])
    target_window = _window(windows, TARGET, target['bytes'])
    assert producer_window['sha256'] == producer['codeWindowSHA256'] == jump['codeWindowSHA256']
    assert target_window['sha256'] == target['codeWindowSHA256']
    assert raw['postStopCodeBandCPUResultAndSnapshotUnchanged'] is True
    band = raw['postStopCodeBand'];assert band['copies'] == 2
    pairs = []
    for row in band['pages']:
        first, second = row['first'], row['second']
        address = int(first['address'], 0)
        if address != (STUB & ~4095):continue
        data = bytes.fromhex(first['hex']);at = STUB-address
        assert row['requestAdmitted'] is True and first == second
        assert first['readable'] is True and first['bytes'] == 4096 and len(data) == 4096
        assert data[at:at+5].hex() == '48872c24c3'
        pairs.append(dict(address=address, bytes=len(data), sha256=hashlib.sha256(data).hexdigest()))
    assert len(pairs) == 1, 'The exact admitted paired current stub page is required'
    evidence = dict(schema='jsnow.exact-declared-ret-transfer-binding/1',
        inputSHA256=INPUT_SHA, parentManifestCanonicalSHA256=digest(manifest),
        captureCanonicalSHA256=digest(raw), source=RET, target=TARGET, stub=STUB,
        stubBytes='48872c24c3', producer=PRODUCER, producerBytes=producer['bytes'],
        jump=JUMP, jumpBytes=jump['bytes'], targetBytes=target['bytes'],
        producerWindow=producer_window, targetWindow=target_window, currentPairedStub=pairs,
        parentOperationSHA256={hex(address): digest(get(address)) for address in (STUB, PRODUCER, JUMP, TARGET)},
        globalReturnSitesSHA256=digest(manifest['returnSites']), observedRSP=rsp,
        observedRBP=TARGET, observedStackQword=old_stack,
        instructionEffectsProvenExecuted=False, targetGuardOrder='after-ret-commit-next-dispatch')
    assert (manifest, windows, raw) == before
    evidence['bindingSHA256'] = digest(evidence)
    return evidence


def return_lines(source, target):
    """Inline ONE guarded RET body; normal helper retained for every old case.

    Preliminary reads are limited to the fixed primary stack's internal arena,
    where read access has no backend callback or guest-state side effect. Every
    other RSP delegates immediately, preserving arbitrary ordinary helper paths.
    """
    return [
        '    /* Versioned declared RET edge; no global return-site additions. */',
        '    uint64_t declared_ret_rsp=cpu->reg[4];',
        f'    if(cpu->ip==UINT64_C({source}) && declared_ret_rsp>=UINT64_C(0x70000000) &&',
        '       declared_ret_rsp-UINT64_C(0x70000000)<=UINT64_C(0x10000)-8) {',
        '        const uint8_t *declared_ret_slot=jn_prepared_memory(cpu,declared_ret_rsp,8,0);',
        '        if(declared_ret_slot) {',
        '            uint64_t declared_ret_target;memcpy(&declared_ret_target,declared_ret_slot,8);',
        f'            if(declared_ret_target==UINT64_C({target})) {{',
        '                unsigned declared_ret_prepared=0;',
        '                for(size_t declared_ret_i=0;declared_ret_i<jn_prepared_code_target_count;declared_ret_i++)',
        '                    if(jn_prepared_code_targets[declared_ret_i]==declared_ret_target)declared_ret_prepared=1;',
        '                if(!declared_ret_prepared)return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,declared_ret_target);',
        '                /* Membership above prevents import/backend tail-call paths. */',
        '                if(!jn_prepared_indirect_jump(cpu,declared_ret_target))return 0;',
        '                cpu->reg[4]=declared_ret_rsp+8;',
        '                if(!jn_prepared_account(cpu,1))return 0;',
        '                goto prepared_dispatch;',
        '            }',
        '        }',
        '    }',
        '    if(!jn_prepared_stack_return(cpu) || !jn_prepared_account(cpu,1))return 0;',
    ]


def _install(prepare_module, source, target):
    previous = prepare_module.partition_dispatch
    def partition(body, operations, base, *args, **kwargs):
        op = operations.get(source-base)
        assert op and op['bytes'] == 'c3' and op['length'] == 1 and op['control'] == 'return'
        assert op['successors'] == [] and op.get('guardExpectedBytes') == 'c3'
        lines = list(body);label = f'prepared_{source-base:x}: {{'
        assert lines.count(label) == 1
        start = lines.index(label);end = start+1
        while end < len(lines) and lines[end] != '}':end += 1
        old = '    if(!jn_prepared_stack_return(cpu) || !jn_prepared_account(cpu,1))return 0;'
        positions = [n for n in range(start, end) if lines[n] == old]
        assert len(positions) == 1
        at = positions[0];lines[at:at+1] = return_lines(source, target)
        return previous(lines, operations, base, *args, **kwargs)
    prepare_module.partition_dispatch = partition
    return previous


def install(prepare_module, evidence):
    checked = dict(evidence);claimed = checked.pop('bindingSHA256')
    assert digest(checked) == claimed and checked['schema'] == 'jsnow.exact-declared-ret-transfer-binding/1'
    assert (checked['source'], checked['target'], checked['stub'], checked['inputSHA256']) == (RET, TARGET, STUB, INPUT_SHA)
    assert checked['stubBytes'] == '48872c24c3' and checked['producerBytes'] == '488d2dbdd9cffd'
    assert checked['jumpBytes'] == 'e994a91ffd' and checked['targetBytes'] == '4883ec28'
    assert checked['targetGuardOrder'] == 'after-ret-commit-next-dispatch'
    return _install(prepare_module, RET, TARGET)
