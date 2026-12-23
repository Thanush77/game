#!/usr/bin/env python3
"""Qualify exact reached F3 C3 with Intel, owned PE, CPU and rejected frames."""
import argparse,difflib,hashlib,json,re,subprocess,sys
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PreparePE import prepare,is_repeat_near_return

def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--output',type=Path,required=True);a=ap.parse_args()
    prior=BASE/'gta-character-type-startup-v1';old=read(prior/'receipt.json');analysis=BASE/'character-type-transition-v1.json';before=BASE/'repeat-return-before-v1';frozen=read(before/'manifest.json')
    assert old['status']=='LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY' and old['result']['resumeAddress']=='0x14180b864'
    assert frozen['startupReceiptSHA256']==read(analysis)['captureReceiptSHA256']==sha(prior/'receipt.json') and frozen['analysisSHA256']==sha(analysis)
    changed={'jsnow/Compiler/PreparePE.py'};assert set(frozen['filesSHA256'])==changed
    for n,h in old['artifactSHA256'].items():assert sha(prior/n)==h,n
    for n,h in old['sourceSHA256'].items():
        assert sha(prior/'sources'/n)==h,n
        assert sha(before/n if n in changed else ROOT/n)==h,n
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(old['sourceSHA256'])|{str(Path(__file__).resolve().relative_to(ROOT)),'Tests/Fixtures/JsnowRepeatReturn.c','Tests/PreparedRepeatReturnChecks.c','Tests/RepeatReturnIntelOracle.c'}
    r=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),priorCaptureSHA256=sha(prior/'receipt.json'),priorAnalysisSHA256=sha(analysis),sourceBeforeManifestSHA256=sha(before/'manifest.json'),intentionalChangedSources=sorted(changed),sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},commands=[],checks=[],phoneUsed=False,gameExecuted=False,gameplayQualified=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    def run(cmd,label):
        cmd=list(map(str,cmd));r['commands'].append(cmd)
        with(out/(label+'.stdout')).open('w')as stdout,(out/(label+'.stderr')).open('w')as stderr:subprocess.run(cmd,cwd=ROOT,stdout=stdout,stderr=stderr,check=True,timeout=300)
        return(out/(label+'.stdout')).read_text()
    with lane.open('a')as f:f.write('\nJSNOW exact repeat return sole build lane '+out.name+'\n')
    try:
        for n in names:
            p=out/'sources'/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((ROOT/n).read_bytes())
        (out/'intentional.patch').write_text(''.join(difflib.unified_diff((before/'jsnow/Compiler/PreparePE.py').read_text().splitlines(True),(ROOT/'jsnow/Compiler/PreparePE.py').read_text().splitlines(True),fromfile='before/PreparePE.py',tofile='current/PreparePE.py')))
        decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe';r['decoderSHA256']=sha(decoder)
        prefixes=[0x66,0x67,0xf0,0xf2,0xf3,0x64,0x65,0x40,0x48,0x4f,0x2e]
        encodings={bytes([x,0xc3])for x in prefixes}|{bytes([x,0xf3,0xc3])for x in prefixes}|{bytes([x,y,0xc3])for x in prefixes for y in prefixes}|{b'\xc3',b'\xf3\xc3'}
        encodings=sorted(encodings);decoded=subprocess.run([decoder,'--stream'],input=''.join(v.hex()+'\n'for v in encodings),capture_output=True,text=True,check=True,timeout=60)
        (out/'decoder.stdout').write_text(decoded.stdout);(out/'decoder.stderr').write_text(decoded.stderr)
        accepted=0;rejected=0
        for raw,line in zip(encodings,decoded.stdout.splitlines(),strict=True):
            op=json.loads(line)['operations'][0];op['bytes']=raw[:op['length']].hex()
            got=is_repeat_near_return(op);expected=raw==b'\xf3\xc3';assert got==expected,(raw.hex(),op,got)
            accepted+=got;rejected+=not got
        r['exactPrefixFormsAccepted']=accepted;r['otherPrefixClassifierFormsRejected']=rejected
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang';fixture=out/'repeat-return.exe'
        run([cc,'-O0','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,ReturnMain','-Wl,--subsystem,console','-Wl,--no-insert-timestamp',out/'sources/Tests/Fixtures/JsnowRepeatReturn.c','-lkernel32','-o',fixture],'sdk-fixture')
        symbols={}
        for line in run([cc.parent/'llvm-nm','-n',fixture],'symbols').splitlines():
            v=line.split()
            if len(v)==3 and v[2].startswith(('Return','Repeat')):symbols[v[2]]=int(v[0],16)
        m=prepare(fixture,decoder,out/'prepared',backend_imports=True,partial=True);assert not m['unsupportedInstructions']
        calls=[(int(k),v)for k,v in m['operations'].items()if v.get('callTarget')==symbols['RepeatReturn']-0x140000000];assert len(calls)==1
        defines=['-D'+re.sub(r'(?<!^)(?=[A-Z])','_',n).upper()+'='+hex(v)for n,v in symbols.items()]
        defines+=['-DRETURN_TARGET='+hex(0x140000000+calls[0][0]+calls[0][1]['length'])]
        units=[out/'prepared'/n for n in m['translationUnits']]or[out/'prepared/PreparedProgram.c']
        flags=['-std=c11','-Wall','-Wextra','-Werror','-I',out/'sources/jsnow/Windows'];graphics=[out/'sources/jsnow/Windows/PreparedGDI.c',out/'sources/jsnow/Windows/PreparedText.m'];frameworks=['-framework','CoreGraphics','-framework','CoreText','-framework','CoreFoundation','-pthread']
        for level in ['O1','O3']:
            binary=out/level
            run(['xcrun','clang',*flags,'-'+level,'-fsanitize=address,undefined','-fno-sanitize-recover=all',*defines,*units,out/'sources/Tests/PreparedRepeatReturnChecks.c',*graphics,*frameworks,'-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-run'));assert result['sdkCases']==1 and result['fullCpuCases']==64 and result['rejectedCases']==7;r['checks'].append(dict(optimization=level,**result))
        oracle=out/'intel-oracle';run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-mno-red-zone',out/'sources/Tests/RepeatReturnIntelOracle.c','-o',oracle],'intel-build');r['intelOracle']=json.loads(run([oracle],'intel-run'));assert r['intelOracle']['intelCases']==128
        guard=BASE/'file-type-v3/memory-O3';proof=read(guard.parent/'receipt.json');assert sha(guard)==proof['artifactSHA256']['memory-O3'];r['coreGuards']=json.loads(run([guard],'core-guards'));assert r['coreGuards']==old['optimizedGuardChecks']
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip();objects=[]
        for i,source in enumerate([out/'sources/jsnow/Windows/PreparedPE.c',out/'sources/jsnow/Windows/PreparedWin32.c',*units]):
            obj=out/f'arm64-{i}.o';run(['xcrun','clang',*flags,'-O2','-target','arm64-apple-ios18.0','-isysroot',sdk,'-c',source,'-o',obj],f'arm64-{i}');objects.append(obj)
        archive=out/'libJsnowRepeatReturn-arm64.a';run(['xcrun','libtool','-static','-o',archive,*objects],'arm64-archive');r['partialArm64ArchiveInfo']=run(['xcrun','lipo','-info',archive],'arm64-info').strip()
        assert all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items())
        r['status']='EXACT_REPEAT_NEAR_RETURN_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat();r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'};(out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW exact repeat return DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r[k]for k in ['status','checks','intelOracle']}))
if __name__=='__main__':main()
