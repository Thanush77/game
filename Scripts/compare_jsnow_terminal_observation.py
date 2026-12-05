"""Compare identical CPU-profile runs while proving process-specific fields.

This adds only two actual DecodePointer input relationships, one carried
EncodePointer result, the terminal captured QPC word and saved cookie witnesses.
Every other trace field and final state is checked. Raw evidence is never edited.
"""
import copy
from analyze_jsnow_spin_transition import lookup_prefix
from compare_jsnow_pointer_encoding import compare_prefix as pointer_prefix, rol17


def compare(before,after,manifest):
    assert before['ownerCPUProfile']==after['ownerCPUProfile']
    for name in ('ownerHeapWordReads','ownerPrimaryModulePath','ownerRawCommandLine','ownerSelectedExtraArguments',
                 'ownerEnvironment','ownerEnvironmentUTF16Hex','ownerAnsiCodePage','explicitOwnerNlsProfile',
                 'instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions'):
        assert before[name]==after[name],name
    assert after['originalEntryRestarted'] and not after['guestCheckpointRestored']
    assert not after['originalGuestInstructionsSkipped'] and not after['originalGamePatched']
    left,right=copy.deepcopy(before),copy.deepcopy(after)
    a,b=left['result'],right['result']
    assert a['status']==b['status']==6 and a['resumeAddress']==b['resumeAddress']=='0x141804ff2'
    assert a['stopTarget']==b['stopTarget']=='0x14194df54'
    assert len(a['apiTrace'])==len(b['apiTrace'])==223
    assert len(a['sliceSamples'])==len(b['sliceSamples'])
    proofs=[]
    for record in (left,right):
        result=record['result'];trace=result['apiTrace'];seed=int(trace[30]['raxAfter'],16)
        allocation=trace[212];assert allocation['function']=='HeapAlloc' and allocation['handled']==1
        decoded=int(allocation['raxAfter'],16);assert decoded==0x72002260
        for number,ip in ((218,'0x1417f7ffd'),(219,'0x1417f800d')):
            call=trace[number-1]
            assert call['call']==number and call['function']=='DecodePointer' and call['ip']==ip and call['handled']==1
            op=manifest['operations'][str(int(ip,16)-0x140000000)]
            assert op['bytes']==op['guardExpectedBytes'] and manifest['imports'][str(op['importSlot'])]['name']=='DecodePointer'
            assert int(call['arguments'][0],16)==seed^rol17(decoded)
            assert int(call['raxAfter'],16)==decoded and call['lastErrorBefore']==call['lastErrorAfter']==0
        carried=trace[221];assert carried['function']=='EncodePointer' and carried['call']==222
        assert carried['raxBefore']==trace[220]['raxAfter']
        qpc=trace[28];assert qpc['function']=='QueryPerformanceCounter' and qpc['handled']==1
        clock=qpc['outputAfter'];assert clock['readable'] and clock['bytes']==8 and clock['address']=='0x7000ffc0'
        for sample in (result['sliceSamples'][-1],result['finalCodeObservation']):
            memory=sample['stackMemory'];assert memory['readable']
            data=bytes.fromhex(memory['hex']);assert len(data)==memory['bytes']
            offset=0x7000ffc0-int(memory['address'],16)
            assert 0<=offset<=len(data)-8 and data[offset:offset+8]==bytes.fromhex(clock['hex'])
        cookie=int(lookup_prefix(record,manifest['operations'])['cookie'],16)
        cells=result['textCookieWitnessesAtStop'];assert len(cells)==3
        for address,value in ((0x141e7d680,cookie),(0x7000feb8,cookie^0x7000fe80)):
            cell=next(c for c in cells if c['address']==hex(address))
            assert cell['readable'] and cell['bytes']==8 and int.from_bytes(bytes.fromhex(cell['hex']),'little')==value
        proofs.append(dict(decodeCalls=[218,219],decodedAllocation=hex(decoded),carriedEncodingCall=222,
            finalClockAddress='0x7000ffc0',finalClockMatchesCapturedCall=29,
            cookieWitnessAddresses=['0x141e7d680','0x7000feb8']))
    for index in (217,218):b['apiTrace'][index]['arguments'][0]=a['apiTrace'][index]['arguments'][0]
    b['apiTrace'][221]['raxBefore']=a['apiTrace'][221]['raxBefore']
    # Older comparator separately proves all EncodePointer outputs and clock
    # arithmetic. It checks every API field and all pre-terminal samples.
    prefix=pointer_prefix(left,right,manifest)
    for sample_old,sample_new in ((a['sliceSamples'][-1],b['sliceSamples'][-1]),
                                  (a['finalCodeObservation'],b['finalCodeObservation'])):
        old_memory,new_memory=sample_old['stackMemory'],sample_new['stackMemory']
        offset=0x7000ffc0-int(new_memory['address'],16)
        old_offset=0x7000ffc0-int(old_memory['address'],16)
        raw=bytearray.fromhex(new_memory['hex']);old_raw=bytes.fromhex(old_memory['hex'])
        raw[offset:offset+8]=old_raw[old_offset:old_offset+8];new_memory['hex']=raw.hex()
        assert sample_old==sample_new,'terminal snapshot'
    for index in (0,1):
        b['textCookieWitnessesAtStop'][index]['hex']=a['textCookieWitnessesAtStop'][index]['hex']
    assert a['textCookieWitnessesAtStop']==b['textCookieWitnessesAtStop']
    separately_checked={'apiTrace','sliceSamples','finalCodeObservation','textCookieWitnessesAtStop'}
    assert {k:v for k,v in a.items()if k not in separately_checked}=={k:v for k,v in b.items()if k not in separately_checked}
    return dict(prefixComparison=prefix,terminalRelationships=proofs,all223RecordsCompared=True,
        sameOriginalBoundary=True,nativeBudgetDelta=0,apiDispatchDelta=0,
        allTerminalRegistersFlagsMemoryAndCodeProbesCompared=True,rawEvidenceModified=False,
        windowsExecutionOracle=False)
