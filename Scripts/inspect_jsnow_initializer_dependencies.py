#!/usr/bin/env python3
"""Record newly captured original helper code without inventing its decision."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import check_jsnow_constructor_batch_model as core
from jsnow_initializer_capture import ROOT, BASE, PRIOR, read, sha, validate
from jsnow_virtual_range_prefix import compare


def observations(value):
    if isinstance(value,dict):
        if value.get('readable') and 'address' in value and 'hex' in value:
            yield int(value['address'],16),bytes.fromhex(value['hex'])
        for child in value.values(): yield from observations(child)
    elif isinstance(value,list):
        for child in value: yield from observations(child)


def main():
    p = argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    out = p.parse_args().output.resolve();out.relative_to(BASE);assert not out.exists()
    folder = BASE/'gta-initializer-dependencies-startup-v1'
    receipt = read(folder/'receipt.json');core.verify_files(folder,receipt)
    assert receipt['status']=='ORIGINAL_GTA_INITIALIZER_DEPENDENCIES_CAPTURED_SAME_STOP_NOT_GAMEPLAY'
    raw = receipt['result'];assert raw==read(folder/'reentry.stdout')
    assert validate(raw['initializerDependenciesAtStop'])==[True]*5
    old = read(PRIOR/'reentry.stdout');manifest=read(BASE/'gta-virtual-range-code-v1/prepared/manifest.json')
    comparison = compare(old,raw,manifest)
    assert comparison==receipt['comparison'] and receipt['nativeBudgetDelta']==receipt['apiDispatchDelta']==0
    first = raw['initializerDependenciesAtStop']['ranges'][0]
    assert first['first']==first['second']
    code=bytes.fromhex(first['first']['hex'])[0xee0:0xee0+39]
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    process=subprocess.Popen([decoder,'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    instructions=[];calls=[];at=0
    try:
        while at<len(code):
            view=code[at:at+15];process.stdin.write(view.hex()+'00'*(15-len(view))+'\n');process.stdin.flush()
            op=json.loads(process.stdout.readline())['operations'][0];n=op['length'];assert 0<n<=len(view)
            data=view[:n];rva=0x24dee0+at
            instructions.append(dict(rva=rva,hex=data.hex(),operation=op))
            if op['opcode']==0xe8:calls.append(dict(callerRVA=rva,targetRVA=rva+n+int.from_bytes(data[-4:],'little',signed=True)))
            at+=n
    finally:
        process.stdin.close();assert process.wait(timeout=10)==0
    assert len(instructions)==13 and code[-1]==0xc3
    assert calls==[dict(callerRVA=0x24def1,targetRVA=0x13772a8)]
    test=next(i for i in instructions if i['rva']==0x24dee8)
    assert test['hex']=='48391d895ba002'
    global_address=0x14024dee8+7+int.from_bytes(bytes.fromhex(test['hex'])[-4:],'little',signed=True)
    assert global_address==0x142c53a78
    captured=list(observations(raw))
    def has(at,n):return any(lo<=at and at+n<=lo+len(data) for lo,data in captured)
    missing=[dict(address=hex(at),bytes=n,captured=has(at,n)) for at,n in (
        (global_address,8),(0x1413772a8,16),(0x141fcf800,16))]
    assert not any(v['captured'] for v in missing)
    assert str(0x13772a8) not in manifest['operations']
    scalars=[]
    for row,kind in zip(raw['initializerDependenciesAtStop']['ranges'][2:],('signed-int32','float32','float32'),strict=True):
        view=row['first'];data=bytes.fromhex(view['hex'])
        scalars.append(dict(address=view['address'],hex=view['hex'],type=kind,
                            value=struct.unpack('<i' if kind=='signed-int32' else '<f',data)[0],
                            capturedAtStopNotObservedRead=True))
    qpath=BASE/'packed-int-float-qualified-v2/receipt.json';q=read(qpath);core.verify_files(qpath.parent,q)
    assert q['status']=='EXACT_PACKED_INTEGER_FLOAT_CONVERSION_MATCHES_INTEL_WITH_EXPLICIT_CONTROL_REJECTIONS_NOT_GAMEPLAY'
    result=dict(status='CAPTURED_ORIGINAL_SHARED_HELPER_AND_SCALARS_NEXT_CONDITIONAL_DEPENDENCIES_EXPLICIT_NOT_GAMEPLAY',
        sourceSHA256={n:sha(ROOT/n) for n in ('Scripts/inspect_jsnow_initializer_dependencies.py','Scripts/jsnow_initializer_capture.py','Scripts/jsnow_virtual_range_prefix.py')},
        captureReceiptSHA256=sha(folder/'receipt.json'),investigationSHA256=sha(BASE/'range-next-initializer-investigation-v1.json'),
        packedConversionQualificationSHA256=sha(qpath),priorHandledAPIRecordsChecked=29585,
        sameStop=True,nativeBudgetDelta=0,apiDispatchDelta=0,pairedRanges=5,sharedHelperRVA=0x24dee0,
        sharedHelperHex=code.hex(),sharedHelperInstructions=instructions,sharedHelperCalls=calls,
        sharedHelperActuallyExecuted=False,globalDecisionCell=hex(global_address),globalDecisionCellBytes=8,
        unknownDependencies=missing,capturedScalars=scalars,
        originalBehavior={'zeroGlobal':'skip nested call; return AL=0 while preserving other RAX bits',
            'nonzeroGlobal':'call original nested function with incoming RCX; return Booleanized low AL',
            'nestedReturnInvented':False,'globalValueInferredFromOriginalDisk':False},
        originalGamePatched=False,originalPreparationNotYetExtended=True,
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,phoneUsed=False,
        fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ('status','pairedRanges','sharedHelperRVA','unknownDependencies','capturedScalars')}))


if __name__=='__main__':main()
