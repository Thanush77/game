#!/usr/bin/env python3
"""Validate the retained capture with disclosed, unexecuted backend build provenance."""
import argparse
import json
import os
from pathlib import Path
from jsnow_object_dependencies import ROOT, BASE, BUILD, PRIOR, PLAN, sha, read, load_plan, derive, validate_capture
import check_jsnow_constructor_batch_model as core
from jsnow_same_stop_trace import compare


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--capture',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();folder=a.capture.resolve();out=a.output.resolve()
    folder.relative_to(BASE);out.relative_to(BASE);assert not out.exists()
    report=read(folder/'receipt.json');core.verify_files(folder,report)
    assert report['status']=='INCOMPLETE' and report['failure']=='StopIteration: '
    assert not report.get('comparison') and report['matchedDependencyRanges']==[True]*5
    raw=read(folder/'reentry.stdout');assert raw==report['result']
    before=read(PRIOR/'receipt.json');core.verify_files(PRIOR,before)
    build=read(BUILD/'receipt.json')
    plan=load_plan();plan_sha=sha(PLAN)
    assert report['previousStartupReceiptSHA256']==sha(PRIOR/'receipt.json')
    assert (folder/'OwnedStartupConsumer.c').read_text()==derive((BUILD/'OwnedStartupConsumer.c').read_text(),plan,plan_sha)
    assert sha(folder/'OwnedStartupConsumer.c')==report['harnessSHA256']
    assert sha(folder/'owned-startup')==report['hostSHA256']
    assert sha(report['backendObjectPath'])==report['backendObjectSHA256']
    assert all(validate_capture(raw['objectResetDependenciesAtStop'],plan,plan_sha))
    for key in ('status','nativeInstructions','interpreterInstructions','apiCalls','resumeAddress','stopAddress','stopTarget',
                'missingLibrary','missingFunction','exited','exitCode','instructionCeiling','apiTraceTruncated'):
        assert raw[key]==before['result'][key],key
    assert not raw['observationWallLimitReached'] and raw['postStopCodeBandCPUResultAndSnapshotUnchanged']
    for key in ('instructionCeiling','nativeWallSeconds','processDeadlineSeconds','targetFollowupInstructions',
                'compiledRuntimeSourceSHA256','compiledObserverSourceSHA256','manifestSHA256','preparedReceiptSHA256'):
        assert report[key]==before[key],key
    for name,digest in report['compiledRuntimeSourceSHA256'].items():assert sha(BUILD/'sources'/name)==digest
    objects={**build['builtTranslationObjectsSHA256'],**build['reusedTranslationObjectsSHA256']}
    for name,digest in objects.items():assert sha(name)==digest
    # Verify the actual new link command, not just its recorded title.
    old_link=next(c for c in build['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup')
    link=report['commands'][0];assert len(link)==len(old_link)
    changes=[(x,y)for x,y in zip(old_link,link,strict=True)if x!=y]
    assert changes==[(str(BUILD/'OwnedStartupConsumer.c'),str(folder/'OwnedStartupConsumer.c')),
                     (str(BUILD/'owned-startup'),str(folder/'owned-startup'))]
    historical=[c for c in build['commands']if Path(c[0]).name!='caffeinate']
    proof=compare(before['result'],raw)
    # No recursive deep-copy of the historical preparation tree is needed for
    # an unchanged-code, same-stop observation. Bind and check each actual input.
    for name,digest in build['compiledObserverSourceSHA256'].items():
        path=BUILD/'sources/Tests'/('PreparedStartupObserverExpanded.c'if name=='source'else'PreparedStartupObserverExpanded.h')
        assert sha(path)==digest
    original=Path(report['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original)==report['gameSHA256']
    final_old,final_new=before['result']['sliceSamples'][-1],raw['sliceSamples'][-1]
    for key in ('ip','registers','flags','xmm','instructions','apiCalls'):
        if key in final_old:assert final_old[key]==final_new[key],key
    value=dict(status='ORIGINAL_GTA_PAIRED_OBJECT_DEPENDENCIES_VALIDATED_NOT_GAMEPLAY',
        captureReceiptSHA256=sha(folder/'receipt.json'),previousReceiptSHA256=sha(PRIOR/'receipt.json'),
        originalBuildReceiptSHA256=sha(BUILD/'receipt.json'),planSHA256=plan_sha,
        qualificationReceiptSHA256=report['observationQualificationSHA256'],
        sourceSHA256={'Scripts/validate_jsnow_object_dependencies.py':sha(__file__),
                      'Scripts/jsnow_same_stop_trace.py':sha(ROOT/'Scripts/jsnow_same_stop_trace.py')},
        comparison=proof,allFiveReadableCopiesMatch=True,earlierReportFailurePreserved=report['failure'],
        historicalBuildCommandsSuppliedForComparisonOnly=historical,
        historicalBuildCommandsExecutedAgain=False,observerMetadataViewDisclosed=False,
        boundedDirectComparisonUsed=True,earlierSuccessfulComparisonSHA256=sha(PRIOR/'receipt.json'),
        actualNewLinkVerified=True,reusedTranslationObjectCount=len(objects),rawEvidenceModified=False,
        nativeBudgetDelta=0,apiDispatchDelta=0,newExecutionProgress=False,
        nativeInstructions=raw['nativeInstructions'],apiDispatches=raw['apiCalls'],handledAPIRecords=len(raw['apiTrace']),
        finalAddress=raw['resumeAddress'],startupComplete=False,graphicsInitialized=False,gameFrameProduced=False,
        phoneUsed=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    out.write_text(json.dumps(value,indent=2)+'\n')
    print(json.dumps({k:value[k]for k in ('status','allFiveReadableCopiesMatch','nativeBudgetDelta','apiDispatchDelta','finalAddress')}),flush=True)


if __name__=='__main__':
    main()
    import sys
    sys.stdout.flush();sys.stderr.flush();os._exit(0)
