#!/usr/bin/env python3
"""Seal the original first-pool completion and bounded second-pool evidence."""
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
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();previous=BASE/'allocation-metadata-evidence-v1.json';old=read(previous)
    assert old['status']=='ORIGINAL_GTA_ALLOCATION_METADATA_EVIDENCE_SEALED_NOT_GAMEPLAY'
    paths=[ROOT/r['path']for r in old['records']]+[previous,
        BASE/'gta-metadata-list-startup-v1/receipt.json',BASE/'metadata-list-investigation-v1.json',
        BASE/'second-pool-investigation-v1.json']
    records=[]
    for path in paths:
        record=read(path)
        if record['status']=='INCOMPLETE':
            assert path.parent.name=='gta-allocation-metadata-startup-v1' and not record['commands']
            for n,d in record['sourceSHA256'].items():assert sha(path.parent/'sources'/n)==d,n
            for n,d in record['artifactSHA256'].items():assert sha(path.parent/n)==d,n
        else:verify(path.parent,record)
        records.append(dict(path=str(path.relative_to(ROOT)),sha256=sha(path),status=record['status'],
            sourcesChecked=len(record['sourceSHA256']),artifactsChecked=len(record.get('artifactSHA256',{}))))
    capture=BASE/'gta-metadata-list-startup-v1/receipt.json';actual=read(capture)
    first=read(BASE/'metadata-list-investigation-v1.json');second=read(BASE/'second-pool-investigation-v1.json')
    assert first['captureReceiptSHA256']==second['captureReceiptSHA256']==sha(capture)
    assert len(first['alteredEvidenceRejected'])==8 and len(second['alteredEvidenceRejected'])==13
    assert actual['nativeBudgetDelta']==276435 and actual['apiDispatchDelta']==18
    assert actual['result']['nativeInstructions']==14501559494 and actual['result']['status']==5
    failed=BASE/'second-pool-inspector-before-v2';frozen=read(failed/'manifest.json')
    assert frozen['captureReceiptSHA256']==sha(capture)
    for n,d in frozen['filesSHA256'].items():assert sha(failed/n)==d,n
    record=dict(status='ORIGINAL_GTA_FIRST_POOL_AND_BOUNDED_SECOND_POOL_EVIDENCE_SEALED_NOT_GAMEPLAY',
        checkedUTC=datetime.now(timezone.utc).isoformat(),records=records,
        retainedInspectorFailureManifestSHA256=sha(failed/'manifest.json'),
        latestActualNativeBudgetUnits=14501559494,latestActualHandledAPIRecords=257,
        latestActualOriginalStop='0x1412e40ad',stopIsObservationBudget=True,
        firstPoolReturnStoresAndAllMetadataVerified=True,secondPoolAdditionalAPICallsVerified=18,
        secondPoolAllMetadataVerified=False,nextInstructionAlreadySupported=True,
        furtherEngineSemanticChangeJustifiedByThisStop=False,
        sourceSHA256={'Scripts/seal_jsnow_pool_progress.py':sha(Path(__file__))},
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,gameplayQualified=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    with args.output.open('x')as out:out.write(json.dumps(record,indent=2)+'\n')
    print(json.dumps(dict(status=record['status'],records=len(records),latestActualOriginalStop=record['latestActualOriginalStop'])))


if __name__=='__main__':main()
