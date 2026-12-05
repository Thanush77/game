// SPDX-License-Identifier: GPL-2.0-or-later
// Same instruction bytes as the captured live copy hotspot; authored aliasing
// inputs. Compare compile-time feature disabled/enabled, never game FPS.
#define _POSIX_C_SOURCE 200809L
#include "BlinkUnicornAdapter.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
static const unsigned char code[]={
    0x48,0x8b,0x45,0x00,0x48,0x8b,0x55,0x08,0x0f,0xb6,0x00,0x88,0x02,
    0x83,0x45,0x10,0x01,0x48,0x83,0x45,0x00,0x01,0x48,0x83,0x45,0x08,0x01,
    0x8b,0x45,0x10,0x8b,0x55,0x40,0x3b,0xc2,0x0f,0x82,0xd7,0xff,0xff,0xff};
static uint64_t nanos(clockid_t clock) { struct timespec t;assert(!clock_gettime(clock,&t));return (uint64_t)t.tv_sec*1000000000+(uint64_t)t.tv_nsec; }
static void put(uint8_t *p,uint64_t value,size_t bytes) { memcpy(p,&value,bytes); }
int main(int argc,char **argv) {
    if(argc!=2)return 2;FILE *out=fopen(argv[1],"wx");if(!out)return 2;
    fprintf(out,"{\"scope\":\"Current source, ordered-control-copy feature off/on; exact live hotspot bytes but authored input state; not game or phone performance\",\"cases\":[");
    for(unsigned mode=0;mode<3;mode++) {
        uc_engine *uc=NULL;assert(!uc_open(UC_ARCH_X86,UC_MODE_64,&uc));
        assert(!uc_blink_require_api_backing_updates(uc));assert(!uc_blink_enable_direct_backing(uc));
        assert(!uc_blink_enable_block_dispatch(uc));assert(!uc_blink_enable_frame_copy(uc));
        uint8_t *frame,*data;assert(!posix_memalign((void **)&frame,4096,4096));assert(!posix_memalign((void **)&data,4096,4096));
        memset(frame,0,4096);memset(data,0,4096);data[17]=3;
        assert(!uc_mem_map(uc,0x100000,4096,7));assert(!uc_mem_write(uc,0x100000,code,sizeof(code)));assert(!uc_mem_protect(uc,0x100000,4096,5));
        assert(!uc_mem_map_ptr(uc,0x200000,4096,3,frame));assert(!uc_mem_map_ptr(uc,0x300000,4096,3,data));
        uint64_t source=mode ? 0x200090 : 0x300011,destination=mode==0 ? 0x200090 : mode==1 ? 0x300080 : 0x2000c0;
        uint32_t count=mode==2 ? 2 : 0,limit=mode==0 ? 4 : mode==1 ? 1 : 3;
        uint8_t initial[68]={0};put(initial,source,8);put(initial+8,destination,8);put(initial+16,count,4);put(initial+64,limit,4);
        uint64_t bp=0x200080;assert(!uc_reg_write(uc,UC_X86_REG_RBP,&bp));
        PCBlinkExecutionStats before,after;assert(!uc_blink_execution_stats(uc,&before));
        const unsigned calls=12000;uint64_t begin=nanos(CLOCK_THREAD_CPUTIME_ID),wall=nanos(CLOCK_MONOTONIC);
        for(unsigned call=0;call<calls;call++) {
            assert(!uc_mem_write(uc,bp,initial,sizeof(initial)));uint64_t flags=0x202;assert(!uc_reg_write(uc,UC_X86_REG_EFLAGS,&flags));
            assert(!uc_emu_start(uc,0x100000,0x100000+sizeof(code),1000000,11));
        }
        uint64_t cpu=nanos(CLOCK_THREAD_CPUTIME_ID)-begin,elapsed=nanos(CLOCK_MONOTONIC)-wall;
        assert(!uc_blink_execution_stats(uc,&after));assert(after.retired_instructions-before.retired_instructions==11U*calls);
        uint32_t actual_count=0,actual_limit=0;memcpy(&actual_count,frame+144,4);memcpy(&actual_limit,frame+192,4);
        assert(actual_count==(mode==0 ? 4U : mode==1 ? 1U : 3U));assert(actual_limit==(mode==2 ? 2U : limit));
        uint64_t native=after.frame_copy_control_alias_instructions-before.frame_copy_control_alias_instructions;
#ifdef PC_BLINK_ALIAS_FRAME_COPY
        assert(native==11U*calls);
#else
        assert(!native);
#endif
        fprintf(out,"%s{\"mode\":%u,\"calls\":%u,\"cpuNanoseconds\":%llu,\"wallNanoseconds\":%llu,\"nativeAliasInstructions\":%llu}",mode?",":"",mode,calls,(unsigned long long)cpu,(unsigned long long)elapsed,(unsigned long long)native);
        assert(!uc_close(uc));free(frame);free(data);
    }
    fputs("],\"gameExecuted\":false,\"phoneUsed\":false}\n",out);return fclose(out)?2:0;
}
