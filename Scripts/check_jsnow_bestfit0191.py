#!/usr/bin/env python3
"""Qualify only the observed GTA U+0191 Windows1252 best-fit requirement."""
import argparse
from datetime import datetime,timezone
import hashlib,json,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--output',type=Path,required=True);a=ap.parse_args()
    prior=BASE/'gta-reverse1252-startup-v1';old=read(prior/'receipt.json')
    capture=BASE/'gta-reverse-input-v1';observed=read(capture/'receipt.json')
    assert observed['status']=='ORIGINAL_GTA_DECLINED_REVERSE_INPUT_CAPTURED_NOT_GAMEPLAY'
    assert observed['sameOriginalExecutionBoundary'] and observed['declinedInput']['cpuAndInputUnchanged']
    assert observed['declinedInput']==read(capture/'declined-input.json')
    for n,h in observed['artifactSHA256'].items():assert sha(capture/n)==h,n
    before=BASE/'bestfit0191-before-v1';frozen=read(before/'manifest.json')
    assert frozen['captureReceiptSHA256']==sha(capture/'receipt.json') and frozen['sourceCaptureSHA256']==sha(capture/'declined-input.json')
    changed={'jsnow/Windows/PreparedWin32.c'}
    for n,h in old['sourceSHA256'].items():
        assert sha(prior/'sources'/n)==h,n
        assert sha(before/n if n in changed else ROOT/n)==h,n
    assert sha(before/'jsnow/Windows/PreparedWin32.c')==frozen['sourceSHA256']
    sdk_prior=BASE/'wide-conversion-v1';sdk_proof=read(sdk_prior/'receipt.json')
    fixture=sdk_prior/'wide-conversion.exe';assert sha(fixture)==sdk_proof['artifactSHA256']['wide-conversion.exe']
    mapping_path=BASE/'windows1252-mapping-reference-v1/receipt.json';mapping=read(mapping_path)
    for n,h in mapping['artifactSHA256'].items():assert sha(mapping_path.parent/n)==h,n
    raw=bytes.fromhex(mapping['utf16LEHex']);assert len(raw)==512 and hashlib.sha256(raw).hexdigest()==mapping['utf16LESHA256']
    words=struct.unpack('<256H',raw);direct={v:i for i,v in enumerate(words)}
    actual_raw=bytes.fromhex(observed['declinedInput']['hex']);actual=struct.unpack('<256H',actual_raw)
    assert [(i,word)for i,word in enumerate(actual)if word not in direct]==[(131,0x191)]
    expected=bytes(direct[word]if word in direct else 0x83 for word in actual)
    reference=mapping_path.parent/'bestfit1252.txt';assert sha(reference)==frozen['referenceSHA256']
    literal=next(row for row in reference.read_text(encoding='utf-8-sig').splitlines()if row.lower().startswith('0x0191'))
    assert literal.split(';')[0].split()==['0x0191','0x83']
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(old['sourceSHA256'])|{str(Path(__file__).resolve().relative_to(ROOT)),
        'Tests/PreparedReverse1252Extra.inc','Tests/PreparedBestFit0191Extra.inc',
        'Tests/PreparedWideConversionChecks.c','Tests/Fixtures/JsnowWideConversion.c'}
    r=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        priorCaptureSHA256=sha(capture/'receipt.json'),priorStartupSHA256=sha(prior/'receipt.json'),
        sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},mappingReferenceReceiptSHA256=sha(mapping_path),
        beforeManifestSHA256=sha(before/'manifest.json'),intentionalChangedRuntimeSources=sorted(changed),
        conversionProfile='Direct Windows1252 plus U+0191 -> 0x83; zero flags and NULL default pointers',
        capturedWordsSHA256=hashlib.sha256(actual_raw).hexdigest(),expectedOutputSHA256=hashlib.sha256(expected).hexdigest(),
        hostLocaleInferred=False,guestRuntimeChanged=True,originalGameChanged=False,
        commands=[],checks=[],phoneUsed=False,gameExecuted=False,gameplayQualified=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def run(cmd,label):
        cmd=list(map(str,cmd));r['commands'].append(cmd)
        with(out/(label+'.stdout')).open('w')as stdout,(out/(label+'.stderr')).open('w')as stderr:
            subprocess.run(cmd,cwd=ROOT,stdout=stdout,stderr=stderr,check=True,timeout=300)
        return(out/(label+'.stdout')).read_text()
    with lane.open('a')as f:f.write('\nJSNOW reached bestfit0191 sole build lane '+out.name+'\n')
    try:
        for n in names:
            p=out/'sources'/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((ROOT/n).read_bytes())
        decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
        manifest=prepare(fixture,decoder,out/'prepared',backend_imports=True,partial=True)
        assert not manifest['unsupportedInstructions'];r['fixtureSHA256']=sha(fixture)
        test=(ROOT/'Tests/PreparedWideConversionChecks.c').read_text()
        assert test.count('int main(void) {')==1 and test.count('    printf(')==1
        test=test.replace('int main(void) {','#include "PreparedReverse1252Extra.inc"\n#include "PreparedBestFit0191Extra.inc"\nint main(void) {')
        test=test.replace('    printf(','    reverse1252_extra();\n    bestfit0191_extra();\n    printf(')
        generated=out/'sources/Tests/PreparedBestFit0191Checks.c';generated.write_text(test)
        # Old extra cases/expectations stay intact; only their broad wording
        # changes in this versioned generated report, not the old receipt/file.
        extra=out/'sources/Tests/PreparedReverse1252Extra.inc'
        extra.write_text(extra.read_text().replace('bestFitStillUnsupported','otherBestFitStillUnsupported'))
        (generated.parent/'Reverse1252Reference.h').write_text('static const uint16_t reverse1252_words[256]={'+','.join(hex(v)for v in words)+'};\n')
        (generated.parent/'BestFit0191Reference.h').write_text('static const uint16_t bestfit_gta_words[256]={'+','.join(hex(v)for v in actual)+'};\n'
            +'static const uint8_t bestfit_gta_bytes[256]={'+','.join(hex(v)for v in expected)+'};\n')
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
            assert len(lines)==3;direct_profile,profile,regression=lines
            assert direct_profile['all256DirectMappings'] and direct_profile['otherBestFitStillUnsupported']
            assert profile['bestfitSdkCases']==4 and profile['bestfitFullCpuCases']==7 and profile['bestfitRejectedCases']==9
            assert regression['sdkCases']==26 and regression['configurationCases']==7 and regression['directAndRejectionCases']==56
            r['checks'].append(dict(optimization=level,profile=profile,directProfile=direct_profile,regression=regression))
        assert all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items())
        guard=BASE/'file-type-v3/memory-O3';guard_proof=read(guard.parent/'receipt.json')
        assert sha(guard)==guard_proof['artifactSHA256']['memory-O3']
        r['coreGuards']=json.loads(run([guard],'core-guards'));assert r['coreGuards']==old['optimizedGuardChecks']
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip();objects=[]
        for i,source in enumerate([out/'sources/jsnow/Windows/PreparedPE.c',out/'sources/jsnow/Windows/PreparedWin32.c',*units]):
            obj=out/f'arm64-{i}.o'
            run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-I',out/'sources/jsnow/Windows',
                '-target','arm64-apple-ios18.0','-isysroot',sdk,'-c',source,'-o',obj],f'arm64-{i}');objects.append(obj)
        archive=out/'libJsnowBestFit0191-arm64.a';run(['xcrun','libtool','-static','-o',archive,*objects],'arm64-archive')
        r['partialArm64ArchiveInfo']=run(['xcrun','lipo','-info',archive],'arm64-info').strip()
        r['status']='ACTUAL_GTA_BESTFIT0191_WINDOWS1252_CONVERSION_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat()
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW reached bestfit0191 DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r[k]for k in ['status','checks']}))


if __name__=='__main__':main()
