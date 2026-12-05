#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the exact observed LOCK XADD against Intel, real guest memory and PE."""
import argparse
from datetime import datetime,timezone
import hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PrepareInstructions import special_instruction,SPECIAL_HELPERS
from CompileBlocks import legacy,HELPERS64
from PreparePE import prepare
def read(p):return json.loads(Path(p).read_bytes())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ['capture','analysis','decoder','output']:ap.add_argument('--'+n,required=True,type=Path)
    a=ap.parse_args();old=read(a.capture);analysis=read(a.analysis)
    assert old['status']=='LOCAL_GTA_CURRENT_WINDOW_REPLAY_OBSERVED_NOT_GAMEPLAY'
    assert analysis['captureReceiptSHA256']==sha(a.capture)
    assert old['result']['resumeAddress']=='0x1418104c7' and old['result']['status']==9 and not old['result']['missingFunction']
    captured=old['result']['finalCodeObservation']['imageProbes'][-1]
    assert captured['readable'] and captured['address']=='0x1418104c7' and bytes.fromhex(captured['hex']).startswith(bytes.fromhex('f00fc101'))
    before=BASE/'locked-xadd-before-v1';frozen=read(before/'manifest.json')
    assert frozen['captureReceiptSHA256']==sha(a.capture) and frozen['analysisSHA256']==sha(a.analysis)
    changed={'jsnow/Compiler/PrepareInstructions.py'}
    for n,h in old['sourceSHA256'].items():
        assert sha(a.capture.parent/'sources'/n)==h,n
        assert sha(before/n if n in changed else ROOT/n)==h,n
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(s.strip()).name in busy for s in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    names=set(old['sourceSHA256'])|{str(Path(__file__).resolve().relative_to(ROOT)),
        'Tests/PreparedLockedXaddChecks.c','Tests/PreparedLockedXaddNativeOracle.c','Tests/Fixtures/JsnowLockedXadd.c','Tests/PreparedPEChecks.c'}
    r=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),commands=[],
        priorCaptureSHA256=sha(a.capture),priorAnalysisSHA256=sha(a.analysis),sourceBeforeManifestSHA256=sha(before/'manifest.json'),
        intentionalChangedSources=sorted(changed),decoderSHA256=sha(a.decoder),
        sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},actualCapturedInstruction='f00fc101',actualAddress='0x1418104c7',
        gameExecuted=False,phoneUsed=False,gameplayQualified=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW exact LOCK XADD sole Intel/PE/ARM64 lane '+out.name+'\n')
    def run(cmd,label,timeout=180):
        cmd=list(map(str,cmd));r['commands'].append(cmd)
        p=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=timeout)
        (out/(label+'.stdout')).write_text(p.stdout);(out/(label+'.stderr')).write_text(p.stderr);p.check_returncode();return p.stdout
    def decode(raw):
        p=subprocess.run([str(a.decoder.resolve()),raw.hex()],capture_output=True,text=True,timeout=5)
        if p.returncode:return None
        o=json.loads(p.stdout)['operations'][0]
        if o['length']!=len(raw):return None
        return dict(o,bytes=raw.hex())
    try:
        for n in names:
            p=out/'sources'/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((ROOT/n).read_bytes())
        oracle=out/'intel-reference'
        run(['xcrun','clang','-std=c11','-O2','-mno-red-zone','-Wall','-Wextra','-Werror',ROOT/'Tests/PreparedLockedXaddNativeOracle.c','-o',oracle],'intel-build')
        ref=json.loads(run([oracle],'intel-reference'));assert ref['caseCount']==len(ref['cases'])==512
        r['intelCaseCount']=512
        op=decode(bytes.fromhex('f00fc101'));assert op and special_instruction(op,0x1418104c7)
        assert op['opcode']==0x1c1 and op['locked'] and not op['registerOperand'] and op['width']==4
        rejected=[]
        for raw in ['0fc101','f00fc001','f00fc1c1','f0480fc101','f0660fc101','f0410fc101','f00fc109',
                    'f00fc14104','f00fc10411','f00fc10500000000','f00fc103','f00fc111']:
            o=decode(bytes.fromhex(raw));assert o is None or special_instruction(o,0x1418104c7)is None;rejected.append(raw)
        for prefix in [b'\xf2',b'\xf3',b'\x67',b'\x2e',b'\x64',b'\x65']:
            raw=prefix+bytes.fromhex('f00fc101');o=decode(raw)
            assert o is None or special_instruction(o,0x1418104c7)is None;rejected.append(raw.hex())
        r['unsupportedEncodingsRejected']=rejected
        helpers=legacy.HELPERS[legacy.HELPERS.index('static inline __attribute__((always_inline)) uint32_t flags32'):]
        helpers=helpers.replace('PCAotReplayState','JNPreparedCPU').replace('static inline','static inline __attribute__((unused))')
        header=helpers+HELPERS64.replace('PCAotReplayState','JNPreparedCPU')+SPECIAL_HELPERS
        header+='\nstatic int form(JNPreparedCPU *cpu){\n'+'\n'.join(special_instruction(op,0x1418104c7))+'\nreturn 1;}\n'
        header+='typedef struct {uint32_t memory,source,before_flags,after_memory,after_rax,after_flags;}Vector;\nstatic const Vector vectors[]={\n'
        for v in ref['cases']:
            assert v['afterRax']==v['memory'] and v['afterMemory']==(v['memory']+v['source'])&0xffffffff
            header+='{'+','.join(str(v[k])+'U'for k in ['memory','source','beforeFlags','afterMemory','afterRax','afterFlags'])+'},\n'
        header+='};\n';(out/'LockedXaddForms.inc').write_text(header)
        flags=['-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',ROOT/'jsnow/Windows','-I',out]
        r['checks']=[]
        for level in ['O1','O3']:
            binary=out/('memory-'+level)
            run(['xcrun','clang',*flags,'-'+level,ROOT/'Tests/PreparedLockedXaddChecks.c',ROOT/'jsnow/Windows/PreparedPE.c','-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-check'))
            assert result['hardwareMatchedCpuAndMemoryCases']==1536 and result['rejectedAddressCases']==10
            r['checks'].append(dict(optimization=level,**result))
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang';r['peCases']=[]
        for name,defines,status in [('ordinary',[],0),('null',['-DXADD_ADDRESS=0'],9),
                ('unaligned',['-DXADD_ADDRESS=0x70000001'],9),('external',['-DXADD_ADDRESS=0x55550000'],9)]:
            exe=out/(name+'.exe')
            run([cc,'-O1','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,XaddMain','-Wl,--subsystem,console',
                '-Wl,--no-insert-timestamp',*defines,ROOT/'Tests/Fixtures/JsnowLockedXadd.c','-lkernel32','-o',exe],name+'-fixture')
            directory=out/('pe-'+name);manifest=prepare(exe,a.decoder.resolve(),directory,backend_imports=True)
            assert not manifest['unsupportedInstructions'] and any(o['bytes']=='f00fc101'for o in manifest['operations'].values())
            units=[directory/n for n in manifest['translationUnits']]or[directory/'PreparedProgram.c'];binary=out/('pe-check-'+name)
            run(['xcrun','clang',*flags,'-O1',*units,ROOT/'jsnow/Windows/PreparedPE.c',ROOT/'Tests/PreparedPEChecks.c','-o',binary],name+'-pe-build')
            result=json.loads(run([binary,exe,'0','',str(status)],name+'-pe-check'));assert result['passed'];r['peCases'].append(dict(case=name,**result))
        guard=BASE/'file-type-v3/memory-O3';assert sha(guard)==read(guard.parent/'receipt.json')['artifactSHA256']['memory-O3']
        r['coreGuards']=json.loads(run([guard],'core-guards'))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip();arm=out/'locked-xadd-arm64.o'
        run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,
             '-I',ROOT/'jsnow/Windows','-I',out,'-c',ROOT/'Tests/PreparedLockedXaddChecks.c','-o',arm],'arm64-build')
        r['arm64ObjectSHA256']=sha(arm)
        assert all(sha(ROOT/n)==h for n,h in r['sourceSHA256'].items())
        r['status']='EXACT_LOCKED_XADD32_MATCHES_INTEL_AND_CHECKED_MEMORY_NOT_GAMEPLAY'
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat();r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW exact LOCK XADD DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r[k]for k in ['status','checks','intelCaseCount','peCases']}))


if __name__=='__main__':main()
