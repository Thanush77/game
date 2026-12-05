// SPDX-License-Identifier: GPL-2.0-or-later
// Identical authored x86 workloads. CPU-component timing only, not GTA FPS.
#include "../../Tests/BlinkUnicornAdapter.h"
#include <unicorn/x86.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#define CODE UINT64_C(0x140000000)
#define DATA UINT64_C(0x180000000)
#define STACK UINT64_C(0x70000000)
#define GATE UINT64_C(0x71000000)
#define ITERATIONS 1000000U
static void ok(uc_err e){if(e){fprintf(stderr,"IR benchmark: %s\n",uc_strerror(e));exit(1);}}
static double milliseconds(clockid_t clock){struct timespec t;if(clock_gettime(clock,&t))exit(2);return t.tv_sec*1000.0+t.tv_nsec/1e6;}
int main(int argc,char **argv) {
    if(argc!=2)return 2;FILE *out=fopen(argv[1],"w");if(!out)return 3;
    static const uint8_t integer[]={0x48,0xb8,0x88,0x77,0x66,0x55,0x44,0x33,0x22,0x11,
        0x48,0x89,0xc2,0x48,0xc1,0xe2,0x0d,0x48,0x31,0xd0,
        0x48,0x89,0xc2,0x48,0xc1,0xea,0x07,0x48,0x31,0xd0,
        0x48,0x89,0xc2,0x48,0xc1,0xe2,0x11,0x48,0x31,0xd0,
        0xff,0xc9,0x75,0xde,0xc3};
    static const uint8_t memory[]={0x8b,0x07,0xc1,0xe0,5,0x8b,0x57,4,0xc1,0xea,7,0x31,0xd0,
        0x03,0x47,8,0x89,0x07,0x83,0x47,8,0x19,0x31,0x47,4,0xff,0xc9,0x75,0xe3,0xc3};
    static const uint8_t vector[]={0x0f,0x10,0x09,0x66,0x0f,0xef,0xc0,
        0x0f,0x58,0xc1,0x48,0xff,0xca,0x75,0xf8,0x41,0x0f,0x11,0x00,0x31,0xc0,0xc3};
    const uint8_t *programs[]={integer,memory,vector};size_t lengths[]={sizeof(integer),sizeof(memory),sizeof(vector)};
    const char *names[]={"register-xorshift","integer-memory","mixed-SSE-fallback"};
    uint64_t expected=UINT64_C(0x1122334455667788);
    uint32_t expected32[]={0x12345678,0x9abcdef0,0xfeedbeef};
    for(unsigned i=0;i<ITERATIONS;i++){
        expected^=expected<<13;expected^=expected>>7;expected^=expected<<17;
        expected32[0]=((expected32[0]<<5)^(expected32[1]>>7))+expected32[2];
        expected32[2]+=25;expected32[1]^=expected32[0];
    }
    uc_engine *u=NULL;ok(uc_open(UC_ARCH_X86,UC_MODE_64,&u));ok(uc_blink_enable_block_dispatch(u));
    ok(uc_blink_require_api_backing_updates(u));ok(uc_blink_enable_direct_backing(u));
    ok(uc_mem_map(u,CODE,4096,5));ok(uc_mem_map(u,DATA,4096,3));
    ok(uc_mem_map(u,STACK,4096,3));ok(uc_mem_map(u,GATE,4096,5));
    fprintf(out,"{\"scope\":\"Authored CPU workloads on Mac; not GTA, phone or JIT comparison\",\"passed\":true,\"iterations\":%u,\"cases\":[",ITERATIONS);
    for(unsigned k=0;k<3;k++) {
        ok(uc_mem_write(u,CODE,programs[k],lengths[k]));
        uint64_t sp=STACK+4096-40,gate=GATE,args[3]={k==2?DATA:ITERATIONS,ITERATIONS,DATA+32};
        const uint32_t init[]={0x12345678,0x9abcdef0,0xfeedbeef};const float floats[]={1,2,3,4};
        ok(uc_mem_write(u,DATA,k==2?(const void*)floats:(const void*)init,k==2?sizeof(floats):sizeof(init)));
        ok(uc_mem_write(u,sp,&gate,8));ok(uc_reg_write(u,UC_X86_REG_RSP,&sp));
        ok(uc_reg_write(u,UC_X86_REG_RCX,&args[0]));ok(uc_reg_write(u,UC_X86_REG_RDX,&args[1]));
        ok(uc_reg_write(u,UC_X86_REG_R8,&args[2]));uint64_t data=DATA;ok(uc_reg_write(u,UC_X86_REG_RDI,&data));
        PCBlinkExecutionStats before={0},after={0};ok(uc_blink_execution_stats(u,&before));
        double start=milliseconds(CLOCK_THREAD_CPUTIME_ID),wall=milliseconds(CLOCK_MONOTONIC);
        ok(uc_emu_start(u,CODE,GATE,5000000,12000000));
        double ms=milliseconds(CLOCK_THREAD_CPUTIME_ID)-start,wallms=milliseconds(CLOCK_MONOTONIC)-wall;
        ok(uc_blink_execution_stats(u,&after));uint64_t ip=0,rax=0;
        ok(uc_reg_read(u,UC_X86_REG_RIP,&ip));ok(uc_reg_read(u,UC_X86_REG_RAX,&rax));
        int valid=ip==GATE;uint32_t actual[3];
        if(k==0)valid&=rax==expected;
        if(k==1){ok(uc_mem_read(u,DATA,actual,sizeof(actual)));valid&=!memcmp(actual,expected32,sizeof(actual));}
        if(k==2){float actualf[4];ok(uc_mem_read(u,DATA+32,actualf,sizeof(actualf)));for(unsigned i=0;i<4;i++)valid&=actualf[i]==floats[i]*ITERATIONS;}
        uint64_t retired=after.retired_instructions-before.retired_instructions;
        valid&=retired==(k==0?11ULL*ITERATIONS+2:k==1?11ULL*ITERATIONS+1:3ULL*ITERATIONS+5);
        if(!valid){fprintf(stderr,"IR benchmark wrong result or retirement case%u count%llu\n",k,(unsigned long long)retired);return 4;}
        fprintf(out,"%s{\"workload\":\"%s\",\"cpuMilliseconds\":%.6f,\"wallMilliseconds\":%.6f,\"retired\":%llu,\"compactIRInstructions\":%llu,\"chainedBlocks\":%llu,\"dispatchAttempts\":%llu}",
            k?",":"",names[k],ms,wallms,(unsigned long long)retired,
            (unsigned long long)(after.compact_ir_instructions-before.compact_ir_instructions),
            (unsigned long long)(after.chained_blocks-before.chained_blocks),
            (unsigned long long)(after.block_dispatch_attempts-before.block_dispatch_attempts));
    }
    fprintf(out,"]}\n");ok(uc_close(u));return fclose(out)?5:0;
}
