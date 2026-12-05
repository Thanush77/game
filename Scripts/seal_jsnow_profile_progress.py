#!/usr/bin/env python3
"""Seal separate startup, resource-profile and original graphics-preparation evidence."""
import argparse,hashlib,json
from pathlib import Path
from jsnow_profile_provenance import verify
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--capture',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    capture=a.capture.resolve();r=read(capture)
    assert r['status']=='ORIGINAL_GTA_VM_PROFILE_CONTINUATION_OBSERVED_NOT_GAMEPLAY'and not r.get('failure')
    assert r['comparison']['backendPrefixRecordsCompared']==264
    assert r['comparison']['successfulAllocationAndNOACCESSTailObserved']
    assert read(capture.parent/'reentry.stdout')==r['result']
    paths=[BASE/'pool-initialization-evidence-v1.json',BASE/'startup-stages-v2/receipt.json',BASE/'pool-prefix-comparison-v1.json',
        BASE/'gta-second-pool-startup-v1/receipt.json',BASE/'second-pool-completion-investigation-v1.json',
        BASE/'vm-profile-qualified-v2.json',BASE/'vm-profile-prefix-comparison-v1.json',BASE/'vm-profile-prefix-comparison-v2.json',capture,
        ROOT/'Reports/local/jsnow-bakery-20261110/original-constant-tables-v2/receipt.json']
    records=[]
    for path in paths:
        record=read(path);verify(path.parent,record)
        for n,d in record.get('inputSHA256',{}).items():assert sha(ROOT/n)==d,n
        records.append(dict(path=str(path.relative_to(ROOT)),sha256=sha(path),status=record['status'],
                            artifactsChecked=len(record.get('artifactSHA256',{}))))
    references=[BASE/'startup-stages-v1/receipt.json',BASE/'second-pool-completion-checker-before-v2/manifest.json',
        BASE/'vm-profile-before-v1/manifest.json',BASE/'vm-profile-candidate-v1/design.json',BASE/'vm-profile-qualified-v1/receipt.json',
        BASE/'gta-vm-profile-startup-v1/receipt.json',BASE/'vm-profile-comparison-before-v3/manifest.json',
        ROOT/'Reports/local/jsnow-bakery-20261110/original-constant-tables-v1/receipt.json']
    failed=[]
    for path in references:
        record=read(path)
        for n,d in record.get('artifactSHA256',{}).items():assert sha(path.parent/n)==d,n
        for n,d in record.get('filesSHA256',{}).items():assert sha(path.parent/n)==d,n
        failed.append(dict(path=str(path.relative_to(ROOT)),sha256=sha(path),status=record.get('status','FROZEN_REFERENCE'),
            artifactsChecked=len(record.get('artifactSHA256',{})),historicalSourceBindingsRetained=True))
    original=Path(r['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==r['gameSHA256']
    for name in ('startupComplete','graphicsInitialized','gameFrameProduced','gameplayQualified','phoneUsed','fps120Qualified','phone10PercentQualified','fiveHourHeatQualified'):
        assert r[name]is False,name
    out=dict(status='ORIGINAL_GTA_MAC_VM_PROFILE_AND_CONSTANT_POINTER_PREPARATION_EVIDENCE_SEALED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(capture),records=records,historicalAndFailedReferences=failed,gameSHA256=r['gameSHA256'],
        newAllocationVerified=True,terminalStatus=r['result']['status'],terminalAddress=r['result']['resumeAddress'],
        nativeBudgetUnits=r['result']['nativeInstructions'],APIDispatches=r['result']['apiCalls'],
        handledAPIRecords=len(r['result']['apiTrace']),parallelPreparationIndependentOfStartup=True,
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,gameplayQualified=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False,
        rawEvidenceModified=False,sourceSHA256={n:sha(ROOT/n)for n in ('Scripts/seal_jsnow_profile_progress.py','Scripts/jsnow_profile_provenance.py')})
    with a.output.open('x')as f:f.write(json.dumps(out,indent=2)+'\n')
    print(json.dumps(dict(status=out['status'],records=len(records),historicalReferences=len(failed))))
if __name__=='__main__':main()
