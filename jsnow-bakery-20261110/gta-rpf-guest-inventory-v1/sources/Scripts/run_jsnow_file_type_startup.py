#!/usr/bin/env python3
"""Replay original GTA entry after the independently qualified file-type API.

Only the three explicitly sealed runtime changes are admitted. Existing generated
objects, original image bytes, byte/permission guards and bounds are retained.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time
from analyze_jsnow_spin_transition import lookup_prefix

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_bytes())

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['checks','output']:parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();args.checks=args.checks.resolve()
    checks=read(args.checks);prior=BASE/'gta-compact-inner-allocation-startup-v1';old=read(prior/'receipt.json')
    prepared=BASE/'gta-compact-state-candidate-v2';recipe=read(prepared/'receipt.json');manifest=read(prepared/'prepared/manifest.json')
    assert checks['status']=='KNOWN_OUTPUT_CHARACTER_TYPE_AND_INVALID_HANDLE_ERRORS_QUALIFIED_NOT_GAMEPLAY' and not checks.get('failure')
    assert checks['previousStartupReceiptSHA256']==sha(prior/'receipt.json')
    assert old['result']['missingFunction']=='GetFileType' and old['stage']=='complete'
    changed=set(checks['intentionalChangedSources'])
    assert changed=={'jsnow/Windows/PreparedAddressSpace.h','jsnow/Windows/PreparedPE.c','jsnow/Windows/PreparedWin32.c'}
    before=BASE/'file-type-before-v1';frozen=read(before/'manifest.json')
    assert checks['beforeManifestSHA256']==sha(before/'manifest.json')
    assert frozen['previousStartupReceiptSHA256']==sha(prior/'receipt.json')
    for directory,report in [(prior,old),(args.checks.parent,checks),(prepared,recipe)]:
        for name,digest in report['artifactSHA256'].items():assert sha(directory/name)==digest,name
    for name,digest in old['sourceSHA256'].items():
        if name in changed:assert sha(before/name)==digest==frozen['filesSHA256'][name]
        else:assert sha(ROOT/name)==digest,name
    for name,digest in checks['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    assert old['manifestSHA256']==sha(prepared/'prepared/manifest.json')==recipe['manifestSHA256']
    assert recipe['projectionQualification']['status']=='ALL_GENERATED_SCALAR_FUNCTIONS_MATCH_PRIOR_COPY_LAYOUT'
    assert manifest['nativeStateProjection']['sourceSHA256']==sha(ROOT/'Scripts/prepare_jsnow_compact_state.py')
    assert len(checks['checks'])==2 and all(c['sdkCases']==8 and c['directAndRejectionCases']==12 for c in checks['checks'])
    assert len(checks['regressions'])==2 and all(c['guardChecks']==old['optimizedGuardChecks']for c in checks['regressions'])
    original=Path(old['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(original)==old['gameSHA256']==manifest['inputSHA256']
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(checks['sourceSHA256'])|{str(Path(__file__).relative_to(ROOT))}
    report=dict(status='BUILDING_LOCAL_GTA_FILE_TYPE',stage='freeze',startedUTC=datetime.now(timezone.utc).isoformat(),
        previousStartupReceiptSHA256=sha(prior/'receipt.json'),fileTypeQualificationSHA256=sha(args.checks),
        preparedReceiptSHA256=sha(prepared/'receipt.json'),manifestSHA256=old['manifestSHA256'],gameSHA256=old['gameSHA256'],
        sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},intentionalChangedSources=sorted(changed),commands=[],
        localInputBinding=old['localInputBinding'],reusedTranslationObjectsSHA256={**old['reusedTranslationObjectsSHA256'],**old['builtTranslationObjectsSHA256']},
        originalEntryRestarted=True,originalGuestInstructionsSkipped=0,guestCheckpointRestored=False,originalGamePatched=False,
        liveByteGuardsRequired=True,instructionCeiling=18000000000,nativeWallSeconds=1485,processDeadlineSeconds=1500,
        targetFollowupInstructions=100000,phoneUsed=False,startupComplete=False,graphicsInitialized=False,
        gameplayQualified=False,fps120Qualified=False,phone10PercentQualified=False,fiveHourHeatQualified=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def store():(out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    def run(command,label,timeout=300):
        command=list(map(str,command))
        if label=='reentry':command=['/usr/bin/caffeinate','-i',*command]
        report['commands'].append(command);report['stage']=label;store();start=time.monotonic()
        with(out/(label+'.stdout')).open('w')as stdout,(out/(label+'.stderr')).open('w')as stderr:
            subprocess.run(command,cwd=ROOT,stdout=stdout,stderr=stderr,check=True,timeout=timeout)
        report[label+'ElapsedSeconds']=time.monotonic()-start;store();return(out/(label+'.stdout')).read_text()
    with lane.open('a')as stream:stream.write('\nJSNOW GTA FILE TYPE original-entry sole build/run lane '+out.name+'\n')
    try:
        for name in names:
            destination=out/'sources'/name;destination.parent.mkdir(parents=True,exist_ok=True)
            destination.write_bytes((ROOT/name).read_bytes())
        for name,digest in report['reusedTranslationObjectsSHA256'].items():assert sha(name)==digest,name
        harness=out/'OwnedStartupProfile.c';harness.write_bytes((prior/'OwnedStartupProfile.c').read_bytes())
        assert sha(harness)==old['copiedHarnessSHA256'];report['copiedHarnessSHA256']=sha(harness)
        phase=prior/'phase-checks';assert sha(phase)==old['artifactSHA256']['phase-checks']
        invocation=next(c for c in old['commands']if Path(c[0]).name=='phase-checks')
        actual=json.loads(run([phase,*invocation[1:]],'phase-checks'));assert actual==old['optimizedFunctionChecks']
        report['optimizedFunctionChecks']=actual
        guards=args.checks.parent/'memory-O3';assert sha(guards)==checks['artifactSHA256']['memory-O3']
        actual=json.loads(run([guards],'memory-guards'));assert actual==old['optimizedGuardChecks'];report['optimizedGuardChecks']=actual
        previous=next(c for c in old['commands']if '-o'in c and Path(c[c.index('-o')+1]).name=='owned-startup')
        command=[str(out/'sources'/Path(x).relative_to(prior/'sources'))if x.startswith(str(prior/'sources')+'/')else
            str(harness)if x==str(prior/'OwnedStartupProfile.c')else x for x in previous]
        command[command.index('-o')+1]=str(out/'owned-startup');run(command,'host-build');report['hostSHA256']=sha(out/'owned-startup')
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report['status']='RUNNING_LOCAL_GTA_FILE_TYPE_ORIGINAL_STARTUP';store()
        result=json.loads(run([out/'owned-startup','GTA5.exe','18000000000','58895291','58895291','1485','100000'],'reentry',1500))
        report['result']=result
        assert result['nativeInstructions']<=18000000000 and not result['interpreterInstructions'] and not result['apiTraceTruncated']
        previous_result=old['result'];prefix=previous_result['sliceSamples'][:-1];common=min(len(prefix),len(result['sliceSamples'])-1)
        assert prefix[:common]==result['sliceSamples'][:common];report['recordedPrefixSamplesMatched']=common
        if result['observationWallLimitReached']:report['status']='LOCAL_GTA_FILE_TYPE_WALL_BOUND_NOT_GAMEPLAY'
        else:
            assert common==len(prefix)
            # The clock checker needs a real upper observation bound before
            # analysis. The final receipt timestamp is refreshed in finally.
            report['finishedUTC']=datetime.now(timezone.utc).isoformat()
            report['clockAndLookupArithmetic']=[lookup_prefix(r,manifest['operations'])for r in [old,report]]
            permitted={26:{'outputAfter'},27:{'raxBefore'},29:{'outputAfter'},31:{'raxAfter'},32:{'raxBefore','raxAfter'},33:{'raxBefore'}}
            assert len(result['apiTrace'])>=91
            for x,y in zip(previous_result['apiTrace'],result['apiTrace'][:91]):
                number=x['call'];assert number==y['call']
                fields={k for k in x.keys()|y.keys()if x.get(k)!=y.get(k)}
                assert fields<=permitted.get(number,{'raxBefore'}if 35<=number<=62 else set())
                if 'outputAfter'in fields:
                    assert {k:v for k,v in x['outputAfter'].items()if k!='hex'}=={k:v for k,v in y['outputAfter'].items()if k!='hex'}
            report['backendPrefixRecordsCompared']=91
            calls=[c for c in result['apiTrace'][91:]if c['function']=='GetFileType' and c['ip']=='0x141808f4d']
            assert calls and calls[0]['arguments'][0]=='0xfedc0001' and calls[0]['handled']==1 and calls[0]['raxAfter']=='0x2'
            assert calls[0]['lastErrorBefore']==calls[0]['lastErrorAfter']==0
            report['actualReachedGetFileTypeHandled']=True
            report['previousCodeBoundaryAdvanced']=result['nativeInstructions']>previous_result['nativeInstructions'] and result['resumeAddress']!=previous_result['resumeAddress']
            report['status']='LOCAL_GTA_FILE_TYPE_BOUNDARY_PASSED_NOT_GAMEPLAY'
        assert sha(original)==report['gameSHA256'] and all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report['stage']='complete'
    except BaseException as error:
        report['status']='INCOMPLETE';report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        store()
        with lane.open('a')as stream:stream.write('JSNOW GTA FILE TYPE DONE '+report['status']+' lane released\n')
    print(json.dumps({k:report.get(k)for k in ['status','actualReachedGetFileTypeHandled','previousCodeBoundaryAdvanced','reentryElapsedSeconds']}))

if __name__=='__main__':main()
