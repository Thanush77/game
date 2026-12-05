// SPDX-License-Identifier: GPL-2.0-or-later
// Same authored guest loop, current native path versus bulk candidate. CPU only.
#define _POSIX_C_SOURCE 200809L
#include "BlinkUnicornAdapter.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#define CODE UINT64_C(0x100000)
#define FRAME UINT64_C(0x200000)
#define DATA UINT64_C(0x300000)
#define TARGET UINT64_C(0x400000)
static const unsigned char code[]={
    0x48,0x8b,0x45,0x00,0x48,0x8b,0x55,0x08,0x0f,0xb6,0x00,0x88,0x02,
    0x83,0x45,0x10,0x01,0x48,0x83,0x45,0x00,0x01,0x48,0x83,0x45,0x08,0x01,
    0x8b,0x45,0x10,0x8b,0x55,0x40,0x3b,0xc2,0x0f,0x82,0xd7,0xff,0xff,0xff};
static double seconds(int cpu){struct timespec t;assert(!clock_gettime(cpu?CLOCK_THREAD_CPUTIME_ID:CLOCK_MONOTONIC,&t));return t.tv_sec+t.tv_nsec/1e9;}
static void put(uc_engine*u,int reg,uint64_t value){assert(!uc_reg_write(u,reg,&value));}
static void store(void*p,uint64_t value,size_t n){memcpy(p,&value,n);}
int main(int argc,char**argv){
    if(argc!=2)return 2;
    FILE *out=fopen(argv[1],"wx");if(!out)return 2;
    fprintf(out,"{\"scope\":\"Authored CPU copy-loop benchmark on Mac; not GTA or iPhone FPS\",\"timing\":\"Thread CPU milliseconds; elapsed wall time recorded separately\",\"cases\":[");
    enum{BYTES=3072,REPEATS=2500};
    for(unsigned mode=0;mode<4;mode++){
        uc_engine*u=NULL;assert(!uc_open(UC_ARCH_X86,UC_MODE_64,&u));
        assert(!uc_blink_enable_block_dispatch(u));assert(!uc_blink_require_api_backing_updates(u));
        assert(!uc_blink_enable_direct_backing(u));assert(!uc_blink_enable_frame_copy(u));
        unsigned char *backing[3],initial[4096],expected[4096];
        for(unsigned j=0;j<3;j++){assert(!posix_memalign((void**)&backing[j],4096,4096));memset(backing[j],0,4096);}
        assert(!uc_mem_map(u,CODE,4096,7));assert(!uc_mem_write(u,CODE,code,sizeof(code)));
        assert(!uc_mem_protect(u,CODE,4096,5));
        assert(!uc_mem_map_ptr(u,FRAME,4096,3,backing[0]));
        assert(!uc_mem_map_ptr(u,DATA,4096,3,backing[1]));
        assert(!uc_mem_map_ptr(u,TARGET,4096,3,backing[2]));
        for(unsigned j=0;j<4096;j++)initial[j]=(unsigned char)((j*73+j/7)^0xa7);
        uint64_t src=DATA+32,dst=mode==0?TARGET+64:mode==1?DATA+31:mode==2?DATA+33:DATA+49;
        memcpy(expected,initial,sizeof(expected));
        if(mode)for(unsigned j=0;j<BYTES;j++)expected[dst-DATA+j]=expected[src-DATA+j];
        unsigned char frame[68]={0};store(frame,src,8);store(frame+8,dst,8);store(frame+64,BYTES,4);
        PCBlinkExecutionStats before,after;assert(!uc_blink_execution_stats(u,&before));
        double wall_began=seconds(0),began=seconds(1);
        for(unsigned n=0;n<REPEATS;n++){
            assert(!uc_mem_write(u,DATA,initial,sizeof(initial)));
            assert(!uc_mem_write(u,FRAME+128,frame,sizeof(frame)));
            put(u,UC_X86_REG_RBP,FRAME+128);
            assert(!uc_emu_start(u,CODE,CODE+sizeof(code),1000000,11*BYTES));
        }
        double elapsed=seconds(1)-began,wall_elapsed=seconds(0)-wall_began;assert(!uc_blink_execution_stats(u,&after));
        uint32_t count;memcpy(&count,backing[0]+144,4);assert(count==BYTES);
        assert(!memcmp(mode?backing[1]:backing[2]+64,mode?expected:initial+32,mode?4096:BYTES));
        assert(after.retired_instructions-before.retired_instructions==UINT64_C(11)*BYTES*REPEATS);
        // Checkpoints at multiples of1024 instructions can split an eleven-
        // instruction iteration, so those prefixes use ordinary CPU stepping.
        uint64_t batched=after.frame_copy_instructions-before.frame_copy_instructions;
        assert(batched>=UINT64_C(11)*BYTES*REPEATS*95/100);
        fprintf(out,"%s{\"mode\":%u,\"repetitions\":%u,\"bytesEach\":%u,\"milliseconds\":%.6f,\"wallMilliseconds\":%.6f,\"retiredInstructions\":%llu,\"batchedInstructions\":%llu}",
            mode?",":"",mode,REPEATS,BYTES,elapsed*1000,wall_elapsed*1000,
            (unsigned long long)(after.retired_instructions-before.retired_instructions),(unsigned long long)batched);
        assert(!uc_close(u));for(unsigned j=0;j<3;j++)free(backing[j]);
    }
    fprintf(out,"],\"passed\":true,\"physicalIPhoneTested\":false,\"gameplayTested\":false}\n");
    return fclose(out)?2:0;
}
