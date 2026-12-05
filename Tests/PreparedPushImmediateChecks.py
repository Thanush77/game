#!/usr/bin/env python3
"""Check emitted PUSH immediates with Intel hardware and the real checked runtime."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'jsnow/Compiler'))
from PrepareInstructions import special_instruction


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--decoder',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if any(Path(p.strip()).name in {'clang','clang++','xcodebuild','make','cmake','swiftc','swift-frontend','ld'}
           for p in subprocess.check_output(['ps','-Ao','comm='],text=True).splitlines()):
        raise ValueError('Build lane occupied')
    out=args.output.resolve();out.relative_to(ROOT/'Reports/local');out.mkdir(parents=True,exist_ok=False)
    tracked=['Tests/PreparedPushImmediateChecks.py','jsnow/Compiler/PrepareInstructions.py','jsnow/Compiler/CompileBlocks.py',
             'jsnow/Windows/PreparedPE.h','jsnow/Windows/PreparedPE.c','jsnow/Windows/PreparedAddressSpace.h','jsnow/Windows/PreparedCallbacks.h']
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    receipt={'status':'INCOMPLETE','commands':[],'sourceSHA256':{n:sha(ROOT/n) for n in tracked},
             'decoderSHA256':sha(args.decoder),'phoneUsed':False,'gameExecuted':False}
    lane=ROOT/'Reports/local/wine-pipeline.log'
    with lane.open('a') as log:log.write('\nJSNOW PUSH IMMEDIATE sole sequential clang '+out.name+'\n')
    def run(command,name,stdin=None):
        command=list(map(str,command));receipt['commands'].append(command)
        result=subprocess.run(command,input=stdin,capture_output=True,text=True,timeout=90,cwd=ROOT)
        (out/(name+'.log')).write_text(result.stdout+result.stderr);result.check_returncode();return result.stdout
    try:
        encodings=['6a00','6a7f','6a80','6aff','6800000000','687f000000','6880000000','68ffffff7f','6800000080','68ffffffff','486a80']
        decoded=run([args.decoder,'--stream'],'decode','\n'.join(encodings)+'\n').splitlines()
        if len(decoded)!=len(encodings):raise AssertionError('decoder output count')
        functions=[];references=[]
        for index,(encoding,line) in enumerate(zip(encodings,decoded)):
            operation=json.loads(line)['operations'][0];operation['bytes']=encoding
            body=special_instruction(operation,0x140001000)
            if body is None:raise AssertionError('missing PUSH immediate emission')
            for field,value in [('operand16',1),('locked',1),('repeat',3),('segment',6),('address64',False)]:
                altered={**operation,field:value}
                if special_instruction(altered,0x140001000) is not None:raise AssertionError('unsupported prefix accepted: '+field)
            functions.append('static int push_'+str(index)+'(JNPreparedCPU *cpu){\n'+'\n'.join(body)+'\nreturn 1;}')
            byte_text=','.join('0x'+encoding[n:n+2] for n in range(0,len(encoding),2))
            references.append('static uint64_t reference_'+str(index)+'(void){uint64_t value,flags[2];\n'
                '__asm__ volatile("pushfq\\n\\tpopq %%rax\\n\\tmovq %%rax, (%1)\\n\\t.byte '+byte_text+
                '\\n\\tpopq %0\\n\\tpushfq\\n\\tpopq %%rax\\n\\tmovq %%rax, 8(%1)" : "=&r"(value) : "r"(flags) : "rax","memory");\n'
                'assert(flags[0]==flags[1]);return value;}')
        source=r'''
#include "PreparedPE.h"
#include "PreparedAddressSpace.h"
#include <assert.h>
#include <string.h>
const uint8_t jn_prepared_original[1]={0},jn_prepared_image[1]={0};
const size_t jn_prepared_original_size=1,jn_prepared_image_size=1;
const uint64_t jn_prepared_base=0x140000000,jn_prepared_entry=0x140000000;
const uint32_t jn_prepared_guard_version=1;
const JNPreparedSection jn_prepared_sections[1]={{0}};
const size_t jn_prepared_section_count=0;
const JNPreparedImport jn_prepared_imports[1]={{0}};
const size_t jn_prepared_import_count=0;
const JNPreparedResource jn_prepared_resources[1]={{0}};
const size_t jn_prepared_resource_count=0;
const char jn_prepared_input_sha256[]="fixture";
const uint64_t jn_prepared_return_sites[1]={0},jn_prepared_code_targets[1]={0},jn_prepared_tls_callbacks[1]={0};
const size_t jn_prepared_return_site_count=0,jn_prepared_code_target_count=0,jn_prepared_tls_callback_count=0;
const uint32_t jn_prepared_tls_template=0,jn_prepared_tls_bytes=0,jn_prepared_tls_zeros=0,jn_prepared_tls_index=0;
'''+ '\n'.join(functions+references)+'''
static int (*const pushes[])(JNPreparedCPU *)={'''+','.join('push_'+str(n) for n in range(len(functions)))+'''};
static uint64_t (*const references[])(void)={'''+','.join('reference_'+str(n) for n in range(len(functions)))+r'''};
int jn_prepared_execute(JNPreparedCPU *cpu) {
    uint8_t *memory=jn_prepared_memory(cpu,JN_PREPARED_STACK_BASE,128,1);assert(memory);
    for(size_t test=0;test<sizeof(pushes)/sizeof(pushes[0]);test++) {
        memset(memory,0xa5,128);uint8_t expected[128];memcpy(expected,memory,128);
        uint64_t value=references[test]();memcpy(expected+56,&value,8);
        for(unsigned n=0;n<16;n++)cpu->reg[n]=0xface0000+n;
        cpu->reg[4]=JN_PREPARED_STACK_BASE+64;cpu->flags=0x8d5;
        uint64_t registers[16];memcpy(registers,cpu->reg,sizeof(registers));registers[4]-=8;
        assert(pushes[test](cpu));assert(!memcmp(memory,expected,128));
        assert(!memcmp(registers,cpu->reg,sizeof(registers)) && cpu->flags==0x8d5);
        const uint64_t invalid[]={0,7,JN_PREPARED_STACK_BASE,JN_PREPARED_STACK_BASE+7,JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES+8,UINT64_MAX};
        for(size_t n=0;n<sizeof(invalid)/sizeof(invalid[0]);n++) {
            cpu->reg[4]=invalid[n];memcpy(registers,cpu->reg,sizeof(registers));
            assert(!pushes[test](cpu));assert(!memcmp(registers,cpu->reg,sizeof(registers)));
            assert(!memcmp(memory,expected,128) && cpu->flags==0x8d5);
        }
    }
    jn_prepared_exit(cpu,0);return 1;
}
int main(void) {
    int status=0;JNPreparedResult result={0};
    JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,1,NULL,&status);assert(session && !status);
    (void)jn_prepared_session_step(session,1000,&result);
    assert(result.exited && !result.exit_code && result.status==JN_PREPARED_ACCESS);
    jn_prepared_session_destroy(session);return 0;
}
'''
        (out/'check.c').write_text(source)
        run(['xcrun','clang','-std=c11','-O1','-mno-red-zone','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
             '-I',ROOT/'jsnow/Windows',out/'check.c',ROOT/'jsnow/Windows/PreparedPE.c','-o',out/'check'],'compile')
        run([out/'check'],'hardware-reference-check')
        if any(sha(ROOT/n)!=digest for n,digest in receipt['sourceSHA256'].items()):raise ValueError('Sources changed')
        receipt.update(status='PUSH_IMMEDIATE_MATCHES_INTEL_AND_CHECKED_STACK',encodings=encodings,rejectedPrefixVariants=55)
    finally:
        (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        with lane.open('a') as log:log.write('JSNOW PUSH IMMEDIATE DONE '+receipt['status']+' lane released\n')
    print(receipt['status'])


if __name__=='__main__':main()
