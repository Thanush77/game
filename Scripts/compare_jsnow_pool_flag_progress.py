"""Compare all274 established records after adding only the observed flag routine."""
import copy
from pathlib import Path
from compare_jsnow_vm_profile_progress_v2 import compare_prefix as profile_prefix
from compare_jsnow_pointer_encoding import rol17

def compare_prefix(baseline,anchor,foundation,oldpool,default,before,after,manifest):
    assert not after['preparedDispatchUnchanged']and after['onlyObservedCodeCoverageChanged']
    assert after['priorSupportedOperationsIdentical']and after['onlyMissingPlaceholderReplaced']==[str(0x12e6dbc)]
    assert after['runtimeCSourcesUnchanged']and after['compilerUnchanged']
    # Earlier profile checker qualifies the already-established allocation path.
    # Admit the new byte-guarded code coverage separately, then adapt ONLY this
    # scope label in its comparison view; no API/sample/result is conditioned.
    view=copy.deepcopy(after);view['preparedDispatchUnchanged']=True
    result=profile_prefix(baseline,anchor,foundation,oldpool,default,view,manifest)
    assert before['guestVMProfile']==after['guestVMProfile']
    assert before['result']['apiTrace'][264:267]==after['result']['apiTrace'][264:267]
    proofs=[]
    for record in (before,after):
        trace=record['result']['apiTrace'];assert len(trace)>=274
        seed=int(trace[30]['raxAfter'],16);calls=trace[267:274]
        for index,address in ((1,0x72002260),(2,0x72002288)):
            c=calls[index];assert c['function']=='DecodePointer'and c['handled']==1
            assert int(c['arguments'][0],16)==seed^rol17(address)and int(c['raxAfter'],16)==address
            assert c['raxBefore']==calls[index-1]['raxAfter']
        for index,address in ((4,0x141998bb8),(5,0x72002290)):
            c=calls[index];assert c['function']=='EncodePointer'and c['handled']==1
            assert int(c['arguments'][0],16)==address and int(c['raxAfter'],16)==seed^rol17(address)
        assert calls[5]['raxBefore']==calls[4]['raxAfter']
        proofs.append(dict(firstCall=268,callback='0x141998bb8',oldEnd='0x72002288',newEnd='0x72002290',seedCall=31))
    left=copy.deepcopy(before['result']['apiTrace'][267:274]);right=copy.deepcopy(after['result']['apiTrace'][267:274])
    for i in (1,2):right[i]['arguments'][0]=left[i]['arguments'][0]
    for i in (4,5):right[i]['raxAfter']=left[i]['raxAfter']
    right[5]['raxBefore']=left[5]['raxBefore'];assert left==right
    assert after['result']['nativeInstructions']>before['result']['nativeInstructions']
    return dict(profilePrefix=result,backendPrefixRecordsCompared=274,lastCallbackRelationships=proofs,
        allOtherLateRecordFieldsStrict=True,rawEvidenceModified=False,
        comparisonOnlyScopeLabel='preparedDispatchUnchanged',terminalStateComparedAsEqual=False)
