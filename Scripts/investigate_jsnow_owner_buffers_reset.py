#!/usr/bin/env python3
"""Decode the saved reached owner/buffer reset and two bounded helper candidates.

Data-only forensics. No preparation, native compilation, guest execution, image
mutation or original-file code substitution. The exact game subsystem is unknown.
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
from investigate_jsnow_pointer_array_reset import runtime_functions

ROOT, BASE = core.ROOT, core.BASE
CAPTURE = BASE/'gta-pointer-array-reset-startup-v1'
PREPARED = BASE/'gta-pointer-array-reset-code-v2'
PRIOR = BASE/'gta-object16-startup-v2'
FROZEN = BASE/'constructor-complete-profile-design-v1/compiler-tree'
IMAGE, START, END = 0x140000000, 0x140777bd4, 0x140777c84
OWNER, HEAP = 0x142597690, 0x300002f490
EXPECTED = ('48895c2408574883ec2033ff488bd933d248897930488979384889794048897948'
            '488979504889795848897960488979686689b984000000488d0d6da6e101'
            '41b8803e0000e8b2270801488d0d5ba6e101e85ee0e900893d88e4e101'
            '488b8bb8000000834b70ff33d241b800e8030089bb900000006689bb94000000'
            '89bbf40200004889bbb0000000e86e270801e8cdeffcff488d0d3285df01'
            'e89dfaffff488b5c2430893d02f2e2014883c4205fc3')
HELPERS = [
    (0x141615c88, 'f30f100540f5850083a16c3e000000c781603e00000000f041f30f1181643e0000c3', 5),
    (0x140777710, '4883c114b80800000033d2488951fc895104488951f08951ec488d492048ffc875e9f3c3', 11),
]


def require(value, reason):
    if not value:
        raise ValueError(reason)


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def complete(spans, address, size):
    result = _captured(spans, address, size)
    require(len(result) == size, 'paired-range-missing:'+hex(address))
    return result


def check_body(code):
    require(type(code) is bytes and len(code) == 176 and code.hex() == EXPECTED,
            'exact-complete-original-body')


def snapshot_check(snapshot):
    require(snapshot['ip'] == hex(START), 'actual-ip')
    regs = [int(x,16) for x in snapshot['registers']]
    require(len(regs) == 16 and regs[1] == regs[3] == OWNER and regs[4] == 0x7000ff08 and
            regs[2] == regs[8] == 0 and regs[7] == HEAP and snapshot['flags'] == 518,
            'actual-entry-registers')
    stack = snapshot['stackMemory'];data = bytes.fromhex(stack['hex'])
    require(stack['readable'] and len(data) == stack['bytes'], 'stack-readable-size')
    offset = regs[4]-int(stack['address'],16)
    require(0 <= offset <= len(data)-152, 'complete-current-stack-chain')
    values = [struct.unpack_from('<Q',data,offset+x)[0] for x in (0,48,96,144)]
    require(values == [0x14073b252,0x1419627f4,0x141804ff4,0x1417f7e79], 'actual-caller-chain')
    return regs, dict(zip(('current','parent','iterator','outer'),map(hex,values)))


def controls(snapshot):
    """Alter small owned inputs only; never rewrite a historical trace/capture."""
    rejected = []
    def reject(name, action):
        try:
            action()
        except (ValueError,AssertionError,KeyError,TypeError):
            rejected.append(name)
        else:
            raise AssertionError('corrupt evidence accepted:'+name)
    code = bytes.fromhex(EXPECTED);check_body(code)
    def pair(a, b=None, admitted=True):
        def window(data):
            return dict(address=hex(START),bytes=len(data),readable=True,hex=data.hex())
        return dict(testPair=dict(first=window(a),second=window(a if b is None else b),requestAdmitted=admitted))
    good = _paired_spans(pair(code))
    require(complete(good,START,176) == code, 'owned-paired-positive')
    reject('short-body',lambda:check_body(code[:-1]))
    reject('changed-first-byte',lambda:check_body(b'\x90'+code[1:]))
    reject('changed-final-return',lambda:check_body(code[:-1]+b'\x90'))
    reject('changed-direct-call-target',lambda:check_body(code[:70]+bytes([code[70]^1])+code[71:]))
    reject('mismatched-paired-copies',lambda:_paired_spans(pair(code,b'\x90'+code[1:])))
    reject('readable-but-denied-pair',lambda:_paired_spans(pair(code,admitted=False)))
    reject('missing-paired-range',lambda:complete(good,END,4))
    reject('short-paired-range',lambda:complete(good,END-2,4))
    changed = dict(snapshot,registers=list(snapshot['registers']));changed['registers'][1] = '0x1'
    reject('wrong-current-argument',lambda:snapshot_check(changed))
    changed = dict(snapshot,stackMemory=dict(snapshot['stackMemory']))
    data = bytearray.fromhex(changed['stackMemory']['hex'])
    at = int(snapshot['registers'][4],16)-int(changed['stackMemory']['address'],16)
    data[at] ^= 1;changed['stackMemory']['hex'] = data.hex()
    reject('wrong-current-return-token',lambda:snapshot_check(changed))
    return dict(ownedPositiveAccepted=True,rejectedControls=rejected,guestExecuted=False)


def decode(spans, start, expected, count, emitter, preparer):
    data = complete(spans,start,len(bytes.fromhex(expected)))
    require(data.hex() == expected, 'pinned-captured-body:'+hex(start))
    end = start+len(data);at = start;instructions = [];unknown = [];decoder = _StreamDecoder()
    try:
        while at < end:
            op = decoder.one(complete(spans,at,min(15,end-at)))
            size = op['length'];op['bytes'] = complete(spans,at,size).hex()
            item = dict(address=hex(at),rva=at-IMAGE,hex=op['bytes'],decoded=op,
                        guardExpectedBytes=op['bytes'])
            special = emitter.special_instruction(op,at)
            if special is not None:
                item['existingFrozenSpecialEmitter'] = special
            elif preparer.is_repeat_near_return(op):
                item['existingFrozenControl'] = 'return'
                item['exactRepeatNearReturnRecognized'] = True
            elif not op['allowed']:
                unknown.append(at-IMAGE)
            if op['opcode'] == 0xe8:
                item['control'] = 'call';item['target'] = hex(at+size+op['displacement'])
                item['successors'] = [at+size+op['displacement']-IMAGE,at+size-IMAGE]
            elif op['opcode'] == 0xc3:
                item['control'] = 'return';item['successors'] = []
            elif 0x70 <= op['opcode'] <= 0x7f:
                item['control'] = 'conditional-branch'
                item['successors'] = [at+size+op['displacement']-IMAGE,at+size-IMAGE]
            else:
                item['successors'] = [at+size-IMAGE]
            instructions.append(item);at += size
    finally:
        decoder.close()
    require(at == end and len(instructions) == count and instructions[-1]['control'] == 'return',
            'bounded-decoded-extent:'+hex(start))
    require(not unknown, 'existing-emitter-or-control-required:'+hex(start))
    return dict(address=hex(start),rva=start-IMAGE,endAddress=hex(end),bytes=len(data),hex=data.hex(),
                instructions=instructions,unknownInstructions=unknown)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=BASE/'owner-buffers-reset-investigation-v2.json')
    output = parser.parse_args().output.resolve()
    require(output == BASE/'owner-buffers-reset-investigation-v2.json' and not output.exists(), 'fresh-fixed-output')
    producer = str(Path(__file__).resolve().relative_to(ROOT))
    report = dict(status='INCOMPLETE',sourceSHA256={producer:sha(__file__)},forensicSourceOnly=True,
                  guestExecuted=False,newBodyExecuted=False,preparedCodeGenerated=False,nativeBuildInvoked=False,
                  runtimeChanged=False,originalGamePatched=False,exactSubsystemIdentified=False,
                  callerOrHelperNativeQualified=False,gameFrameProduced=False,gameplayQualified=False,phoneUsed=False)
    evidence = {}
    def load(path, expected=None):
        data = path.read_bytes();digest = hashlib.sha256(data).hexdigest()
        require(expected is None or digest == expected, 'input-sha256:'+str(path))
        evidence[str(path.relative_to(ROOT))] = digest
        return json.loads(data)
    try:
        failed = load(BASE/'owner-buffers-reset-investigation-v1.json')
        failed_source = BASE/'owner-buffers-reset-investigation-v1-source.py'
        require(failed['status'] == 'INCOMPLETE' and
                failed['failure'] == 'ValueError: current-known-body-guard:0x17fa4a0' and
                sha(failed_source) == failed['sourceSHA256'][producer], 'preserved-first-forensic-failure')
        evidence[str(failed_source.relative_to(ROOT))] = sha(failed_source)
        report['previousFailedInvestigation'] = dict(path=str((BASE/'owner-buffers-reset-investigation-v1.json').relative_to(ROOT)),
            reason='Overstrict predicate treated matching existing unsupported MOVNTI as a supported old instruction',
            retainedSource=str(failed_source.relative_to(ROOT)),failedReceiptModified=False)
        capture = load(CAPTURE/'receipt.json')
        require(capture['status'] == 'ORIGINAL_GTA_POINTER_ARRAY_RESET_CONTINUATION_OBSERVED_NOT_GAMEPLAY' and
                capture['stage'] == 'complete' and not capture.get('failure'), 'completed-current-capture')
        raw = load(CAPTURE/'reentry.stdout',capture['artifactSHA256']['reentry.stdout'])
        require(raw == capture.pop('result'), 'exact-main-json-capture')
        require(raw['status'] == 10 and raw['resumeAddress'] == hex(START) and
                raw['nativeInstructions'] == 14504281489 and raw['apiCalls'] == 32922 and
                raw['apiTraceTruncated'] is False and len(raw['apiTrace']) == 32919 and
                not raw['interpreterInstructions'] and not raw['observationWallLimitReached'], 'actual-boundary-counts')
        require(all(type(x.get('call')) is int and x['call'] == i+1 for i,x in enumerate(raw['apiTrace'])), 'contiguous-full-api-trace')
        require(capture['comparison']['allPriorAPIRecordsCompared'] and
                capture['comparison']['priorAPIRecordsCompared'] == 32919 and
                capture['nativeBudgetDelta'] == 26 and capture['apiDispatchDelta'] == 0 and
                capture['additionalBackendRecords'] == [], 'complete-prior-prefix-and-no-new-records')
        prior = load(PRIOR/'receipt.json',capture['previousStartupReceiptSHA256'])
        require(prior['status'] == 'ORIGINAL_GTA_OBJECT16_CONTINUATION_OBSERVED_NOT_GAMEPLAY' and
                raw['nativeInstructions']-prior['result']['nativeInstructions'] == 26 and
                raw['apiCalls'] == prior['result']['apiCalls'] and
                len(prior['result']['apiTrace']) == 32919 and not prior['result']['apiTraceTruncated'], 'independent-prior-deltas')
        del prior
        recipe = load(PREPARED/'receipt.json',capture['preparedReceiptSHA256'])
        require(recipe['status'] == 'MATCHED_CURRENT_POINTER_ARRAY_RESET_WITH_EXISTING_EMITTERS_PREPARED_NOT_EXECUTED' and
                recipe['manifestSHA256'] == capture['manifestSHA256'], 'current-preparation-identity')
        manifest = load(PREPARED/'prepared/manifest.json',capture['manifestSHA256'])
        original = Path(capture['localInputBinding']['files'][0]['localPreparationFile'])
        require(sha(original) == manifest['inputSHA256'] == capture['gameSHA256'], 'original-input-identity')
        evidence[str(original.relative_to(ROOT))] = manifest['inputSHA256']
        require(sha(DECODER) == manifest['decoderSHA256'], 'saved-byte-decoder-identity')
        responses_path = CAPTURE/'post-stop-responses.jsonl';response_bytes = responses_path.read_bytes()
        digest = hashlib.sha256(response_bytes).hexdigest()
        require(digest == capture['artifactSHA256']['post-stop-responses.jsonl'], 'paired-response-binding')
        evidence[str(responses_path.relative_to(ROOT))] = digest
        responses = [json.loads(line) for line in response_bytes.splitlines()]
        require(responses[-1]['postStopReadsClosure'] and responses[-1]['cpuResultAndSnapshotUnchanged'] and
                not responses[-1]['guestExecutionResumed'] and responses[-1]['closed'], 'irreversible-reader-closure')
        accepted = [x for x in responses if x.get('accepted') is True]
        require(len(accepted) == 10 and [x['sequence'] for x in accepted] == list(range(1,11)) and
                all(x['requestAdmitted'] and x['matchedReadableCopies'] and x['first'] == x['second'] for x in accepted),
                'complete-ten-paired-reads')
        observed = {k:v for k,v in raw.items() if k not in ('sliceSamples','apiTrace')};observed['responses'] = responses
        spans = _paired_spans(observed)
        def provenance(address, size):
            return [dict(address=hex(a),bytes=len(data),evidencePointer=p,sha256=hashlib.sha256(data).hexdigest())
                    for a,data,p in spans if a < address+size and address < a+len(data)]
        sys.path.insert(0,str(FROZEN/'jsnow/Compiler'))
        import PrepareInstructions as emitter
        import PreparePE as preparer
        require(Path(emitter.__file__).resolve() == FROZEN/'jsnow/Compiler/PrepareInstructions.py' and
                Path(preparer.__file__).resolve() == FROZEN/'jsnow/Compiler/PreparePE.py', 'frozen-compiler-modules')
        sources = dict(report['sourceSHA256'])
        for name in ('Scripts/jsnow_post_stop_requests.py','Scripts/check_jsnow_constructor_batch_model.py',
                     'Scripts/investigate_jsnow_pointer_array_reset.py'):
            sources[name] = sha(ROOT/name)
        for module in list(sys.modules.values()):
            filename = getattr(module,'__file__',None)
            if filename:
                path = Path(filename).resolve()
                if path.is_relative_to(FROZEN) and path.suffix == '.py':
                    logical = str(path.relative_to(FROZEN));digest = sha(path)
                    require(digest == manifest['sourceSHA256'][logical], 'frozen-compiler-source:'+logical)
                    sources[str(path.relative_to(ROOT))] = digest
        require(sha(ROOT/'Scripts/replay_jsnow_pointer_array_reset.py') == capture['sourceSHA256']['Scripts/replay_jsnow_pointer_array_reset.py'],
                'completed-prefix-comparison-producer')
        sources['Scripts/replay_jsnow_pointer_array_reset.py'] = capture['sourceSHA256']['Scripts/replay_jsnow_pointer_array_reset.py']
        report['sourceSHA256'] = sources
        body = decode(spans,START,EXPECTED,38,emitter,preparer);check_body(bytes.fromhex(body['hex']))
        require(not any(x.get('control') == 'conditional-branch' for x in body['instructions']), 'linear-main-cfg')
        calls = [dict(address=x['address'],target=x['target'],returnAddress=hex(int(x['address'],16)+5),
                      conditional=False,reachedByCurrentRun=False) for x in body['instructions'] if x.get('control') == 'call']
        require([x['target'] for x in calls] == ['0x1417fa3d0','0x141615c88','0x1417fa3d0','0x140746c34','0x140777710'], 'exact-direct-calls')
        word_stores = [x for x in body['instructions'] if x['rva'] in (0x777c05,0x777c49)]
        require(len(word_stores) == 2 and all(x.get('existingFrozenSpecialEmitter') for x in word_stores), 'both-word-stores-existing-emitter')
        metadata = runtime_functions(original,[START,0x1417fa3d0,0x140746c34])
        require(metadata[hex(START)]['beginRVA'] == START-IMAGE and metadata[hex(START)]['endRVA'] == END-IMAGE, 'original-main-pdata-extent')
        helpers = []
        for address,expected,count in HELPERS:
            helper = decode(spans,address,expected,count,emitter,preparer)
            require(str(address-IMAGE) not in manifest['operations'], 'candidate-not-already-admitted')
            helper.update(captureProvenance=provenance(address,helper['bytes']),nativeQualified=False,
                          preparedOrExecuted=False,actualPathNotObserved=True,
                          extentEvidence='Bounded paired linear decode to RET; no matching original .pdata row established')
            helpers.append(helper)
        literal = 0x141e751d0
        require(not _captured(spans,literal,4), 'literal-gap-retained')
        helpers[0]['dataReferences'] = [dict(address=hex(literal),bytes=4,access='read',currentBitsKnown=False,
            pairedCapturedBytes=0,originalFileDataSubstituted=False),
            *[dict(address=hex(0x142592280+off),bytes=4,access='write',currentHex=complete(spans,0x142592280+off,4).hex())
              for off in (0x3e60,0x3e64,0x3e6c)]]
        helpers[0]['localBehavior'] = 'Load current four-byte literal into XMM0 (upper96 cleared), clear DWORD+3e6c, write DWORD41f00000 at+3e60, store literal bits at+3e64, return'
        helpers[1]['dataReferences'] = [dict(address='0x1425701a0',bytes=256,access='sparse-write',
            currentHex=complete(spans,0x1425701a0,256).hex(),iterations=8,stride=32,
            perIterationWrites=[dict(offset=x,bytes=n) for x,n in ((0,4),(4,8),(16,8),(24,4))],
            untouchedOffsetsWithinStride=[12,13,14,15,28,29,30,31])]
        helpers[1]['localBehavior'] = 'Eight iterations clear24 of each32 bytes; RAX decrements8 to0; final exact F3C3 uses existing near-return recognizer'
        require(helpers[1]['instructions'][-1]['exactRepeatNearReturnRecognized'], 'existing-f3c3-recognizer')
        known = []
        for lo,hi,expected_count in ((0x17fa3d0,0x17fa4da,60),(0x746c34,0x746ca0,28)):
            selected = sorted((int(a),op) for a,op in manifest['operations'].items() if lo <= int(a) < hi)
            require(len(selected) == expected_count, 'known-body-operation-count')
            for a,op in selected:
                require(op['bytes'] == op['guardExpectedBytes'] ==
                        complete(spans,IMAGE+a,op['length']).hex(), 'current-known-body-guard:'+hex(a))
            outgoing = [dict(source=hex(IMAGE+a),target=hex(IMAGE+t)) for a,op in selected
                        for t in op['successors'] if not lo <= t < hi]
            known.append(dict(address=hex(IMAGE+lo),endAddress=hex(IMAGE+hi),
                guardedOperationsCompared=expected_count,allCurrentBytesMatch=True,
                supportedOperations=sum(op.get('control') != 'unsupported' for _,op in selected),
                unchangedUnsupportedOperations=[dict(rva=a,operation=op,
                    remainsUnsupported=True,actualUpcomingPathNotEstablished=True)
                    for a,op in selected if op.get('control') == 'unsupported'],
                captureProvenance=provenance(IMAGE+lo,hi-lo),outgoingEdges=outgoing,
                freshCompleteTransitiveClosureQualified=False))
        snapshot = raw['sliceSamples'][-1];regs,chain = snapshot_check(snapshot)
        op = manifest['operations'][str(0x73b24d)]
        require(op['bytes'] == op['guardExpectedBytes'] == 'e882c90300' and op['callTarget'] == START-IMAGE and
                int(chain['current'],16) in manifest['returnSites'], 'retained-guarded-caller')
        obj = complete(spans,OWNER,0x300)
        require(struct.unpack_from('<Q',obj)[0] == 0x141a45808 and struct.unpack_from('<Q',obj,0xb8)[0] == HEAP,
                'paired-owner-and-current-buffer-pointer')
        single = raw['terminalImageObservation']['windows'][3]['window']
        require(single['readable'] and int(single['address'],16) == OWNER and bytes.fromhex(single['hex']) == obj[:256],
                'single-and-paired-owner-agree')
        static_prefix = _captured(spans,0x142592280,16000)
        require(len(static_prefix) == 3456, 'bounded-static-buffer-prefix')
        report.update(status='PAIRED_REACHED_OWNER_BUFFERS_RESET_INSPECTED_NOT_PREPARED_OR_EXECUTED',
            captureReceiptSHA256=evidence[str((CAPTURE/'receipt.json').relative_to(ROOT))],
            preparationReceiptSHA256=capture['preparedReceiptSHA256'],manifestSHA256=capture['manifestSHA256'],
            originalSHA256=manifest['inputSHA256'],decoderSHA256=manifest['decoderSHA256'],
            **body,selectedOriginalCode=dict(evidencePointer='/result/postStopCodeBand/pages/8',
                pageAddress='0x140777000',pageBytes=4096,copies=2,provenance=provenance(START,176)),
            originalRuntimeFunctionMetadata=metadata,finalCPUSnapshot=snapshot,
            completedReplayEvidence=dict(priorAPIRecords=32919,allPriorAPIRecordsComparedByCompletedReplay=True,
                currentTraceRecords=32919,truncated=False,newRecords=0,apiDispatchDelta=0,nativeBudgetDelta=26,
                prefixContractComparisonProducer='Scripts/replay_jsnow_pointer_array_reset.py'),
            actualReturnToken=chain['current'],actualCallerChain=chain,retainedCaller=op,
            currentPairedObject=dict(address=hex(OWNER),bytes=len(obj),hex=obj.hex(),provenance=provenance(OWNER,len(obj))),
            directCalls=calls,capturedHelperCandidates=helpers,existingGuardedCalleeBodies=known,
            localBehavior=dict(exactSubsystemUnknown=True,mainConditionalBranches=0,
                initialZeroStores=dict(qwordOffsets=[48,56,64,72,80,88,96,104],wordOffsets=[132]),
                laterLocalStores=dict(dwordOffsets=[112,144,756],wordOffsets=[148],qwordOffsets=[176],
                    dword112Operation='OR withffffffff; other listed stores use EDI/DI/RDI',
                    zeroValueAfterCalleesRequiresPreservedRDI=True),
                globalStoreAddresses=['0x1425960b8','0x1425a6e80'],
                returnBehavior='Restore RBX/RDI/RSP and RET; RAX is not explicitly assigned after the final callee',
                callsAreNotSkipped=True,calleeEffectsNotSubstituted=True),
            currentDataRequirements=[
                dict(address=hex(OWNER),bytes=760,role='Owner accesses extend through DWORD+2f4',pairedBytes=768),
                dict(address='0x142592280',bytes=16000,role='First fill destination',pairedPrefixBytes=3456,
                    fullContentsCaptured=False,pairedPrefixHex=static_prefix.hex()),
                dict(address=hex(HEAP),bytes=256000,role='Second fill destination loaded from owner+B8',
                    pointerPaired=True,payloadCaptured=False,imageOnlyReaderCanReadPayload=False),
                dict(address=hex(literal),bytes=4,role='Unqualified helper MOVSS literal',currentBitsKnown=False),
                dict(address='0x1425701a0',bytes=256,role='Eight-record sparse reset destination',pairedBytes=256)],
            firstCallArguments=dict(target='0x1417fa3d0',rcx='0x142592280',rdx='0x0',r8=16000,
                predictableOnlyIfPriorLocalInstructionsExecute=True),
            firstCallStack=dict(entryRSP='0x7000fed8',returnAddress='0x140777c1e',
                followsUnexecutedMainPrologue=True),
            smallestJustifiedPreparation=dict(mainBytes=176,mainInstructions=38,helperBytes=70,helperInstructions=16,
                addHelperCoverageOnlyAfterSeparateNativeQualification=True,newInstructionSemanticsRequired=False,
                newAPISemanticsRequiredByTheseDecodedBodies=False,newRootsRequired=False,
                actualContinuationNotYetExecuted=True,unknownDynamicDependenciesStillStop=True),
            boundedOfflinePreparationPermittedOnlyWithConstantExpectedBytes=True,controls=controls(snapshot))
        require(all(sha(ROOT/name) == digest for name,digest in sources.items()), 'source-closure-stable')
        require(all(sha(ROOT/name) == digest for name,digest in evidence.items()), 'evidence-stable')
    except BaseException as error:
        report['failure'] = type(error).__name__+': '+str(error)
        raise
    finally:
        report['evidenceSHA256'] = evidence
        output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],bytes=report['bytes'],instructions=len(report['instructions']),
                         helperCandidates=len(report['capturedHelperCandidates']),rejectedControls=len(report['controls']['rejectedControls']))))


if __name__ == '__main__':
    main()
