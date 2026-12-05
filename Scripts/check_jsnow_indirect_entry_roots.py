#!/usr/bin/env python3
"""Qualify explicit guarded preparation roots for actually observed indirect code."""
import argparse
from datetime import datetime,timezone
import hashlib,json
from pathlib import Path
import subprocess,sys

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare,PE


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_bytes())


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);a=parser.parse_args()
    prior=BASE/'gta-crt-lock-startup-v1';old=read(prior/'receipt.json');before=BASE/'indirect-root-before-v1';frozen=read(before/'manifest.json')
    assert old['result']['status']==6 and old['result']['stopTarget']=='0x1417f90f0'
    assert frozen['captureReceiptSHA256']==sha(prior/'receipt.json')
    changed={'jsnow/Compiler/PreparePE.py'};assert set(frozen['filesSHA256'])==changed
    for n,h in old['sourceSHA256'].items():
        assert sha(prior/'sources'/n)==h,n
        assert sha(before/n if n in changed else ROOT/n)==h,n
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()),'Sole lane occupied'
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(old['sourceSHA256'])|{'Scripts/check_jsnow_indirect_entry_roots.py','Tests/Fixtures/JsnowIndirectEntry.c','Tests/PreparedIndirectEntryChecks.c'}
    report=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),sourceSHA256={n:sha(ROOT/n) for n in sorted(names)},
        priorCaptureSHA256=sha(prior/'receipt.json'),sourceBeforeManifestSHA256=sha(before/'manifest.json'),intentionalChangedSources=sorted(changed),
        commands=[],checks=[],controls=[],originalGameChanged=False,runtimeCSourcesChanged=False,phoneUsed=False,gameplayQualified=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def run(cmd,label):
        cmd=list(map(str,cmd));report['commands'].append(cmd)
        with (out/(label+'.stdout')).open('w') as so,(out/(label+'.stderr')).open('w') as se:
            subprocess.run(cmd,cwd=ROOT,stdout=so,stderr=se,check=True,timeout=300)
        return (out/(label+'.stdout')).read_text()
    with lane.open('a') as f:f.write('\nJSNOW INDIRECT ENTRY ROOTS sole build lane '+out.name+'\n')
    try:
        for n in names:
            p=out/'sources'/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((ROOT/n).read_bytes())
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe';report['decoderSHA256']=sha(decoder)
        fixture=out/'indirect.exe'
        run([cc,'-O0','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,IndirectEntryMain','-Wl,--subsystem,console',
            '-Wl,--no-insert-timestamp',out/'sources/Tests/Fixtures/JsnowIndirectEntry.c','-lkernel32','-o',fixture],'fixture')
        symbols={parts[2]:int(parts[0],16) for line in run([cc.parent/'llvm-nm','-n',fixture],'symbols').splitlines()
                 if len(parts:=line.split())==3 and parts[2] in ('ObservedTarget','ObservedPointer','IndirectEntryMain')}
        target=symbols['ObservedTarget']-0x140000000
        image=PE(fixture.read_bytes(),True,False,False);data=image.read(target,6,5)
        assert data==bytes.fromhex('b807000000c3')
        window=dict(rva=target,hex=data.hex(),provenanceSHA256=sha(fixture))
        root=dict(rva=target,provenanceSHA256=sha(fixture))
        common=dict(backend_imports=True,partial=True,entry_startup=True,execution_windows=[window])
        missing=prepare(fixture,decoder,out/'missing',**common)
        present=prepare(fixture,decoder,out/'present',execution_entry_roots=[root],**common)
        assert target not in missing['operations'] and target in present['operations']
        assert not present['unsupportedInstructions'] and present['preparedInstructionGuardVersion']==2 and not present['runtimeCodeGeneration']
        assert present['binaryAssets']==missing['binaryAssets']
        assert all(present['operations'][n]==op for n,op in missing['operations'].items())
        report['existingInstructionSemanticsUnchanged']=True
        # The runtime replay's closure does not stage every offline emitter
        # dependency. Reconstruct an old compiler tree from the separately
        # sealed preparation manifest, without modifying its raw evidence.
        prior_preparation=BASE/'gta-crt-lock-code-v1/prepared/manifest.json'
        assert sha(prior_preparation)==old['manifestSHA256']
        old_manifest=read(prior_preparation);old_tree=out/'frozen-compiler'
        for name,digest in old_manifest['sourceSHA256'].items():
            source=before/name if name in changed else ROOT/name
            assert sha(source)==digest,name
            destination=old_tree/name;destination.parent.mkdir(parents=True,exist_ok=True);destination.write_bytes(source.read_bytes())
        frozen_compiler=old_tree/'jsnow/Compiler'
        code='import sys;from pathlib import Path;sys.path.insert(0,sys.argv[1]);from PreparePE import prepare;prepare(Path(sys.argv[2]),Path(sys.argv[3]),Path(sys.argv[4]),backend_imports=True,partial=True,entry_startup=True)'
        run([sys.executable,'-c',code,frozen_compiler,fixture,decoder,out/'old-default'],'old-default')
        default=prepare(fixture,decoder,out/'new-default',backend_imports=True,partial=True,entry_startup=True)
        previous=read(out/'old-default/manifest.json')
        assert previous['operations']==json.loads(json.dumps(default['operations'])) and previous['binaryAssets']==default['binaryAssets']
        report['defaultGraphMatchesFrozenPriorCompiler']=True
        bad=[None,False,{'rva':target,'provenanceSHA256':'bad'},dict(root,rva=True),dict(root,rva=-1),dict(root,rva=target+6)]
        for i,value in enumerate(bad):
            try:prepare(fixture,decoder,out/f'reject-{i}',execution_entry_roots=[value],**common)
            except ValueError:report['controls'].append('invalid-root-'+str(i))
            else:raise AssertionError('Invalid root admitted')
        for label,entries,kwargs in [('duplicate',[root,root],common),('tooMany',[root]*65,common),
            ('missingWindow',[root],dict(backend_imports=True,partial=True,entry_startup=True))]:
            try:prepare(fixture,decoder,out/('reject-'+label),execution_entry_roots=entries,**kwargs)
            except ValueError:report['controls'].append(label)
            else:raise AssertionError(label)
        caller=next(int(n)+0x140000000 for n,op in present['operations'].items() if op.get('control')=='indirect-call')
        flags=['-std=c11','-Wall','-Wextra','-Werror','-I',out/'sources/jsnow/Windows',
            '-DOBSERVED_TARGET='+hex(symbols['ObservedTarget']),'-DINDIRECT_CALLER='+hex(caller)]
        support=[out/'sources/jsnow/Windows/PreparedGDI.c',out/'sources/jsnow/Windows/PreparedText.m']
        frameworks=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread']
        for level in ('O1','O3'):
            for label,m in [('missing',missing),('present',present)]:
                directory=out/label;units=[directory/n for n in m['translationUnits']] or [directory/'PreparedProgram.c']
                binary=out/(level+'-'+label)
                run(['xcrun','clang',*flags,'-'+level,'-fsanitize=address,undefined','-fno-sanitize-recover=all',*units,
                    out/'sources/Tests/PreparedIndirectEntryChecks.c',*support,*frameworks,'-o',binary],level+'-'+label+'-build')
                for mode in ([0] if label=='missing' else [1,2,3,4]):
                    result=json.loads(run([binary,mode],level+'-'+label+'-'+str(mode)));report['checks'].append(dict(optimization=level,**result))
        guard=BASE/'file-type-v3/memory-O3';proof=read(guard.parent/'receipt.json');assert sha(guard)==proof['artifactSHA256']['memory-O3']
        report['coreGuards']=json.loads(run([guard],'core-guards'));assert report['coreGuards']==old['optimizedGuardChecks']
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        for i,source in enumerate([out/'present'/n for n in present['translationUnits']] or [out/'present/PreparedProgram.c']):
            run(['xcrun','clang',*flags,'-O2','-target','arm64-apple-ios18.0','-isysroot',sdk,'-c',source,'-o',out/f'arm64-{i}.o'],f'arm64-{i}')
        assert all(sha(ROOT/n)==h for n,h in report['sourceSHA256'].items())
        report['status']='EXPLICIT_GUARDED_INDIRECT_PREPARATION_ROOTS_QUALIFIED_DEFAULT_GRAPH_AND_RUNTIME_UNCHANGED_NOT_GAMEPLAY'
    except BaseException as error:
        report['failure']=type(error).__name__+': '+str(error);raise
    finally:
        report['finishedUTC']=datetime.now(timezone.utc).isoformat()
        report['artifactSHA256']={str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file() and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW INDIRECT ENTRY ROOTS DONE '+report['status']+' lane released\n')
    print(json.dumps(dict(status=report['status'],cases=len(report['checks']),controls=report['controls'])))


if __name__=='__main__':main()
