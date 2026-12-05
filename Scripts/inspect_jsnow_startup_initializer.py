#!/usr/bin/env python3
"""Record paired original initializer/helper bytes and exact missing dependencies."""
import argparse
import json
from pathlib import Path
import select
import subprocess
import check_jsnow_constructor_batch_model as core

ROOT, BASE, read, sha = core.ROOT, core.BASE, core.read, core.sha
RANGES=((0xd9f92c,137,34),(0xda65a8,102,23),(0xda5f90,52,15))


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    out=parser.parse_args().output.resolve();out.relative_to(BASE);assert not out.exists()
    capture=BASE/'gta-virtual-range-startup-v1';receipt=read(capture/'receipt.json');core.verify_files(capture,receipt)
    raw=read(capture/'reentry.stdout');assert raw==receipt['result']
    assert receipt['status']=='ORIGINAL_GTA_VIRTUAL_RANGE_STARTUP_CONTINUATION_OBSERVED_NOT_GAMEPLAY'
    assert raw['status']==10 and raw['resumeAddress']==raw['stopTarget']=='0x140d9f92c'
    assert receipt['comparison']['all29244PriorAPIRecordsCompared']and raw['postStopCodeBandCPUResultAndSnapshotUnchanged']
    manifest=read(BASE/'gta-virtual-range-code-v1/prepared/manifest.json')
    op=manifest['operations'][str(RANGES[0][0])];assert op.get('codeWindowRequired')and op['bytes']=='aa'
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    process=subprocess.Popen([str(decoder),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    functions=[]
    try:
        for start,n,count in RANGES:
            index,page=next((i,p)for i,p in enumerate(raw['postStopCodeBand']['pages'])if int(p['first']['address'],16)<=start+0x140000000 and start+n+0x140000000<=int(p['first']['address'],16)+p['first']['bytes'])
            assert page['requestAdmitted']and page['first']['readable']and page['first']==page['second']
            offset=start+0x140000000-int(page['first']['address'],16);data=bytes.fromhex(page['first']['hex'])[offset:offset+n]
            instructions=[];calls=[];at=0
            while at<n:
                view=data[at:at+15];process.stdin.write((view+bytes(15-len(view))).hex()+'\n');process.stdin.flush();assert select.select([process.stdout],[],[],5)[0]
                operations=json.loads(process.stdout.readline())['operations'];assert len(operations)==1
                decoded=operations[0];size=decoded['length'];assert 0<size<=len(view)
                inst=data[at:at+size];instructions.append(dict(rva=start+at,hex=inst.hex(),operation=decoded))
                if decoded['opcode']==0xe8:
                    target=start+at+size+int.from_bytes(inst[-4:],'little',signed=True)
                    calls.append(dict(callerRVA=start+at,targetRVA=target))
                at+=size
            assert len(instructions)==count and data[-1]==0xc3
            functions.append(dict(startRVA=start,bytes=n,instructionCount=count,pageIndex=index,hex=data.hex(),instructions=instructions,directCalls=calls,actuallyReached=start==RANGES[0][0]))
        process.stdin.close();assert process.wait(timeout=5)==0
    finally:
        if process.poll()is None:process.kill();process.wait()
    assert [c['targetRVA']for c in functions[0]['directCalls']]==[0xda65a8,0xda5f90]
    assert [c['targetRVA']for f in functions[1:]for c in f['directCalls']]==[0x24dee0,0x24dee0]
    conversion=next(i for i in functions[1]['instructions']if i['rva']==0xda65bf)
    assert conversion['hex']=='0f5bc0'
    windows=read(BASE/'gta-virtual-range-code-v1/execution-windows.json')
    def prepared_view(at,n):return any(w['rva']<=at and at+n<=w['rva']+len(w['hex'])//2 for w in windows)
    def observations(value):
        if isinstance(value,dict):
            if value.get('readable')and 'address'in value and 'hex'in value:
                try:yield int(value['address'],16),bytes.fromhex(value['hex'])
                except (TypeError,ValueError):pass
            for child in value.values():yield from observations(child)
        elif isinstance(value,list):
            for child in value:yield from observations(child)
    captured=list(observations(raw))
    def has_capture(at,n):return any(lo<=at and at+n<=lo+len(data)for lo,data in captured)
    assert str(0x24dee0)not in manifest['operations']and not prepared_view(0x24dee0,16)and not has_capture(0x14024dee0,16)
    missing=[dict(address=hex(at),bytes=n,captured=has_capture(at,n))for at,n in ((0x14024dee0,16),(0x1422a9a24,4),(0x141adaecc,4),(0x1419de85c,4))]
    assert not any(m['captured']for m in missing)
    result=dict(status='NEXT_ORIGINAL_INITIALIZER_AND_UNRESOLVED_HELPER_DEPENDENCIES_INVESTIGATED_NOT_PREPARED',
                sourceSHA256={str(Path(__file__).relative_to(ROOT)):sha(Path(__file__))},captureReceiptSHA256=sha(capture/'receipt.json'),
                preparationSHA256=sha(BASE/'gta-virtual-range-code-v1/receipt.json'),decoderSHA256=sha(decoder),
                originalInputSHA256=receipt['gameSHA256'],observedStopRVA=RANGES[0][0],functions=functions,
                unsupportedPackedConversionRVA=0xda65bf,unsupportedPackedConversionHex='0f5bc0',
                sharedCalleeRVA=0x24dee0,sharedCalleeReturnAndSideEffectsUnknown=True,
                sharedCalleeFirstArgument='0x141fcf800',uncapturedDependencies=missing,
                smallestNextSteps=['Qualify guarded initializer and bounded helper handoffs without callback substitution.',
                                  'Capture paired live code for 0x14024dee0 and needed live scalar inputs through the checked read-only observer.',
                                  'Independently qualify packed signed conversion with guest rounding, all lanes, MXCSR status/masks and explicit unsupported exception paths.',
                                  'Qualify complete actual helper behavior before claiming closed-function correctness.'],
                originalGamePatched=False,runtimeChanged=False,gameFrameProduced=False,phoneUsed=False)
    out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(status=result['status'],functionExtents=[{k:f[k]for k in ('startRVA','bytes','instructionCount','actuallyReached')}for f in functions],uncapturedDependencies=missing)))


if __name__=='__main__':main()
