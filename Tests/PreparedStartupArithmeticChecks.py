#!/usr/bin/env python3
"""Compare the observed GTA loop's emitted arithmetic with actual Intel instructions."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from CompileBlocks import compile_block,HELPERS64,legacy
from PrepareInstructions import special_instruction,SPECIAL_HELPERS


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observation',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if any(Path(p.strip()).name in {'clang','clang++','make','cmake','xcodebuild','swiftc','ld'} for p in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):
        raise ValueError('Build lane occupied')
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    receipt=json.loads((args.observation/'receipt.json').read_text());manifest=json.loads((args.observation/'prepared/manifest.json').read_text())
    sample=receipt['result']['sliceSamples'][-1];window=sample['stackMemory'];data=bytes.fromhex(window['hex']);base=int(window['address'],16)
    if not window['readable']:raise ValueError('Readable snapshot required')
    branch=manifest['operations'][str(0x3509941)]
    fallthrough=0x140000000+0x3509941+branch['length']
    taken=fallthrough+branch['displacement']
    if {taken-0x140000000,fallthrough-0x140000000}!=set(branch['successors']):raise ValueError('Branch metadata differs from displacement')
    source_names=['Tests/PreparedStartupArithmeticChecks.py','jsnow/Compiler/CompileBlocks.py','jsnow/Compiler/PrepareInstructions.py',
        'Scripts/generate_aot_block_replay.py','jsnow/Windows/PreparedPE.h','jsnow/Windows/PreparedFloatingPoint.h']
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    proof={'status':'INCOMPLETE','sourceSHA256':{n:sha(ROOT/n) for n in source_names},'commands':[],
        'observationReceiptSHA256':sha(args.observation/'receipt.json'),'gameExecuted':False,'phoneUsed':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as f:f.write('\nJSNOW STARTUP ARITHMETIC sole sequential clang '+out.name+'\n')
    def run(command,name):
        command=list(map(str,command));proof['commands'].append(command)
        r=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=90)
        (out/(name+'.log')).write_text(r.stdout+r.stderr);r.check_returncode();return r.stdout
    try:
        helpers=legacy.HELPERS[legacy.HELPERS.index('static inline __attribute__((always_inline)) uint32_t flags32'):]
        helpers=helpers.replace('PCAotReplayState','JNPreparedCPU').replace('static inline','static inline __attribute__((unused))')
        helpers+=HELPERS64.replace('PCAotReplayState','JNPreparedCPU')+SPECIAL_HELPERS
        functions=[]
        for label,rva in [('read_count',0x3509914),('negative',0x3509916),('add_total',0x3509918),('compare',0x350993f),('branch',0x3509941)]:
            operation=manifest['operations'][str(rva)];special=special_instruction(operation,0x140000000+rva)
            if special is not None:
                functions.append('static int block_'+label+'(JNPreparedCPU *cpu){\n'+'\n'.join(special)+'\nreturn 1;}')
            else:
                text=compile_block({'address':0x140000000+rva,'code':operation['bytes'],'operations':[operation]},label,1)
                text=text[:text.index('static unsigned batch_'+label+'(')].replace('PCAotReplayState','JNPreparedCPU')
                functions.append(text.split('static inline __attribute__((always_inline)) int fixed_',1)[0])
        source=r'''
#include "PreparedPE.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
static uint8_t bytes[] = {'''+','.join(str(v) for v in data)+r'''};
static const uint64_t first='''+str(base)+r''';
uint8_t *jn_prepared_memory(JNPreparedCPU *cpu,uint64_t address,size_t count,int write) {
    (void)cpu;assert(!write);
    return address>=first && count<=sizeof(bytes) && address-first<=sizeof(bytes)-count ? bytes+(address-first):NULL;
}
static inline uint8_t *memory(JNPreparedCPU *s,uint64_t a,unsigned n,int w){return jn_prepared_memory(s,a,n,w);}
static inline __attribute__((unused)) int separate_view(const JNPreparedCPU *s,const uint8_t *p,unsigned n){(void)s;(void)p;return !n;}
static inline uint32_t read32(const uint8_t *p){uint32_t n;memcpy(&n,p,4);return n;}
static inline __attribute__((unused)) uint64_t read64(const uint8_t *p){uint64_t n;memcpy(&n,p,8);return n;}
'''+helpers+'\n'+'\n'.join(functions)+r'''
static uint64_t reference(const uint8_t *count,const uint8_t *pair,uint64_t flags,uint64_t *out_flags) {
    uint64_t value,result_flags;
    __asm__ volatile("movq %2, %%rdx\n\tmovq %3, %%rax\n\tpushq %4\n\tpopfq\n\tmovl (%%rdx), %%edx\n\tnegl %%edx\n\taddl 4(%%rax), %%edx\n\tpushfq\n\tpopq %1\n\tmovq %%rdx, %0"
        : "=&r"(value),"=&r"(result_flags) : "r"(count),"r"(pair),"r"(flags) : "rax","rdx","cc","memory");
    *out_flags=result_flags;return value;
}
static unsigned reference_branch(uint32_t value) {
    uint32_t step=4;unsigned char taken;
    __asm__ volatile("cmpl %2,%1\n\tsetae %0" : "=q"(taken) : "r"(step),"r"(value) : "cc");return taken;
}
int main(void) {
    const uint64_t count_address='''+sample['registers'][2]+',pair_address='+sample['registers'][0]+r''';
    const uint32_t edges[]={0,1,4,0x7fffffff,0x80000000,0xffffffff};
    const uint32_t initial_flags[]={2,3,0x8d7,0x42};unsigned vectors=0;
    uint32_t observed_count=read32(bytes+(count_address-first)),observed_total=read32(bytes+(pair_address-first)+4);
    assert(observed_count==0x5ce && observed_total==0x647);
    for(unsigned k=0;k<37;k++)for(unsigned f=0;f<4;f++) {
        uint32_t count=k==36 ? observed_count:edges[k/6],total=k==36 ? observed_total:edges[k%6];
        memcpy(bytes+(count_address-first),&count,4);memcpy(bytes+(pair_address-first)+4,&total,4);
        JNPreparedCPU cpu={0};for(unsigned r=0;r<16;r++)cpu.reg[r]=UINT64_C(0xfeed000000000000)+r;
        cpu.reg[0]=pair_address;cpu.reg[2]=count_address;cpu.flags=initial_flags[f];
        uint64_t before[16];memcpy(before,cpu.reg,sizeof(before));
        cpu.ip=UINT64_C(0x143509914);assert(block_read_count(&cpu) && cpu.reg[2]==count && cpu.flags==initial_flags[f]);
        cpu.ip=UINT64_C(0x143509916);assert(block_negative(&cpu));
        cpu.ip=UINT64_C(0x143509918);assert(block_add_total(&cpu));
        uint64_t flags=0,expected=reference(bytes+(count_address-first),bytes+(pair_address-first),initial_flags[f],&flags);
        assert(cpu.reg[2]==expected && ((cpu.flags^flags)&0x8d5)==0);
        for(unsigned r=0;r<16;r++)if(r!=2)assert(cpu.reg[r]==before[r]);
        cpu.reg[0]=4;cpu.ip=UINT64_C(0x14350993f);assert(block_compare(&cpu));
        cpu.ip=UINT64_C(0x143509941);assert(block_branch(&cpu));
        assert(cpu.ip==(reference_branch((uint32_t)expected) ? UINT64_C('''+hex(taken)+'''):UINT64_C('''+hex(fallthrough)+r''')));
        vectors++;
    }
    const uint64_t invalid[]={0,first+sizeof(bytes)-3,UINT64_MAX};
    for(unsigned n=0;n<3;n++) {
        JNPreparedCPU cpu={0};cpu.reg[2]=invalid[n];cpu.flags=0x8d7;
        assert(!block_read_count(&cpu) && !cpu.completed && cpu.reg[2]==invalid[n] && cpu.flags==0x8d7);
    }
    printf("{\"hardwareVectors\":%u,\"invalidLoadsRejected\":3,\"observedRemaining\":121,\"flagsAndZeroExtensionMatch\":true}\n",vectors);return 0;
}
'''
        (out/'oracle.c').write_text(source)
        run(['xcrun','clang','-std=c11','-O1','-mno-red-zone','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-I',ROOT/'jsnow/Windows',out/'oracle.c','-o',out/'oracle'],'build')
        proof['result']=json.loads(run([out/'oracle'],'intel-reference'))
        if any(sha(ROOT/n)!=h for n,h in proof['sourceSHA256'].items()):raise ValueError('Sources changed')
        proof['status']='OBSERVED_LOOP_ARITHMETIC_MATCHES_INTEL_NOT_FULL_WINDOWS_ORACLE'
    except BaseException as error:
        proof['failure']=type(error).__name__+': '+str(error);raise
    finally:
        (out/'receipt.json').write_text(json.dumps(proof,indent=2)+'\n')
        with lane.open('a') as f:f.write('JSNOW STARTUP ARITHMETIC DONE '+proof['status']+' lane released\n')
    print(json.dumps({'status':proof['status'],'result':proof['result']}))


if __name__=='__main__':main()
