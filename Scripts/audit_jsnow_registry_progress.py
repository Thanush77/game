#!/usr/bin/env python3
"""Audit the completed registry-enabled original run without rerunning it."""
import copy
import json
from pathlib import Path
import sys
sys.dont_write_bytecode=True
import check_jsnow_constructor_batch_model as core
import jsnow_registry_startup_prefix as typed
from qualify_jsnow_owner_link_snapshot_differences import check as snapshots


def main():
    base=core.BASE;folder=base/'gta-registry-open-startup-v1';prior=base/'gta-observed-initializer-startup-v1'
    output=typed.AUDIT;assert not output.exists()
    receipt,previous=[core.read(p/'receipt.json')for p in(folder,prior)]
    for p,r in((folder,receipt),(prior,previous)):
        core.verify_files(p,r)
        assert r['stage']=='complete' and 'OBSERVED_NOT_GAMEPLAY'in r['status']
        assert r['result']==core.read(p/'reentry.stdout')
    assert receipt['previousStartupReceiptSHA256']==core.sha(prior/'receipt.json')
    assert receipt['manifestSHA256']==previous['manifestSHA256']
    raw=receipt['result'];assert len(raw['apiTrace'])==typed.END
    manifest_path=Path(receipt['preparationDirectory'])/'prepared/manifest.json'
    assert core.sha(manifest_path)==receipt['manifestSHA256'];manifest=core.read(manifest_path)
    proof=typed.validate(raw,manifest)
    shared=snapshots(previous['result'],raw);assert shared==receipt['sharedSnapshotComparison']
    assert receipt['comparison']['priorAPIRecordsCompared']==typed.FIRST
    assert receipt['additionalBackendRecords']==raw['apiTrace'][typed.FIRST:]
    assert raw['nativeInstructions']-previous['result']['nativeInstructions']==receipt['nativeBudgetDelta']==11557
    assert raw['apiCalls']-previous['result']['apiCalls']==receipt['apiDispatchDelta']==24
    assert not raw['interpreterInstructions'] and not raw['observationWallLimitReached']
    checks=core.read(base/'registry-win32-current-runtime-v1/receipt.json')
    assert core.sha(base/'registry-win32-current-runtime-v1/receipt.json')==receipt['registryQualificationSHA256']
    assert checks['runtimeVariantManifestSHA256']==receipt['runtimeVariantManifestSHA256']
    compare=typed.compare(raw,raw,manifest)
    negative=[]
    mutations=[('registry-success-invented',lambda t:t[typed.FIRST].update(raxAfter='0x0')),
               ('registry-key-handle',lambda t:t[typed.FIRST]['arguments'].__setitem__(0,'0x0')),
               ('registry-output-argument',lambda t:t[typed.FIRST]['stackArgumentSlots'][0].update(value='0x0')),
               ('registry-return-address-slot',lambda t:t[typed.FIRST]['stackArgumentSlots'][0].update(address='0x7000fe98')),
               ('registry-last-error',lambda t:t[typed.FIRST].update(lastErrorAfter=1)),
               ('registry-unhandled',lambda t:t[typed.FIRST].update(handled=0)),
               ('registry-target',lambda t:t[typed.FIRST].update(target='0x0')),
               ('known-heap-size',lambda t:next(c for c in t[typed.FIRST:]if c['function']=='HeapSize').update(raxAfter='0x0'))]
    for name,mutate in mutations:
        bad=dict(raw,apiTrace=raw['apiTrace'][:typed.FIRST]+copy.deepcopy(raw['apiTrace'][typed.FIRST:]))
        mutate(bad['apiTrace'])
        try:typed.validate(bad,manifest)
        except(AssertionError,ValueError,KeyError,TypeError):negative.append(name)
        else:raise AssertionError('Altered evidence admitted: '+name)
    report=dict(status='ACTUAL_REGISTRY_AND_KNOWN_API_TAIL_AUDITED_NOT_GAMEPLAY',
                captureReceiptSHA256=core.sha(folder/'receipt.json'),priorReceiptSHA256=core.sha(prior/'receipt.json'),
                manifestSHA256=receipt['manifestSHA256'],registryQualificationSHA256=receipt['registryQualificationSHA256'],
                sourceSHA256={n:core.sha(core.ROOT/n)for n in('Scripts/audit_jsnow_registry_progress.py','Scripts/jsnow_registry_startup_prefix.py')},
                proof=proof,isolatedSelfComparison=compare,rejectedControls=negative,
                firstNewRecord=typed.FIRST+1,records=typed.END-typed.FIRST,functionCounts=typed.COUNTS,
                sharedSnapshotComparison=shared,nativeBudgetDelta=11557,apiDispatchDelta=24,
                note='25 newly handled records versus 24 extra dispatches: the previous unhandled registry attempt is now handled',
                nextBoundary={k:raw[k]for k in('status','resumeAddress','stopTarget','nativeInstructions','apiCalls')},
                registryOutputWritesAtCallsCaptured=False,rawEvidenceModified=False,
                wholeWindowsOracle=False,gameExecutedAgain=False,gameFrameProduced=False,phoneUsed=False)
    output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],records=report['records'],rejectedControls=negative,next=report['nextBoundary'])))


if __name__=='__main__':main()
