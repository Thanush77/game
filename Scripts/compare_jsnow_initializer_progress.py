"""Compare the actual startup prefix after adding captured initializer coverage.

Terminal state is allowed to advance, not conditioned to the old terminal state.
The same two DecodePointer inputs and carried EncodePointer result are proved
before the existing strict comparison checks every prior API record and sample.
"""
import copy
from compare_jsnow_pointer_encoding import compare_prefix as pointer_prefix,rol17

def compare_prefix(before,after,manifest):
    assert before['ownerCPUProfile']==after['ownerCPUProfile']
    for name in ('ownerHeapWordReads','ownerPrimaryModulePath','ownerRawCommandLine','ownerSelectedExtraArguments',
                 'ownerEnvironment','ownerEnvironmentUTF16Hex','ownerAnsiCodePage','explicitOwnerNlsProfile',
                 'instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions'):
        assert before[name]==after[name],name
    assert after['originalEntryRestarted']and not after['guestCheckpointRestored']
    assert not after['originalGuestInstructionsSkipped']and not after['originalGamePatched']
    left,right=copy.deepcopy(before),copy.deepcopy(after);proofs=[]
    for record in (left,right):
        trace=record['result']['apiTrace'];assert len(trace)>=223
        seed=int(trace[30]['raxAfter'],16);allocation=trace[212]
        assert allocation['function']=='HeapAlloc'and allocation['handled']==1 and allocation['raxAfter']=='0x72002260'
        for number,ip in ((218,'0x1417f7ffd'),(219,'0x1417f800d')):
            call=trace[number-1];assert call['call']==number and call['function']=='DecodePointer'and call['ip']==ip
            assert call['handled']==1 and call['raxAfter']==allocation['raxAfter']
            assert int(call['arguments'][0],16)==seed^rol17(int(allocation['raxAfter'],16))
            op=manifest['operations'][str(int(ip,16)-0x140000000)]
            assert op['bytes']==op['guardExpectedBytes']and manifest['imports'][str(op['importSlot'])]['name']=='DecodePointer'
            assert call['lastErrorBefore']==call['lastErrorAfter']==0
        assert trace[221]['function']=='EncodePointer'and trace[221]['call']==222
        assert trace[221]['raxBefore']==trace[220]['raxAfter']
        proofs.append(dict(decodeCalls=[218,219],decodedAllocation='0x72002260',carriedEncodeResultCall=222))
    for i in (217,218):right['result']['apiTrace'][i]['arguments'][0]=left['result']['apiTrace'][i]['arguments'][0]
    right['result']['apiTrace'][221]['raxBefore']=left['result']['apiTrace'][221]['raxBefore']
    result=pointer_prefix(left,right,manifest)
    assert result['backendPrefixRecordsCompared']==223
    result['additionalLatePointerRelationships']=proofs
    result['terminalStateComparedAsEqual']=False
    return result
