#!/usr/bin/env python3
"""Seal the completed original constructor/DIV and preparation-capacity evidence."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
from prepare_jsnow_allocation_helper import verify

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    names=['gta-adjacent-constructors-startup-v1/receipt.json','adjacent-constructors-investigation-v1.json',
        'memory-divide-v3/receipt.json','gta-memory-divide-code-v1/receipt.json',
        'gta-memory-divide-code-v2/receipt.json','gta-memory-divide-startup-v1/receipt.json',
        'memory-divide-investigation-v1.json','code-window-capacity-candidate-v1/receipt.json',
        'gta-allocation-helper-code-v1/receipt.json','gta-allocation-helper-code-v2/receipt.json']
    records=[];historical=[]
    for name in names:
        path=BASE/name;record=read(path)
        if record['status']=='INCOMPLETE':
            # Failed tool attempts retain their own exact source snapshots.
            for n,d in record['sourceSHA256'].items():assert sha(path.parent/'sources'/n)==d,n
            for n,d in record['artifactSHA256'].items():assert sha(path.parent/n)==d,n
        else:verify(path.parent,record)
        for n,d in record.get('sourceSHA256',{}).items():
            if sha(ROOT/n)!=d:
                historical.append(dict(receipt=name,source=n,sha256=d,
                    resolution='exact receipt snapshot'if record['status']=='INCOMPLETE'else'exact frozen historical source'))
        records.append(dict(path=str(path.relative_to(ROOT)),sha256=sha(path),status=record['status'],
            artifactsChecked=len(record.get('artifactSHA256',{})),sourcesChecked=len(record.get('sourceSHA256',{}))))
    latest=read(BASE/'gta-memory-divide-startup-v1/receipt.json')
    analysis=read(BASE/'memory-divide-investigation-v1.json')
    assert analysis['captureReceiptSHA256']==sha(BASE/'gta-memory-divide-startup-v1/receipt.json')
    assert analysis['findings']['nativeBudgetDelta']==latest['nativeBudgetDelta']==108
    assert analysis['findings']['apiDispatchDelta']==latest['apiDispatchDelta']==4
    assert latest['result']['nativeInstructions']==14500594663 and latest['result']['resumeAddress']=='0x1412e3e26'
    assert len(analysis['alteredEvidenceRejected'])==12
    r=dict(status='ORIGINAL_CONSTRUCTOR_DIVIDE_AND_CAPTURE_CAPACITY_EVIDENCE_SEALED_NOT_GAMEPLAY',
        checkedUTC=datetime.now(timezone.utc).isoformat(),records=records,historicalSourceResolutions=historical,
        latestActualOriginalStop='0x1412e3e26',latestActualNativeBudgetUnits=14500594663,
        latestActualHandledAPIRecords=239,newOriginalAllocationCallsChecked=True,
        nextCompleteHelperPreparedNotExecuted=True,sourceSHA256={'Scripts/seal_jsnow_memory_divide_progress.py':sha(Path(__file__))},
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,gameplayQualified=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    with a.output.open('x')as f:f.write(json.dumps(r,indent=2)+'\n')
    print(json.dumps(dict(status=r['status'],records=len(records),latestActualOriginalStop=r['latestActualOriginalStop'])))

if __name__=='__main__':main()
