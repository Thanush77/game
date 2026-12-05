#!/usr/bin/env python3
"""Bind the reached original conditional critical-section wrapper to the actual stopped session.

This admits evidence, not execution. It does not identify the particular guest
write that produced the current code, or replace the live instruction guard.
"""
import json
from pathlib import Path
import struct
import sys

import check_jsnow_constructor_batch_model as core
import jsnow_post_stop_requests as reader
from compare_jsnow_stable_indexed_progress import sections

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
START, LENGTH = 0x12e5608, 21


def main():
    folder = BASE/'gta-empty-format-startup-v1'
    prepared = BASE/'gta-empty-format-code-v1'
    output = BASE/'conditional-lock-investigation-v1.json'
    assert not output.exists()
    receipt = read(folder/'receipt.json')
    core.verify_files(folder, receipt)
    assert receipt['stage'] == 'complete'
    assert receipt['comparison']['all31684PriorAPIRecordsCompared']
    recipe = read(prepared/'receipt.json')
    core.verify_files(prepared, recipe)
    manifest = read(prepared/'prepared/manifest.json')
    assert sha(prepared/'prepared/manifest.json') == receipt['manifestSHA256'] == recipe['manifestSHA256']
    result = receipt['result']
    assert result == read(folder/'reentry.stdout')
    absolute = 0x140000000+START
    assert result['status'] == 10
    assert result['resumeAddress'] == result['stopTarget'] == hex(absolute)
    assert not result['interpreterInstructions'] and not result['apiTraceTruncated']
    original = Path(receipt['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original) == manifest['inputSHA256'] == receipt['gameSHA256']
    for name, digest in manifest['binaryAssets'].items():
        assert sha(prepared/'prepared'/name) == digest
    for name, digest in receipt['compiledRuntimeSourceSHA256'].items():
        assert sha(BASE/'gta-object-reset-startup-v1/sources'/name) == digest

    spans = reader._paired_spans(result)
    for line in (folder/'post-stop-responses.jsonl').read_text().splitlines():
        response = json.loads(line)
        if response.get('accepted'):
            assert response['matchedReadableCopies'] and response['first'] == response['second']
            view = response['first']
            assert view['readable']
            spans.append((int(view['address'], 16), bytes.fromhex(view['hex']), 'post-stop/'+str(response['sequence'])))
    code = reader._captured(spans, absolute, LENGTH)
    assert code.hex() == '4883ec28488339007406ff1594ed5e004883c428c3'
    assert len(code) == LENGTH
    decoder = reader._StreamDecoder()
    at, instructions = 0, []
    try:
        while at < LENGTH:
            op = decoder.one(code[at:at+15])
            n = op['length']
            assert 0 < n <= LENGTH-at
            instructions.append(dict(rva=START+at, hex=code[at:at+n].hex(), decode=op))
            at += n
    finally:
        decoder.close()
    assert [i['hex'] for i in instructions] == ['4883ec28','48833900','7406','ff1594ed5e00','4883c428','c3']
    assert sum(i['decode']['ripRelative'] for i in instructions) == 1
    slot_rva=0x18d43ac
    imported=manifest['imports'][str(slot_rva)]
    assert imported == dict(name='EnterCriticalSection',library='kernel32.dll',function=4199)
    actual_import=reader._captured(spans,0x140000000+slot_rva,8)
    assert len(actual_import)==8 and int.from_bytes(actual_import,'little')==0x7fff00000000+4199

    snapshot = result['sliceSamples'][-1]
    assert snapshot['ip'] == hex(absolute)
    object_address = int(snapshot['registers'][1], 16)
    object_bytes = reader._captured(spans, object_address, 40)
    assert len(object_bytes) == 40
    stack = snapshot['stackMemory']
    rsp = int(snapshot['registers'][4], 16)
    offset = rsp-int(stack['address'], 16)
    assert stack['readable'] and 0 <= offset <= stack['bytes']-8
    returned = struct.unpack_from('<Q', bytes.fromhex(stack['hex']), offset)[0]
    callers = [(int(address), op) for address, op in manifest['operations'].items()
               if 0x140000000+int(address)+op['length'] == returned]
    assert len(callers) == 1
    caller_address, caller = callers[0]
    assert caller['control'] == 'call' and caller['callTarget'] == START
    assert caller['guardExpectedBytes'] == caller['bytes']
    assert returned == 0x141303ae7 and caller_address == 0x1303ae2

    initialized=None;depth=0
    for event in result['apiTrace']:
        if int(event['arguments'][0],16)!=object_address:continue
        name=event['function']
        if name in ('InitializeCriticalSection','InitializeCriticalSectionEx','InitializeCriticalSectionAndSpinCount'):
            assert initialized is None;initialized=event;depth=0
        elif name=='EnterCriticalSection':assert initialized is not None;depth+=1
        elif name=='LeaveCriticalSection':assert depth>0;depth-=1
        elif name=='DeleteCriticalSection':initialized=None
    assert initialized and initialized['function']=='InitializeCriticalSectionAndSpinCount'
    assert initialized['call']==921 and depth==0
    assert initialized['outputAfter']==dict(address=hex(object_address),bytes=40,readable=True,hex='ff'*12+'00'*28)
    assert object_bytes==bytes.fromhex('ff'*12+'00'*28)
    old = manifest['operations'][str(START)]
    assert old['control'] == 'unsupported' and old['codeWindowRequired']
    image = (prepared/'prepared/PreparedImage.bin').read_bytes()
    original_bytes = image[START:START+LENGTH]
    assert original_bytes[:1].hex() == old['bytes'] == 'df'
    compiler = BASE/'constructor-complete-profile-design-v1/compiler-tree/jsnow/Compiler'
    sys.path.insert(0, str(compiler))
    import PreparePE
    pe = PreparePE.PE(original.read_bytes(), backend_imports=True, large_image=True)
    assert bytes(pe.image) == image
    loader_ranges = [(int(slot), 8, 'import') for slot in manifest['imports']]
    if manifest['tls']['indexRVA']:
        loader_ranges.append((manifest['tls']['indexRVA'], 4, 'tls-index'))
    assert not any(lo < START+LENGTH and START < lo+n for lo,n,_ in loader_ranges)
    assert any(s['rva'] <= START and START+LENGTH <= s['rva']+s['size'] and s['permissions']&4
               for s in pe.sections)
    groups = read(prepared/'layout.json')['groups']
    group = next(i for i, values in enumerate(groups) if START in values)
    body = sections((prepared/'prepared'/f'PreparedGroup-{group}.c').read_text())[START]
    assert 'jn_prepared_instruction_guard(cpu,' in body
    assert body.index('jn_prepared_instruction_guard') < body.index('JN_PREPARED_UNSUPPORTED')
    selected = {i['rva'] for i in instructions}
    assert selected & set(map(int, manifest['operations'])) == {START}
    assert not any(w['rva'] < START+LENGTH and START < w['rva']+w['bytes']
                   for w in manifest['executionCodeWindows'])
    report = dict(status='REACHED_CURRENT_CONDITIONAL_LOCK_CODE_VERSION_AND_CALLER_BOUND_NOT_EXECUTED',
        sourceSHA256={name:sha(ROOT/name) for name in (
            'Scripts/investigate_jsnow_conditional_lock.py', 'Scripts/jsnow_post_stop_requests.py',
            'Scripts/check_jsnow_constructor_batch_model.py', 'Scripts/compare_jsnow_stable_indexed_progress.py')},
        captureReceiptSHA256=sha(folder/'receipt.json'), captureStdoutSHA256=sha(folder/'reentry.stdout'),
        preparationReceiptSHA256=sha(prepared/'receipt.json'), manifestSHA256=sha(prepared/'prepared/manifest.json'),
        originalSHA256=sha(original), decoderSHA256=reader.DECODER_SHA256,
        mappedOriginalImageSHA256=sha(prepared/'prepared/PreparedImage.bin'),
        startAddress=hex(absolute), bytes=LENGTH, hex=code.hex(), instructions=instructions,
        originalMappedBytes=original_bytes.hex(), currentBytesDifferFromOriginal=True,
        finalCPUSnapshot=snapshot, actualObjectAddress=hex(object_address), actualObjectBytes=object_bytes.hex(),
        objectExtentFromInitializedCriticalSection=True, callerRVA=caller_address,
        caller=caller, actualReturnAddress=hex(returned), callerDerivedFromActualRSP=True,
        loaderWriteRangesExamined=len(loader_ranges), importAndTLSLoaderWritesExcludedAtRoutine=True,
        originalMappedImageReconstructedByteIdentical=True, changedCodeGuardPrecedesUnsupportedStop=True,
        currentCodeBoundToTrustedStoppedSession=True, exactMutationWriterIdentified=False,
        mutationTimingNotEstablished=True, unexpectedWholeProgramBehaviorExcluded=False,
        boundedOfflinePreparationPermittedOnlyWithConstantExpectedBytes=True,
        runtimeGuardsMustRemain=True, runtimeChanged=False, originalGamePatched=False,
        directCalls=False, branches=True, actualImportSlot=hex(0x140000000+slot_rva),
        actualImportCell=actual_import.hex(), importedFunction=imported,
        actualCriticalSectionInitializationCall=initialized['call'], actualCriticalSectionLockDepth=depth, actualMXCSRNotCaptured=True,
        inferredSemanticNamesNotProven=True, newWindowsServiceRequiredByRoutine=False, realExistingCriticalSectionBackendMustRemain=True,
        fixtureContractModelMustNotBeLinkedIntoGame=True,
        nextRequirement='Prepare only this matched current code version, qualify complete semantics and rejects against Intel, then re-run original entry with constant live-byte guards.',
        gameFrameProduced=False, phoneUsed=False, startupComplete=False)
    output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ('status','bytes','actualReturnAddress','actualObjectBytes','exactMutationWriterIdentified')}))


if __name__ == '__main__':
    main()
