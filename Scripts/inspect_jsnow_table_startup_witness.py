#!/usr/bin/env python3
"""Bind the actual original constructor cursor, entry and reached table call.

This is bounded consistency evidence. A table cursor is not a count of verified
completed initializers, a whole-program Windows oracle or gameplay progress.
"""
import argparse
import json
from pathlib import Path
import struct
import check_jsnow_constructor_batch_model as core

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(); out=args.output.resolve(); out.relative_to(BASE); assert not out.exists()
    folder=BASE/'gta-registration-page-startup-v1'
    receipt=read(folder/'receipt.json'); core.verify_files(folder,receipt)
    assert receipt['status']=='ORIGINAL_GTA_REGISTRATION_PAGE_OBSERVED_NOT_GAMEPLAY' and not receipt.get('failure')
    investigation=read(BASE/'registration-page-progress-investigation-v1.json')
    core.verify_files(BASE,investigation)
    assert investigation['captureReceiptSHA256']==sha(folder/'receipt.json')
    result=receipt['result']; assert result==read(folder/'reentry.stdout')
    final=result['sliceSamples'][-1]
    assert final['ip']=='0x1412eede8' and result['resumeAddress']==final['ip']
    table_start,table_end,initializer=0x1419b0ed8,0x1419c0ac8,0x14194e08c
    assert final['registers'][7]==hex(table_end) and final['registers'][0]==hex(initializer)
    assert (table_end-table_start)%8==0
    stack=final['stackMemory']; assert stack['readable']
    raw_stack=bytes.fromhex(stack['hex']); assert len(raw_stack)==stack['bytes']
    sp=int(final['registers'][4],16); offset=sp-int(stack['address'],16)
    assert struct.unpack_from('<Q',raw_stack,offset)[0]==0x1412ea096
    windows=[]
    def visit(value,path):
        if isinstance(value,dict):
            if 'window'in value and isinstance(value['window'],dict):windows.append((path,value))
            for k,v in value.items():visit(v,path+'.'+k)
        elif isinstance(value,list):
            for i,v in enumerate(value):visit(v,path+f'[{i}]')
    visit(result['constructorIntakeAtStop'],'result.constructorIntakeAtStop')
    candidates=[]
    for offset in range(0,len(raw_stack)-15,8):
        cursor=struct.unpack_from('<Q',raw_stack,offset)[0]
        if not(table_start<=cursor<table_end and (cursor-table_start)%8==0):continue
        for path,item in windows:
            w=item['window'];lo=int(w['address'],16)
            if item['requestAdmitted'] and w['readable'] and lo<=cursor and cursor+8<=lo+w['bytes']:
                data=bytes.fromhex(w['hex']);assert len(data)==w['bytes']
                target=struct.unpack_from('<Q',data,cursor-lo)[0]
                candidates.append(dict(stackAddress=hex(int(stack['address'],16)+offset),cursor=hex(cursor),
                    sourceWindowPath=path,sourceWindowAddress=w['address'],target=hex(target),
                    followingStackWord=hex(struct.unpack_from('<Q',raw_stack,offset+8)[0])))
    leading_null=[]
    for path,item in windows:
        w=item['window'];lo=int(w['address'],16)
        if item['requestAdmitted'] and w['readable'] and lo<=table_start and table_start+8<=lo+w['bytes']:
            assert struct.unpack_from('<Q',bytes.fromhex(w['hex']),table_start-lo)[0]==0
            leading_null.append(path)
    assert leading_null
    matches=[c for c in candidates if c['target']==hex(initializer) and c['followingStackWord']=='0x141804ff4']
    assert len(matches)==1
    cursor=int(matches[0]['cursor'],16);locations=[matches[0]['stackAddress']]
    prepared=BASE/'gta-registration-page-code-v1/prepared'
    manifest=read(prepared/'manifest.json'); assert sha(prepared/'manifest.json')==receipt['manifestSHA256']
    call=manifest['operations'][str(0x12ea091)]
    assert call['bytes']==call['guardExpectedBytes']=='e8524d0000' and call['callTarget']==0x12eede8
    assert call['length']==5 and 0x140000000+0x12ea091+call['length']==0x1412ea096
    indirect=manifest['operations'][str(0x1804ff2)]
    assert indirect['bytes']==indirect['guardExpectedBytes']=='ffd0' and indirect['control']=='indirect-call' and indirect['length']==2
    for rva,target in [(0x1804fda,table_start),(0x1804fe1,table_end)]:
        op=manifest['operations'][str(rva)]
        assert op['ripRelative'] and 0x140000000+rva+op['length']+op['displacement']==target
    report=dict(status='ORIGINAL_CONSTRUCTOR_CURSOR_AND_REACHED_TABLE_CALL_CONSISTENT_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(folder/'receipt.json'),investigationSHA256=sha(BASE/'registration-page-progress-investigation-v1.json'),
        manifestSHA256=receipt['manifestSHA256'],tableStart=hex(table_start),tableEnd=hex(table_end),
        observedCursor=hex(cursor),zeroBasedCursorSlot=(cursor-table_start)//8,tableSlots=(table_end-table_start)//8,
        leadingNullSlotCaptured=True,leadingNullSourcePaths=leading_null,
        priorPreparedRangeStart=hex(table_start+8),priorPreparedRangeSlots=(table_end-table_start)//8-1,
        zeroBasedCursorInPriorPreparedRange=(cursor-table_start)//8-1,
        completedInitializersCountNotClaimed=True,percentGameCompletionNotClaimed=True,
        savedCursorAddresses=locations,capturedTableEntry=matches,allSavedTablePointerCandidates=candidates,
        selectedByOriginalTargetAndAdjacentLoopReturn=True,independentCallTraceNotClaimed=True,
        currentInitializer=hex(initializer),actualTableCall=hex(0x1412ea091),actualSavedReturn=hex(0x1412ea096),
        reachedOriginalRoutine=final['ip'],observedOutputPointer=final['registers'][2],observedSeed=final['registers'][8],
        wholeProgramWindowsOracle=False,completeInitialization=False,graphicsInitialized=False,gameFrameProduced=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False,
        sourceSHA256={'Scripts/inspect_jsnow_table_startup_witness.py':sha(__file__)})
    out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in('status','zeroBasedCursorSlot','tableSlots','currentInitializer','reachedOriginalRoutine')}))


if __name__=='__main__':main()
