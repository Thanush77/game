// SPDX-License-Identifier: GPL-2.0-or-later
// Original x64 workload: eight data pages that collided in the four-entry
// operand cache. Includes warm-cache permission revocation and remapping.
#include "BlinkUnicornAdapter.h"
#include <unicorn/x86.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#define CODE UINT64_C(0x140000000)
#define DATA UINT64_C(0x180000000)
#define LOOPS 1000000U
static void check(int ok,const char *what) { if(!ok){fprintf(stderr,"FAIL %s\n",what);exit(1);} }
static void good(uc_err e) { check(e==UC_ERR_OK,uc_strerror(e)); }
static void put(uc_engine *u,int r,uint64_t v) { good(uc_reg_write(u,r,&v)); }
static uint64_t get(uc_engine *u,int r) { uint64_t v=0;good(uc_reg_read(u,r,&v));return v; }
static double now(void) { struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec/1e9; }
int main(void) {
    uc_engine *u=NULL;good(uc_open(UC_ARCH_X86,UC_MODE_64,&u));good(uc_blink_enable_block_dispatch(u));
    good(uc_mem_map(u,CODE,4096,UC_PROT_READ|UC_PROT_EXEC));
    for(unsigned i=0;i<8;i++) {
        good(uc_mem_map(u,DATA+i*16384,4096,UC_PROT_READ|UC_PROT_WRITE));
        uint32_t value=i+1;good(uc_mem_write(u,DATA+i*16384,&value,4));
    }
    // ADD EAX,[RDI+disp32] x8; SUB ECX,1; JNZ loop. No game bytes.
    uint8_t code[64]={0};size_t n=0;
    for(unsigned i=0;i<8;i++) { code[n++]=0x03;code[n++]=0x87;uint32_t d=i*16384;memcpy(code+n,&d,4);n+=4; }
    code[n++]=0x83;code[n++]=0xe9;code[n++]=1;code[n++]=0x75;code[n]=(uint8_t)(-(int)(n+1));n++;
    good(uc_mem_write(u,CODE,code,n));put(u,UC_X86_REG_RDI,DATA);
    double seconds[3];
    for(unsigned r=0;r<3;r++) {
        put(u,UC_X86_REG_RAX,0);put(u,UC_X86_REG_RCX,LOOPS);
        PCBlinkExecutionStats a,b;good(uc_blink_execution_stats(u,&a));double t=now();
        good(uc_emu_start(u,CODE,CODE+n,30000000,LOOPS*10U));seconds[r]=now()-t;
        good(uc_blink_execution_stats(u,&b));
        check(get(u,UC_X86_REG_RAX)==LOOPS*36U && get(u,UC_X86_REG_RCX)==0 && get(u,UC_X86_REG_RIP)==CODE+n,"all loads and loop state exact");
        check(b.retired_instructions-a.retired_instructions==LOOPS*10U,"exact retired instruction count");
    }
    good(uc_mem_protect(u,DATA+7*16384,4096,0));
    put(u,UC_X86_REG_RAX,0);put(u,UC_X86_REG_RCX,1);
    check(uc_emu_start(u,CODE,CODE+n,1000000,10)==UC_ERR_READ_PROT,"cached mapping cannot bypass read revoke");
    check(get(u,UC_X86_REG_RIP)==CODE+42 && get(u,UC_X86_REG_RAX)==28,"precise partial progress before read fault");
    good(uc_mem_unmap(u,DATA+7*16384,4096));
    put(u,UC_X86_REG_RAX,0);put(u,UC_X86_REG_RCX,1);
    check(uc_emu_start(u,CODE,CODE+n,1000000,10)==UC_ERR_READ_UNMAPPED,"unmapped cached page faults");
    good(uc_mem_map(u,DATA+7*16384,4096,UC_PROT_READ|UC_PROT_WRITE));
    uint32_t replacement=80;good(uc_mem_write(u,DATA+7*16384,&replacement,4));
    put(u,UC_X86_REG_RAX,0);put(u,UC_X86_REG_RCX,1);
    good(uc_emu_start(u,CODE,CODE+n,1000000,10));
    check(get(u,UC_X86_REG_RAX)==108,"same address observes new allocation after remap");
    // Warm the store operand then revoke write while retaining read.
    const uint8_t store[]={0x90,0x89,0x07};good(uc_mem_write(u,CODE,store,sizeof(store)));
    put(u,UC_X86_REG_RDI,DATA);good(uc_emu_start(u,CODE,CODE+sizeof(store),1000000,2));
    good(uc_mem_protect(u,DATA,4096,UC_PROT_READ));
    check(uc_emu_start(u,CODE,CODE+sizeof(store),1000000,2)==UC_ERR_WRITE_PROT,"cached store honors write revoke");
    check(get(u,UC_X86_REG_RIP)==CODE+1,"store fault reports original PC");
    good(uc_close(u));
    printf("{\"passed\":true,\"instructionsPerSample\":%u,\"seconds\":[%.6f,%.6f,%.6f],\"scope\":\"host authored workload, not GTA or iPhone FPS\"}\n",LOOPS*10U,seconds[0],seconds[1],seconds[2]);
}
