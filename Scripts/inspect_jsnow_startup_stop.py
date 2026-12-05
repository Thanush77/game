#!/usr/bin/env python3
"""Summarize a sealed original-entry stop without changing or resuming it.

Decoded bytes are inspection candidates only. This does not admit code,
establish Windows equivalence, or certify a game or performance milestone.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import check_jsnow_constructor_batch_model as core

ROOT,BASE,read,sha=core.ROOT,core.BASE,core.read,core.sha
DECODER=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'


def inspect(folder,prepared):
    receipt=read(folder/'receipt.json');core.verify_files(folder,receipt)
    assert receipt['status'].endswith('_OBSERVED_NOT_GAMEPLAY')
    raw=receipt['result'];assert raw==read(folder/'reentry.stdout')
    manifest=read(prepared/'prepared/manifest.json')
    assert sha(prepared/'prepared/manifest.json')==receipt['manifestSHA256']
    assert manifest['inputSHA256']==receipt['gameSHA256']
    assert receipt['originalEntryRestarted'] and receipt['originalGuestInstructionsSkipped']==0
    assert not receipt['guestCheckpointRestored'] and not receipt['originalGamePatched']
    assert receipt['liveByteGuardsRequired'] and not raw['interpreterInstructions']
    final=raw['sliceSamples'][-1];at=int(raw['resumeAddress'],16)
    assert final['ip']==raw['resumeAddress'] and final['instructions']==raw['nativeInstructions']
    compared={k:v for k,v in receipt['comparison'].items()if k.startswith('all')and k.endswith('Compared')}
    assert compared and all(v is True for v in compared.values())
    paired=[]
    assert raw['postStopCodeBandCPUResultAndSnapshotUnchanged']
    for i,page in enumerate(raw['postStopCodeBand']['pages']):
        a,b=page['first'],page['second']
        if not(page['requestAdmitted']and a['readable']and a==b):continue
        data=bytes.fromhex(a['hex']);assert len(data)==a['bytes']
        lo=int(a['address'],16)
        if lo<=at<lo+len(data):
            offset=at-lo;data=data[offset:offset+64]
            paired.append(dict(pageIndex=i,address=hex(at),bytes=len(data),hex=data.hex(),
                               pairedPageSHA256=hashlib.sha256(bytes.fromhex(a['hex'])).hexdigest()))
    assert len(paired)<=1
    decoded=None
    if paired:
        result=subprocess.run([str(DECODER),paired[0]['hex']],capture_output=True,text=True,timeout=5)
        decoded=dict(exitCode=result.returncode,stderr=result.stderr,completeDecode=result.returncode==0,
                     inputBytes=paired[0]['bytes'],usedForPreparation=False)
        try:decoded['output']=json.loads(result.stdout)
        except json.JSONDecodeError:decoded['unparsedOutput']=result.stdout
        # Exit 3 may represent an incomplete final instruction or unsupported
        # bytes. Preserve it, rather than treating a partial decode as complete.
    trace=raw['apiTrace'];new=receipt.get('additionalBackendRecords',[])
    assert not new or trace[-len(new):]==new
    op=manifest['operations'].get(str(at-0x140000000))
    if raw['status']==10:
        next_step='Investigate paired live bytes versus the existing guard; admit only justified original code after independent checks.'
    elif raw['status']==9:
        next_step='Establish the exact unsupported instruction or service semantics before adding an implementation.'
    elif any(not c['handled']for c in trace):
        next_step='Inspect the actual unhandled API, required arguments and Windows contract; do not fabricate a successful response.'
    elif raw['status']==2:
        next_step='Inspect the actual mapped range, access permissions, allocation ownership and faulting operands.'
    else:
        next_step='Inspect this explicit stop and state history before changing runtime behavior or execution limits.'
    return dict(status='SEALED_ORIGINAL_STARTUP_STOP_INSPECTED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(folder/'receipt.json'),manifestSHA256=sha(prepared/'prepared/manifest.json'),
        decoderSHA256=sha(DECODER),originalSHA256=receipt['gameSHA256'],
        sourceSHA256={'Scripts/inspect_jsnow_startup_stop.py':sha(__file__)},
        executionStatus=raw['status'],resumeAddress=raw['resumeAddress'],stopTarget=raw['stopTarget'],
        nativeBudgetUnits=raw['nativeInstructions'],apiDispatches=raw['apiCalls'],traceRecords=len(trace),
        nativeBudgetDelta=receipt.get('nativeBudgetDelta'),apiDispatchDelta=receipt.get('apiDispatchDelta'),
        previousRecordComparisons=compared,newFunctionCounts=dict(Counter(c['function']for c in new)),
        unhandledRecords=[c for c in trace if not c['handled']],lastAPIRecords=trace[-8:],
        sampleIPs=[s['ip']for s in raw['sliceSamples']],finalRegisters=final['registers'],
        finalFlags=final['flags'],finalXMM=final['xmm'],finalStack=final['stackMemory'],
        preparedStopOperation=op,pairedLivePrefix=paired,inspectionDecode=decoded,
        observationWallLimitReached=raw['observationWallLimitReached'],apiTraceTruncated=raw['apiTraceTruncated'],
        originalEntryRestarted=True,guestCheckpointRestored=False,gamePatched=False,
        nextEvidenceRequirement=next_step,changingIPIsNotWindowsOracle=True,wholeWindowsOracle=False,
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,phoneUsed=False,
        fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--capture',type=Path,required=True);p.add_argument('--prepared',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    folder,prepared,out=map(Path.resolve,(a.capture,a.prepared,a.output))
    for path in(folder,prepared,out):path.relative_to(BASE)
    assert not out.exists();r=inspect(folder,prepared);out.write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k]for k in ('status','executionStatus','resumeAddress','nativeBudgetDelta','apiDispatchDelta')}))


if __name__=='__main__':main()
