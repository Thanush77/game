// SPDX-License-Identifier: GPL-2.0-or-later
// Every CPU prefix is compared against the same interpreter with batching off.
#include "BlinkUnicornAdapter.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CODE UINT64_C(0x100000)
#define DATA UINT64_C(0x300000)
static const unsigned char code[]={
    0x4c,0x39,0x00,0x75,0x06,0x48,0x39,0x50,0x08,0x74,0x0d,
    0x48,0xff,0xc0,0x48,0x3b,0xc1,0x72,0xed,0xe9,0,0,0,0};
static const int registers[]={UC_X86_REG_RAX,UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_RBX,
    UC_X86_REG_RSP,UC_X86_REG_RBP,UC_X86_REG_RSI,UC_X86_REG_RDI,UC_X86_REG_R8,UC_X86_REG_R9,
    UC_X86_REG_R10,UC_X86_REG_R11,UC_X86_REG_R12,UC_X86_REG_R13,UC_X86_REG_R14,UC_X86_REG_R15,
    UC_X86_REG_RIP,UC_X86_REG_EFLAGS};
typedef struct { uint64_t reg[18];uc_err error;PCBlinkExecutionStats stats;unsigned hooks; } Result;
static unsigned checks,comparisons;
static void check(int condition,const char *name) {
    checks++;if(!condition) { fprintf(stderr,"search failed: %s\n",name);exit(1); }
}
static void good(uc_err error) { check(error==UC_ERR_OK,uc_strerror(error)); }
static void hook(uc_engine *uc,uint64_t pc,uint32_t bytes,void *context) {
    (void)uc;(void)pc;(void)bytes;(*(unsigned *)context)++;
}
static void run(int fast,unsigned mode,size_t budget,uint32_t seed,Result *out) {
    memset(out,0,sizeof(*out));uc_engine *uc=NULL;good(uc_open(UC_ARCH_X86,UC_MODE_64,&uc));
    if(fast) {
        check(uc_blink_enable_memory_search(uc)==UC_ERR_ARG,"requires block dispatch");
        good(uc_blink_enable_block_dispatch(uc));good(uc_blink_enable_memory_search(uc));
        check(uc_blink_enable_memory_search(uc)==UC_ERR_ARG,"one-shot enable");
    }
    good(uc_mem_map(uc,CODE,8192,UC_PROT_ALL));good(uc_mem_map(uc,DATA,4096,UC_PROT_ALL));
    if(fast)check(uc_blink_enable_memory_search(uc)==UC_ERR_ARG,"cannot enable after mapping");
    unsigned char current[sizeof(code)],data[4096];memcpy(current,code,sizeof(current));
    if(mode==8)current[4]=7;if(mode==9)current[13]=0xc1;
    uint64_t start=mode==15 ? CODE+4090 : CODE;
    good(uc_mem_write(uc,start,current,sizeof(current)));good(uc_mem_protect(uc,CODE,8192,UC_PROT_READ|UC_PROT_EXEC));
    for(unsigned i=0;i<sizeof(data);i++) { seed=seed*1664525+1013904223;data[i]=(unsigned char)(seed>>24); }
    uint64_t cursor=DATA+17,limit=cursor+31,key=UINT64_C(0xa477671281ceaa31),second=UINT64_C(0x7ce88a837226dfb5);
    if(mode==1 || mode==2 || mode==3) {
        unsigned position=17+(mode==1 ? 0 : 11);
        memcpy(data+position,&key,8);
        if(mode!=3)memcpy(data+position+8,&second,8);
    }
    if(mode==4) { cursor=DATA+4092;limit=DATA+4150; }
    if(mode==5) { cursor=DATA+4070;limit=DATA+4150; }
    if(mode==7) { cursor=0x500000;limit=cursor+31; }
    if(mode==12) { cursor=CODE+13;limit=CODE+20; }
    if(mode==13)limit=cursor;
    if(mode==16)limit=cursor-1;
    if(mode==17) { memset(data,1,sizeof(data));key=UINT64_C(0x8877665544332201); }
    if(mode==18) { cursor=DATA;limit=DATA+4000; }
    good(uc_mem_write(uc,DATA,data,sizeof(data)));
    good(uc_mem_protect(uc,DATA,4096,mode==6 ? UC_PROT_EXEC : UC_PROT_READ));
    for(unsigned i=0;i<16;i++) {
        uint64_t value=UINT64_C(0x1234567812340000)+i*137;
        if(i==0)value=cursor;if(i==1)value=limit;if(i==2)value=second;if(i==8)value=key;
        good(uc_reg_write(uc,registers[i],&value));
    }
    uint64_t flags=0xed7;good(uc_reg_write(uc,UC_X86_REG_EFLAGS,&flags));
    uc_hook h;
    if(mode==10)good(uc_hook_add(uc,&h,UC_HOOK_CODE,(void *)hook,&out->hooks,start+11,start+18));
    uint64_t until=start+(mode==11 ? 3 : mode==14 ? 14 : sizeof(code));
    out->error=uc_emu_start(uc,start,until,100000,budget);
    for(unsigned i=0;i<18;i++)good(uc_reg_read(uc,registers[i],out->reg+i));
    good(uc_blink_execution_stats(uc,&out->stats));good(uc_close(uc));
}
static void compare(unsigned mode,size_t budget,uint32_t seed) {
    Result plain,fast;run(0,mode,budget,seed,&plain);run(1,mode,budget,seed,&fast);comparisons++;
    if(plain.error!=fast.error || memcmp(plain.reg,fast.reg,sizeof(plain.reg))) {
        fprintf(stderr,"mode=%u budget=%zu plain=%d fast=%d native=%llu\n",mode,budget,plain.error,fast.error,
            (unsigned long long)fast.stats.memory_search_instructions);
        for(unsigned i=0;i<18;i++)if(plain.reg[i]!=fast.reg[i])fprintf(stderr,"reg%u plain=%llx fast=%llx\n",i,
            (unsigned long long)plain.reg[i],(unsigned long long)fast.reg[i]);
    }
    check(plain.error==fast.error,"exact original fault");
    check(!memcmp(plain.reg,fast.reg,sizeof(plain.reg)),"all original registers and flags");
    check(plain.stats.retired_instructions==fast.stats.retired_instructions,"exact retired prefix");
    check(plain.hooks==fast.hooks,"original code hook delivery");
    if((mode==0 || mode==17 || mode==18) && budget>=5)check(fast.stats.memory_search_instructions>0,"native search actually used");
    if(mode==1 || mode==4 || (mode>=6 && mode<=11) || mode==13 || mode==14 || mode==15 || mode==16)
        check(!fast.stats.memory_search_instructions,"match/fault/mutation/hook/stop falls back");
}
int main(void) {
    for(unsigned mode=0;mode<19;mode++)for(size_t n=1;n<=100;n++)compare(mode,n,0x37151+(uint32_t)n);
    const size_t budgets[]={1023,1024,1025,16383,16384,16385,32769};
    for(unsigned i=0;i<7;i++)compare(18,budgets[i],i*127+3);
    for(unsigned i=0;i<96;i++)compare(i%19,10000,i*77291+1);
    printf("{\"passed\":true,\"testCases\":%u,\"interpreterComparisons\":%u,\"originalMatchPathPreserved\":true,"
        "\"hostExecutableAllocationRequested\":false,\"physicalIPhoneTested\":false,\"gtaVTested\":false}\n",checks,comparisons);
    return 0;
}
