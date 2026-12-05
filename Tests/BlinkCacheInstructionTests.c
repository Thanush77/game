// SPDX-License-Identifier: GPL-2.0-or-later
// Authored cache instructions through the checked CPU, not a game benchmark.
#include "BlinkUnicornAdapter.h"
#include <unicorn/x86.h>
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CODE UINT64_C(0x140000000)
#define DATA UINT64_C(0x300000000)
#define STACK UINT64_C(0x70000000)
static unsigned checks;
static void need(int ok){checks++;if(!ok){fprintf(stderr,"failed check %u\n",checks);abort();}}
static void put(uc_engine*u,int reg,uint64_t v){assert(!uc_reg_write(u,reg,&v));}
static uint64_t get(uc_engine*u,int reg){uint64_t v=0;assert(!uc_reg_read(u,reg,&v));return v;}
static uc_err run(uc_engine*u,const uint8_t*p,size_t n){
    assert(!uc_mem_write(u,CODE,p,n));put(u,UC_X86_REG_RIP,CODE);
    return uc_emu_start(u,CODE,CODE+n,1000000,100);
}
static void mode(int block,int direct){
    uc_engine*u=NULL;assert(!uc_open(UC_ARCH_X86,UC_MODE_64,&u));
    if(block)assert(!uc_blink_enable_block_dispatch(u));
    if(direct)assert(!uc_blink_enable_direct_backing(u));
    void *backing=NULL;assert(!posix_memalign(&backing,4096,4096));memset(backing,0xa5,4096);
    assert(!uc_mem_map(u,CODE,4096,7));assert(!uc_mem_map(u,STACK,4096,3));
    assert(!uc_mem_map_ptr(u,DATA,4096,3,backing));
    const uint8_t cpuid[]={0x0f,0xa2};
    put(u,UC_X86_REG_RAX,1);put(u,UC_X86_REG_RCX,0);put(u,UC_X86_REG_EFLAGS,0x8d7);
    need(!run(u,cpuid,sizeof(cpuid)));
    uint64_t leaf_bx=get(u,UC_X86_REG_RBX),leaf_dx=get(u,UC_X86_REG_RDX);
    uint32_t line=(uint32_t)((leaf_bx>>8)&255U)*8U;
    need((leaf_dx&(1U<<19)) && line>=8 && line<=1024 && !(line&(line-1)));
    need(get(u,UC_X86_REG_EFLAGS)==0x8d7);
    need(leaf_bx==(uint64_t)(line/8U)<<8);
    put(u,UC_X86_REG_RAX,0);put(u,UC_X86_REG_RCX,0);
    need(!run(u,cpuid,sizeof(cpuid)));
    need(get(u,UC_X86_REG_RAX)==7 && get(u,UC_X86_REG_RBX)==UINT64_C(0x756e6547));
    for(unsigned cache=0;cache<4;cache++) {
        put(u,UC_X86_REG_RAX,4);put(u,UC_X86_REG_RCX,cache);
        need(!run(u,cpuid,sizeof(cpuid)));
        need(((get(u,UC_X86_REG_RBX)&4095U)+1U)==line);
    }
    put(u,UC_X86_REG_RAX,UINT64_C(0xffffffff00000001));put(u,UC_X86_REG_RCX,UINT64_MAX);
    need(!run(u,cpuid,sizeof(cpuid)));
    need(get(u,UC_X86_REG_RBX)==leaf_bx && get(u,UC_X86_REG_RDX)==leaf_dx);
    // The ordinary CPU-reported mask must align a valid buffer to a valid
    // address. A zero CPUID line creates address zero before CLFLUSH.
    const uint8_t align_flush[]={0x8b,0xce,0x48,0xf7,0xd9,0x4c,0x8b,0xc1,0x4c,0x23,0xc2,0x0f,0xae,0xf0,0x49,0x0f,0xae,0x38};
    for(unsigned offset=0;offset<4096;offset+=127) {
        put(u,UC_X86_REG_RSI,line);put(u,UC_X86_REG_RDX,DATA+offset);
        need(!run(u,align_flush,sizeof(align_flush)));
        need(get(u,UC_X86_REG_R8)==((DATA+offset)&-(uint64_t)line));
    }
    PCBlinkExecutionStats stats;need(!uc_blink_execution_stats(u,&stats));
    need(stats.cpuid_leaf1_calls==2 && stats.cpuid_cache_line_bytes==line);
    put(u,UC_X86_REG_R8,DATA+63);put(u,UC_X86_REG_RSP,STACK+4096-16);put(u,UC_X86_REG_EFLAGS,0x8d7);
    const uint8_t flush[]={0x49,0x0f,0xae,0x38};
    uint64_t flags=get(u,UC_X86_REG_EFLAGS);
    need(!run(u,flush,sizeof(flush)) && get(u,UC_X86_REG_RIP)==CODE+4);
    need(get(u,UC_X86_REG_R8)==DATA+63 && get(u,UC_X86_REG_EFLAGS)==flags);
    uint8_t bytes[4096];assert(!uc_mem_read(u,DATA,bytes,sizeof(bytes)));need(!memcmp(bytes,backing,4096));
    assert(!uc_mem_protect(u,DATA,4096,1));need(!run(u,flush,sizeof(flush)));
    put(u,UC_X86_REG_R8,DATA+4095);need(!run(u,flush,sizeof(flush)));
    put(u,UC_X86_REG_R8,DATA+4096);need(run(u,flush,sizeof(flush))==UC_ERR_READ_UNMAPPED && get(u,UC_X86_REG_RIP)==CODE);
    assert(!uc_mem_protect(u,DATA,4096,0));put(u,UC_X86_REG_R8,DATA);
    need(run(u,flush,sizeof(flush))==UC_ERR_READ_PROT && get(u,UC_X86_REG_RIP)==CODE);
    assert(!uc_mem_protect(u,DATA,4096,3));
    const uint8_t lock[]={0xf0,0x49,0x0f,0xae,0x38},opt[]={0x66,0x49,0x0f,0xae,0x38};
    need(run(u,lock,sizeof(lock))==UC_ERR_INSN_INVALID);
    need(run(u,opt,sizeof(opt))==UC_ERR_INSN_INVALID);
    for(unsigned reg=4;reg<=6;reg++) { uint8_t x[]={0x49,0x0f,0xae,(uint8_t)(reg<<3)};need(run(u,x,sizeof(x))==UC_ERR_INSN_INVALID); }
    const uint8_t store_flush[]={0x41,0xc6,0x00,0x42,0x49,0x0f,0xae,0x38};
    need(!run(u,store_flush,sizeof(store_flush)) && ((uint8_t*)backing)[0]==0x42);
    // Warm a decoded leaf, mutate it using guest instructions, flush it, call it.
    uint8_t leaf[]={0xb8,1,0,0,0};assert(!uc_mem_write(u,CODE+128,leaf,sizeof(leaf)));
    need(!uc_emu_start(u,CODE+128,CODE+133,1000000,5) && get(u,UC_X86_REG_RAX)==1);
    const uint8_t edit[]={0x41,0xc6,0x00,2,0x49,0x0f,0xae,0x38};
    put(u,UC_X86_REG_R8,CODE+129);need(!run(u,edit,sizeof(edit)));
    need(!uc_emu_start(u,CODE+128,CODE+133,1000000,5) && get(u,UC_X86_REG_RAX)==2);
    assert(!uc_close(u));free(backing);
}
int main(void){
    mode(0,0);mode(1,0);mode(1,1);
    printf("{\"passed\":true,\"checks\":%u,\"modes\":3,\"gtaFPSQualified\":false}\n",checks);
    return 0;
}
