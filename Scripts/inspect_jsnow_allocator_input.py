#!/usr/bin/env python3
"""Check actual pool-input fields; do not invent unobserved free-list links."""
import argparse
import json
from pathlib import Path
import struct
from check_jsnow_constructor_batch_model import ROOT,BASE,read,sha


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    dest=a.output.resolve();dest.relative_to(BASE);assert not dest.exists()
    folder=BASE/'gta-stable-indexed-startup-v1';r=read(folder/'receipt.json')
    assert sha(folder/'reentry.stdout')==r['artifactSHA256']['reentry.stdout']and r['result']==read(folder/'reentry.stdout')
    inspection=read(BASE/'stable-indexed-progress-investigation-v1.json');assert inspection['captureReceiptSHA256']==sha(folder/'receipt.json')
    result=r['result'];assert result['status']==10 and result['resumeAddress']=='0x1412e0dc0'
    regs=result['sliceSamples'][-1]['registers'];request=int(regs[2],16);alignment=int(regs[8],16)
    assert request==0x3ff0 and alignment==0x4000 and regs[1]=='0x141f19190'
    prepared=BASE/'gta-allocator-continuation-code-v3';recipe=read(prepared/'receipt.json')
    assert sha(prepared/'prepared/manifest.json')==recipe['manifestSHA256'];m=read(prepared/'prepared/manifest.json')
    for at,encoding in((0x12e0dd8,'41bc10000000'),(0x12e0dee,'490f42d4'),(0x12e0df6,'4883e6f0'),(0x12e0e0a,'4c0fbdf6'),(0x12e0e10,'41ffc6')):
        assert m['operations'][str(at)]['bytes']==encoding
    loads=[(int(at),op)for at,op in m['operations'].items()if 0x12e0028<=int(at)<0x12e0060 and op.get('bytes')=='488b5cc118']
    assert len(loads)==1;op=loads[0][1];assert op['base']==1 and op['index']==0 and op['scale']==3 and op['displacement']==24 and op['reg']==3
    view=result['terminalImageObservation']['windows'][4];w=view['window']
    assert view['requestAdmitted']and w['readable']and w['address']==regs[1];raw=bytes.fromhex(w['hex']);assert len(raw)==1024
    rounded=(max(request,16)+15)&~15;initial=rounded.bit_length()
    heads=[struct.unpack_from('<Q',raw,24+8*i)[0]for i in range(32)]
    nonempty=[dict(sizeClass=i,node=hex(heads[i]))for i in range(initial,32)if heads[i]]
    assert initial==14 and nonempty==[dict(sizeClass=28,node='0x3000000010')]
    node=heads[28];prefix=None;source=None
    for alloc_index,allocation in enumerate(result['virtualMemoryAtStop']['observedAllocations']):
        for window_index,item in enumerate(allocation['sampleWindows']):
            # VM observation entries carry their checked read as a window.
            v=item.get('window',item);data=bytes.fromhex(v['hex'])if v.get('readable')else b''
            start=int(v['address'],16)
            if start<=node and node+16<=start+len(data):
                candidate=data[node-start:node-start+16]
                assert prefix is None or prefix==candidate
                prefix=candidate;source=dict(allocation=alloc_index,window=window_index,address=v['address'],bytes=v['bytes'])
    assert prefix is not None
    self32,size32=struct.unpack_from('<II',prefix);assert self32==node&0xffffffff
    maximum=struct.unpack_from('<Q',raw,0x230)[0];assert size32==maximum and rounded<=size32
    findings=dict(originalRequestBytes=request,originalAlignment=alignment,roundedSize=rounded,initialSearchClass=initial,
        firstNonemptyCapturedClass=nonempty[0],nodePrefixHex=prefix.hex(),nodeSelfLow32=hex(self32),nodeSize=size32,
        descriptorCapacity=maximum,nodePrefixSource=source,fullFreeListLinksNotQualified=True,
        backingBlockAllocationExecutedByThisCheck=False,nextActualChosenBlockNotYetObserved=True,gameFrameProduced=False)
    report=dict(status='ACTUAL_ALLOCATOR_INPUT_HEAD_SELF_MARKER_AND_CAPACITY_CHECKED_NOT_ALLOCATION_EXECUTION',
        captureReceiptSHA256=sha(folder/'receipt.json'),preparationReceiptSHA256=sha(prepared/'receipt.json'),findings=findings,
        sourceSHA256={'Scripts/inspect_jsnow_allocator_input.py':sha(__file__)},rawEvidenceModified=False)
    dest.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(status=report['status'],findings=findings)))


if __name__=='__main__':main()
