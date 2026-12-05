// SPDX-License-Identifier: GPL-2.0-or-later
// Authored memory loops through the actual adapter. Host CPU measurements do
// not predict iPhone frame rates, game compatibility, or thermal behavior.
#include "BlinkUnicornAdapter.h"
#include <unicorn/x86.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "MemoryViewWorkloads.h"

#define DATA UINT64_C(0x200000000)
static const int registers[16]={UC_X86_REG_RAX,UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_RBX,
    UC_X86_REG_RSP,UC_X86_REG_RBP,UC_X86_REG_RSI,UC_X86_REG_RDI,UC_X86_REG_R8,
    UC_X86_REG_R9,UC_X86_REG_R10,UC_X86_REG_R11,UC_X86_REG_R12,UC_X86_REG_R13,
    UC_X86_REG_R14,UC_X86_REG_R15};
static void ok(uc_err error) {
    if(error){fprintf(stderr,"memory workload: %s\n",uc_strerror(error));exit(1);}
}
static double seconds(void) {
    struct timespec t;if(clock_gettime(CLOCK_MONOTONIC,&t))exit(2);
    return t.tv_sec+t.tv_nsec/1e9;
}
int main(int argc,char **argv) {
    if(argc!=3)return 2;
    unsigned index=(unsigned)strtoul(argv[1],NULL,10),iterations=(unsigned)strtoul(argv[2],NULL,10);
    if(index>=sizeof(workloads)/sizeof(workloads[0]) || iterations<100 || iterations>1000000)return 2;
    const MemoryWorkload *w=&workloads[index];
    const PCAotReplayBlock *block=NULL;
    for(size_t i=0;i<pc_jsnow_signed_block_count;i++)
        if(pc_jsnow_signed_blocks[i].code_bytes==w->bytes && !memcmp(pc_jsnow_signed_blocks[i].code,w->code,w->bytes))
            block=&pc_jsnow_signed_blocks[i];
    if(!block){fputs("authored workload missing from native registry\n",stderr);return 1;}
    uint64_t code=UINT64_C(0x140000000)+index*4096,ptr=DATA+2048;
    uc_engine *uc=NULL;ok(uc_open(UC_ARCH_X86,UC_MODE_64,&uc));
    ok(uc_blink_require_api_backing_updates(uc));ok(uc_blink_enable_block_dispatch(uc));
    ok(uc_blink_enable_aot_dispatch(uc));ok(uc_blink_enable_chunked_aot_dispatch(uc));
    ok(uc_mem_map(uc,code,4096,UC_PROT_READ|UC_PROT_EXEC));ok(uc_mem_write(uc,code,w->code,w->bytes));
    ok(uc_mem_map(uc,DATA,4096,UC_PROT_READ|UC_PROT_WRITE));
    uint32_t initial32[3]={0x12345678,0x9abcdef0,0xfeedbeef},expected32[3];
    memcpy(expected32,initial32,sizeof(expected32));
    uint64_t initial64=UINT64_C(0x1122334455667788),expected64=initial64;
    for(unsigned i=0;i<iterations;i++) {
        if(w->wide){expected64^=expected64<<13;expected64^=expected64>>7;expected64^=expected64<<17;}
        else {
            expected32[0]=((expected32[0]<<5)^(expected32[1]>>7))+expected32[2];
            expected32[2]+=25;expected32[1]^=expected32[0];
        }
    }
    ok(uc_mem_write(uc,ptr,w->wide ? (void *)&initial64 : (void *)initial32,w->wide ? 8 : 12));
    for(unsigned i=0;i<16;i++) {
        uint64_t value=UINT64_C(0xa2340000)+i;
        if(i==1)value=iterations;
        if(i==4)value=DATA+3840;
        if(i==5)value=w->frame ? ptr : UINT64_C(0x1d991b);
        if(i==7)value=ptr;
        ok(uc_reg_write(uc,registers[i],&value));
    }
    uint32_t flags=0x202;ok(uc_reg_write(uc,UC_X86_REG_EFLAGS,&flags));
    PCBlinkExecutionStats before,after;ok(uc_blink_execution_stats(uc,&before));
    double began=seconds();
    ok(uc_emu_start(uc,code,code+w->bytes,10000000,(size_t)block->instructions*iterations));
    double elapsed=seconds()-began;ok(uc_blink_execution_stats(uc,&after));
    uint64_t retired=after.retired_instructions-before.retired_instructions;
    uint64_t native=after.aot_dispatch_instructions-before.aot_dispatch_instructions;
    uint64_t ip=0,result=0;ok(uc_reg_read(uc,UC_X86_REG_RIP,&ip));
    uint32_t actual32[3]={0};
    if(w->wide){ok(uc_mem_read(uc,ptr,&result,8));if(result!=expected64)return 1;}
    else {ok(uc_mem_read(uc,ptr,actual32,12));if(memcmp(actual32,expected32,12))return 1;result=actual32[0];}
    if(ip!=code+w->bytes || retired!=(uint64_t)block->instructions*iterations)return 1;
    ok(uc_reg_read(uc,UC_X86_REG_EFLAGS,&flags));
    printf("{\"workload\":\"%s\",\"iterations\":%u,\"instructions\":%" PRIu64
           ",\"nativeInstructions\":%" PRIu64 ",\"milliseconds\":%.9f,\"result\":%" PRIu64
           ",\"flags\":%u,\"ip\":%" PRIu64 ",\"registers\":[",w->name,iterations,retired,native,elapsed*1000,result,flags,ip);
    for(unsigned i=0;i<16;i++) {
        uint64_t v=0;ok(uc_reg_read(uc,registers[i],&v));printf("%s%" PRIu64,i ? "," : "",v);
    }
    printf("],\"memory\":[%u,%u,%u],\"passed\":true}\n",actual32[0],actual32[1],actual32[2]);
    ok(uc_close(uc));return 0;
}
