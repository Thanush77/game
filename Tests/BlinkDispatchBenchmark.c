// SPDX-License-Identifier: GPL-2.0-or-later
// Authored integer workload only. Host timings do not qualify GTA or iOS.
#include "BlinkUnicornAdapter.h"
#include <unicorn/x86.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#define CODE UINT64_C(0x140000000)
#define STACK UINT64_C(0x70000000)
#define GATE UINT64_C(0x71000000)
static void ok(uc_err error) {
    if(error) { fprintf(stderr,"interpreter error: %s\n",uc_strerror(error));exit(1); }
}
static double milliseconds(void) {
    struct timespec t;if(clock_gettime(CLOCK_MONOTONIC,&t))exit(2);
    return (double)t.tv_sec*1000+(double)t.tv_nsec/1e6;
}
int main(void) {
    const uint8_t code[]={
        0xb9,0x40,0x42,0x0f,0x00,
        0x48,0xb8,0x88,0x77,0x66,0x55,0x44,0x33,0x22,0x11,
        0x48,0x89,0xc2,0x48,0xc1,0xe2,0x0d,0x48,0x31,0xd0,
        0x48,0x89,0xc2,0x48,0xc1,0xea,0x07,0x48,0x31,0xd0,
        0x48,0x89,0xc2,0x48,0xc1,0xe2,0x11,0x48,0x31,0xd0,
        0xff,0xc9,0x75,0xde,0xc3};
    uint64_t expected=UINT64_C(0x1122334455667788);
    for(unsigned i=0;i<1000000;i++) { expected^=expected<<13;expected^=expected>>7;expected^=expected<<17; }
    uc_engine *uc=NULL;ok(uc_open(UC_ARCH_X86,UC_MODE_64,&uc));
#if defined(PC_BLINK_BLOCK_DISPATCH) && PC_BLINK_BLOCK_DISPATCH
    ok(uc_blink_enable_block_dispatch(uc));
#endif
    ok(uc_blink_require_api_backing_updates(uc));
    ok(uc_mem_map(uc,CODE,4096,UC_PROT_READ|UC_PROT_EXEC));
    ok(uc_mem_map(uc,STACK,65536,UC_PROT_READ|UC_PROT_WRITE));
    ok(uc_mem_map(uc,GATE,4096,UC_PROT_READ|UC_PROT_EXEC));
    ok(uc_mem_write(uc,CODE,code,sizeof(code)));
    for(unsigned repeat=0;repeat<5;repeat++) {
        uint64_t sp=STACK+65536-40,actual=0,stop=GATE;
        ok(uc_mem_write(uc,sp,&stop,8));ok(uc_reg_write(uc,UC_X86_REG_RSP,&sp));
        PCBlinkExecutionStats before,after;
        ok(uc_blink_execution_stats(uc,&before));double began=milliseconds();
        ok(uc_emu_start(uc,CODE,GATE,5000000,12000000));double elapsed=milliseconds()-began;
        ok(uc_reg_read(uc,UC_X86_REG_RAX,&actual));ok(uc_blink_execution_stats(uc,&after));
        uint64_t retired=after.retired_instructions-before.retired_instructions;
        if(actual!=expected || retired!=11000003) { fprintf(stderr,"wrong actual result or instruction count\n");return 1; }
        printf("{\"passed\":true,\"workload\":\"integer\",\"repeat\":%u,\"milliseconds\":%.6f,\"instructions\":%llu,\"result\":%llu}\n",
            repeat,elapsed,(unsigned long long)retired,(unsigned long long)actual);
    }
    // Mostly unchanged 8 MiB of backed writable data, with a real guest store
    // on one page each run. Validate publication and total retirement exactly.
    uint8_t *backing=calloc(1,8*1024*1024);if(!backing)return 2;
    const uint64_t data=UINT64_C(0x180000000);
    ok(uc_mem_map_ptr(uc,data,8*1024*1024,UC_PROT_READ|UC_PROT_WRITE,backing));
    const uint8_t store[]={0x48,0xff,0x07,0xc3};ok(uc_mem_write(uc,CODE,store,sizeof(store)));
    uint64_t expected_store=0;
    for(unsigned repeat=0;repeat<5;repeat++) {
        PCBlinkExecutionStats before,after;ok(uc_blink_execution_stats(uc,&before));
        double began=milliseconds();
        for(unsigned run=0;run<100;run++) {
            uint64_t sp=STACK+65536-40,stop=GATE;
            ok(uc_mem_write(uc,sp,&stop,8));ok(uc_reg_write(uc,UC_X86_REG_RSP,&sp));
            ok(uc_reg_write(uc,UC_X86_REG_RDI,&data));
            ok(uc_emu_start(uc,CODE,GATE,5000000,3));
            uint64_t actual;ok(uc_mem_read(uc,data,&actual,8));expected_store++;
            if(actual!=expected_store || *(uint64_t *)backing!=expected_store)return 1;
        }
        double elapsed=milliseconds()-began;ok(uc_blink_execution_stats(uc,&after));
        uint64_t retired=after.retired_instructions-before.retired_instructions;
        if(retired!=200)return 1;
        printf("{\"passed\":true,\"workload\":\"publication\",\"repeat\":%u,\"milliseconds\":%.6f,\"instructions\":%llu,\"result\":%llu}\n",
            repeat,elapsed,(unsigned long long)retired,(unsigned long long)expected_store);
    }
    // Authored 32-bit stack-like arithmetic. Native reference computes every
    // iteration; no shortcut, game routine or address-based specialization.
    const uint8_t integer32[]={0xb9,0x40,0x42,0x0f,0x00,
        0x8b,0x07,0xc1,0xe0,5,0x8b,0x57,4,0xc1,0xea,7,0x31,0xd0,
        0x03,0x47,8,0x89,0x07,0x83,0x47,8,0x19,0x31,0x47,4,
        0xff,0xc9,0x75,0xe3,0xc3};
    uint32_t expected32[3]={0x12345678,0x9abcdef0,0xfeedbeef};
    for(unsigned i=0;i<1000000;i++) {
        expected32[0]=((expected32[0]<<5)^(expected32[1]>>7))+expected32[2];
        expected32[2]+=25;expected32[1]^=expected32[0];
    }
    ok(uc_mem_write(uc,CODE,integer32,sizeof(integer32)));
    for(unsigned repeat=0;repeat<5;repeat++) {
        uint32_t initial[3]={0x12345678,0x9abcdef0,0xfeedbeef},actual[3]={0};
        uint64_t sp=STACK+65536-40,stop=GATE;
        ok(uc_mem_write(uc,data,initial,sizeof(initial)));ok(uc_mem_write(uc,sp,&stop,8));
        ok(uc_reg_write(uc,UC_X86_REG_RSP,&sp));ok(uc_reg_write(uc,UC_X86_REG_RDI,&data));
        PCBlinkExecutionStats before,after;ok(uc_blink_execution_stats(uc,&before));double began=milliseconds();
        ok(uc_emu_start(uc,CODE,GATE,5000000,12000000));double elapsed=milliseconds()-began;
        ok(uc_mem_read(uc,data,actual,sizeof(actual)));ok(uc_blink_execution_stats(uc,&after));
        uint64_t retired=after.retired_instructions-before.retired_instructions;
        if(retired!=11000002 || memcmp(actual,expected32,sizeof(actual)) || memcmp(backing,expected32,sizeof(actual)))return 1;
        printf("{\"passed\":true,\"workload\":\"integer32-memory\",\"repeat\":%u,\"milliseconds\":%.6f,\"instructions\":%llu,\"result\":%u}\n",
            repeat,elapsed,(unsigned long long)retired,actual[0]);
    }
    ok(uc_close(uc));free(backing);return 0;
}
