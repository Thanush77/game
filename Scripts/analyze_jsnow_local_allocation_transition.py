#!/usr/bin/env python3
"""Check the observed allocation/stdio boundary, with no guest-state injection."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
from analyze_jsnow_spin_transition import lookup_prefix

def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def analyze(before,after,manifest):
    a,b=before['result'],after['result']
    assert before['status']==after['status']=='LOCAL_GTA_REACHED_HELPER_REPLAY_OBSERVED_NOT_GAMEPLAY'
    assert before['gameSHA256']==after['gameSHA256']==manifest['inputSHA256']
    assert a['status']==10 and a['resumeAddress']=='0x141802af8'
    assert b['status']==9 and b['resumeAddress']=='0x141808f4d' and b['missingFunction']=='GetFileType'
    assert b['missingLibrary']=='kernel32.dll' and not b['observationWallLimitReached']
    assert b['nativeInstructions']-a['nativeInstructions']==761
    assert a['sliceSamples'][:-1]==b['sliceSamples'][:-1]
    assert not b['interpreterInstructions'] and not b['apiTraceTruncated']
    arithmetic=[lookup_prefix(r,manifest['operations'])for r in [before,after]]
    allowed={26:{'outputAfter'},27:{'raxBefore'},29:{'outputAfter'},31:{'raxAfter'},32:{'raxBefore','raxAfter'},33:{'raxBefore'}}
    changes=[]
    assert len(a['apiTrace'])==84 and len(b['apiTrace'])==91 and b['apiCalls']==94
    for x,y in zip(a['apiTrace'],b['apiTrace'][:84]):
        number=x['call'];assert number==y['call']
        fields={k for k in x.keys()|y.keys()if x.get(k)!=y.get(k)}
        assert fields<=allowed.get(number,{'raxBefore'}if 35<=number<=62 else set())
        if 'outputAfter'in fields:
            assert {k:v for k,v in x['outputAfter'].items()if k!='hex'}=={k:v for k,v in y['outputAfter'].items()if k!='hex'}
        if fields:changes.append(dict(call=number,fields=sorted(fields)))
    calls=b['apiTrace'][84:]
    expected=[('HeapAlloc','0x141802b4d',['0x600000000010','0x0','0x28'],'0x72001480'),
        ('EnterCriticalSection','0x141809e69',['0x142f76728'],'0x72001480'),
        ('InitializeCriticalSectionAndSpinCount','0x141809f81',['0x72001480','0xfa0'],'0x1'),
        ('LeaveCriticalSection','0x141809f9a',['0x142f76728'],'0x1'),
        ('EnterCriticalSection','0x141809e69',['0x72001480'],'0x1'),
        ('HeapAlloc','0x141815eeb',['0x600000000010','0x8','0xb00'],'0x720014b0'),
        ('GetStartupInfoW','0x141808d7f',['0x7000ff10'],'0x72001fb0')]
    for call,(name,ip,args,value)in zip(calls,expected):
        assert call['function']==name and call['ip']==ip and call['handled']==1
        assert call['arguments'][:len(args)]==args and call['raxAfter']==value
        assert call['lastErrorBefore']==call['lastErrorAfter']==0
    aligned=lambda n:(n+15)&~15
    assert aligned(0x72001000+1144)==int(calls[0]['raxAfter'],16)
    assert aligned(int(calls[0]['raxAfter'],16)+40)==int(calls[5]['raxAfter'],16)
    lock=calls[2];assert lock['outputBefore']['readable'] and lock['outputAfter']['readable']
    assert lock['outputBefore']['bytes']==lock['outputAfter']['bytes']==40
    assert bytes.fromhex(lock['outputBefore']['hex'])==bytes(40)
    assert bytes.fromhex(lock['outputAfter']['hex'])==b'\xff'*12+bytes(28)
    snapshot=b['sliceSamples'][-1];regs=[int(n,16)for n in snapshot['registers']]
    assert regs[0]==regs[1]==regs[6]==0xfedc0001 and regs[7]==1
    assert regs[3]==0x720014b0+0x58 and regs[4]==0x7000feb8
    assert snapshot['xmm']==a['sliceSamples'][-1]['xmm']
    frame=snapshot['stackMemory'];raw=bytes.fromhex(frame['hex']);offset=regs[4]-int(frame['address'],16)
    assert frame['readable'] and int.from_bytes(raw[offset:offset+8],'little')==0x141808f53
    op=manifest['operations'][str(0x1808f4d)];entry=manifest['imports'][str(op['importSlot'])]
    assert entry['library']=='kernel32.dll' and entry['name']=='GetFileType'
    assert op['bytes']==op['guardExpectedBytes']=='ff15f1b10c00'
    assert b['stopTarget']==hex(0x7fff00000000+entry['function'])
    code=b['finalCodeObservation']['imageProbes'][-1]
    assert code['address']==b['resumeAddress'] and code['readable'] and code['bytes']==32
    assert code['hex'].startswith(op['bytes'])
    std=manifest['operations'][str(0x1808f37)]
    assert manifest['imports'][str(std['importSlot'])]['name']=='GetStdHandle'
    return dict(status='LOCAL_GTA_ALLOCATIONS_AND_REACHED_STDIO_TYPE_QUERY_EXPLAINED_NOT_GAMEPLAY',
        apiPrefixRecordsCompared=84,clockAndLookupArithmetic=arithmetic,explainedClockDifferences=changes,
        newlyObservedBackendCalls=7,newHeapAllocationSizes=[40,2816],newCriticalObjectBytes=40,
        heapAlignmentAndCallReturnsChecked=True,criticalObjectCapturedBeforeAndAfter=True,
        finalOutputHandleAndDescriptorPointerChecked=True,originalReturnTokenChecked=True,
        nativeBudgetDelta=761,backendTraceRecords=91,coreApiDispatches=94,
        untracedDispatchExplanation='Two core GetStdHandle calls and the GetFileType rejection before backend invocation',
        allFinalRegistersIndependentlyDerived=False,completeMemoryHistoryAvailable=False,
        isolatedPerformanceBenchmark=False,independentWindowsOracle=False,
        startupComplete=False,graphicsInitialized=False,gameplayQualified=False,phoneUsed=False)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for n in ['before','after','prepared','output']:parser.add_argument('--'+n,type=Path,required=True)
    args=parser.parse_args();before,after=read(args.before),read(args.after);mp=args.prepared/'manifest.json';manifest=read(mp)
    assert sha(mp)==after['manifestSHA256'];report=analyze(before,after,manifest)
    rejected=[]
    for name in ['allocationSize','outputHandle','missingFunction']:
        changed=copy.deepcopy(after)
        if name=='allocationSize':changed['result']['apiTrace'][84]['arguments'][2]='0x29'
        elif name=='outputHandle':changed['result']['sliceSamples'][-1]['registers'][1]='0x1'
        else:changed['result']['missingFunction']='WriteFile'
        try:analyze(before,changed,manifest)
        except AssertionError:rejected.append(name)
        else:raise AssertionError('Changed evidence accepted: '+name)
    report.update(beforeReceiptSHA256=sha(args.before),afterReceiptSHA256=sha(args.after),
        manifestSHA256=sha(mp),changedEvidenceRejected=rejected,sourceSHA256=sha(__file__))
    with args.output.open('x')as stream:stream.write(json.dumps(report,indent=2)+'\n')
    print(report['status'])

if __name__=='__main__':main()
