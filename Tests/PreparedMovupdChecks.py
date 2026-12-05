#!/usr/bin/env python3
"""Check newly supported MOVUPD emission against this Intel Mac's instruction.

No PC game execution, GPU work or phone operation. Run on the sole build lane.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PrepareVectorInstructions import vector_instruction


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--decoder',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    receipt={'status':'INCOMPLETE','commands':[],'phoneUsed':False,'gameExecuted':False}
    receipt['sourceSHA256']={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in ['Tests/PreparedMovupdChecks.py','jsnow/Compiler/PrepareVectorInstructions.py','jsnow/Compiler/CompileBlocks.py','jsnow/Windows/PreparedPE.h']}
    receipt['decoderSHA256']=hashlib.sha256(args.decoder.read_bytes()).hexdigest()
    def run(command,name,stdin=None):
        command=list(map(str,command));receipt['commands'].append(command)
        result=subprocess.run(command,input=stdin,capture_output=True,text=True,timeout=90)
        (out/(name+'.log')).write_text(result.stdout+result.stderr)
        if result.returncode:raise RuntimeError(name+': '+result.stderr[-1500:])
        return result.stdout
    try:
        names=['store','load','store_reg','load_reg','self_reg']
        encodings=['660f113424','660f103424','660f11f1','660f10f1','660f10f6']
        decoded=run([args.decoder,'--stream'],'decode','\n'.join(encodings)+'\n').splitlines()
        functions=[]
        for name,line in zip(names,decoded):
            operation=json.loads(line)['operations'][0]
            body=vector_instruction(operation,0x140001000)
            if body is None:raise AssertionError('missing '+name)
            functions.append('static int '+name+'(JNPreparedCPU *cpu){\n'+'\n'.join(body)+'\nreturn 1;}')
        if len(functions)!=5:raise AssertionError('decoder output count')
        source=r'''
#include "PreparedPE.h"
#include <assert.h>
#include <string.h>
static uint8_t memory[64];
static unsigned accesses,last_bytes,last_write;
uint8_t *jn_prepared_memory(JNPreparedCPU *cpu,uint64_t address,size_t bytes,int write) {
    (void)cpu;accesses++;last_bytes=(unsigned)bytes;last_write=(unsigned)write;
    return address<=64 && bytes<=64-address ? memory+address:0;
}
static void reference(const uint8_t *source,uint8_t *destination) {
    __asm__ volatile("movupd (%0), %%xmm6\n\tmovupd %%xmm6, (%1)" : : "r"(source),"r"(destination) : "xmm6","memory");
}
'''+ '\n'.join(functions)+r'''
int main(void) {
    JNPreparedCPU cpu={0};uint8_t expected[64],registers[16][16];
    for(unsigned a=0;a<=64;a++) {
        memset(memory,0xa5,64);memcpy(expected,memory,64);
        for(unsigned r=0;r<16;r++)for(unsigned b=0;b<16;b++)cpu.xmm[r][b]=(uint8_t)(r*19+b*31);
        memcpy(registers,cpu.xmm,sizeof(registers));cpu.reg[4]=a;cpu.flags=0x8d5;
        accesses=0;
        if(a<=48)reference(registers[6],expected+a);
        assert(store(&cpu)==(a<=48));assert(!memcmp(memory,expected,64));
        assert(!memcmp(cpu.xmm,registers,sizeof(registers)) && cpu.flags==0x8d5);
        assert(accesses==1 && last_bytes==16 && last_write==1);
        for(unsigned b=0;b<64;b++)memory[b]=(uint8_t)(b*17);
        memcpy(expected,registers[6],16);if(a<=48)reference(memory+a,expected);
        accesses=0;
        assert(load(&cpu)==(a<=48));assert(!memcmp(cpu.xmm[6],expected,16));
        assert(cpu.flags==0x8d5 && accesses==1 && last_bytes==16 && last_write==0);
    }
    accesses=0;reference(cpu.xmm[6],expected);assert(store_reg(&cpu));
    assert(!memcmp(cpu.xmm[1],expected,16));
    for(unsigned b=0;b<16;b++)cpu.xmm[1][b]=(uint8_t)(b*29);
    reference(cpu.xmm[1],expected);assert(load_reg(&cpu));assert(!memcmp(cpu.xmm[6],expected,16));
    assert(self_reg(&cpu));assert(!memcmp(cpu.xmm[6],expected,16));
    assert(cpu.flags==0x8d5 && !accesses);return 0;
}
'''
        (out/'check.c').write_text(source)
        run(['xcrun','clang','-std=c11','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-I',ROOT/'jsnow/Windows',out/'check.c','-o',out/'check'],'compile')
        run([out/'check'],'hardware-reference-check')
        receipt['status']='MOVUPD_EMISSION_MATCHES_INTEL_REFERENCE_WITH_BOUNDS_CHECKS'
    finally:(out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(receipt['status'])


if __name__=='__main__':main()
