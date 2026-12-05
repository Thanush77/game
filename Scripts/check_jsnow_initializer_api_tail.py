#!/usr/bin/env python3
"""Independently audit the 69 new initializer API records, without game execution.

State comes from this run's earlier allocation/lock history, not guessed game
objects. Pointer arithmetic is JSNOW's already qualified per-process model.
Clock checks retain their distinct host sources and quantization uncertainty;
they are not an independent Windows timing oracle or an FPS measurement.
"""
import argparse
from collections import Counter
import copy
import json
from pathlib import Path
import check_jsnow_constructor_batch_model as core
from compare_jsnow_pointer_encoding import rol17

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
CAPTURE=BASE/'gta-initializer-startup-v1'
PREVIOUS=BASE/'gta-initializer-decision-startup-v1'
PREPARATION=BASE/'gta-initializer-code-v1'
FIRST,COUNT=29585,69
EXPECTED=dict(EnterCriticalSection=9,LeaveCriticalSection=9,DecodePointer=18,
              EncodePointer=18,HeapSize=9,timeGetTime=4,QueryPerformanceCounter=2)
REQUIRED=dict(EnterCriticalSection=1,LeaveCriticalSection=1,DecodePointer=1,
              EncodePointer=1,HeapSize=3,timeGetTime=0,QueryPerformanceCounter=1)
EMPTY=dict(address='0x0',bytes=0,readable=False,hex='')


def value(output):
    assert output['readable'] and output['bytes']==8
    raw=bytes.fromhex(output['hex']);assert len(raw)==8
    return int.from_bytes(raw,'little')


def validate(result,manifest):
    trace=result['apiTrace'];assert len(trace)==FIRST+COUNT and not result['apiTraceTruncated']
    tail=trace[FIRST:];assert dict(Counter(c['function']for c in tail))==EXPECTED
    first=trace[30]
    assert first['call']==31 and first['function']=='EncodePointer' and first['arguments'][0]=='0x0'
    seed=int(first['raxAfter'],16)
    allocations,critical={},{}
    process_heap=None;previous_counter=None;previous_tick=None;frequency=None
    critical_before=None;tail_clocks=[];heap_sizes=[];locks=[];pointer_checks=0
    for index,call in enumerate(trace):
        assert call['call']==index+1
        name=call['function'];args=[int(a,16)for a in call['arguments']];returned=int(call['raxAfter'],16)
        if index==FIRST:critical_before=critical.copy()
        if name=='GetProcessHeap':process_heap=returned
        elif name=='HeapAlloc' and returned:
            assert args[0]==process_heap;allocations[returned]=args[2]
        elif name=='HeapReAlloc' and returned:
            assert args[0]==process_heap and args[2]in allocations
            allocations.pop(args[2]);allocations[returned]=args[3]
        elif name=='HeapFree' and returned and args[2]:
            assert args[2]in allocations;allocations.pop(args[2])
        if name in ('InitializeCriticalSection','InitializeCriticalSectionEx','InitializeCriticalSectionAndSpinCount'):
            assert args[0]not in critical;critical[args[0]]=0
        elif name=='EnterCriticalSection':
            assert args[0]in critical;critical[args[0]]+=1
        elif name=='LeaveCriticalSection':
            assert critical.get(args[0],0)>0;critical[args[0]]-=1
        elif name=='DeleteCriticalSection':
            assert critical[args[0]]==0;critical.pop(args[0])
        if name=='QueryPerformanceFrequency':
            assert returned==1;frequency=value(call['outputAfter']);assert frequency==1000000000
        if name=='QueryPerformanceCounter':
            sample=value(call['outputAfter']);assert 0<=sample<1<<63
            if previous_counter is not None:assert sample>=previous_counter
            previous_counter=sample
        if name=='timeGetTime':
            assert 0<=returned<=0xffffffff
            if previous_tick is not None:assert (returned-previous_tick)&0xffffffff<0x80000000
            previous_tick=returned
        if index<FIRST:continue
        assert call['handled']==1 and call['nameSource']=='import'
        assert call['library']==('winmm.dll'if name=='timeGetTime'else'kernel32.dll')
        assert call['nativeLookupCall']==0 and call['nativeModule']=='0x0'
        assert call['lastErrorBeforeReadable']and call['lastErrorAfterReadable']
        assert call['lastErrorBefore']==call['lastErrorAfter']==0
        operation=manifest['operations'][str(int(call['ip'],16)-0x140000000)]
        assert operation['bytes']==operation['guardExpectedBytes']and operation['opcode']==255
        entry=manifest['imports'][str(operation['importSlot'])]
        assert entry['name']==name and entry['library']==call['library']
        assert int(call['target'],16)==0x7fff00000000+entry['function']
        assert [s['position']for s in call['stackArgumentSlots']]==[5,6]
        for slot in call['stackArgumentSlots']:
            assert slot['readable']and not slot['overflow']
            assert int(slot['address'],16)==int(call['stackPointer'],16)+8*slot['position']
        if name=='EncodePointer':assert returned==seed^rol17(args[0]);pointer_checks+=1
        elif name=='DecodePointer':assert args[0]==seed^rol17(returned);pointer_checks+=1
        elif name=='HeapSize':
            assert args[0]==process_heap and args[1]==0 and args[2]in allocations
            assert returned==allocations[args[2]]
            heap_sizes.append(dict(call=call['call'],pointer=hex(args[2]),bytes=returned))
        elif name in ('EnterCriticalSection','LeaveCriticalSection'):
            assert call['raxAfter']==call['raxBefore'] # JSNOW policy; Windows has no return value.
            locks.append(dict(call=call['call'],function=name,address=hex(args[0])))
        elif name=='QueryPerformanceCounter':
            assert returned==1 and frequency==1000000000
            for key in ('outputBefore','outputAfter'):
                assert call[key]['address']==call['arguments'][0];value(call[key])
            tail_clocks.append(dict(call=call['call'],source='CLOCK_MONOTONIC',counterNanoseconds=sample))
        elif name=='timeGetTime':
            tail_clocks.append(dict(call=call['call'],source='CLOCK_MONOTONIC_RAW',millisecondsModulo2To32=returned,
                nanosecondResidueInclusive=[returned*1000000,returned*1000000+999999],
                residuePeriodNanoseconds=(1<<32)*1000000))
        if name!='QueryPerformanceCounter':assert call['outputBefore']==call['outputAfter']==EMPTY
    assert critical_before==critical and all(depth==0 for depth in critical.values())
    counters=[c['counterNanoseconds']for c in tail_clocks if c['source']=='CLOCK_MONOTONIC']
    ticks=[c['millisecondsModulo2To32']for c in tail_clocks if c['source']=='CLOCK_MONOTONIC_RAW']
    quantized=[]
    for before,after in zip(ticks,ticks[1:]):
        delta=(after-before)&0xffffffff
        # Integer-nanosecond floor-to-ms uncertainty, conditional on the same
        # unwrapped DWORD epoch (already constrained by the bounded trace).
        quantized.append(dict(dwordMillisecondsDelta=delta,
            elapsedRawNanosecondsInclusive=[max(0,(delta-1)*1000000+1),(delta+1)*1000000-1]))
    return dict(records=COUNT,functionCounts=EXPECTED,requiredArgumentsQualified=True,
        actualPriorAllocationHistoryChecked=True,heapSizes=heap_sizes,heapSizesChecked=len(heap_sizes),
        lockEvents=locks,criticalSectionEventsBalancedAgainstPriorState=True,
        opaquePointerArithmeticChecks=pointer_checks,encodingSeedFromActualNullCall=31,
        clocks=tail_clocks,queryPerformanceFrequency=frequency,
        queryPerformanceCounterDeltaNanoseconds=counters[1]-counters[0],
        rawMillisecondIntervalUncertainties=quantized,
        clockModel=dict(queryPerformanceCounter='CLOCK_MONOTONIC, nanoseconds',
            timeGetTime='CLOCK_MONOTONIC_RAW, floor nanoseconds to milliseconds modulo2^32',
            counterClockEpochOrRateEqualityAssumed=False,
            absoluteClockOriginOrDWORDWrapCountEstablished=False,
            simultaneousHostSamplesCaptured=False,
            measuredGameplayLatencyOrFrameRate=False),
        unusedRegistersOrStackValuesTreatedAsArguments=False,wholeWindowsOracle=False)


def records(before,after,manifest):
    left,right=validate(before,manifest),validate(after,manifest)
    # Timing values can legitimately differ; validate each against its own
    # trace history. Required inputs and non-opaque results remain exact.
    for a,b in zip(before['apiTrace'][FIRST:],after['apiTrace'][FIRST:],strict=True):
        assert set(a)==set(b)and a['function']==b['function']
        name=a['function'];count=REQUIRED[name]
        if name!='DecodePointer':assert a['arguments'][:count]==b['arguments'][:count]
        if name in ('DecodePointer','HeapSize','QueryPerformanceCounter'):assert a['raxAfter']==b['raxAfter']
        for key in set(a)-{'arguments','raxBefore','raxAfter','stackArgumentSlots','outputBefore','outputAfter'}:
            assert a[key]==b[key]
        for key in ('outputBefore','outputAfter'):
            if name=='QueryPerformanceCounter':
                assert {k:v for k,v in a[key].items()if k!='hex'}=={k:v for k,v in b[key].items()if k!='hex'}
            else:assert a[key]==b[key]
    assert left['functionCounts']==right['functionCounts']
    return left


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    out=parser.parse_args().output.resolve();out.relative_to(BASE);out.mkdir(exist_ok=False)
    names=['Scripts/check_jsnow_initializer_api_tail.py','Scripts/compare_jsnow_pointer_encoding.py',
           'Scripts/check_jsnow_virtual_range_api_tail.py']
    receipt=dict(status='INCOMPLETE',sourceSHA256={n:sha(ROOT/n)for n in names},
        captureReceiptSHA256=sha(CAPTURE/'receipt.json'),rawOutputSHA256=sha(CAPTURE/'reentry.stdout'),
        previousStartupReceiptSHA256=sha(PREVIOUS/'receipt.json'),manifestSHA256=sha(PREPARATION/'prepared/manifest.json'),
        alteredEvidenceRejected=[],gameRerun=False,newAPIImplemented=False,gameFrameProduced=False,
        phoneUsed=False,wholeWindowsOracle=False)
    try:
        parent=read(CAPTURE/'receipt.json');prior=read(PREVIOUS/'receipt.json')
        assert parent['previousStartupReceiptSHA256']==receipt['previousStartupReceiptSHA256']
        assert parent['manifestSHA256']==receipt['manifestSHA256']
        assert parent['preparedReceiptSHA256']==sha(PREPARATION/'receipt.json')
        assert parent['comparison']['all29585PriorAPIRecordsCompared']
        raw=parent['result'];assert raw==read(CAPTURE/'reentry.stdout')
        assert len(prior['result']['apiTrace'])==FIRST
        assert raw['status']==5 and raw['resumeAddress']=='0x1400fc480'
        frozen=Path(parent['actualCompiledSourceRoot'])/'jsnow/Windows/PreparedWin32.c'
        assert sha(frozen)==parent['compiledRuntimeSourceSHA256']['jsnow/Windows/PreparedWin32.c']
        text=frozen.read_text();counter=text[text.index('if(!strcmp(name,"QueryPerformanceCounter")'):]
        multimedia=text[text.index('if(!strcmp(entry->library,"winmm.dll") && !strcmp(entry->name,"timeGetTime"))'):]
        assert 'clock_gettime(CLOCK_MONOTONIC,&now)'in counter[:1800]
        assert 'clock_gettime(CLOCK_MONOTONIC_RAW,&now)'in multimedia[:1000]
        assert 'time->tv_nsec/1000000'in text
        receipt['compiledClockSourceSHA256']=sha(frozen)
        manifest=read(PREPARATION/'prepared/manifest.json');receipt['proof']=records(raw,raw,manifest)
        def find(result,name):return next(c for c in result['apiTrace'][FIRST:]if c['function']==name)
        edits={
            'unhandled':lambda x:find(x,'HeapSize').update(handled=0),
            'heap-pointer':lambda x:find(x,'HeapSize')['arguments'].__setitem__(2,'0x0'),
            'heap-result':lambda x:find(x,'HeapSize').update(raxAfter='0x0'),
            'heap-flags':lambda x:find(x,'HeapSize')['arguments'].__setitem__(1,'0x8'),
            'decode-result':lambda x:find(x,'DecodePointer').update(raxAfter='0x0'),
            'encode-result':lambda x:find(x,'EncodePointer').update(raxAfter='0x0'),
            'lock-address':lambda x:find(x,'EnterCriticalSection')['arguments'].__setitem__(0,'0x0'),
            'lock-count':lambda x:find(x,'LeaveCriticalSection').update(function='EnterCriticalSection'),
            'last-error':lambda x:find(x,'HeapSize').update(lastErrorAfter=1),
            'stack-address':lambda x:find(x,'HeapSize')['stackArgumentSlots'][0].update(address='0x0'),
            'import-target':lambda x:find(x,'HeapSize').update(target='0x7fff00000000'),
            'counter-failure':lambda x:find(x,'QueryPerformanceCounter').update(raxAfter='0x0'),
            'counter-order':lambda x:find(x,'QueryPerformanceCounter')['outputAfter'].update(hex='0000000000000000'),
            'counter-output-pointer':lambda x:find(x,'QueryPerformanceCounter')['outputAfter'].update(address='0x0'),
            'counter-output-size':lambda x:find(x,'QueryPerformanceCounter')['outputAfter'].update(bytes=4),
            'tick-width':lambda x:find(x,'timeGetTime').update(raxAfter='0x100000000'),
            'tick-reversal':lambda x:find(x,'timeGetTime').update(raxAfter='0x0'),
            'lock-return-policy':lambda x:find(x,'EnterCriticalSection').update(raxAfter='0x0'),
        }
        for label,mutate in edits.items():
            bad=dict(raw,apiTrace=raw['apiTrace'][:FIRST]+copy.deepcopy(raw['apiTrace'][FIRST:]));mutate(bad)
            try:records(raw,bad,manifest)
            except (AssertionError,ValueError,KeyError,TypeError):receipt['alteredEvidenceRejected'].append(label)
            else:raise AssertionError('Altered trace accepted: '+label)
        own=dict(raw,apiTrace=copy.deepcopy(raw['apiTrace']))
        seed=int(own['apiTrace'][30]['raxAfter'],16)^0x123456789
        own['apiTrace'][30]['raxAfter']=hex(seed)
        for call in own['apiTrace'][FIRST:]:
            name=call['function']
            if name=='EncodePointer':call['raxAfter']=hex(seed^rol17(int(call['arguments'][0],16)))
            elif name=='DecodePointer':call['arguments'][0]=hex(seed^rol17(int(call['raxAfter'],16)))
            elif name=='timeGetTime':call['raxAfter']=hex((int(call['raxAfter'],16)+3)&0xffffffff)
            elif name=='QueryPerformanceCounter':
                for key in ('outputBefore','outputAfter'):
                    call[key]['hex']=(value(call[key])+1000).to_bytes(8,'little').hex()
            call['stackArgumentSlots'][0]['value']='0xdeadbeef'
            for slot in range(REQUIRED[name],4):call['arguments'][slot]='0xfeedface'
        records(raw,own,manifest);receipt['ownedChangedOpaqueClockAndUnusedInputsAccepted']=True
        wrapped=dict(raw,apiTrace=copy.deepcopy(raw['apiTrace']));tick=0xffffffe0
        for call in wrapped['apiTrace']:
            if call['function']=='timeGetTime':call['raxAfter']=hex(tick&0xffffffff);tick+=4
        records(raw,wrapped,manifest);receipt['ownedDWORDWrapAccepted']=True
        receipt['status']='INITIALIZER_NEXT_69_HANDLED_API_RECORDS_AND_CLOCK_UNCERTAINTY_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as error:receipt['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'qualifier-source.py').write_bytes(Path(__file__).read_bytes())
        receipt['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(dict(status=receipt['status'],records=COUNT,rejections=len(receipt['alteredEvidenceRejected']))))


if __name__=='__main__':main()
