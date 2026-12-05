"""Bounded same-stop trace comparison; retain raw records and explicit variance.

This checks the retained runtime's trace, not Windows-wide equivalence. Only
per-process pointer encodings, clock outputs and explicitly unused ABI fields
may differ. Every other recorded field remains exact.
"""
from collections import Counter

MASK=(1<<64)-1


def rol17(value): return ((value<<17)|(value>>47))&MASK


def validate(trace):
    assert len(trace)==27027
    assert trace[30]['function']=='EncodePointer' and trace[30]['arguments'][0]=='0x0'
    seed=int(trace[30]['raxAfter'],16)
    previous_counter=previous_tick=None;counts=Counter()
    for index,call in enumerate(trace):
        name=call['function'];counts[name]+=1
        assert call['call']==index+1 and call['handled']==1
        args=list(map(lambda x:int(x,16),call['arguments']));returned=int(call['raxAfter'],16)
        if name=='EncodePointer': assert returned==seed^rol17(args[0]),call['call']
        if name=='DecodePointer': assert args[0]==seed^rol17(returned),call['call']
        if name in ('QueryPerformanceCounter','GetSystemTimeAsFileTime'):
            w=call['outputAfter'];assert w['address']==call['arguments'][0]
            assert w['readable'] and w['bytes']==8 and len(bytes.fromhex(w['hex']))==8
            value=int.from_bytes(bytes.fromhex(w['hex']),'little');assert 0<value<(1<<63)
            if name=='QueryPerformanceCounter':
                assert returned==1 and (previous_counter is None or value>=previous_counter)
                previous_counter=value
        if name=='timeGetTime':
            assert 0<=returned<=0xffffffff
            if previous_tick is not None: assert (returned-previous_tick)&0xffffffff<1485000
            previous_tick=returned
        if name in ('EnterCriticalSection','LeaveCriticalSection'):
            assert call['raxBefore']==call['raxAfter']
    assert counts['EncodePointer']==603 and counts['DecodePointer']==586
    assert counts['QueryPerformanceCounter']==9 and counts['timeGetTime']==4
    return dict(functionCounts=dict(counts),pointerEncodingsChecked=1189,orderedCounters=9,orderedMultimediaTicks=4)


def compare(before,after):
    a,b=before['apiTrace'],after['apiTrace'];left,right=validate(a),validate(b);assert left==right
    variants=Counter()
    unused_rax_before={'GetCurrentThreadId','EncodePointer','GetModuleHandleW','GetProcAddress',
                       'GetLastError','GetCPInfo','MultiByteToWideChar','timeGetTime'}
    for old,new in zip(a,b,strict=True):
        assert old.keys()==new.keys() and old['function']==new['function']
        name=old['function']
        for key in old:
            x,y=old[key],new[key]
            if x==y:continue
            variants[name+'.'+key]+=1
            if key=='raxBefore' and name in unused_rax_before:continue # RAX is not an input in these signatures.
            if key=='raxAfter' and name in ('EncodePointer','timeGetTime'):continue # Independently checked above.
            if key=='arguments' and name=='DecodePointer':
                continue # Sole pointer argument is independently decoded above; other registers are not inputs.
            if key=='arguments' and name=='timeGetTime':continue # No arguments.
            if key=='arguments' and name=='EnterCriticalSection':
                assert x[0]==y[0] # One pointer argument; other registers are not inputs.
                continue
            if key=='stackArgumentSlots' and name=='GetCommandLineA':
                assert [{k:v for k,v in q.items()if k!='value'}for q in x]==[{k:v for k,v in q.items()if k!='value'}for q in y]
                continue # No arguments; still require the same stack slot addresses/readability.
            if key in ('outputBefore','outputAfter') and name=='QueryPerformanceCounter' or key=='outputAfter' and name=='GetSystemTimeAsFileTime':
                assert {k:v for k,v in x.items()if k!='hex'}=={k:v for k,v in y.items()if k!='hex'}
                assert len(bytes.fromhex(x['hex']))==len(bytes.fromhex(y['hex']))==8
                continue
            raise AssertionError((old['call'],name,key))
    return dict(all27027PriorAPIRecordsCompared=True,**left,allowedVarianceCounts=dict(variants),
                rawEvidenceModified=False,recursiveHistoricalModelsLoaded=False,wholeWindowsOracle=False)
