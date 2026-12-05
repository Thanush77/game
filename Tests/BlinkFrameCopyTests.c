// SPDX-License-Identifier: GPL-2.0-or-later
// Compare every retired CPU prefix with the unchanged Blink interpreter.
#include "BlinkUnicornAdapter.h"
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
static const int registers[]={UC_X86_REG_RAX,UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_RBX,
    UC_X86_REG_RSP,UC_X86_REG_RBP,UC_X86_REG_RSI,UC_X86_REG_RDI,UC_X86_REG_R8,UC_X86_REG_R9,
    UC_X86_REG_R10,UC_X86_REG_R11,UC_X86_REG_R12,UC_X86_REG_R13,UC_X86_REG_R14,UC_X86_REG_R15,
    UC_X86_REG_RIP,UC_X86_REG_EFLAGS};
typedef struct {
    uint64_t reg[18];unsigned char memory[3][4096];uc_err error;
    PCBlinkExecutionStats stats;unsigned hooks;
} Result;
static unsigned checks;
static void check(int ok,const char *why){checks++;if(!ok){fprintf(stderr,"copy failed: %s\n",why);exit(1);}}
static void good(uc_err e){check(e==UC_ERR_OK,uc_strerror(e));}
static void store(unsigned char *p,uint64_t v,unsigned n){memcpy(p,&v,n);}
static void hook(uc_engine *uc,uint64_t address,uint32_t size,void *opaque) {
    (void)uc;(void)address;(void)size;(*(unsigned *)opaque)++;
}
static void run(int fast,unsigned mode,size_t budget,uint32_t count,uint32_t limit,uint32_t seed,Result *out) {
    memset(out,0,sizeof(*out));uc_engine *uc=NULL;good(uc_open(UC_ARCH_X86,UC_MODE_64,&uc));
    if(fast){
        check(uc_blink_enable_frame_copy(uc)==UC_ERR_ARG,"copy requires blocks");
        good(uc_blink_enable_block_dispatch(uc));good(uc_blink_enable_frame_copy(uc));
        check(uc_blink_enable_frame_copy(uc)==UC_ERR_ARG,"copy opt-in is one-shot");
    }
    good(uc_mem_map(uc,CODE,4096,UC_PROT_ALL));good(uc_mem_map(uc,FRAME,4096,UC_PROT_ALL));
    good(uc_mem_map(uc,DATA,4096,UC_PROT_ALL));good(uc_mem_map(uc,TARGET,4096,UC_PROT_ALL));
    if(fast)check(uc_blink_enable_frame_copy(uc)==UC_ERR_ARG,"late opt-in rejected");
    unsigned char current[sizeof(code)];memcpy(current,code,sizeof(code));
    if(mode==10)current[12]=0x03; // distinct destination register: no specialization
    good(uc_mem_write(uc,CODE,current,sizeof(current)));good(uc_mem_protect(uc,CODE,4096,UC_PROT_READ|UC_PROT_EXEC));
    for(unsigned page=0;page<3;page++)for(unsigned i=0;i<4096;i++) {
        seed=seed*1664525+1013904223;out->memory[page][i]=(unsigned char)(seed>>24);
    }
    uint64_t source=DATA+17,destination=TARGET+31;
    if(mode==1)destination=source+1;if(mode==2)destination=source-1;
    if(mode==3)source=DATA+4093;if(mode==4)destination=TARGET+4094;
    if(mode==5)source=0x500000;if(mode==6)destination=0x600000;
    if(mode==7)source=FRAME+132;if(mode==8)destination=FRAME+144;
    if(mode==13){source=FRAME+200;destination=FRAME+300;}
    if(mode==14){source=FRAME+100;destination=TARGET+10;}
    if(mode==15){source=DATA+17;destination=FRAME+100;}
    if(mode==16)destination=source+17;
    static const unsigned control_offsets[]={0,1,7,8,15,16,17,19,20,63,64,67};
    if(mode>=18 && mode<30)destination=FRAME+128+control_offsets[mode-18];
    if(mode>=30 && mode<42)source=FRAME+128+control_offsets[mode-30];
    store(out->memory[0]+128,source,8);store(out->memory[0]+136,destination,8);
    store(out->memory[0]+144,count,4);store(out->memory[0]+192,limit,4);
    good(uc_mem_write(uc,FRAME,out->memory[0],4096));good(uc_mem_write(uc,DATA,out->memory[1],4096));
    good(uc_mem_write(uc,TARGET,out->memory[2],4096));
    good(uc_mem_protect(uc,FRAME,4096,UC_PROT_READ|UC_PROT_WRITE));
    good(uc_mem_protect(uc,DATA,4096,UC_PROT_READ|UC_PROT_WRITE));
    good(uc_mem_protect(uc,TARGET,4096,mode==9 ? UC_PROT_READ : mode==17 ? UC_PROT_ALL : UC_PROT_READ|UC_PROT_WRITE));
    for(unsigned i=0;i<16;i++) {
        uint64_t v=UINT64_C(0x1234567812340000)+i*131;
        if(i==4)v=FRAME+3072;if(i==5)v=FRAME+128;
        good(uc_reg_write(uc,registers[i],&v));
    }
    if(mode==10){uint64_t v=destination;good(uc_reg_write(uc,UC_X86_REG_RBX,&v));}
    uint64_t flags=0xed7;good(uc_reg_write(uc,UC_X86_REG_EFLAGS,&flags));
    uc_hook h;if(mode==11)good(uc_hook_add(uc,&h,UC_HOOK_CODE,(void *)hook,&out->hooks,CODE,CODE+sizeof(code)));
    out->error=uc_emu_start(uc,CODE,CODE+(mode==12 ? 13 : sizeof(code)),100000,budget);
    for(unsigned i=0;i<18;i++)good(uc_reg_read(uc,registers[i],out->reg+i));
    good(uc_mem_read(uc,FRAME,out->memory[0],4096));good(uc_mem_read(uc,DATA,out->memory[1],4096));
    good(uc_mem_read(uc,TARGET,out->memory[2],4096));good(uc_blink_execution_stats(uc,&out->stats));good(uc_close(uc));
}
static void compare(unsigned mode,size_t budget,uint32_t count,uint32_t limit,uint32_t seed) {
    Result plain,fast;run(0,mode,budget,count,limit,seed,&plain);run(1,mode,budget,count,limit,seed,&fast);
    if(plain.error!=fast.error || memcmp(plain.reg,fast.reg,sizeof(plain.reg)) || memcmp(plain.memory,fast.memory,sizeof(plain.memory))) {
        fprintf(stderr,"mode=%u budget=%zu count=%u limit=%u plain=%d fast=%d fast-instructions=%llu\n",
            mode,budget,count,limit,plain.error,fast.error,(unsigned long long)fast.stats.frame_copy_instructions);
        for(unsigned i=0;i<18;i++)if(plain.reg[i]!=fast.reg[i])fprintf(stderr,"register%u plain=%llx fast=%llx\n",i,(unsigned long long)plain.reg[i],(unsigned long long)fast.reg[i]);
    }
    check(plain.error==fast.error,"exact original interpreter error");
    check(!memcmp(plain.reg,fast.reg,sizeof(plain.reg)),"exact complete register and flag state");
    check(!memcmp(plain.memory,fast.memory,sizeof(plain.memory)),"exact forward copy and frame memory state");
    check(plain.stats.retired_instructions==fast.stats.retired_instructions,"same retired instruction prefix");
    check(plain.hooks==fast.hooks,"same code hooks");
    if((mode==0 || mode==13) && budget>=11)check(fast.stats.frame_copy_instructions>0,"specialized path actually executes");
    if(mode>=7 && mode<=12) {
#ifdef PC_BLINK_ALIAS_FRAME_COPY
        if(mode!=7 && mode!=8)
#endif
        check(!fast.stats.frame_copy_instructions,"unsupported alias/mutation/permissions/hook/until uses ordinary CPU");
    }
#ifdef PC_BLINK_ALIAS_FRAME_COPY
    if((mode==7 || mode==8) && budget>=11)check(fast.stats.frame_copy_control_alias_instructions>0,"ordered control-alias path executes");
#endif
    if(mode==17 && budget>=11)check(fast.stats.frame_copy_instructions>0,"unrelated executable destination is ordinary writable guest data");
}
#ifdef PC_BLINK_BULK_FRAME_COPY
static void deadline_prefix(void) {
    enum{BYTES=8*1024*1024};uc_engine *u[2]={0};unsigned char *memory[2][3];
    for(unsigned v=0;v<2;v++) {
        good(uc_open(UC_ARCH_X86,UC_MODE_64,&u[v]));
        good(uc_blink_enable_block_dispatch(u[v]));good(uc_blink_require_api_backing_updates(u[v]));
        good(uc_blink_enable_direct_backing(u[v]));if(v)good(uc_blink_enable_frame_copy(u[v]));
        // Larger, disjoint guest ranges than the small prefix fixtures.
        const uint64_t addresses[]={FRAME,UINT64_C(0x10000000),UINT64_C(0x20000000)};
        for(unsigned j=0;j<3;j++) {
            size_t n=j?BYTES:4096;check(!posix_memalign((void**)&memory[v][j],4096,n),"deadline backing");
            for(size_t k=0;k<n;k++)memory[v][j][k]=(unsigned char)(j?k*73+17:0);
            good(uc_mem_map_ptr(u[v],addresses[j],n,3,memory[v][j]));
        }
        good(uc_mem_map(u[v],CODE,4096,7));good(uc_mem_write(u[v],CODE,code,sizeof(code)));
        good(uc_mem_protect(u[v],CODE,4096,5));
        unsigned char f[68]={0};store(f,addresses[1]+17,8);store(f+8,addresses[2]+31,8);
        store(f+64,BYTES-64,4);good(uc_mem_write(u[v],FRAME+128,f,sizeof(f)));
        uint64_t bp=FRAME+128,flags=0x202;good(uc_reg_write(u[v],UC_X86_REG_RBP,&bp));
        good(uc_reg_write(u[v],UC_X86_REG_EFLAGS,&flags));
    }
    struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);double start=t.tv_sec+t.tv_nsec/1e9;
    good(uc_emu_start(u[1],CODE,CODE+sizeof(code),100,11U*(BYTES-64)));
    clock_gettime(CLOCK_MONOTONIC,&t);double elapsed=t.tv_sec+t.tv_nsec/1e9-start;
    PCBlinkExecutionStats stats;good(uc_blink_execution_stats(u[1],&stats));
    check(stats.retired_instructions>0 && stats.retired_instructions<11U*(BYTES-64),"deadline interrupts long copy");
    check(elapsed<1,"bounded page batches return promptly");
    good(uc_emu_start(u[0],CODE,CODE+sizeof(code),60000000,stats.retired_instructions));
    for(unsigned j=0;j<18;j++) {
        uint64_t a=0,b=0;good(uc_reg_read(u[0],registers[j],&a));good(uc_reg_read(u[1],registers[j],&b));
        check(a==b,"timed batch preserves exact original register prefix");
    }
    for(unsigned j=0;j<3;j++)check(!memcmp(memory[0][j],memory[1][j],j?BYTES:4096),"timed batch preserves full memory prefix");
    for(unsigned v=0;v<2;v++){good(uc_close(u[v]));for(unsigned j=0;j<3;j++)free(memory[v][j]);}
}
#endif
int main(void) {
    for(unsigned mode=0;mode<15;mode++)for(size_t budget=1;budget<=128;budget++)compare(mode,budget,0,19,0x617241+(unsigned)budget);
    // Walk into the frame only after initially eligible cycles. Native work
    // must stop before aliasing writes and ordinary stepping keeps semantics.
    for(size_t budget=1;budget<=128;budget++)compare(14,budget,0,40,0x637171+(unsigned)budget);
    const size_t alias_edges[]={296,297,298,307,308,309,319,320,440};
    for(unsigned mode=14;mode<=15;mode++)for(unsigned n=0;n<sizeof(alias_edges)/sizeof(alias_edges[0]);n++)
        compare(mode,alias_edges[n],0,40,0x61738+n);
    for(size_t budget=1;budget<=128;budget++)compare(17,budget,0,19,0x761152+(unsigned)budget);
#ifdef PC_BLINK_ALIAS_FRAME_COPY
    // Writes to every pointer/counter/limit boundary can change later operands
    // in this SAME iteration. Compare each completed prefix, including faults
    // after a control pointer is rewritten by the copied byte.
    for(unsigned mode=18;mode<42;mode++)for(size_t budget=1;budget<=34;budget++)
        compare(mode,budget,0,19,0x173827+(unsigned)budget+mode);
#endif
    const uint32_t periods[]={16,17,18,31,32,33,127,128,129,1023,1024,2048};
    for(unsigned i=0;i<sizeof(periods)/sizeof(periods[0]);i++)
        compare(16,11U*periods[i],0,periods[i],i*127+0x456a);
    for(unsigned n=0;n<96;n++)compare(n%3,10000,n%31,(n*13)%97,n*77291+1);
    const uint32_t counts[]={0,1,UINT32_MAX,UINT32_MAX-1,0x80000000};
    const uint32_t limits[]={0,1,UINT32_MAX,0x80000000};
    for(unsigned i=0;i<5;i++)for(unsigned j=0;j<4;j++)compare(0,66,counts[i],limits[j],i*19+j);
    const size_t boundaries[]={1023,1024,1025,16383,16384,16385,32769};
    for(unsigned i=0;i<7;i++)compare(0,boundaries[i],0,4000,i*127+3);
    // The real Windows bridge maps caller-owned backing. Direct native data
    // stores must publish to that backing at the ordinary run boundary.
    uc_engine *uc=NULL;unsigned char backing[3][4096]={{0}};unsigned char scratch[4096];
    good(uc_open(UC_ARCH_X86,UC_MODE_64,&uc));good(uc_blink_require_api_backing_updates(uc));
    good(uc_blink_enable_block_dispatch(uc));good(uc_blink_enable_frame_copy(uc));
    good(uc_mem_map(uc,CODE,4096,UC_PROT_ALL));good(uc_mem_write(uc,CODE,code,sizeof(code)));
    good(uc_mem_protect(uc,CODE,4096,UC_PROT_READ|UC_PROT_EXEC));
    good(uc_mem_map_ptr(uc,FRAME,4096,UC_PROT_READ|UC_PROT_WRITE,backing[0]));
    good(uc_mem_map_ptr(uc,DATA,4096,UC_PROT_READ|UC_PROT_WRITE,backing[1]));
    good(uc_mem_map_ptr(uc,TARGET,4096,UC_PROT_READ|UC_PROT_WRITE,backing[2]));
    memset(scratch,0,sizeof(scratch));store(scratch+128,DATA,8);store(scratch+136,TARGET,8);store(scratch+192,64,4);
    good(uc_mem_write(uc,FRAME,scratch,sizeof(scratch)));
    for(unsigned i=0;i<4096;i++)scratch[i]=(unsigned char)(i^0xa7);
    good(uc_mem_write(uc,DATA,scratch,sizeof(scratch)));
    uint64_t rbp=FRAME+128;good(uc_reg_write(uc,UC_X86_REG_RBP,&rbp));
    good(uc_emu_start(uc,CODE,CODE+sizeof(code),100000,11*64));
    check(!memcmp(backing[2],scratch,64),"native copy publishes caller-owned backing");
    uint32_t final_count;memcpy(&final_count,backing[0]+144,4);
    check(final_count==64,"native frame state publishes caller-owned backing");
    PCBlinkExecutionStats stats;good(uc_blink_execution_stats(uc,&stats));
    check(stats.frame_copy_instructions==704,"backed copy actually took native path");good(uc_close(uc));
    check(uc_blink_enable_frame_copy(NULL)==UC_ERR_HANDLE,"invalid engine rejected");
#ifdef PC_BLINK_BULK_FRAME_COPY
    deadline_prefix();
#endif
    printf("{\"passed\":true,\"checks\":%u,\"scope\":\"Original Blink comparison of exact byte-copy semantics, prefixes, aliases, permissions, hooks and wrap; not GTA or physical iPhone\"}\n",checks);
    return 0;
}
