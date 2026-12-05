"""Compare checkpoint state, proving one retained QPC cell against each run."""
import copy


def compare(before_result,after_result,before,after):
    views=[];witnesses=[]
    for result,checkpoint in ((before_result,before),(after_result,after)):
        stack=checkpoint['stackMemory'];assert stack['readable']
        data=bytes.fromhex(stack['hex']);assert len(data)==stack['bytes']
        clock=[c for c in result['apiTrace']if c['function']=='QueryPerformanceCounter']
        assert len(clock)==1
        call=clock[0];w=call['outputAfter']
        assert call['call']==29 and call['handled']==1 and call['raxAfter']=='0x1'
        assert call['library']=='kernel32.dll' and call['nameSource']=='import'
        assert call['lastErrorBeforeReadable'] and call['lastErrorAfterReadable']
        assert call['lastErrorBefore']==call['lastErrorAfter']==0
        assert w['address']==call['arguments'][0]=='0x7000ffc0' and w['readable'] and w['bytes']==8
        raw=bytes.fromhex(w['hex']);assert len(raw)==8
        offset=int(w['address'],16)-int(stack['address'],16)
        assert 0<=offset<=len(data)-8 and data[offset:offset+8]==raw
        normalized=bytearray(data);normalized[offset:offset+8]=bytes(8)
        view=copy.deepcopy(checkpoint);view['stackMemory']['hex']=normalized.hex();views.append(view)
        witnesses.append(dict(call=29,ip=call['ip'],target=call['target'],address=w['address'],rawQPC=w['hex'],retainedBytesVerified=8))
    assert witnesses[0]['ip']==witnesses[1]['ip'] and witnesses[0]['target']==witnesses[1]['target']
    assert views[0]==views[1], 'Checkpoint differs beyond independently verified retained QPC cell'
    return dict(allOtherCheckpointStateComparedLiterally=True,conditionedCheckpointBytes=8,
        bothRawClockCellsRetainedAndCheckedAgainstOwnAPIOutput=True,witnesses=witnesses,
        rawEvidenceModified=False,wholeProgramWindowsOracle=False)
