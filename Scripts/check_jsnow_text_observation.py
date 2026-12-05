#!/usr/bin/env python3
"""Qualify read-only cookie observations without executing GTA or changing it."""
import argparse,hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_bytes())
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ['checks','output']:ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();proof=read(a.checks)
    assert proof['status']=='WINDOWS1252_MULTIBYTE_CONVERSION_QUALIFIED_NOT_GAMEPLAY'
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(exist_ok=False)
    sources=set(proof['sourceSHA256'])|{str(Path(__file__).resolve().relative_to(ROOT)),'Tests/GtaTextObservation.h','Tests/PreparedTextWitnessChecks.c','Scripts/compare_jsnow_observed_text_startup.py'}
    r=dict(status='INCOMPLETE',checksSHA256=sha(a.checks),sourceSHA256={n:sha(ROOT/n)for n in sorted(sources)},commands=[],results=[],gameExecuted=False,phoneUsed=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def run(cmd,label):
        cmd=list(map(str,cmd));r['commands'].append(cmd)
        with(out/(label+'.stdout')).open('w')as stdout,(out/(label+'.stderr')).open('w')as stderr:subprocess.run(cmd,cwd=ROOT,stdout=stdout,stderr=stderr,check=True,timeout=300)
        return(out/(label+'.stdout')).read_text()
    with lane.open('a')as f:f.write('\nJSNOW read-only text observation sole build lane '+out.name+'\n')
    try:
        for n,d in proof['sourceSHA256'].items():assert sha(ROOT/n)==d,n
        for n in sources:
            dest=out/'sources'/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/n).read_bytes())
        m=read(a.checks.parent/'prepared/manifest.json');units=[a.checks.parent/'prepared'/n for n in m['translationUnits']] or[a.checks.parent/'prepared/PreparedProgram.c']
        flags=['-std=c11','-Wall','-Wextra','-Werror','-I',out/'sources/jsnow/Windows']
        for level in ['O1','O3']:
            binary=out/level
            run(['xcrun','clang',*flags,'-'+level,'-fsanitize=address,undefined','-fno-sanitize-recover=all',*units,out/'sources/Tests/PreparedTextWitnessChecks.c',out/'sources/jsnow/Windows/PreparedGDI.c',out/'sources/jsnow/Windows/PreparedText.m','-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread','-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-run'));valid=result['validSession']['textCookieWitnessesAtStop'];invalid=result['nullCpu']['textCookieWitnessesAtStop']
            assert valid==[dict(address='0x141e7d680',bytes=8,readable=False,hex=''),dict(address='0x7000feb8',bytes=8,readable=True,hex='8070605040302010'),dict(address='0x7000fe60',bytes=8,readable=True,hex='1122334455667788')]
            assert all(not c['readable'] and not c['hex']for c in invalid)
            r['results'].append(dict(optimization=level,**result,cpuAndStackUnchanged=True))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        run(['xcrun','clang',*flags,'-O2','-target','arm64-apple-ios18.0','-isysroot',sdk,'-c',out/'sources/Tests/PreparedTextWitnessChecks.c','-o',out/'observer-arm64.o'],'arm64-build')
        assert all(sha(ROOT/n)==d for n,d in r['sourceSHA256'].items())
        r['status']='READ_ONLY_TEXT_COOKIE_OBSERVATION_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW text observation DONE '+r['status']+' lane released\n')
    print(json.dumps(dict(status=r['status'],checks=len(r['results']))))
if __name__=='__main__':main()
