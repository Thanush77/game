#!/usr/bin/env python3
"""Seal actual flag-continuation evidence without promoting startup into gameplay."""
import argparse,hashlib,json
from pathlib import Path
from jsnow_profile_provenance import verify
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('capture','investigation','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();capture=a.capture.resolve();r=read(capture);investigation=read(a.investigation)
    assert r['status']=='ORIGINAL_GTA_POOL_FLAG_CONTINUATION_OBSERVED_NOT_GAMEPLAY'and not r.get('failure')
    assert r['comparison']['backendPrefixRecordsCompared']==274
    assert read(capture.parent/'reentry.stdout')==r['result']
    assert investigation['captureReceiptSHA256']==sha(capture)and len(investigation['alteredEvidenceRejected'])>=8
    paths=[BASE/'profile-and-constant-table-evidence-v1.json',BASE/'vm-profile-progress-investigation-v1.json',
        BASE/'gta-pool-flag-code-v1/receipt.json',BASE/'pool-flag-prefix-comparison-v1.json',capture,a.investigation.resolve()]
    records=[]
    for path in paths:
        record=read(path);verify(path.parent,record)
        records.append(dict(path=str(path.relative_to(ROOT)),sha256=sha(path),status=record['status'],
                            artifactsChecked=len(record.get('artifactSHA256',{}))))
    original=Path(r['localInputBinding']['files'][0]['localPreparationFile']);assert sha(original)==r['gameSHA256']
    for n in ('startupComplete','graphicsInitialized','gameFrameProduced','gameplayQualified','phoneUsed','fps120Qualified','phone10PercentQualified','fiveHourHeatQualified'):
        assert r[n]is False,n
    report=dict(status='ORIGINAL_GTA_POOL_FLAG_CONTINUATION_EVIDENCE_SEALED_NOT_GAMEPLAY',records=records,
        captureReceiptSHA256=sha(capture),investigationSHA256=sha(a.investigation),gameSHA256=r['gameSHA256'],
        nativeInstructions=r['result']['nativeInstructions'],APIDispatches=r['result']['apiCalls'],
        handledAPIRecords=len(r['result']['apiTrace']),terminalStatus=r['result']['status'],
        terminalAddress=r['result']['resumeAddress'],executionBoundsUnchanged=True,
        runtimeAndCompilerSemanticsUnchanged=True,originalGamePatched=False,rawEvidenceModified=False,
        startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,gameplayQualified=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False,
        sourceSHA256={n:sha(ROOT/n)for n in ('Scripts/seal_jsnow_pool_flag_progress.py','Scripts/jsnow_profile_provenance.py')})
    with a.output.open('x')as f:f.write(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],records=len(records),terminalAddress=report['terminalAddress'])))
if __name__=='__main__':main()
