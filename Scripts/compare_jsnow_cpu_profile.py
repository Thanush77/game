"""Compare a declared CPU-model change without hiding unrelated differences."""
import copy
import struct
from compare_jsnow_pointer_encoding import compare_prefix as pointer_prefix


def system_info(profile):
    level,revision=6,0
    if profile is not None:
        assert profile['version']==1 and profile['leaf0'][0]==7 and profile['leaf7'][0]==0
        assert profile['leaf1'][1]>>16==1 and not profile['leaf1'][3]&(1<<28)
        signature=profile['leaf1'][0]
        family=(signature>>8)&15;model=(signature>>4)&15
        if family in (6,15):model|=((signature>>16)&15)<<4
        if family==15:family+=(signature>>20)&255
        level=family;revision=(model<<8)|(signature&15)
    return struct.pack('<HHIQQQIIIHH',9,0,4096,65536,0x7ffffffeffff,1,1,8664,65536,level,revision)


def compare_prefix(before,after,manifest,profile):
    assert not before.get('ownerCPUProfile') and after['ownerCPUProfile']==profile
    left,right=copy.deepcopy(before),copy.deepcopy(after)
    outputs=[]
    for record,expected in ((left,system_info(None)),(right,system_info(profile))):
        calls=[c for c in record['result']['apiTrace'] if c['function']=='GetSystemInfo']
        assert len(calls)==1
        call=calls[0];assert call['call']==1 and call['ip']=='0x140d1a447' and call['handled']==1
        assert call['lastErrorBefore']==call['lastErrorAfter']==0
        output=call['outputAfter'];assert output['readable'] and output['bytes']==48
        assert output['address']==call['arguments'][0]=='0x7000fd80'
        assert bytes.fromhex(output['hex'])==expected
        outputs.append(output)
    # Only the documented level/revision words can differ. Every other output
    # byte, argument, result, trace item, representative state and guard remains
    # subject to the existing strict comparison and its independent proofs.
    assert bytes.fromhex(outputs[0]['hex'])[:44]==bytes.fromhex(outputs[1]['hex'])[:44]
    outputs[1]['hex']=outputs[0]['hex']
    result=pointer_prefix(left,right,manifest)
    result['declaredCpuModelComparison']=dict(call=1,field='outputAfter',qualifiedBytes=[44,45,46,47],
        oldSystemInfoHex=system_info(None).hex(),newSystemInfoHex=system_info(profile).hex(),
        bothCompleteOutputsIndependentlyChecked=True,rawEvidenceModified=False)
    return result
