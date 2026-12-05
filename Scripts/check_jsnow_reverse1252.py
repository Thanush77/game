#!/usr/bin/env python3
"""Qualify reached direct Windows1252 reverse conversion, retaining all guards."""
import argparse
from datetime import datetime,timezone
import hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--output',type=Path,required=True);a=ap.parse_args()
    prior=BASE/'gta-default-locale-startup-v1';old=read(prior/'receipt.json');analysis=BASE/'default-locale-transition-v1.json'
    assert old['status']=='LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY'
    assert old['result']['resumeAddress']=='0x141812b38' and not old['result']['apiTraceTruncated']
    assert old['result']['apiTrace'][-1]['function']=='WideCharToMultiByte' and old['result']['apiTrace'][-1]['handled']==0
    assert read(analysis)['captureReceiptSHA256']==sha(prior/'receipt.json')
    for n,h in old['artifactSHA256'].items():assert sha(prior/n)==h,n
    before=BASE/'reverse1252-before-v1';frozen=read(before/'manifest.json')
    changed={'jsnow/Windows/PreparedWin32.c'}
    assert frozen['startupReceiptSHA256']==sha(prior/'receipt.json')
    assert frozen['analysisSHA256']==sha(analysis) and set(frozen['filesSHA256'])==changed
    for n,h in old['sourceSHA256'].items():
        assert sha(prior/'sources'/n)==h,n
        assert sha(before/n if n in changed else ROOT/n)==h,n
    sdk_prior=BASE/'wide-conversion-v1';sdk_proof=read(sdk_prior/'receipt.json')
    fixture=sdk_prior/'wide-conversion.exe';assert sha(fixture)==sdk_proof['artifactSHA256']['wide-conversion.exe']
    mapping_path=BASE/'windows1252-mapping-reference-v1/receipt.json';mapping=read(mapping_path)
    for n,h in mapping['artifactSHA256'].items():assert sha(mapping_path.parent/n)==h,n
    raw=bytes.fromhex(mapping['utf16LEHex']);assert len(raw)==512 and hashlib.sha256(raw).hexdigest()==mapping['utf16LESHA256']
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(old['sourceSHA256'])|{str(Path(__file__).resolve().relative_to(ROOT)),
        'Tests/PreparedReverse1252Extra.inc','Tests/PreparedWideConversionChecks.c','Tests/Fixtures/JsnowWideConversion.c'}
    r=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        priorCaptureSHA256=sha(prior/'receipt.json'),priorAnalysisSHA256=sha(analysis),
        sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},mappingReferenceReceiptSHA256=sha(mapping_path),
        previousMapQualificationSHA256=sha(sdk_prior/'receipt.json'),
        beforeManifestSHA256=sha(before/'manifest.json'),intentionalChangedRuntimeSources=sorted(changed),
        conversionProfile='Direct 256-word Windows1252 mapping; zero flags/default pointers; retained bounds and errors',
        hostLocaleInferred=False,guestRuntimeChanged=True,originalGameChanged=False,
        commands=[],checks=[],phoneUsed=False,gameExecuted=False,gameplayQualified=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def run(cmd,label):
        cmd=list(map(str,cmd));r['commands'].append(cmd)
        with(out/(label+'.stdout')).open('w')as stdout,(out/(label+'.stderr')).open('w')as stderr:
            subprocess.run(cmd,cwd=ROOT,stdout=stdout,stderr=stderr,check=True,timeout=300)
        return(out/(label+'.stdout')).read_text()
    with lane.open('a')as f:f.write('\nJSNOW direct reverse1252 sole build lane '+out.name+'\n')
    try:
        for n in names:
            p=out/'sources'/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((ROOT/n).read_bytes())
        decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
        manifest=prepare(fixture,decoder,out/'prepared',backend_imports=True,partial=True)
        assert not manifest['unsupportedInstructions'];r['fixtureSHA256']=sha(fixture)
        test=(ROOT/'Tests/PreparedWideConversionChecks.c').read_text()
        assert test.count('int main(void) {')==1 and test.count('    printf(')==1
        test=test.replace('int main(void) {','#include "PreparedReverse1252Extra.inc"\nint main(void) {')
        test=test.replace('    printf(','    reverse1252_extra();\n    printf(')
        generated=out/'sources/Tests/PreparedWide1252Checks.c';generated.write_text(test)
        words=[int.from_bytes(raw[i:i+2],'little')for i in range(0,512,2)]
        (generated.parent/'Reverse1252Reference.h').write_text('static const uint16_t reverse1252_words[256]={'+','.join(hex(v)for v in words)+'};\n')
        old_command=next(c for c in sdk_proof['commands']if any('PreparedWideConversionChecks.c'in str(v)for v in c))
        defines=[v for v in old_command if v.startswith('-D')]
        units=[out/'prepared'/n for n in manifest['translationUnits']]or[out/'prepared/PreparedProgram.c']
        for level in ['O1','O3']:
            binary=out/level
            run(['xcrun','clang','-std=c11','-'+level,'-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',out/'sources/jsnow/Windows',
                *defines,*units,generated,out/'sources/jsnow/Windows/PreparedGDI.c',out/'sources/jsnow/Windows/PreparedText.m',
                '-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread','-o',binary],level+'-build')
            lines=[json.loads(v)for v in run([binary,out/(level+'-kernel32.dll')],level+'-run').splitlines()]
            assert len(lines)==2
            profile,regression=lines
            assert profile['reverseSdkCases']==8 and profile['reverseFullCpuCases']==6 and profile['reverseRejectedCases']==3
            assert profile['all256DirectMappings'] and profile['bestFitStillUnsupported']
            assert regression['sdkCases']==22 and regression['configurationCases']==7
            assert regression['directAndRejectionCases']==sdk_proof['checks'][0]['directAndRejectionCases']+9
            r['checks'].append(dict(optimization=level,profile=profile,regression=regression))
        assert all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items())
        guard=BASE/'file-type-v3/memory-O3';guard_proof=read(guard.parent/'receipt.json')
        assert sha(guard)==guard_proof['artifactSHA256']['memory-O3']
        r['coreGuards']=json.loads(run([guard],'core-guards'));assert r['coreGuards']==old['optimizedGuardChecks']
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip();objects=[]
        for i,source in enumerate([out/'sources/jsnow/Windows/PreparedPE.c',out/'sources/jsnow/Windows/PreparedWin32.c',*units]):
            obj=out/f'arm64-{i}.o'
            run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-I',out/'sources/jsnow/Windows',
                '-target','arm64-apple-ios18.0','-isysroot',sdk,'-c',source,'-o',obj],f'arm64-{i}');objects.append(obj)
        archive=out/'libJsnowReverse1252-arm64.a';run(['xcrun','libtool','-static','-o',archive,*objects],'arm64-archive')
        r['partialArm64ArchiveInfo']=run(['xcrun','lipo','-info',archive],'arm64-info').strip()
        r['status']='DIRECT_WINDOWS1252_REVERSE_MAPPING_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat()
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW direct reverse1252 DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r[k]for k in ['status','checks']}))
if __name__=='__main__':main()
