#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Qualify the reached DIV r64 form against Intel hardware and real PE dispatch."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PrepareInstructions import special_instruction
from PreparePE import prepare

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_bytes())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for n in ['capture','decoder','output']:parser.add_argument('--'+n,type=Path,required=True)
    a=parser.parse_args();prior=read(a.capture)
    assert prior['actualPriorFlsRegistrationHandled'] and prior['result']['resumeAddress']=='0x141815e94'
    changed='jsnow/Compiler/PrepareInstructions.py'
    frozen=ROOT/'Reports/local/jsnow-gta-intake-20261109/division-before-v1'
    for n,h in prior['sourceSHA256'].items():assert sha(frozen/n if n==changed else ROOT/n)==h,n
    busy={'clang','clang++','make','cmake','xcodebuild','swiftc','swift-frontend','ld','owned-startup'}
    assert not any(Path(s.strip()).name in busy for s in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines())
    out=a.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    additions=[str(Path(__file__).resolve().relative_to(ROOT)),'Tests/Fixtures/JsnowUnsignedDivide.c','Tests/PreparedPEChecks.c']
    names=set(prior['sourceSHA256'])|set(additions)
    proof=dict(status='INCOMPLETE',startedUTC=datetime.now(timezone.utc).isoformat(),
        priorCaptureSHA256=sha(a.capture),intentionalChangedSources=[changed],commands=[],
        sourceSHA256={n:sha(ROOT/n)for n in sorted(names)},decoderSHA256=sha(a.decoder),
        gameExecuted=False,phoneUsed=False,guestDivideExceptionDeliveryImplemented=False)
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a')as f:f.write('\nJSNOW DIV R64 sole sequential hardware/PE/iOS checks '+out.name+'\n')
    def run(cmd,label,timeout=120):
        cmd=list(map(str,cmd));proof['commands'].append(cmd)
        r=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=timeout)
        (out/(label+'.log')).write_text(r.stdout+r.stderr);r.check_returncode();return r.stdout
    def decode(raw):
        r=subprocess.run([str(a.decoder),raw.hex()],capture_output=True,text=True,timeout=5)
        if r.returncode:return None
        op=json.loads(r.stdout)['operations'][0];op['bytes']=raw[:op['length']].hex();return op
    try:
        for n in names:
            f=out/'sources'/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes((ROOT/n).read_bytes())
        forms=[];rejected=0
        for reg in range(16):
            raw=bytes([0x48|(reg>>3),0xf7,0xf0|(reg&7)]);op=decode(raw)
            body=special_instruction(op,0x1000)
            assert body is not None and op['rm']==reg
            forms.append('static __attribute__((unused)) int form_'+str(reg)+'(JNPreparedCPU *cpu){\n'+'\n'.join(body)+'\nreturn 1;}')
            for prefix in [b'\x66',b'\x67',b'\xf0',b'\xf2',b'\xf3',b'\x2e',b'\x36',b'\x3e',b'\x26',b'\x64',b'\x65']:
                invalid=decode(prefix+raw)
                assert invalid is None or special_instruction(invalid,0x1000) is None
                rejected+=1
        for raw in [bytes.fromhex(v)for v in ['f7f1','66f7f1','48f7f9','48f731','48f73500000000','48f73424']]:
            op=decode(raw);assert op is None or special_instruction(op,0x1000) is None;rejected+=1
        common='''#include "PreparedPE.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
static unsigned stops;
static uint64_t stopped_target;
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned status,uint64_t target) {
    (void)cpu;assert(status==JN_PREPARED_UNSUPPORTED);stops++;stopped_target=target;return 0;
}
'''+ '\n'.join(forms)
        oracle=common+'''
#include <setjmp.h>
#include <signal.h>
static sigjmp_buf recovery;
static void divide_signal(int sig) { assert(sig==SIGFPE);siglongjmp(recovery,1); }
static int hardware(uint64_t low,uint64_t high,uint64_t divisor,uint64_t *q,uint64_t *r) {
    if(sigsetjmp(recovery,1))return 0;
    __asm__ volatile("divq %2" : "+a"(low),"+d"(high) : "r"(divisor) : "cc");
    *q=low;*r=high;return 1;
}
typedef int (*Form)(JNPreparedCPU *);
static const Form forms[]={'''+','.join('form_'+str(i)for i in range(16))+'''};
int main(void) {
    assert(signal(SIGFPE,divide_signal)!=SIG_ERR);
    unsigned valid=0,faults=0;uint64_t random=UINT64_C(0x354f123dabcd7001);
    for(unsigned reg=0;reg<16;reg++)for(unsigned v=0;v<64;v++) {
        random^=random<<13;random^=random>>7;random^=random<<17;
        uint64_t low=random,high=random>>7,divisor=(random>>1)|1;
        if(v%8==0){low=0;high=0;divisor=1;}
        if(v%8==1){low=UINT64_MAX;high=0;divisor=1;}
        if(v%8==2){low=UINT64_MAX;high=UINT64_MAX-1;divisor=UINT64_MAX;}
        if(v%8==3){low=0;high=1;divisor=2;}
        if(v%8==4){high=divisor;}
        if(v%8==5){divisor=0;}
        if(v==63){low=UINT64_MAX-31;high=0;divisor=1;}
        JNPreparedCPU cpu={0};for(unsigned i=0;i<16;i++)cpu.reg[i]=UINT64_C(0xfeed000000000000)+i;
        cpu.reg[0]=low;cpu.reg[2]=high;if(reg!=0 && reg!=2)cpu.reg[reg]=divisor;
        cpu.ip=0x1000;cpu.flags=v&1 ? 0xad7:0x402;JNPreparedCPU before=cpu;
        uint64_t q=0,r=0;int expected=hardware(cpu.reg[0],cpu.reg[2],cpu.reg[reg],&q,&r);
        unsigned old_stops=stops;int actual=forms[reg](&cpu);assert(actual==expected);
        if(expected) {
            assert(stops==old_stops && cpu.reg[0]==q && cpu.reg[2]==r);valid++;
            for(unsigned i=0;i<16;i++)if(i!=0 && i!=2)assert(cpu.reg[i]==before.reg[i]);
            assert(cpu.ip==before.ip && cpu.flags==before.flags && !cpu.completed);
        } else {
            assert(stops==old_stops+1 && stopped_target==before.ip && !memcmp(&cpu,&before,sizeof(cpu)));faults++;
        }
    }
    printf("{\\"nativeHardwareVectors\\":1024,\\"validResults\\":%u,\\"actualHardwareDivideFaults\\":%u,\\"all16SourceRegisters\\":true,\\"faultStatePreserved\\":true,\\"undefinedFlagsNotComparedToIntel\\":true}\\n",valid,faults);
}
'''
        (out/'oracle.c').write_text(oracle)
        flags=['-std=c11','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=undefined','-I',ROOT/'jsnow/Windows']
        proof['hardware']=[]
        for level in ['O1','O3']:
            binary=out/('oracle-'+level);run(['xcrun','clang',*flags,'-'+level,out/'oracle.c','-o',binary],level+'-build')
            result=json.loads(run([binary],level+'-hardware'));assert result['nativeHardwareVectors']==1024
            proof['hardware'].append(dict(optimization=level,**result))
        proof['unsupportedEncodingsRejected']=rejected
        cc=ROOT/'ThirdParty/downloads/llvm-mingw-20260421-ucrt-macos-universal/bin/x86_64-w64-mingw32-clang'
        proof['peCases']=[]
        for name,defines,status in [('valid',[],0),('zero',['-DDIVISOR=0'],9),('overflow',['-DDIV_HIGH=1'],9)]:
            exe=out/(name+'.exe')
            run([cc,'-O1','-Wall','-Wextra','-Werror','-nostdlib','-fno-builtin','-Wl,--entry,DivideMain','-Wl,--subsystem,console',
                '-Wl,--no-insert-timestamp',*defines,ROOT/'Tests/Fixtures/JsnowUnsignedDivide.c','-lkernel32','-o',exe],name+'-fixture')
            folder=out/(name+'-prepared');manifest=prepare(exe,a.decoder.resolve(),folder,backend_imports=True)
            assert not manifest['unsupportedInstructions']
            units=[folder/n for n in manifest['translationUnits']]or[folder/'PreparedProgram.c']
            binary=out/(name+'-check')
            run(['xcrun','clang',*flags,'-O1',*units,ROOT/'jsnow/Windows/PreparedPE.c',ROOT/'Tests/PreparedPEChecks.c','-o',binary],name+'-build')
            observed=run([binary,exe,'0','',str(status)],name+'-dispatch')
            proof['peCases'].append(dict(case=name,expectedStatus=status,result=json.loads(observed)))
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],'sdk').strip()
        (out/'arm64-emitter.c').write_text(common+'\nint jsnow_divide_arm64_case(JNPreparedCPU *cpu){return form_1(cpu);}\n')
        arm=out/'arm64-emitter.o'
        run(['xcrun','clang','-std=c11','-O2','-Wall','-Wextra','-Werror','-target','arm64-apple-ios18.0','-isysroot',sdk,
            '-I',ROOT/'jsnow/Windows','-c',out/'arm64-emitter.c','-o',arm],'arm64-build')
        proof['arm64ObjectSHA256']=sha(arm)
        assert all(sha(ROOT/n)==h for n,h in proof['sourceSHA256'].items())
        proof['status']='DIV_R64_REGISTER_RESULTS_AND_EXPLICIT_DIVIDE_ERROR_STOPS_VERIFIED_NOT_GAMEPLAY'
    except BaseException as e:proof['failure']=type(e).__name__+': '+str(e);raise
    finally:
        proof['finishedUTC']=datetime.now(timezone.utc).isoformat()
        proof['artifactSHA256']={str(f.relative_to(out)):sha(f)for f in out.rglob('*')if f.is_file()and f.name!='receipt.json'}
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a')as f:f.write('JSNOW DIV R64 DONE '+proof['status']+' lane released\n')
    print(json.dumps({k:proof[k]for k in ['status','unsupportedEncodingsRejected','hardware']}))


if __name__=='__main__':main()
