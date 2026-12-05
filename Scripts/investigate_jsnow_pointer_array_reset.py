#!/usr/bin/env python3
"""Scoped forensics of saved 746c34 bytes in an INCOMPLETE/truncated run.

Decode saved bytes only. Never execute guest code, prepare/build a program,
repair a trace, or infer a game subsystem from the local reset operation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
import check_jsnow_constructor_batch_model as core
from jsnow_post_stop_requests import DECODER, _paired_spans, _captured, _StreamDecoder

ROOT, BASE = core.ROOT, core.BASE
CAPTURE = BASE/'gta-object16-startup-v1'
PARENT = BASE/'gta-object16-code-v1'
FROZEN = BASE/'constructor-complete-profile-design-v1/compiler-tree'
START, END, IMAGE = 0x140746c34, 0x140746ca0, 0x140000000
EXPECTED = ('48895c2408574883ec200fb7154b78730233ff8bdf663bfa7327'
            '488b05337873028bcb488b0cc84885c9740ce8aba38bff0fb71524787302'
            'ffc30fb7c23bd87cd9488b0d0c787302e89ba38bff488b5c2430'
            '48893dfb777302893dfd77730240883d031573024883c4205fc3')


def require(value, reason):
    if not value:
        raise ValueError(reason)


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def check_body(code):
    require(type(code) is bytes and len(code) == END-START == 108, 'complete-bounded-body')
    require(code.hex() == EXPECTED, 'exact-original-body')


def complete(spans, address, size):
    data = _captured(spans, address, size)
    require(len(data) == size, 'paired-range-missing:'+hex(address))
    return data


def controls():
    """Owned data only; do not copy or alter the historical 32K-record trace."""
    rejected = []
    def reject(name, action):
        try:
            action()
        except (ValueError, AssertionError):
            rejected.append(name)
        else:
            raise AssertionError('corrupt evidence accepted:'+name)
    def pair(first, second=None, admitted=True):
        def window(data):
            return dict(address=hex(START), bytes=len(data), readable=True, hex=data.hex())
        return dict(code=dict(requestAdmitted=admitted, first=window(first),
                              second=window(first if second is None else second)))
    code = bytes.fromhex(EXPECTED)
    check_body(code)
    require(complete(_paired_spans(pair(code)), START, 108) == code, 'owned-pair-positive')
    reject('short-body', lambda:check_body(code[:-1]))
    reject('changed-body', lambda:check_body(b'\x90'+code[1:]))
    reject('missing-return', lambda:check_body(code[:-1]+b'\x90'))
    reject('mismatched-copies', lambda:_paired_spans(pair(code, b'\x90'+code[1:])))
    reject('unadmitted-readable-pair', lambda:_paired_spans(pair(code, admitted=False)))
    reject('absent-data', lambda:complete(_paired_spans(pair(code)), START+0x1000, 8))
    reject('short-data', lambda:complete(_paired_spans(pair(code)), END-4, 8))
    return dict(ownedPairedBodyAccepted=True, rejectedControls=rejected, gameExecuted=False)


def runtime_functions(original, addresses):
    """Read original x64 .pdata metadata without building a mapped executable."""
    with original.open('rb') as stream:
        stream.seek(0x3c);pe = struct.unpack('<I', stream.read(4))[0]
        stream.seek(pe+4);coff = stream.read(20)
        count, optional_size = struct.unpack_from('<H',coff,2)[0], struct.unpack_from('<H',coff,16)[0]
        require(0 < count <= 96 and 144 <= optional_size <= 4096, 'pe-header-bounds')
        optional = stream.read(optional_size)
        require(struct.unpack_from('<H',optional)[0] == 0x20b, 'pe64-required')
        rva, size = struct.unpack_from('<II',optional,112+3*8)
        require(0 < size <= 8*1024*1024 and size%12 == 0, 'exception-table-bound')
        sections = []
        for _ in range(count):
            row = stream.read(40)
            virtual_size, start, raw_size, raw = struct.unpack_from('<IIII',row,8)
            sections.append((start, max(virtual_size,raw_size), raw))
        matches = [(raw+rva-start, extent-(rva-start)) for start,extent,raw in sections if start<=rva<start+extent]
        require(len(matches) == 1 and size <= matches[0][1], 'exception-table-section')
        stream.seek(matches[0][0]);data = stream.read(size)
        require(len(data) == size, 'exception-table-truncated')
    answer = {}
    for address in addresses:
        rows = [struct.unpack_from('<III',data,at) for at in range(0,size,12)
                if struct.unpack_from('<I',data,at)[0] <= address-IMAGE < struct.unpack_from('<I',data,at+4)[0]]
        require(len(rows) == 1, 'unique-original-runtime-function:'+hex(address))
        lo, hi, unwind = rows[0]
        answer[hex(address)] = dict(beginRVA=lo, endRVA=hi, unwindRVA=unwind,
                                    metadataOnlyNotExecutionCoverage=True)
    return answer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=BASE/'pointer-array-reset-investigation-v1.json')
    output = parser.parse_args().output.resolve();output.relative_to(BASE)
    require(not output.exists(), 'fresh-investigation-required')
    report = dict(status='INCOMPLETE', forensicSourceOnly=True, fullAPITraceQualified=False,
                  newAPITailQualified=False, sourceRunRemainsIncomplete=True,
                  originalGamePatched=False, runtimeChanged=False, newBodyExecuted=False,
                  gameFrameProduced=False, gameplayQualified=False, phoneUsed=False,
                  exactSubsystemIdentified=False, allPathsQualified=False)
    evidence = {}
    def load(path, expected=None):
        data = path.read_bytes();digest = hashlib.sha256(data).hexdigest()
        require(expected is None or digest == expected, 'input-digest:'+str(path))
        evidence[str(path.relative_to(ROOT))] = digest
        return json.loads(data)
    try:
        receipt = load(CAPTURE/'receipt.json')
        recipe = load(PARENT/'receipt.json', receipt['preparedReceiptSHA256'])
        require(receipt['status'] == 'INCOMPLETE' and receipt['failure'] == 'AssertionError: ' and
                receipt['stage'] == 'guest-stopped-post-stop-diagnostics', 'actual-incomplete-source-required')
        raw = load(CAPTURE/'reentry.stdout', receipt['artifactSHA256']['reentry.stdout'])
        require(raw == receipt.pop('result'), 'exact-saved-main-result')
        require(raw['status'] == 10 and raw['resumeAddress'] == hex(START) and
                raw['apiTraceTruncated'] is True and len(raw['apiTrace']) == 32768 and
                raw['nativeInstructions'] == 14504281463 and raw['apiCalls'] == 32922 and
                not raw['interpreterInstructions'] and not raw['observationWallLimitReached'],
                'actual-truncated-boundary')
        prefix = load(BASE/'object16-prefix-reconciliation-v1.json')
        require(prefix['status'] == 'PRIOR_PREFIX_ONLY_COMPARED_FULL_TRACE_INCOMPLETE_NOT_GAMEPLAY' and
                prefix['rawTraceTruncated'] is True and prefix['comparedRecords'] == 32506 and
                prefix['evidenceSHA256'][str((CAPTURE/'receipt.json').relative_to(ROOT))] == evidence[str((CAPTURE/'receipt.json').relative_to(ROOT))],
                'prefix-only-source-scope')
        require(recipe['status'] == 'MATCHED_CURRENT_OBJECT16_WITH_EXISTING_EMITTERS_PREPARED_NOT_EXECUTED' and
                recipe['manifestSHA256'] == receipt['manifestSHA256'], 'preparation-identity')
        manifest = load(PARENT/'prepared/manifest.json', receipt['manifestSHA256'])
        original = Path(receipt['localInputBinding']['files'][0]['localPreparationFile'])
        require(sha(original) == manifest['inputSHA256'] == receipt['gameSHA256'], 'original-input-identity')
        evidence[str(original.relative_to(ROOT))] = manifest['inputSHA256']
        require(sha(DECODER) == manifest['decoderSHA256'], 'retained-decoder-identity')
        responses = (CAPTURE/'post-stop-responses.jsonl').read_bytes()
        require(hashlib.sha256(responses).hexdigest() == receipt['artifactSHA256']['post-stop-responses.jsonl'], 'response-file-binding')
        evidence[str((CAPTURE/'post-stop-responses.jsonl').relative_to(ROOT))] = hashlib.sha256(responses).hexdigest()
        observed = {k:v for k,v in raw.items() if k not in ('sliceSamples','apiTrace')}
        observed['responses'] = [json.loads(line) for line in responses.splitlines()]
        spans = _paired_spans(observed)
        code = complete(spans,START,END-START);check_body(code)
        page = raw['postStopCodeBand']['pages'][8]
        require(page['requestAdmitted'] and page['first'] == page['second'] and page['first']['readable'] and
                page['first']['address'] == '0x140746000', 'body-paired-page-provenance')
        instructions = [];decoder = _StreamDecoder();at = START
        try:
            while at < END:
                op = decoder.one(complete(spans,at,min(15,END-at)))
                length = op['length'];op['bytes'] = complete(spans,at,length).hex()
                instructions.append(dict(address=hex(at),rva=at-IMAGE,hex=op['bytes'],decoded=op));at += length
        finally:
            decoder.close()
        require(at == END and len(instructions) == 28 and instructions[-1]['hex'] == 'c3', 'exact-decoded-function')
        sys.path.insert(0,str(FROZEN/'jsnow/Compiler'))
        import PrepareInstructions as emitter
        require(Path(emitter.__file__).resolve() == FROZEN/'jsnow/Compiler/PrepareInstructions.py', 'frozen-emitter-module')
        compiler_sources = {}
        for module in list(sys.modules.values()):
            filename = getattr(module,'__file__',None)
            if filename:
                path = Path(filename).resolve()
                if path.is_relative_to(FROZEN) and path.suffix == '.py':
                    logical = str(path.relative_to(FROZEN));digest = sha(path)
                    require(digest == manifest['sourceSHA256'][logical], 'frozen-emitter-source:'+logical)
                    compiler_sources[str(path.relative_to(ROOT))] = digest
        unknown = []
        for item in instructions:
            special = emitter.special_instruction(item['decoded'],int(item['address'],16))
            if special is not None:item['existingFrozenSpecialEmitter'] = special
            elif not item['decoded']['allowed']:unknown.append(item['rva'])
        word_cmp = next(item for item in instructions if item['address'] == '0x140746c49')
        require(word_cmp['existingFrozenSpecialEmitter'] == ['    (void)prepared_alu(cpu,7,(uint16_t)cpu->reg[7],(uint16_t)cpu->reg[2],2);'], 'expected-existing-word-compare-emitter')
        require(not unknown, 'new-instruction-semantics-required')
        globals_ = [dict(address=hex(a),bytes=n,hex=complete(spans,a,n).hex())
                    for a,n in [(0x142e7e488,8),(0x142e7e490,4),(0x142e7819d,1)]]
        require(all(int.from_bytes(bytes.fromhex(item['hex']),'little') == 0 for item in globals_), 'captured-current-zero-globals')
        snapshot = raw['sliceSamples'][-1];registers = [int(value,16) for value in snapshot['registers']]
        require(snapshot['ip'] == hex(START) and registers[4] == 0x7000ff08, 'current-cpu-boundary')
        stack = snapshot['stackMemory'];stack_data = bytes.fromhex(stack['hex']);offset = registers[4]-int(stack['address'],16)
        require(stack['readable'] and 0 <= offset <= len(stack_data)-152, 'captured-stack-extent')
        qword = lambda displacement:struct.unpack_from('<Q',stack_data,offset+displacement)[0]
        require(qword(0) == 0x14073b24a and qword(48) == 0x1419627f4 and
                qword(96) == 0x141804ff4 and qword(144) == 0x1417f7e79, 'caller-stack-return-chain')
        ops = manifest['operations']
        caller = ops[str(0x73b245)]
        require(caller['control'] == 'call' and caller['callTarget'] == START-IMAGE and
                caller['bytes'] == caller['guardExpectedBytes'] == 'e8eab90000' and
                qword(0) in manifest['returnSites'], 'retained-guarded-caller')
        require(registers[3] == 0x142597690 and registers[7] == 0x300002f490 and
                registers[5] == 0xffffffff and registers[6] == registers[7]+0xc0+640*0x190,
                'actual-success-loop-state')
        ancestry_ranges = [(0x73b178,0x73b272),(0x19627e4,0x1962804),
                           (0x1804fea,0x1804ffd),(0x17f7e72,0x17f7e84)]
        ancestry = {hex(lo):[{**ops[str(a)],'rva':a} for a in sorted(int(k) for k in ops if lo<=int(k)<hi)]
                    for lo,hi in ancestry_ranges}
        require(ops[str(0x19627ef)]['callTarget'] == 0x73b178 and
                ops[str(0x17f7e74)]['callTarget'] == 0x1804f84 and
                ops[str(0x1804ff2)]['control'] == 'indirect-call', 'prepared-initializer-ancestry')
        obj = raw['terminalImageObservation']['windows'][3]['window']
        object_data = bytes.fromhex(obj['hex'])
        require(obj['readable'] and int(obj['address'],16) == registers[3] and len(object_data) == 256 and
                struct.unpack_from('<Q',object_data)[0] == 0x141a45808 and
                struct.unpack_from('<Q',object_data,0xb8)[0] == registers[7], 'single-copy-current-caller-object')
        helper = [];pending = [0x1010,0x101c];seen = set()
        while pending:
            a = pending.pop()
            if a in seen:continue
            require(len(seen)<64 and str(a) in ops, 'bounded-known-helper-closure')
            seen.add(a);op = ops[str(a)]
            require(op.get('control') != 'unsupported' and op['bytes'] == op['guardExpectedBytes'], 'helper-old-supported-guard')
            require(complete(spans,IMAGE+a,op['length']).hex() == op['bytes'], 'helper-paired-current-bytes')
            helper.append(dict(rva=a,operation=op));pending.extend(op['successors'])
        require(len(helper) == 16 and {a for a in seen if ops[str(a)].get('control') == 'indirect-call'} == {0x1346}, 'helper-indirect-frontier')
        metadata = runtime_functions(original,[START,0x14073b245,0x1419627f4,0x141804ff4,0x1417f7e79])
        require(metadata[hex(START)]['beginRVA'] == START-IMAGE and metadata[hex(START)]['endRVA'] == END-IMAGE, 'original-function-boundary')
        sources = {str(Path(__file__).resolve().relative_to(ROOT)):sha(__file__),
                   'Scripts/jsnow_post_stop_requests.py':sha(ROOT/'Scripts/jsnow_post_stop_requests.py'),
                   **compiler_sources}
        require(all(sha(ROOT/name) == value for name,value in sources.items()), 'analysis-sources-stable')
        report.update(status='INCOMPLETE_SOURCE_SCOPED_ARRAY_RESET_FORENSICS_FULL_API_TRACE_UNQUALIFIED_NOT_GAMEPLAY',
            captureReceiptSHA256=evidence[str((CAPTURE/'receipt.json').relative_to(ROOT))],
            preparationReceiptSHA256=receipt['preparedReceiptSHA256'], manifestSHA256=receipt['manifestSHA256'],
            originalSHA256=manifest['inputSHA256'],decoderSHA256=manifest['decoderSHA256'],
            sourceCaptureStatus='INCOMPLETE',sourceCaptureFailure=receipt['failure'],sourceTraceTruncated=True,
            comparedPriorPrefixRecords=32506, newRetainedAndMissingAPITailAudited=False,
            address=hex(START),rva=START-IMAGE,endAddress=hex(END),bytes=108,hex=code.hex(),instructions=instructions,
            boundedOfflinePreparationPermittedOnlyWithConstantExpectedBytes=True,
            selectedOriginalCode=dict(evidencePointer='/result/postStopCodeBand/pages/8',
                pageAddress='0x140746000',pageBytes=4096,pageSHA256=hashlib.sha256(bytes.fromhex(page['first']['hex'])).hexdigest(),copies=2),
            originalRuntimeFunctionMetadata=metadata,finalCPUSnapshot=snapshot,
            currentPairedGlobals=globals_,currentObjectSingleCopyOnly=obj,actualReturnToken=hex(qword(0)),retainedCaller=caller,
            directCalls=[dict(address='0x140746c60',target='0x140001010',conditional=True),
                         dict(address='0x140746c7c',target='0x14000101c',conditional=False)],
            existingGuardedHelperClosure=helper,unknownInstructions=unknown,
            conditionalPathInference=dict(condition='Only if captured globals are unchanged at original loads',
                observedCount=0,observedTablePointer='0x0',loopSkipped=True,calledHelperRCX='0x0',
                helperNullBranchSkipsIndirectAt='0x140001346',expectedReturn='0x14073b24a',
                actualContinuationNotExecuted=True,nonzeroLoopAndIndirectCalleeBehaviorQualified=False),
            ancestryClassification=dict(conclusion='Local reset within original static-initialization constructor path',
                support='Retained caller writes a vtable, allocates0x3e800, completes640 construction loops, then calls this reset unconditionally',
                allocationFailureBranchMatchesActualState=False,wholeTitleTeardownOrErrorPathEstablished=False,
                exactSubsystemUnknown=True,activeInitializerTableSlotNotPairedAtCurrentStop=True,
                preparedAncestorOperations=ancestry),
            nativeFixtureCandidate=dict(bodyBytes=108,bodyInstructions=28,
                actualZeroInputClosure='Original body plus two existing entry thunks and original1318 helper; exercise null branch without replacing its return',
                originalHelperBodyBytes=54,originalHelperStaticInstructions=14,
                additionalSemanticsRequired=False,fullRoutineOracleAlreadyExists=False,
                allNonzeroPathsQualificationRequired=True,stackAndGuardFixtureScaffoldingIsNotRealCoreQualification=True),
            controls=controls(),sourceSHA256=sources,evidenceSHA256=evidence)
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error);raise
    finally:
        output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ('status','address','bytes','unknownInstructions')}))


if __name__ == '__main__':
    main()
