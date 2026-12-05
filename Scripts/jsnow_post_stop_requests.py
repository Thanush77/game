"""Plan bounded LOCAL title-image reads from a completed actual main result.

No guest execution, source admission, backend, network or host-pointer reads.
Only saved paired code is decoded, by the retained --stream data decoder.
Every callee/pointer is an acquisition candidate, never a proven next call.
The checked runtime reader remains authoritative about image admission/access.
"""
import hashlib
import json
import os
from pathlib import Path
import select
import struct
import subprocess
import time

ROOT=Path(__file__).resolve().parents[1]
DECODER=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
DECODER_SHA256='b6cd58a90511c0785a804caf12f860600c4bb7c37f6e9c69312483fe415ecf5d'
TITLE_IMAGE_BASE=0x140000000
TITLE_IMAGE_BYTES=63526912
TITLE_IMAGE_END=TITLE_IMAGE_BASE+TITLE_IMAGE_BYTES
TITLE_ORIGINAL_SHA256='e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7'
TITLE_MANIFEST_SHA256='a03af3480ef775588e34576d2ad268efeef1dc7ba4aa1ccf757535c5ecc1c8a8'
MAX_REQUESTS,MAX_RANGE,MAX_BOTH_COPY_BYTES=32,4096,262144
MAX_INSTRUCTIONS,MAX_BODY_BYTES,DECODER_SECONDS=256,2048,3.0


def _sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def _address(value):
    if type(value) is int and 0<=value<=0xffffffffffffffff:
        return value
    if isinstance(value,str) and value.startswith('0x') and 1<=len(value)-2<=16 and all(c in '0123456789abcdefABCDEF' for c in value[2:]):
        return int(value,16)
    raise ValueError('invalid unsigned image address')


def _in_image(address,bytes=1):
    return type(address) is int and type(bytes) is int and bytes>0 and TITLE_IMAGE_BASE<=address<TITLE_IMAGE_END and bytes<=TITLE_IMAGE_END-address


def _window(value):
    if not isinstance(value,dict) or value.get('readable') is not True:
        return None
    address=_address(value.get('address'));count=value.get('bytes');encoded=value.get('hex')
    if type(count) is not int or not 0<count<=MAX_RANGE or not isinstance(encoded,str) or len(encoded)!=2*count:
        raise ValueError('malformed readable image window')
    try:data=bytes.fromhex(encoded)
    except ValueError as error:raise ValueError('invalid readable image hex') from error
    if len(data)!=count or not _in_image(address,count):
        raise ValueError('readable window outside this title image')
    return address,data


def _paired_spans(raw):
    found=[];nodes=0
    def visit(value,pointer,depth):
        nonlocal nodes
        nodes+=1
        if nodes>12000 or depth>24:raise ValueError('observation traversal bound')
        if isinstance(value,dict):
            if isinstance(value.get('first'),dict) and isinstance(value.get('second'),dict):
                first,second=value['first'],value['second']
                # Denied/unreadable pairs cannot establish readable coverage.
                if first.get('readable') is True or second.get('readable') is True:
                    if first!=second:raise ValueError('mismatched paired image copies')
                    if value.get('requestAdmitted') is False or value.get('firstAdmitted') is False or value.get('secondAdmitted') is False:
                        raise ValueError('readable pair marked unadmitted')
                    window=_window(first)
                    if window:found.append((*window,pointer))
            for key,child in value.items():
                if isinstance(child,(dict,list)):visit(child,pointer+'/'+key,depth+1)
        elif isinstance(value,list):
            for index,child in enumerate(value):
                if isinstance(child,(dict,list)):visit(child,pointer+'/'+str(index),depth+1)
    # Prior slice samples are transient; API records are not image captures.
    for key,value in raw.items():
        if key not in ('sliceSamples','apiTrace') and isinstance(value,(dict,list)):
            visit(value,'/'+key,0)
    if len(found)>256:raise ValueError('paired image-window bound')
    found.sort(key=lambda row:(row[0],len(row[1]),row[2]))
    for i,(a,left,_) in enumerate(found):
        for b,right,_ in found[i+1:]:
            if b>=a+len(left):break
            overlap=min(a+len(left),b+len(right))-b
            if overlap>0 and left[b-a:b-a+overlap]!=right[:overlap]:
                raise ValueError('conflicting overlapping paired observations')
    return found


def _captured(spans,address,count):
    result=bytearray();at=address
    while len(result)<count:
        candidates=[(a,data) for a,data,_ in spans if a<=at<a+len(data)]
        if not candidates:break
        a,data=max(candidates,key=lambda row:row[0]+len(row[1]))
        part=data[at-a:at-a+count-len(result)];result.extend(part);at+=len(part)
    return bytes(result)


class _DecodeFailure(Exception):
    pass


class _StreamDecoder:
    """One data-only subprocess, with bounded nonblocking request/response I/O."""
    def __init__(self):
        self.deadline=time.monotonic()+DECODER_SECONDS;self.pending=b'';self.count=0
        self.process=subprocess.Popen([str(DECODER),'--stream'],stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0)
        os.set_blocking(self.process.stdin.fileno(),False)
        os.set_blocking(self.process.stdout.fileno(),False)

    def _wait(self,fd,writing=False):
        while True:
            remaining=self.deadline-time.monotonic()
            if remaining<=0:raise _DecodeFailure('decoder-time-bound')
            try:
                ready=select.select([] if writing else [fd],[fd] if writing else [],[],remaining)
            except InterruptedError:continue
            if ready[1] if writing else ready[0]:return
            raise _DecodeFailure('decoder-time-bound')

    def one(self,data):
        if not 0<len(data)<=15 or self.count>=MAX_INSTRUCTIONS:raise _DecodeFailure('decoder-query-bound')
        self.count+=1;encoded=data.hex().encode()+b'\n';sent=0
        while sent<len(encoded):
            self._wait(self.process.stdin.fileno(),True)
            try:count=os.write(self.process.stdin.fileno(),encoded[sent:])
            except (BlockingIOError,InterruptedError):continue
            except OSError as error:raise _DecodeFailure('decoder-input-closed') from error
            if count<=0:raise _DecodeFailure('decoder-input-closed')
            sent+=count
        while b'\n' not in self.pending:
            self._wait(self.process.stdout.fileno())
            try:data_out=os.read(self.process.stdout.fileno(),4096)
            except (BlockingIOError,InterruptedError):continue
            if not data_out:raise _DecodeFailure('decoder-rejected-or-closed')
            self.pending+=data_out
            if len(self.pending)>8192:raise _DecodeFailure('decoder-response-bound')
        line,self.pending=self.pending.split(b'\n',1)
        try:
            result=json.loads(line);operations=result['operations']
            if not isinstance(operations,list) or len(operations)!=1:raise ValueError()
            operation=operations[0]
            if type(operation.get('length')) is not int or not 0<operation['length']<=len(data):raise ValueError()
            if type(operation.get('opcode')) is not int or type(operation.get('displacement')) is not int:raise ValueError()
        except (ValueError,KeyError,TypeError) as error:raise _DecodeFailure('invalid-decoder-response') from error
        return operation

    def close(self):
        self.process.stdin.close()
        try:self.process.wait(timeout=0.2)
        except subprocess.TimeoutExpired:self.process.kill();self.process.wait(timeout=0.2)
        self.process.stdout.close()


def validate_requests(requests):
    """Reject corrupt/out-of-profile plans before the caller sends any line."""
    if not isinstance(requests,list) or len(requests)>MAX_REQUESTS:raise ValueError('request-count-bound')
    charged=0;seen=[]
    for request in requests:
        if not isinstance(request,dict):raise ValueError('invalid-request')
        address,count=request.get('address'),request.get('bytes')
        if not _in_image(address,count) or count>MAX_RANGE or not isinstance(request.get('reason'),str) or not request['reason']:
            raise ValueError('image-range-bound')
        if any(max(address,a)<min(address+count,a+n) for a,n in seen):raise ValueError('duplicate-overlapping-request')
        seen.append((address,count));charged+=2*count
    if charged>MAX_BOTH_COPY_BYTES:raise ValueError('both-copy-byte-bound')
    return charged


def plan(raw):
    """Return deterministic image-only candidates from a NEW actual main JSON.

    This utility assumes the caller has bound the result to this original title
    and host. It makes no claim that every image-valued integer is a pointer.
    A simple linear body scan stops at RET/unconditional/indirect transfer; it
    never traverses into a callee or invents absent/unsupported decoder bytes.
    """
    if not isinstance(raw,dict):raise ValueError('main-result-required')
    stop=_address(raw.get('resumeAddress'))
    if not _in_image(stop) or raw.get('stopAddress')!=raw.get('resumeAddress'):
        raise ValueError('actual-title-image-stop-required')
    samples=raw.get('sliceSamples')
    if not isinstance(samples,list) or not samples or not isinstance(samples[-1],dict):raise ValueError('final-state-required')
    final=samples[-1]
    if _address(final.get('ip'))!=stop:raise ValueError('final-stop-mismatch')
    registers=final.get('registers')
    if not isinstance(registers,list) or len(registers)!=16:raise ValueError('final-registers-required')
    registers=[_address(value) for value in registers]
    spans=_paired_spans(raw);requests=[];omitted=[];by_page={};candidates=[];issues=[]
    def candidate(address,reason,evidence):
        if not _in_image(address):
            omitted.append(dict(address=address,reason='outside-title-image',evidence=evidence));return
        page=address&~4095;count=min(MAX_RANGE,TITLE_IMAGE_END-page)
        if not _in_image(page,count):
            omitted.append(dict(address=address,reason='page-outside-title-image',evidence=evidence));return
        item=dict(address=address,page=page,reason=reason,evidence=evidence,reached=False)
        candidates.append(item)
        if len(_captured(spans,page,count))==count:
            omitted.append(dict(address=page,reason='fully-readable-paired-range-already-present',evidence=evidence));return
        if page in by_page:
            by_page[page]['reasons'].append(reason);return
        if len(requests)>=MAX_REQUESTS:
            omitted.append(dict(address=page,reason='bounded-request-quota',evidence=evidence));return
        request=dict(address=page,bytes=count,reason=reason,reasons=[reason]);requests.append(request);by_page[page]=request
    body=[];direct=[];body_end='absent-paired-body';decoder=None
    decoder_hash=_sha(DECODER)
    if decoder_hash!=DECODER_SHA256:raise ValueError('retained-decoder-hash-mismatch')
    if not _captured(spans,stop,1):
        issues.append('No matching readable paired code at the actual stop; no instructions decoded.')
        candidate(stop,'actual stopped instruction page lacks a complete readable paired capture','actual-stop')
    else:
        try:
            decoder=_StreamDecoder();at=stop
            for index in range(MAX_INSTRUCTIONS):
                available=min(15,MAX_BODY_BYTES-(at-stop));data=_captured(spans,at,available)
                if not data:body_end='paired-code-or-body-byte-bound';break
                operation=decoder.one(data);count=operation['length'];opcode=operation['opcode']
                # `allowed` describes the decoder's older baseline execution
                # profile, not whether these bytes were decoded or qualified
                # by the current extended compiler. Retain it as evidence;
                # this utility only proposes checked reads, never admission.
                body.append(dict(address=at,hex=data[:count].hex(),opcode=opcode,length=count,
                                 decoderBaselineAllowed=operation.get('allowed')))
                if opcode==0xe8:
                    target=at+count+operation['displacement']
                    edge=dict(source=at,target=target,classification='linear-body-direct-callee-candidate-not-proven-reached')
                    direct.append(edge)
                    candidate(target,'direct callee candidate in captured stopped body; conditional/path reachability unproven',edge)
                at+=count
                if opcode in (0xc2,0xc3):body_end='return';break
                if opcode in (0xe9,0xeb) or opcode==0xff and operation.get('alu') in (2,3,4,5):
                    body_end='unconditional-or-indirect-transfer';break
                if at-stop>=MAX_BODY_BYTES:body_end='body-byte-bound';break
            else:body_end='instruction-count-bound'
        except (_DecodeFailure,OSError,ValueError) as error:
            body_end='decoder-failed';issues.append(str(error))
        finally:
            if decoder:decoder.close()
    for name,index in (('RCX',1),('RDX',2),('R8',8),('R9',9)):
        value=registers[index]
        if _in_image(value):
            candidate(value,'current '+name+' has a title-image value; pointer interpretation unproven',dict(register=name,value=value))
    # Only an explicitly captured window starting at CURRENT RCX is treated as
    # its object witness. No stale stack/slice register or host-address chasing.
    object_witnesses=[]
    for index,entry in enumerate(raw.get('terminalImageObservation',{}).get('windows',[])):
        if not isinstance(entry,dict) or not isinstance(entry.get('window'),dict):continue
        value=entry['window']
        if value.get('readable') is not True or _address(value.get('address'))!=registers[1]:continue
        if entry.get('requestAdmitted') is False:raise ValueError('unadmitted-current-object')
        window=_window(value)
        if not window:continue
        address,data=window;data=data[:256];pointer='/terminalImageObservation/windows/'+str(index)+'/window'
        object_witnesses.append(dict(address=address,bytes=len(data),pointer=pointer,sameRunPairedRead=False))
        for offset in range(0,len(data)-7,8):
            target=struct.unpack_from('<Q',data,offset)[0]
            if _in_image(target):candidate(target,'title-image-valued QWORD in captured current RCX object; pointer interpretation unproven',
                dict(objectAddress=address,offset=offset,value=target,capturePointer=pointer))
        break
    for request in requests:
        request['reason']='; '.join(dict.fromkeys(request.pop('reasons')))
    charged=validate_requests(requests)
    assert all(len(_captured(spans,x['address'],x['bytes']))<x['bytes'] for x in requests)
    return dict(schema='jsnow.bounded-local-post-stop-image-candidates/1',
        status='ACQUISITION_CANDIDATES_PLANNED_NOT_READ_OR_EXECUTED',requests=requests,
        sourceSHA256=_sha(Path(__file__)),decoderSHA256=decoder_hash,decoderMode='--stream',
        titleImage=dict(base=TITLE_IMAGE_BASE,bytes=TITLE_IMAGE_BYTES,endExclusive=TITLE_IMAGE_END,
                       originalSHA256=TITLE_ORIGINAL_SHA256,profileManifestSHA256=TITLE_MANIFEST_SHA256,
                       callerMustBindActualTitleResult=True,runtimeReaderAuthoritative=True),
        actualStop=stop,nativeInstructions=raw.get('nativeInstructions'),apiCalls=raw.get('apiCalls'),
        body=dict(instructions=body,bytes=sum(x['length'] for x in body),end=body_end,
                  maximumInstructions=MAX_INSTRUCTIONS,maximumBytes=MAX_BODY_BYTES),
        directCalleeCandidates=direct,currentObjectWitnesses=object_witnesses,
        candidates=candidates,omitted=omitted,issues=issues,
        pairedCodeEvidence=[dict(address=a,bytes=len(data),pointer=pointer,sha256=hashlib.sha256(data).hexdigest()) for a,data,pointer in spans],
        requestLimit=MAX_REQUESTS,rangeLimit=MAX_RANGE,bothCopiesByteLimit=MAX_BOTH_COPY_BYTES,
        bothCopiesBytesRequested=charged,conditionalCalleesProvenReached=False,
        decodingIsNotExecutionQualification=True,
        guestExecuted=False,bytesAcquired=False,hostPointersRequested=False,gameplayQualified=False)


def check_bounds():
    """Small pure-Python corrupt-plan controls; no decoder or guest invocation."""
    good=[dict(address=TITLE_IMAGE_BASE,bytes=4096,reason='owned-boundary-control')]
    assert validate_requests(good)==8192
    bad=[[],[dict(address=TITLE_IMAGE_BASE-1,bytes=1,reason='outside')],
         [dict(address=TITLE_IMAGE_END-1,bytes=2,reason='overflow')],
         [dict(address=TITLE_IMAGE_BASE,bytes=4097,reason='oversize')],
         good*2,[dict(address=TITLE_IMAGE_BASE+i*4096,bytes=4096,reason='quota') for i in range(33)],
         [dict(address=True,bytes=1,reason='boolean')],
         [dict(address=TITLE_IMAGE_BASE,bytes=1,reason='')]]
    # An empty request set is legitimate; all remaining controls must reject.
    assert validate_requests(bad[0])==0;rejected=0
    for requests in bad[1:]:
        try:validate_requests(requests)
        except ValueError:rejected+=1
        else:raise AssertionError('corrupt bounded request accepted')
    return dict(positiveBoundaryChecked=True,corruptedPlansRejected=rejected)
