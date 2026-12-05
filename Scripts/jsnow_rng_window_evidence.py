"""Measured original partial-table state justifying a bounded observation change."""
import struct
import check_jsnow_constructor_batch_model as core

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
CAPTURE=BASE/'gta-rng-table-startup-v1'


def model(m):
    r=m['receipt'];d=r['result'];f=d['sliceSamples'][-1]
    assert r['status']=='ORIGINAL_GTA_RNG_TABLE_OBSERVED_NOT_GAMEPLAY' and not r.get('failure')
    assert (r['instructionCeiling'],r['nativeWallSeconds'],r['processDeadlineSeconds'],r['targetFollowupInstructions'])==(18000000000,1485,1500,1000000)
    assert r['comparison']['all989PriorAPIRecordsComparedAccordingToSignatures']
    assert r['compiledRuntimeSourceSHA256']==m['before']['compiledRuntimeSourceSHA256']
    assert r['hostSHA256']==m['binarySHA256'] and r['harnessSHA256']==m['harnessSHA256']
    assert d['status']==5 and not d['observationWallLimitReached'] and not d['apiTraceTruncated'] and not d['interpreterInstructions']
    assert d['nativeInstructions']-d['targetInstructions']==d['followupInstructionLimit']==1000000
    assert d['nativeInstructions']<=r['instructionCeiling'] and f['instructions']==d['nativeInstructions']
    assert f['ip']==d['resumeAddress']=='0x1418087aa'
    assert m['before']['result']['resumeAddress']=='0x1412eede8'
    prior=m['before']['result']['sliceSamples'][-1]
    assert prior['registers'][8]=='0x1' and prior['registers'][2]=='0x142bef450'
    tail=d['apiTrace'][989:];assert tail and len(tail)%3==0
    lookup=d['apiTrace'][35]
    assert lookup['call']==36 and lookup['function']=='GetProcAddress' and lookup['handled']==1
    assert lookup['inputString']['hex']=='466c7347657456616c756500' and lookup['inputString']['terminated']
    for offset in range(0,len(tail),3):
        triple=tail[offset:offset+3]
        assert [c['function']for c in triple]==['GetLastError','FlsGetValue','SetLastError']
        for k,c in enumerate(triple):
            assert c['call']==990+offset+k and c['handled']==1
            assert c['lastErrorBeforeReadable'] and c['lastErrorAfterReadable'] and c['lastErrorBefore']==c['lastErrorAfter']==0
        assert triple[0]['raxAfter']=='0x0'
        assert triple[1]['arguments'][0]=='0x1' and triple[1]['raxAfter']=='0x72001000'
        assert triple[1]['target']==lookup['raxAfter'] and triple[1]['nativeLookupCall']==36
        assert triple[1]['nameSource']=='observedGetProcAddress' and triple[1]['nativeModule']==lookup['arguments'][0]
        assert triple[2]['arguments'][0]=='0x0' and triple[2]['raxAfter']==triple[2]['raxBefore']
    getters=len(tail)//3;assert (getters-1)%2==0
    words=(getters-1)//2;assert 0<words<4096 and int(f['registers'][7],16)==words
    assert f['registers'][6]==prior['registers'][2]
    state=1
    for _ in range(words):
        state=(214013*state+2531011)&0xffffffff;high=(state>>16)&0x7fff
        state=(214013*state+2531011)&0xffffffff;low=(state>>16)&0x7fff
    assert int(f['registers'][0],16)==high<<16|low
    assert int(f['registers'][3],16)==high<<16 and int(f['registers'][1],16)==low
    stack=f['stackMemory'];assert stack['readable']
    raw=bytes.fromhex(stack['hex']);offset=int(f['registers'][4],16)-int(stack['address'],16)
    assert 0<=offset<=len(raw)-8 and struct.unpack_from('<Q',raw,offset)[0]==high<<16
    assert d['apiCalls']-m['before']['result']['apiCalls']==len(tail)
    assert m['newFollowup']==2000000 and d['targetInstructions']+m['newFollowup']<=r['instructionCeiling']
    return dict(observedCompletedLoopIterations=words,totalLoopIterations=4096,
        remainingLoopIterations=4096-words,actualAdditionalCalls=len(tail),completedThreadGetterCalls=getters,
        expectedLastWord=hex(high<<16|low),observedLastWord=f['registers'][0],
        independentUnsignedRecurrenceMatchesRegisters=True,fullOutputTableBytesSampled=False,
        previousFollowup=1000000,followup=2000000,globalAndWallBoundsUnchanged=True,
        reason='The actual1M observation ends after2851of4096seeded-table iterations; complete this known loop and inspect its real successor.',
        gameFrameProduced=False,phoneUsed=False)


def load_data():
    r=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,r)
    before_dir=BASE/'gta-registration-page-startup-v1'
    before=read(before_dir/'receipt.json');core.verify_files(before_dir,before)
    assert r['result']==read(CAPTURE/'reentry.stdout')
    assert r['previousStartupReceiptSHA256']==sha(before_dir/'receipt.json')
    qdir=BASE/'rng-table-qualified-v3';q=read(qdir/'receipt.json');core.verify_files(qdir,q)
    assert q['status']=='MATCHED_RNG_TABLE_PAGE_AND_ORIGINAL_ROUTINE_QUALIFIED_NOT_GAMEPLAY'
    assert r['rngTableQualificationSHA256']==sha(qdir/'receipt.json')
    return dict(receipt=r,before=before,binarySHA256=sha(CAPTURE/'owned-startup'),
        harnessSHA256=sha(CAPTURE/'OwnedStartupConsumer.c'),newFollowup=2000000)
