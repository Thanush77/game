// SPDX-License-Identifier: GPL-2.0-or-later
// Live adapter comparison against its unaccelerated interpreter. The observed
// instruction bytes use authored input memory, never original game state.
#include "AotBlockReplay.h"
#include "BlinkUnicornAdapter.h"
#include <unicorn/x86.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <inttypes.h>
#include <time.h>
static unsigned checks;
static int chunked;
static const int regs[16]={UC_X86_REG_RAX,UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_RBX,
    UC_X86_REG_RSP,UC_X86_REG_RBP,UC_X86_REG_RSI,UC_X86_REG_RDI,UC_X86_REG_R8,UC_X86_REG_R9,
    UC_X86_REG_R10,UC_X86_REG_R11,UC_X86_REG_R12,UC_X86_REG_R13,UC_X86_REG_R14,UC_X86_REG_R15};
static void check(int truth,const char *why) { checks++;if(!truth){fprintf(stderr,"AOT integration failed: %s\n",why);exit(1);} }
static void ok(uc_err error) { if(error){fprintf(stderr,"CPU error: %s\n",uc_strerror(error));exit(2);} }
static uint32_t rng(uint32_t *seed) { uint32_t x=*seed;x^=x<<13;x^=x>>17;x^=x<<5;return *seed=x; }
static double now_ms(void) { struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec*1000.0+t.tv_nsec/1e6; }
static uc_engine *create(const PCAotReplayBlock *b,int enabled,uint64_t code,uint64_t data,uint64_t aux) {
    uc_engine *uc=NULL;ok(uc_open(UC_ARCH_X86,UC_MODE_64,&uc));ok(uc_blink_enable_block_dispatch(uc));
    ok(uc_blink_require_api_backing_updates(uc));
    check(uc_blink_enable_chunked_aot_dispatch(uc)==UC_ERR_ARG,"chunked execution requires enabled signed registry");
    if(enabled)ok(uc_blink_enable_aot_dispatch(uc));
    if(enabled && chunked)ok(uc_blink_enable_chunked_aot_dispatch(uc));
    ok(uc_mem_map(uc,code&~UINT64_C(4095),4096,UC_PROT_READ|UC_PROT_EXEC));
    ok(uc_mem_write(uc,code,b->code,b->code_bytes));
    if(data!=(code&~UINT64_C(4095)))ok(uc_mem_map(uc,data,4096,UC_PROT_READ|UC_PROT_WRITE));
    else ok(uc_mem_protect(uc,data,4096,UC_PROT_ALL));
    ok(uc_mem_map(uc,aux,4096,UC_PROT_READ));return uc;
}
static void restore(uc_engine *uc,const PCAotReplayBlock *b,uint64_t data,uint64_t aux,uint32_t *seed,int randomize) {
    uint8_t bytes[4096];memcpy(bytes,b->data,4096);
    for(unsigned i=0;i<16;i++) {
        uint64_t v=b->registers[i];if(randomize && i!=4 && i!=5)v=((uint64_t)rng(seed)<<32)|rng(seed);
        if(i==4 || i==5)v=data+(v-b->data_address);ok(uc_reg_write(uc,regs[i],&v));
    }
    if(randomize)for(unsigned i=0;i<4096;i++)bytes[i]=(uint8_t)rng(seed);
    for(unsigned i=0;i<b->pointer_slot_count;i++)memcpy(bytes+b->pointer_slots[i],&aux,8);
    // Keep the observed backward branch running through bounded test slices.
    uint32_t loop=0,limit=1000000;unsigned rbp=(unsigned)(b->registers[5]-b->data_address);
    memcpy(bytes+rbp+0x24,&loop,4);memcpy(bytes+rbp+0x10,&limit,4);
    ok(uc_mem_write(uc,data,bytes,4096));
    for(unsigned i=0;i<4096;i++)bytes[i]=(uint8_t)(randomize ? rng(seed) : i*29+17);
    ok(uc_mem_write(uc,aux,bytes,4096));uint32_t flags=0x602|(randomize ? rng(seed)&0x8d5 : b->flags&0x8d5);
    ok(uc_reg_write(uc,UC_X86_REG_EFLAGS,&flags));
}
static void compare(uc_engine *a,uc_engine *b,uint64_t data,uint64_t aux,int have_aux) {
    for(unsigned i=0;i<16;i++) { uint64_t x=0,y=0;ok(uc_reg_read(a,regs[i],&x));ok(uc_reg_read(b,regs[i],&y));check(x==y,"all general registers"); }
    uint64_t x=0,y=0;ok(uc_reg_read(a,UC_X86_REG_RIP,&x));ok(uc_reg_read(b,UC_X86_REG_RIP,&y));check(x==y,"instruction pointer");
    uint32_t f=0,g=0;ok(uc_reg_read(a,UC_X86_REG_EFLAGS,&f));ok(uc_reg_read(b,UC_X86_REG_EFLAGS,&g));check(f==g,"architectural flags");
    uint8_t left[4096],right[4096];ok(uc_mem_read(a,data,left,4096));ok(uc_mem_read(b,data,right,4096));check(!memcmp(left,right,4096),"owned mutable data");
    if(have_aux){ok(uc_mem_read(a,aux,left,4096));ok(uc_mem_read(b,aux,right,4096));check(!memcmp(left,right,4096),"indexed read table");}
    PCBlinkExecutionStats sa,sb;ok(uc_blink_execution_stats(a,&sa));ok(uc_blink_execution_stats(b,&sb));check(sa.retired_instructions==sb.retired_instructions,"exact retired instructions");
}
static void callback(uc_engine *uc,uint64_t pc,uint32_t bytes,void *opaque) { (void)uc;(void)pc;(void)bytes;(*(unsigned *)opaque)++; }
int pc_blink_aot_dispatch_test_main(int argc,char **argv) {
    if((argc!=2 && argc!=3) || pc_aot_replay_count<1)return 2;
    chunked=argc==3 && !strcmp(argv[2],"chunked");
    const PCAotReplayBlock *b=&pc_aot_replay_blocks[0];check(b->data_bytes==4096 && b->instructions==37 && b->pointer_slot_count==1,"expected observed bounded block");
    uint64_t code=b->address,data=b->data_address,aux=b->aux_address&~UINT64_C(4095);uint32_t seed=0x42534;
    uc_engine *plain=create(b,0,code,data,aux),*fast=create(b,1,code,data,aux);
    check(uc_blink_enable_aot_dispatch(fast)!=UC_ERR_OK,"cannot change execution contract after mapping");
    check(uc_blink_enable_chunked_aot_dispatch(fast)!=UC_ERR_OK,"cannot change chunk contract after mapping");
    unsigned native_trials=0;
    for(unsigned trial=0;trial<257;trial++) {
        uint32_t s=seed;restore(plain,b,data,aux,&s,trial!=0);restore(fast,b,data,aux,&seed,trial!=0);
        size_t count=trial<75 ? trial+1 : (size_t)(37*(trial%60+1)+trial%37);
        PCBlinkExecutionStats before,after;ok(uc_blink_execution_stats(fast,&before));
        uc_err x=uc_emu_start(plain,code,code+b->code_bytes,1000000,count),y=uc_emu_start(fast,code,code+b->code_bytes,1000000,count);
        check(x==UC_ERR_OK && y==x,"bounded execution result");compare(plain,fast,data,aux,1);ok(uc_blink_execution_stats(fast,&after));
        if(after.aot_dispatch_instructions>before.aot_dispatch_instructions)native_trials++;
        if(count<37)check(after.aot_dispatch_instructions==before.aot_dispatch_instructions,"partial instruction budget uses original path");
    }
    check(native_trials>150,"compiled native path actually used");
    const size_t budgets[]={1023,1024,1025,16383,16384,16385,32769};
    for(unsigned trial=0;trial<sizeof(budgets)/sizeof(budgets[0]);trial++) {
        uint32_t s=seed;restore(plain,b,data,aux,&s,1);restore(fast,b,data,aux,&seed,1);
        ok(uc_emu_start(plain,code,code+b->code_bytes,1000000,budgets[trial]));
        ok(uc_emu_start(fast,code,code+b->code_bytes,1000000,budgets[trial]));compare(plain,fast,data,aux,1);
    }
    if(chunked) {
        uint32_t s=seed;restore(plain,b,data,aux,&s,0);restore(fast,b,data,aux,&seed,0);
        PCBlinkExecutionStats before,after;ok(uc_blink_execution_stats(fast,&before));double start=now_ms();
        ok(uc_emu_start(fast,code,code+b->code_bytes,500,37*1000000));
        double elapsed=now_ms()-start;ok(uc_blink_execution_stats(fast,&after));
        size_t retired=(size_t)(after.retired_instructions-before.retired_instructions);
        check(retired>0 && retired<37*1000000 && elapsed<250,"native deadline ends long guest loop promptly");
        ok(uc_emu_start(plain,code,code+b->code_bytes,1000000,retired));compare(plain,fast,data,aux,1);
    }
    // Hooks, until boundaries, byte mutation and data permissions must preserve
    // the original interpreter's behavior and invalidate native eligibility.
    for(unsigned test=0;test<6;test++) {
        uint32_t s=seed;restore(plain,b,data,aux,&s,0);restore(fast,b,data,aux,&seed,0);
        uint64_t until=code+b->code_bytes;uc_hook hooks[2]={0};unsigned hits[2]={0};
        if(test==0){ok(uc_hook_add(plain,&hooks[0],UC_HOOK_CODE,(void *)callback,&hits[0],code,code+b->code_bytes));ok(uc_hook_add(fast,&hooks[1],UC_HOOK_CODE,(void *)callback,&hits[1],code,code+b->code_bytes));}
        if(test==1)until=code+3;
        if(test==2){uint8_t changed=0x03;ok(uc_mem_write(plain,code+8,&changed,1));ok(uc_mem_write(fast,code+8,&changed,1));}
        if(test==3){ok(uc_mem_protect(plain,data,4096,UC_PROT_READ));ok(uc_mem_protect(fast,data,4096,UC_PROT_READ));}
        if(test==4){ok(uc_mem_unmap(plain,aux,4096));ok(uc_mem_unmap(fast,aux,4096));}
        if(test==5){uint64_t edge=aux+4094;ok(uc_mem_write(plain,data+b->pointer_slots[0],&edge,8));ok(uc_mem_write(fast,data+b->pointer_slots[0],&edge,8));}
        PCBlinkExecutionStats before,after;ok(uc_blink_execution_stats(fast,&before));
        uc_err x=uc_emu_start(plain,code,until,1000000,37),y=uc_emu_start(fast,code,until,1000000,37);
        check(x==y,"guard/fault preserves original result");compare(plain,fast,data,aux,test!=4);ok(uc_blink_execution_stats(fast,&after));
        if(test<5)check(after.aot_dispatch_instructions==before.aot_dispatch_instructions,"guard uses original instructions");
        else check(after.aot_dispatch_instructions==before.aot_dispatch_instructions,"bounded table guard falls back before the original dynamic fault");
        if(test==0){check(hits[0]==37 && hits[1]==hits[0],"all original code hooks called");ok(uc_hook_del(plain,hooks[0]));ok(uc_hook_del(fast,hooks[1]));}
        if(test==2){ok(uc_mem_write(plain,code,b->code,b->code_bytes));ok(uc_mem_write(fast,code,b->code,b->code_bytes));}
        if(test==3){ok(uc_mem_protect(plain,data,4096,UC_PROT_READ|UC_PROT_WRITE));ok(uc_mem_protect(fast,data,4096,UC_PROT_READ|UC_PROT_WRITE));}
        if(test==4){ok(uc_mem_map(plain,aux,4096,UC_PROT_READ));ok(uc_mem_map(fast,aux,4096,UC_PROT_READ));}
    }
    double timings[2][3];uint64_t native_instructions=0;
    for(unsigned sample=0;sample<3;sample++)for(unsigned mode=0;mode<2;mode++) {
        uc_engine *uc=mode ? fast : plain;uint32_t s=seed;restore(uc,b,data,aux,&s,0);
        PCBlinkExecutionStats before,after;ok(uc_blink_execution_stats(uc,&before));double start=now_ms();
        ok(uc_emu_start(uc,code,code+b->code_bytes,10000000,37*20000));timings[mode][sample]=now_ms()-start;
        ok(uc_blink_execution_stats(uc,&after));check(after.retired_instructions-before.retired_instructions==37*20000,"long batch retirement");
        native_instructions+=after.aot_dispatch_instructions-before.aot_dispatch_instructions;
    }
    compare(plain,fast,data,aux,1);ok(uc_close(plain));ok(uc_close(fast));
    // Identical code at another guest base uses relative branches correctly.
    uint64_t relocated=code+0x100000000ULL;
    plain=create(b,0,relocated,data,aux);fast=create(b,1,relocated,data,aux);
    uint32_t s=seed;restore(plain,b,data,aux,&s,0);restore(fast,b,data,aux,&seed,0);
    ok(uc_emu_start(plain,relocated,relocated+b->code_bytes,1000000,74));ok(uc_emu_start(fast,relocated,relocated+b->code_bytes,1000000,74));compare(plain,fast,data,aux,1);
    PCBlinkExecutionStats stats;ok(uc_blink_execution_stats(fast,&stats));check(stats.aot_dispatch_instructions==74,"byte identity works at relocated guest PC");
    ok(uc_close(plain));ok(uc_close(fast));
    // Writable code/data aliases cannot enter native batches: original stores
    // may change instructions later in the same block.
    uint64_t alias=code&~UINT64_C(4095);
    plain=create(b,0,code,alias,aux);fast=create(b,1,code,alias,aux);
    s=seed;restore(plain,b,alias,aux,&s,0);restore(fast,b,alias,aux,&seed,0);
    ok(uc_mem_write(plain,code,b->code,b->code_bytes));ok(uc_mem_write(fast,code,b->code,b->code_bytes));
    ok(uc_emu_start(plain,code,code+b->code_bytes,1000000,74));ok(uc_emu_start(fast,code,code+b->code_bytes,1000000,74));compare(plain,fast,alias,aux,1);
    ok(uc_blink_execution_stats(fast,&stats));check(!stats.aot_dispatch_instructions,"code/data alias uses original checked path");
    ok(uc_close(plain));ok(uc_close(fast));
    // An operand crossing the primary page must fall back, even when both
    // pages are mapped and normal interpretation succeeds.
    plain=create(b,0,code,data,aux);fast=create(b,1,code,data,aux);
    ok(uc_mem_map(plain,data+4096,4096,UC_PROT_READ|UC_PROT_WRITE));ok(uc_mem_map(fast,data+4096,4096,UC_PROT_READ|UC_PROT_WRITE));
    s=seed;restore(plain,b,data,aux,&s,0);restore(fast,b,data,aux,&seed,0);
    uint64_t bp=data+4088;uint32_t loop=0,limit=1000000;
    for(unsigned mode=0;mode<2;mode++){uc_engine *uc=mode ? fast : plain;ok(uc_reg_write(uc,UC_X86_REG_RBP,&bp));ok(uc_mem_write(uc,bp,&aux,8));ok(uc_mem_write(uc,bp+0x24,&loop,4));ok(uc_mem_write(uc,bp+0x10,&limit,4));ok(uc_emu_start(uc,code,code+b->code_bytes,1000000,74));}
    compare(plain,fast,data,aux,1);uint8_t l[4096],r[4096];ok(uc_mem_read(plain,data+4096,l,4096));ok(uc_mem_read(fast,data+4096,r,4096));check(!memcmp(l,r,4096),"cross-page write data matches");
    ok(uc_blink_execution_stats(fast,&stats));check(!stats.aot_dispatch_instructions,"cross-page primary view uses original path");
    ok(uc_close(plain));ok(uc_close(fast));
    FILE *f=fopen(argv[1],"wx");if(!f)return 2;
    fprintf(f,"{\"scope\":\"Live adapter CPU differential with authored memory; not GTA startup\",\"passed\":true,\"checks\":%u,\"nativeTrials\":%u,\"nativeInstructionsTimed\":%" PRIu64 ",\"runtimeCodeGeneration\":false,\"gtaLoadingScreenTested\":false,\"measurements\":[",checks,native_trials,native_instructions);
    for(unsigned sample=0;sample<3;sample++)fprintf(f,"%s{\"originalMilliseconds\":%.6f,\"aotMilliseconds\":%.6f}",sample ? "," : "",timings[0][sample],timings[1][sample]);
    fputs("]}\n",f);if(fclose(f))return 2;printf("%u live AOT adapter checks passed\n",checks);return 0;
}
#ifndef PC_AOT_DISPATCH_NO_MAIN
int main(int argc,char **argv) { return pc_blink_aot_dispatch_test_main(argc,argv); }
#endif
