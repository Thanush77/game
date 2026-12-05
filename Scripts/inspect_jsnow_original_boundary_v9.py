#!/usr/bin/env python3
"""Inspect the actual nested-call handoff and record missing live dependencies."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import check_jsnow_constructor_batch_model as core

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
CAPTURE=BASE/'gta-object-reset-startup-v2-awake-retry'
PREPARED=BASE/'gta-object-reset-code-v2'
BEFORE=BASE/'gta-unpack-high-startup-v1'
START,LENGTH=0x19f2a4,112


def memory_views(value,path='result'):
    if isinstance(value,dict):
        if {'address','bytes','readable','hex'}<=value.keys()and value['readable']:
            yield path,value
        for key,item in value.items():
            if isinstance(item,(dict,list)):yield from memory_views(item,path+'.'+key)
    elif isinstance(value,list):
        for i,item in enumerate(value):
            if isinstance(item,(dict,list)):yield from memory_views(item,path+'['+str(i)+']')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    out=p.parse_args().output.resolve();out.relative_to(BASE);assert not out.exists()
    receipt=read(CAPTURE/'receipt.json');core.verify_files(CAPTURE,receipt)
    old=read(BEFORE/'receipt.json');core.verify_files(BEFORE,old)
    assert receipt['status']=='ORIGINAL_GTA_OBJECT_RESET_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert receipt['comparison']['all27027PriorAPIRecordsCompared'] and receipt['comparison']['reusedBuildCommandViewDisclosed']
    raw=receipt['result'];assert raw==read(CAPTURE/'reentry.stdout')
    assert receipt['nativeBudgetDelta']==12 and receipt['apiDispatchDelta']==0
    assert raw['status']==10 and raw['resumeAddress']==raw['stopTarget']==hex(START+0x140000000)
    assert len(raw['apiTrace'])==27027 and all(c['handled']for c in raw['apiTrace'])
    assert not raw['observationWallLimitReached'] and not raw['apiTraceTruncated'] and not raw['interpreterInstructions']
    assert receipt['originalEntryRestarted'] and not receipt['guestCheckpointRestored'] and receipt['originalGuestInstructionsSkipped']==0
    assert receipt['compiledRuntimeSourceSHA256']==old['compiledRuntimeSourceSHA256']
    final=raw['sliceSamples'][-1];regs=final['registers']
    assert regs[:5]==['0x0','0x141fe5cc8','0x0','0x141fe5cb0','0x7000fed8']
    stack=final['stackMemory'];assert stack['readable']
    def word(at):
        offset=at-int(stack['address'],16);data=bytes.fromhex(stack['hex'])
        assert 0<=offset<=len(data)-8;return struct.unpack_from('<Q',data,offset)[0]
    sp=int(regs[4],16)
    assert word(sp)==0x140433138 and word(sp+40)==0x141fe5cb0 and word(sp+48)==0x14042e738
    views=list(memory_views(raw));prior_views=list(memory_views(old['result']))
    def object_bytes(windows):
        w=next(w for _,w in windows if w['address']=='0x141fe5cb0'and w['bytes']==256)
        return bytes.fromhex(w['hex'])
    before,after=object_bytes(prior_views),object_bytes(views)
    expected=bytearray(before);expected[8:20]=bytes(12);expected[76]=0
    assert bytes(expected)==after
    # These fields were zero before the call, so equal snapshots alone do not
    # independently witness a write or complete constructor initialization.
    assert before==after
    page=next(v for v in raw['postStopCodeBand']['pages']if int(v['first']['address'],16)<=START+0x140000000<int(v['first']['address'],16)+v['first']['bytes'])
    assert raw['postStopCodeBandCPUResultAndSnapshotUnchanged'] and page['requestAdmitted'] and page['first']==page['second']
    window=page['first'];offset=START+0x140000000-int(window['address'],16)
    data=bytes.fromhex(window['hex'])[offset:offset+LENGTH];assert len(data)==LENGTH
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    decoded=json.loads(subprocess.check_output([str(decoder),data.hex()],text=True))['operations']
    manifest=read(PREPARED/'prepared/manifest.json');at=START;instructions=[];calls=[];references=[]
    for op in decoded:
        instructions.append(dict(rva=at,bytes=data[at-START:at-START+op['length']].hex(),decoded=op))
        if op['opcode']==232:
            target=at+op['length']+op['displacement'];assert str(target)not in manifest['operations']
            calls.append(dict(sourceRVA=at,targetRVA=target,alreadyPrepared=False))
        if op.get('ripRelative'):
            target=at+op['length']+op['displacement']
            references.append(dict(sourceRVA=at,targetRVA=target,bytes=4 if op['opcode']==0x110 else 8))
        at+=op['length']
    assert at==START+LENGTH and len(instructions)==27 and decoded[-1]['opcode']==195
    assert [(c['sourceRVA'],c['targetRVA'])for c in calls]==[(0x19f2c3,0x1d45ac),(0x19f2d2,0x13047d0)]
    assert [v['targetRVA']for v in references]==[0x19c4e98,0x19c4e78,0x2c528b0,0x2c528b8,0x2c528c0,0x2c528c8,0x2c528d0]
    observed={}
    for target,size in [(0x1d45ac,16),(0x13047d0,16),(0x19c4e98,4),(0x19c4e78,4),(0x2c528b0,40)]:
        absolute=0x140000000+target;found=[]
        for path,w in views:
            lo=int(w['address'],16)
            if lo<=absolute and absolute+size<=lo+w['bytes']:
                offset=absolute-lo;found.append(dict(path=path,address=w['address'],bytes=w['bytes'],
                                                    selectedHex=w['hex'][offset*2:(offset+size)*2]))
        observed[hex(absolute)]=found
    assert not observed['0x1401d45ac'] and len(observed['0x1413047d0'])==1
    assert all(not observed[hex(0x140000000+x)]for x in (0x19c4e98,0x19c4e78,0x2c528b0))
    requests=[dict(rva=0x1d4000,bytes=4096,purpose='first direct callee'),
              dict(rva=0x1304000,bytes=4096,purpose='conditional direct callee'),
              dict(rva=0x19c4e98,bytes=4,purpose='EDX==0 scalar float input'),
              dict(rva=0x19c4e78,bytes=4,purpose='EDX!=0 scalar float input'),
              dict(rva=0x2c528b0,bytes=40,purpose='five original 64-bit template values')]
    plan=dict(schema='jsnow.next-original-boundary-read-only-request/1',requests=requests,copiesEach=2,
              totalRequestedBytes=2*sum(v['bytes']for v in requests),
              executeOrChangeGuestState=False,preparedEntryRootsChanged=False,
              requirePairedCopiesAndUnchangedCPUSnapshot=True,collectorImplementedForThisPlan=False)
    assert plan['totalRequestedBytes']==16480
    report=dict(status='ACTUAL_NESTED_CONSTRUCTOR_HANDOFF_AND_MISSING_DEPENDENCIES_INSPECTED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(CAPTURE/'receipt.json'),previousReceiptSHA256=sha(BEFORE/'receipt.json'),
        sourceSHA256={'Scripts/inspect_jsnow_original_boundary_v9.py':sha(__file__)},decoderSHA256=sha(decoder),
        nativeBudgetUnits=raw['nativeInstructions'],apiDispatches=raw['apiCalls'],traceRecords=len(raw['apiTrace']),
        nativeBudgetDelta=12,apiDispatchDelta=0,all27027PriorRecordsCompared=True,
        finalAddress=raw['resumeAddress'],finalRegisters=regs,finalFlags=final['flags'],
        handoff=dict(objectPlus24=regs[1],secondArgument=regs[2],stackPointer=regs[4],
                     nestedReturn=hex(word(sp)),savedRBX=hex(word(sp+40)),outerReturn=hex(word(sp+48))),
        objectWindowBeforeHex=before.hex(),objectWindowAfterHex=after.hex(),
        expectedIdempotentPrefixConsistent=True,objectBytesChanged=False,writesIndependentlyWitnessed=False,
        parentConstructorCompleted=False,matchedRoutineBytes=data.hex(),matchedRoutineLength=LENGTH,
        decodedInstructions=instructions,originalCallReferences=calls,originalDataReferences=references,
        retainedDependencyCaptures=observed,readOnlyDependencyPlan=plan,
        rankedRequirements=[
            'Collect the five exact live ranges in paired read-only copies before trusting external constants or either callee.',
            'Qualify the 112-byte wrapper first-call handoff with controlled scalar loads, flags, original guards and rejected accesses.',
            'Determine and independently qualify the actual callees and AL-controlled branch; do not substitute a return value.',
            'Restart original entry with justified coverage and compare the whole prior prefix before claiming further startup progress.',
            'Complete original initialization, graphics and first scene before playable Telegram packaging, phone deployment and performance tests.'],
        nextBehaviorSufficientlyEstablishedForFullImplementation=False,
        noNewRuntimeAPIJustified=True,wholeWindowsOracle=False,startupComplete=False,
        graphicsInitialized=False,gameFrameProduced=False,phoneUsed=False,
        fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ('status','nativeBudgetDelta','apiDispatchDelta','finalAddress')}))


if __name__=='__main__':main()
