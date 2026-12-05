"""Strict established-prefix comparison around the reached Mac VM allowance change."""
import copy
from pathlib import Path
from compare_jsnow_pool_observation import compare_prefix as pool_prefix
from compare_jsnow_pointer_encoding import rol17
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def third_callback(record,manifest):
    trace=record['result']['apiTrace'];assert len(trace)>=264
    seed=int(trace[30]['raxAfter'],16);calls=trace[257:264]
    names=['EnterCriticalSection','DecodePointer','DecodePointer','HeapSize','EncodePointer','EncodePointer','LeaveCriticalSection']
    ips=['0x141809e69','0x1417f7ffd','0x1417f800d','0x141803612','0x1417f809b','0x1417f80a8','0x14180a025']
    for i,(c,name,ip)in enumerate(zip(calls,names,ips,strict=True)):
        assert c['call']==258+i and c['function']==name and c['ip']==ip and c['handled']==1
        assert c['library']=='kernel32.dll'and c['nameSource']=='import'
        assert c['lastErrorBeforeReadable']and c['lastErrorAfterReadable']and c['lastErrorBefore']==c['lastErrorAfter']==0
        op=manifest['operations'][str(int(ip,16)-0x140000000)]
        assert op['bytes']==op['guardExpectedBytes']and manifest['imports'][str(op['importSlot'])]['name']==name
    assert calls[0]['raxBefore']==calls[0]['raxAfter']=='0x141f1f520'
    for i,address in ((1,0x72002260),(2,0x72002280)):
        assert int(calls[i]['arguments'][0],16)==seed^rol17(address)and int(calls[i]['raxAfter'],16)==address
        assert calls[i]['raxBefore']==calls[i-1]['raxAfter']
    for i,address in ((4,0x141998bc4),(5,0x72002288)):
        assert int(calls[i]['arguments'][0],16)==address and int(calls[i]['raxAfter'],16)==seed^rol17(address)
    assert calls[5]['raxBefore']==calls[4]['raxAfter']
    return dict(firstCall=258,callback='0x141998bc4',oldEnd='0x72002280',newEnd='0x72002288',seedCall=31)

def compare_prefix(baseline,anchor,foundation,oldpool,before,after,manifest):
    assert before['result']['status']==3 and before['result']['resumeAddress']=='0x1412e51ea'
    assert after['guestVMProfile']==dict(name='mac-startup-2g',defaultBytes=0x40000000,bytes=0x80000000,
        macOnly=True,phoneProfileChanged=False,allocationAlgorithmChanged=False)
    assert after['runtimeCSourcesUnchanged']and after['compilerUnchanged']and after['preparedDispatchUnchanged']
    command=next(c for c in after['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup')
    assert command.count('-DJN_PREPARED_MAC_STARTUP_VM_2G=1')==1
    old_command=next(c for c in before['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup')
    assert '-DJN_PREPARED_MAC_STARTUP_VM_2G=1'not in old_command
    result=pool_prefix(baseline,anchor,foundation,oldpool,after,manifest)
    assert before['result']['targetInstructions']==after['result']['targetInstructions']
    assert after['result']['nativeInstructions']>before['result']['nativeInstructions']
    assert after['result']['apiCalls']>before['result']['apiCalls']
    proofs=[third_callback(r,manifest)for r in (before,after)]
    left=copy.deepcopy(before['result']['apiTrace'][257:264]);right=copy.deepcopy(after['result']['apiTrace'][257:264])
    for index in (1,2):right[index]['arguments'][0]=left[index]['arguments'][0]
    for index in (4,5):right[index]['raxAfter']=left[index]['raxAfter']
    right[5]['raxBefore']=left[5]['raxBefore'];assert left==right
    a,b=before['result']['apiTrace'][264],after['result']['apiTrace'][264]
    assert a['function']==b['function']=='VirtualAlloc'and a['arguments']==b['arguments']==['0x0','0xac01000','0x3000','0x4']
    assert a['raxAfter']=='0x0'and a['lastErrorAfter']==8
    assert b['raxAfter']=='0x303db20000'and b['lastErrorAfter']==0
    reduced=copy.deepcopy(b);reduced['raxAfter']=a['raxAfter'];reduced['lastErrorAfter']=a['lastErrorAfter'];assert a==reduced
    allocations=after['result']['virtualMemoryAtStop']['observedAllocations']
    v=next(a for a in allocations if a['call']==265)
    assert v['address']=='0x303db20000'and v['requestedBytes']==0xac01000
    assert v['queries']==[
        dict(valid=True,base='0x303db20000',allocation='0x303db20000',bytes=0xac00000,initial=4,state=0x1000,protection=4,type=0x20000),
        dict(valid=True,base='0x3048720000',allocation='0x303db20000',bytes=4096,initial=4,state=0x1000,protection=1,type=0x20000)]
    protect=after['result']['apiTrace'][265]
    assert protect['call']==266 and protect['function']=='VirtualProtect'and protect['ip']=='0x1412e9c8d'
    assert protect['handled']==1 and protect['arguments']==['0x3048720000','0x1000','0x1',hex(int(b['stackPointer'],16)+64)]
    assert protect['raxAfter']=='0x1'and protect['outputAfter']==dict(address=hex(int(b['stackPointer'],16)+64),bytes=4,readable=True,hex='04000000')
    return dict(poolPrefix=result,backendPrefixRecordsCompared=264,newThirdCallbackRelationships=proofs,
        changedAllocationRecord=265,onlyAllocationReturnAndLastErrorChanged=True,
        successfulAllocationAndNOACCESSTailObserved=True,rawEvidenceModified=False,terminalStateComparedAsEqual=False)
