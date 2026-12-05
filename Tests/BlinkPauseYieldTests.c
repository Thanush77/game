// SPDX-License-Identifier: GPL-2.0-or-later
// Pause-loop exit: a top-level run ends right after its Nth PAUSE, with every
// instruction retired exactly as without the option; nested runs never end early.
#include "BlinkUnicornAdapter.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CODE UINT64_C(0x100000)
#define OUTER (CODE+0x100)
// L: inc rax; pause; jmp L
static const unsigned char spin[]={0x48,0xff,0xc0,0xf3,0x90,0xeb,0xf9};
// REPNE NOP (F2 90) is not PAUSE.
static const unsigned char not_pause[]={0x48,0xff,0xc0,0xf2,0x90,0xeb,0xf9};
static const unsigned char outer[]={0x90,0x90,0x90,0x90};
static unsigned checks;
static void check(int condition,const char *name) {
    checks++;if(!condition) { fprintf(stderr,"pause yield failed: %s\n",name);exit(1); }
}
static void good_at(uc_err error,int line) {
    checks++;if(error!=UC_ERR_OK) { fprintf(stderr,"pause yield failed at line %d: %s\n",line,uc_strerror(error));exit(1); }
}
#define good(e) good_at((e),__LINE__)
static uint64_t reg(uc_engine *uc,int r) { uint64_t v=0;good(uc_reg_read(uc,r,&v));return v; }
static void set(uc_engine *uc,int r,uint64_t v) { good(uc_reg_write(uc,r,&v)); }
static PCBlinkExecutionStats stats(uc_engine *uc) { PCBlinkExecutionStats s;good(uc_blink_execution_stats(uc,&s));return s; }
static uint64_t nested_retired;
static void nested(uc_engine *uc,uint64_t pc,uint32_t bytes,void *context) {
    (void)bytes;(void)context;
    if(pc!=OUTER)return;
    // Counter snapshots are intentionally disallowed inside a run/callback.
    // Observe the nested register result here and read counters after return.
    set(uc,UC_X86_REG_RAX,0);
    good(uc_emu_start(uc,CODE,0,0,60));
    nested_retired=reg(uc,UC_X86_REG_RAX);
    set(uc,UC_X86_REG_RIP,OUTER);
}
static uc_engine *engine(int blocks,unsigned threshold,const unsigned char *code,size_t bytes) {
    uc_engine *uc=NULL;good(uc_open(UC_ARCH_X86,UC_MODE_64,&uc));
    if(blocks)good(uc_blink_enable_block_dispatch(uc));
    if(threshold) {
        check(uc_blink_enable_pause_yield(uc,0)==UC_ERR_ARG,"zero threshold refused");
        good(uc_blink_enable_pause_yield(uc,threshold));
        check(uc_blink_enable_pause_yield(uc,threshold)==UC_ERR_ARG,"one-shot enable");
    }
    good(uc_mem_map(uc,CODE,4096,UC_PROT_ALL));
    if(!threshold)check(uc_blink_enable_pause_yield(uc,8)==UC_ERR_ARG,"cannot enable after mapping");
    good(uc_mem_write(uc,CODE,code,bytes));good(uc_mem_write(uc,OUTER,outer,sizeof(outer)));
    good(uc_mem_protect(uc,CODE,4096,UC_PROT_READ|UC_PROT_EXEC));
    set(uc,UC_X86_REG_RAX,0);set(uc,UC_X86_REG_RSP,CODE+4000);
    return uc;
}
int main(void) {
    for(int blocks=0;blocks<2;blocks++) {
        // Off: the full budget runs and every PAUSE is counted.
        uc_engine *uc=engine(blocks,0,spin,sizeof(spin));
        good(uc_emu_start(uc,CODE,0,0,1000));
        PCBlinkExecutionStats s=stats(uc);
        check(reg(uc,UC_X86_REG_RAX)==334,"off: inc count");
        check(s.retired_instructions==1000 && s.pause_instructions==333 && !s.pause_yields,"off: counters");
        check(s.budget_exhausted_runs==1,"off: budget exhausted");
        uc_close(uc);

        // On: ends just after the 8th PAUSE, resumes at the JMP.
        uc=engine(blocks,8,spin,sizeof(spin));
        good(uc_emu_start(uc,CODE,0,0,1000));
        s=stats(uc);
        check(reg(uc,UC_X86_REG_RAX)==8 && reg(uc,UC_X86_REG_RIP)==CODE+5,"on: stops after the PAUSE");
        check(s.retired_instructions==23 && s.pause_instructions==8 && s.pause_yields==1,"on: counters");
        check(!s.budget_exhausted_runs,"on: not a budget stop");
        good(uc_emu_start(uc,reg(uc,UC_X86_REG_RIP),0,0,1000));
        check(reg(uc,UC_X86_REG_RAX)==16 && stats(uc).pause_yields==2,"on: count resets per run");
        // A smaller budget still wins.
        good(uc_emu_start(uc,reg(uc,UC_X86_REG_RIP),0,0,5));
        check(reg(uc,UC_X86_REG_RAX)==18 && stats(uc).budget_exhausted_runs==1,"budget before threshold");
        // Nested runs are never shortened.
        uc_hook h;good(uc_hook_add(uc,&h,UC_HOOK_CODE,(void *)nested,NULL,OUTER,OUTER));
        good(uc_mem_protect(uc,CODE,4096,UC_PROT_ALL));
        uint64_t yields=stats(uc).pause_yields;
        good(uc_emu_start(uc,OUTER,OUTER+2,0,10));
        check(nested_retired==20,"nested run: 60 instructions, 20 iterations");
        check(stats(uc).pause_yields==yields,"nested run: no yield");
        uc_close(uc);

        // F2 90 is not PAUSE.
        uc=engine(blocks,8,not_pause,sizeof(not_pause));
        good(uc_emu_start(uc,CODE,0,0,300));
        check(reg(uc,UC_X86_REG_RAX)==100 && !stats(uc).pause_instructions && !stats(uc).pause_yields,"REPNE NOP");
        uc_close(uc);
    }
    printf("{\"passed\":true,\"checks\":%u}\n",checks);
    return 0;
}
