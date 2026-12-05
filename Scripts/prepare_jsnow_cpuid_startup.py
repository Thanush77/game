#!/usr/bin/env python3
"""Reprepare the reached original CPU query with qualified lowering, same guards."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare
from prepare_jsnow_compact_state import BLOCK

def read(path):return json.loads(path.read_bytes())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('checks','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();checks=read(a.checks)
    assert checks['status']=='BOUNDED_CPUID_AND_EXPLICIT_MAC_REFERENCE_PROFILE_QUALIFIED_NOT_COMPLETE_ISA_OR_GAMEPLAY'
    assert len(checks['checks'])==2 and checks['intelOracle']['intelCases']==320
    previous=BASE/'gta-initializer-register-code-v4';capture=BASE/'gta-initializer-register-startup-v1/receipt.json'
    analysis=BASE/'initializer-register-transition-v1.json';observed=read(analysis);old=read(capture)
    assert observed['captureReceiptSHA256']==checks['captureReceiptSHA256']==sha(capture)
    assert old['failure']==observed['rawReplayReportingFailure']=="AssertionError: (203, {'raxAfter'})"
    assert observed['rawNativeEvidenceVerified'] and old['result']['resumeAddress']=='0x141809c9f'
    changed=set(checks['intentionalChangedSources']);before=BASE/'cpuid-before-v1'
    for name,digest in old['sourceSHA256'].items():
        assert sha(capture.parent/'sources'/name)==digest,name
        assert sha(before/name if name in changed else ROOT/name)==digest,name
    for name,digest in checks['sourceSHA256'].items():assert sha(ROOT/name)==digest,name
    for name,digest in checks['artifactSHA256'].items():assert sha(a.checks.parent/name)==digest,name
    recipe=read(previous/'receipt.json');manifest=read(previous/'prepared/manifest.json')
    assert sha(previous/'receipt.json')==old['preparedReceiptSHA256']
    assert sha(previous/'prepared/manifest.json')==old['manifestSHA256']==recipe['manifestSHA256']
    for name,digest in recipe['artifactSHA256'].items():assert sha(previous/name)==digest,name
    windows=read(previous/'execution-windows.json');roots=read(previous/'execution-entry-roots.json')
    assert roots==manifest['executionEntryRoots']
    source=Path(old['localInputBinding']['files'][0]['localPreparationFile'])
    assert sha(source)==old['gameSHA256']==manifest['inputSHA256']
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    assert sha(decoder)==checks['decoderSHA256']==manifest['decoderSHA256']
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(checks['sourceSHA256'])|{'Scripts/prepare_jsnow_cpuid_startup.py','Scripts/prepare_jsnow_compact_state.py'}
    r=dict(status='INCOMPLETE',captureReceiptSHA256=sha(capture),analysisSHA256=sha(analysis),
        checksReceiptSHA256=sha(a.checks),previousPreparationReceiptSHA256=sha(previous/'receipt.json'),
        intentionalChangedSources=sorted(changed),sourceSHA256={n:sha(ROOT/n) for n in sorted(names)},
        originalGamePatched=False,guestStateInjected=False,runtimeCodeGeneration=False,
        windowsAndRootsUnchanged=True,phoneUsed=False,gameplayQualified=False,changedPriorOperations=[])
    try:
        for name in names:
            dest=out/'sources'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
        (out/'execution-windows.json').write_bytes((previous/'execution-windows.json').read_bytes())
        (out/'execution-entry-roots.json').write_bytes((previous/'execution-entry-roots.json').read_bytes())
        new=prepare(source,decoder,out/'prepared',backend_imports=True,partial=True,maximum_instructions=65536,
                    large_image=True,entry_startup=True,execution_windows=windows,execution_entry_roots=roots)
        assert new['binaryAssets']==manifest['binaryAssets'] and new['preparedInstructionGuardVersion']==2
        assert new['executionCodeWindows']==manifest['executionCodeWindows'] and new['executionEntryRoots']==roots
        operations={str(n):op for n,op in new['operations'].items()}
        for address,old_op in manifest['operations'].items():
            op=operations[address]
            if op==old_op:continue
            assert old_op['control']=='unsupported' and old_op['bytes']==old_op['guardExpectedBytes']=='0fa2'
            assert op['special']==['    if(!jn_prepared_cpuid(cpu))return 0;']
            assert op['guardExpectedBytes']=='0fa2' and op['successors']==[int(address)+2]
            assert {k:v for k,v in op.items() if k not in ('special','successors')}=={k:v for k,v in old_op.items() if k not in ('control','successors')}
            r['changedPriorOperations'].append(dict(rva=int(address),instruction='CPUID',liveGuardRetained=True))
        assert any(v['rva']==0x1809c9f for v in r['changedPriorOperations'])
        # Reuse only the previously byte-proven scalar transactions. All newly
        # discovered functions retain the original full CPU-state transaction.
        raw_parent=Path(recipe['projectionParentPath'])
        raw_functions={m[1]:m[0] for m in BLOCK.finditer((raw_parent/'prepared/PreparedProgram.c').read_text())}
        old_functions={m[1]:m[0] for m in BLOCK.finditer((previous/'prepared/PreparedProgram.c').read_text())}
        inherited={v['function'] for v in recipe['projectionFunctions']};seen=set();full=set()
        def inherit(match):
            name=match[1]
            if name in inherited:
                assert match[0]==raw_functions[name],name
                seen.add(name);return old_functions[name]
            full.add(name);return match[0]
        for path in [out/'prepared/PreparedProgram.c',*(out/'prepared').glob('PreparedGroup-*.c')]:
            path.write_text(BLOCK.sub(inherit,path.read_text()))
        assert seen==inherited and len(seen)==manifest['nativeStateProjection']['functions']
        new['nativeStateProjection']={**manifest['nativeStateProjection'],'inheritedByteIdenticalFunctions':True,
            'parentReceiptSHA256':sha(previous/'receipt.json'),'newFunctionBodiesUseOriginalFullStateCopy':sorted(full)}
        new['generatedSourceSHA256']=sha(out/'prepared/PreparedProgram.c')
        for name in new['translationUnits']:new['translationUnits'][name]=sha(out/'prepared'/name)
        (out/'prepared/manifest.json').write_text(json.dumps(new,indent=2)+'\n')
        r.update(status='ORIGINAL_GTA_CPU_QUERY_REPREPARED_WITH_QUALIFIED_LOWERING_NOT_EXECUTED',
            manifestSHA256=sha(out/'prepared/manifest.json'),originalInputSHA256=sha(source),
            priorOtherOperationsIdentical=True,inheritedProjectedFunctions=len(seen),
            projectionQualification=recipe['projectionQualification'],projectionFunctions=recipe['projectionFunctions'],
            projectionParentPath=str(raw_parent),projectionQualificationEvidenceReusedNotRerun=True,
            newFullStateFunctions=sorted(full),preparedInstructions=new['reachableInstructions'],
            explicitUnsupportedStops=new['unsupportedInstructions'])
        assert all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items())
    except BaseException as error:r['failure']=type(error).__name__+': '+str(error);raise
    finally:
        r['artifactSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k] for k in ('status','preparedInstructions','changedPriorOperations','explicitUnsupportedStops')}))

if __name__=='__main__':main()
