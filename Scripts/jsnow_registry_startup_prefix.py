"""Typed extension of the retained prefix through two observed registry opens.

No event renumbering, trace projection or new successful game/API response. The
known-API validator handles its original records; the registry rows have their
own contract. Counts identify this captured prefix, not a future game sequence.
"""
from collections import Counter
import check_jsnow_constructor_batch_model as core
from audit_jsnow_known_api_tail import model
from jsnow_current_startup_prefix import compare as previous_compare

FIRST, END = 33421, 33446
REGISTRY_ROWS = (33421, 33423)
COUNTS = dict(RegOpenKeyExW=2,InitializeCriticalSectionAndSpinCount=2,
              EnterCriticalSection=3,DecodePointer=6,HeapSize=3,
              EncodePointer=6,LeaveCriticalSection=3)
AUDIT = core.BASE/'registry-progress-audit-v1.json'


def validate(raw, manifest):
    trace=raw['apiTrace'];assert len(trace)>=END and not raw['apiTraceTruncated']
    assert dict(Counter(c['function']for c in trace[FIRST:END]))==COUNTS
    registry=[]
    for index in REGISTRY_ROWS:
        c=trace[index]
        assert c['call']==index+1 and c['function']=='RegOpenKeyExW'
        assert c['library']=='advapi32.dll' and c['handled']==1
        assert c['ip']=='0x14184cbfe' and c['nameSource']=='import'
        assert c['nativeLookupCall']==0 and c['nativeModule']=='0x0'
        assert c['arguments']==['0xffffffff80000002','0x141bf0880','0x0','0x20019']
        assert c['raxAfter']=='0x2'
        assert c['lastErrorBeforeReadable'] and c['lastErrorAfterReadable']
        assert c['lastErrorBefore']==c['lastErrorAfter']==0
        slots=c['stackArgumentSlots'];assert [s['position']for s in slots]==[5,6]
        for s in slots:
            assert s['readable'] and not s['overflow']
            assert int(s['address'],16)==int(c['stackPointer'],16)+s['position']*8
        assert slots[0]['value']=='0x7000feb0'
        op=manifest['operations'][str(int(c['ip'],16)-0x140000000)]
        entry=manifest['imports'][str(op['importSlot'])]
        assert (entry['library'],entry['name'])==('advapi32.dll','RegOpenKeyExW')
        assert int(c['target'],16)==0x7fff00000000+entry['function']
        assert op['bytes']==op['guardExpectedBytes']
        # The old observer does not capture registry PHKEY outputs. Do not
        # interpret its empty output window as a witnessed zero-handle write.
        assert c['outputBefore']==c['outputAfter']==dict(address='0x0',bytes=0,readable=False,hex='')
        registry.append(dict(call=c['call'],result=2,outputPointer=slots[0]['value'],
                             outputWriteCaptured=False,inlineKeyContentsCaptured=False))
    proofs=[]
    for start,end in ((33422,33423),(33424,END)):
        counts=dict(Counter(c['function']for c in trace[start:end]))
        check,_=model(start,counts)
        proof=check(dict(raw,apiTrace=trace[:end]),manifest)
        proofs.append(proof)
        for c in trace[start:end]:
            op=manifest['operations'][str(int(c['ip'],16)-0x140000000)]
            entry=manifest['imports'][str(op['importSlot'])]
            assert (c['library'],c['function'])==(entry['library'],entry['name'])
            assert int(c['target'],16)==0x7fff00000000+entry['function']
    return dict(records=END-FIRST,functionCounts=COUNTS,registry=registry,
                knownContractProofs=proofs,rawEvidenceModified=False,wholeWindowsOracle=False)


def compare(before,after,manifest):
    assert len(before['apiTrace'])==END and len(after['apiTrace'])>=END
    prefix=lambda raw,n:dict(raw,apiTrace=raw['apiTrace'][:n])
    retained=previous_compare(prefix(before,FIRST),prefix(after,FIRST),manifest)
    proofs=[validate(r,manifest)for r in(before,after)];assert proofs[0]==proofs[1]
    for index in REGISTRY_ROWS:
        a,b=before['apiTrace'][index],after['apiTrace'][index]
        for key in set(a)-{'raxBefore','stackArgumentSlots'}:assert a[key]==b[key],(index,key)
        for slot in (0,1):
            for key in set(a['stackArgumentSlots'][slot])-({'value'}if slot==1 else set()):
                assert a['stackArgumentSlots'][slot][key]==b['stackArgumentSlots'][slot][key]
    for start,end in ((33422,33423),(33424,END)):
        counts=dict(Counter(c['function']for c in before['apiTrace'][start:end]))
        _,check=model(start,counts);check(prefix(before,end),prefix(after,end),manifest)
    return dict(allPriorAPIRecordsCompared=True,priorAPIRecordsCompared=END,
                retainedPrefixProof=retained,registryExtensionProof=proofs[0],
                newAPITailIndependentlyAudited=False,wholeWindowsOracle=False)
