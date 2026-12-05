"""Account only for complete, identified copies of the declared SYSTEM_INFO.

The first eight recorded startup slices retain the actual call1 output at its
known guest address. Check all48bytes of both expected records before adjusting
the four identity bytes. No retired-frame lifetime or arbitrary mask is assumed.
"""
import copy
from compare_jsnow_cpu_profile import compare_prefix as identity_prefix,system_info


def compare_prefix(before,after,manifest,profile):
    left,right=copy.deepcopy(before),copy.deepcopy(after)
    proofs=[]
    for i in range(8):
        locations=[]
        for record,expected in ((left,system_info(None)),(right,system_info(profile))):
            sample=record['result']['sliceSamples'][i]
            assert sample['instructions']==(i+1)*1024
            memory=sample['stackMemory'];assert memory['readable']
            data=bytes.fromhex(memory['hex']);assert len(data)==memory['bytes']
            address=int(record['result']['apiTrace'][0]['outputAfter']['address'],16)
            assert address==0x7000fd80
            offset=address-int(memory['address'],16)
            assert 0<=offset<=len(data)-48 and data[offset:offset+48]==expected
            locations.append((memory,data,offset))
        old,new=locations
        assert old[2]==new[2]
        data=bytearray(new[1]);data[new[2]+44:new[2]+48]=old[1][old[2]+44:old[2]+48]
        new[0]['hex']=data.hex()
        proofs.append(dict(sample=i,instructions=(i+1)*1024,guestAddress='0x7000fd80',
            completeOldAndNewSystemInfoVerified=True,changedGuestBytes=['0x7000fdac','0x7000fdad','0x7000fdae','0x7000fdaf']))
    result=identity_prefix(left,right,manifest,profile)
    result['declaredCpuIdentitySnapshotProofs']=proofs
    result['rawEvidenceModified']=False
    return result
