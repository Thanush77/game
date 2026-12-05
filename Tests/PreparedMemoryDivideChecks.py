#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Qualify the captured DIV qword [RBX+disp32] without executing GTA."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Reports/local/jsnow-gta-intake-20261109'
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PrepareInstructions import special_instruction
from PreparePE import prepare

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_bytes())

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    capture_path=BASE/'gta-adjacent-constructors-startup-v1/receipt.json'
    capture=read(capture_path)
    frozen=BASE/'memory-divide-before-v1'
    index=read(frozen/'manifest.json')
    changed='jsnow/Compiler/PrepareInstructions.py'
    assert index['priorCaptureSHA256']==sha(capture_path)
    assert sha(frozen/changed)==index['filesSHA256'][changed]==capture['sourceSHA256'][changed]
    assert capture['result']['resumeAddress']=='0x1412e3ce4'
    assert index['candidateBytes']=='48f7b3e8010000' and not index['candidateExecuted']
    for n,d in capture['sourceSHA256'].items():
        if sha(ROOT/n)==d:continue
        if n==changed:assert sha(frozen/n)==d;continue
        assert n=='Scripts/replay_jsnow_vm_forwarder.py',n
        older=BASE/'vm-forwarder-driver-before-v2'
        assert read(older/'manifest.json')['filesSHA256'][n]==sha(older/n)==d
    decoder=ROOT/'Reports/local/jsnow-m6-20261105/gta-startup-v13-page-tail/decode-pe'
    manifest=read(BASE/'gta-adjacent-constructors-code-v2/prepared/manifest.json')
    assert sha(decoder)==manifest['decoderSHA256']
    spec=importlib.util.spec_from_file_location('before_memory_divide',frozen/changed)
    old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
    # Every previously decoded operation keeps exactly the old emission.
    for n,op in manifest['operations'].items():
        if 'width' not in op:
            assert op['control']=='unsupported' and (op.get('codeWindowRequired') or op.get('codeWindowBoundary')),n
            continue
        assert special_instruction(op,0x140000000+int(n))==old.special_instruction(op,0x140000000+int(n)),n
    busy={'clang','clang++','ld','make','cmake','xcodebuild','swiftc','swift-frontend','owned-startup'}
    assert not any(Path(n.strip()).name in busy for n in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    additions=['Tests/PreparedMemoryDivideChecks.py','Tests/MemoryDivideIntelOracle.c',
        'Tests/PreparedMemoryDivideChecks.c','Tests/Fixtures/JsnowMemoryDivide.c','Tests/PreparedPEChecks.c']
    names=set(capture['sourceSHA256'])|set(additions)
    r=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),commands=[],
        captureReceiptSHA256=sha(capture_path),frozenCompilerManifestSHA256=sha(frozen/'manifest.json'),
        sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},decoderSHA256=sha(decoder),
        priorOperationEmissionsUnchanged=len(manifest['operations']),
        instructionReference='https://www.intel.com/content/dam/www/public/us/en/documents/manuals/64-ia-32-architectures-software-developer-vol-2a-manual.pdf#page=387',
        guestDivideExceptionDeliveryImplemented=False,gameExecuted=False,phoneUsed=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW MEMORY DIVIDE sole sequential Intel/core/PE/ARM64 lane '+out.name+'\n')
    def run(cmd,label,timeout=180):
        cmd=list(map(str,cmd));r['commands'].append(cmd)
        result=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=timeout)
        (out/(label+'.log')).write_text(result.stdout+result.stderr)
        result.check_returncode();return result.stdout
    def decode(raw):
        result=subprocess.run([str(decoder),raw.hex()],capture_output=True,text=True,timeout=5)
        if result.returncode:return None
        op=json.loads(result.stdout)['operations'][0];op['bytes']=raw[:op['length']].hex();return op
    try:
        for n in names:
            dst=out/'sources'/n;dst.parent.mkdir(parents=True,exist_ok=True)
            subprocess.run(['cp','-c',ROOT/n,dst],check=True)
        bodies=[];rejected=0
        for i,disp in enumerate((488,0,-8,2147483647,-2147483648)):
            raw=bytes.fromhex('48f7b3')+struct.pack('<i',disp);op=decode(raw)
            body=special_instruction(op,0x1000);assert body and old.special_instruction(op,0x1000)is None
            bodies.append('static __attribute__((unused)) int form_'+str(i)+'(JNPreparedCPU *cpu){\n'+'\n'.join(body)+'\nreturn 1;}')
            for prefix in ('66','67','f0','f2','f3','2e','36','3e','26','64','65'):
                bad=decode(bytes.fromhex(prefix)+raw)
                assert bad is None or special_instruction(bad,0x1000)is None
                rejected+=1
        # Other memory base/SIB/RIP, widths, redundant REX and signed divide remain stops.
        for raw in ('f7b3e8010000','6648f7b3e8010000','48f7bbe8010000','48f733',
                    '48f77308','48f73500000000','48f73424','4948f7b3e8010000',
                    '49f7b3e8010000','48f7b1e8010000'):
            bad=decode(bytes.fromhex(raw));assert bad is None or special_instruction(bad,0x1000)is None,raw
            rejected+=1
        header='\n'.join(bodies)+'\ntypedef int (*MemoryDivideForm)(JNPreparedCPU *);\nstatic const MemoryDivideForm memory_divide_forms[]={form_0,form_1,form_2,form_3,form_4};\n'
        (out/'memory-divide-forms.h').write_text(header)
        flags=['-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
            '-fno-sanitize-recover=undefined','-I',ROOT/'jsnow/Windows','-I',out]
        r['hardware']=[];r['coreMemory']=[]
        for level in ('O1','O3'):
            binary=out/('oracle-'+level)
            run(['xcrun','clang',*flags,'-'+level,ROOT/'Tests/MemoryDivideIntelOracle.c','-o',binary],level+'-oracle-build')
            result=json.loads(run([binary],level+'-oracle'));assert result['hardwareMemoryVectors']==2560
            r['hardware'].append(dict(optimization=level,**result))
            binary=out/('core-'+level)
            run(['xcrun','clang',*flags,'-'+level,ROOT/'Tests/PreparedMemoryDivideChecks.c',
                ROOT/'jsnow/Windows/PreparedPE.c','-o',binary],level+'-core-build')
            result=json.loads(run([binary],level+'-core'));assert result['coreMemoryCases']==12
            r['coreMemory'].append(dict(optimization=level,**result))
        r['unsupportedEncodingsRejected']=rejected
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        r['peCases']=[]
        for name,defines,status in (('valid',[],0),('zero',['-DDIVISOR=0'],9),('overflow',['-DDIV_HIGH=8192'],9)):
            exe=out/(name+'.exe')
            run([cc,'-O1','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,DivideMain',
                '-Wl,--subsystem,console','-Wl,--no-insert-timestamp',*defines,
                ROOT/'Tests/Fixtures/JsnowMemoryDivide.c','-lkernel32','-o',exe],name+'-fixture')
            folder=out/(name+'-prepared');m=prepare(exe,decoder,folder,backend_imports=True)
            assert not m['unsupportedInstructions']
            units=[folder/n for n in m['translationUnits']]or[folder/'PreparedProgram.c']
            binary=out/(name+'-check')
            run(['xcrun','clang',*flags,'-O1',*units,ROOT/'jsnow/Windows/PreparedPE.c',
                ROOT/'Tests/PreparedPEChecks.c','-o',binary],name+'-build')
            observed=json.loads(run([binary,exe,'0','',str(status)],name+'-dispatch'))
            r['peCases'].append(dict(case=name,expectedStatus=status,result=observed))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        arm_source='#include "PreparedPE.h"\n#include <string.h>\nstatic uint64_t prepared_read(const uint8_t*p,unsigned b){uint64_t v=0;memcpy(&v,p,b);return v;}\n'+header+'\nint jsnow_memory_divide_arm64(JNPreparedCPU*c,unsigned n){return memory_divide_forms[n%5](c);}\n'
        (out/'arm64-emitter.c').write_text(arm_source)
        obj=out/'arm64-emitter.o'
        run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0',
            '-isysroot',sdk,'-I',ROOT/'jsnow/Windows','-c',out/'arm64-emitter.c','-o',obj],'arm64-build')
        r['arm64ObjectSHA256']=sha(obj)
        assert all(sha(ROOT/n)==d for n,d in r['sourceSHA256'].items())
        r['status']='DIV_RBX_DISP32_INTEL_CHECKED_MEMORY_AND_OWNED_PE_QUALIFIED_NOT_GAMEPLAY'
    except BaseException as e:r['failure']=type(e).__name__+': '+str(e);raise
    finally:
        r['finishedUTC']=datetime.now(timezone.utc).isoformat()
        r['artifactSHA256']={str(p.relative_to(out)):sha(p)for p in out.rglob('*')if p.is_file()and p.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(r,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW MEMORY DIVIDE DONE '+r['status']+' lane released\n')
    print(json.dumps({k:r[k]for k in ('status','hardware','coreMemory','unsupportedEncodingsRejected')}))

if __name__=='__main__':main()
