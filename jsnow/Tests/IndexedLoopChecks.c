// SPDX-License-Identifier: GPL-2.0-or-later
// Authored indexed-memory workloads through the original CPU and native CPU.
// No captured game data, Windows process or device performance measurement.
#include "../Compiler/SignedBlocks.h"
#include "BlinkUnicornAdapter.h"
#include <unicorn/x86.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define DATA UINT64_C(0x200000000)
#define KEYS UINT64_C(0x300000000)
static const int regs[16]={UC_X86_REG_RAX,UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_RBX,
    UC_X86_REG_RSP,UC_X86_REG_RBP,UC_X86_REG_RSI,UC_X86_REG_RDI,UC_X86_REG_R8,
    UC_X86_REG_R9,UC_X86_REG_R10,UC_X86_REG_R11,UC_X86_REG_R12,UC_X86_REG_R13,
    UC_X86_REG_R14,UC_X86_REG_R15};
static unsigned checks,cases,fast_cases,active_n,active_mode;
static uint32_t seed=0x4b271381;
static uint32_t random32(void){seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;}
static void check(int ok,const char *what){checks++;if(!ok){fprintf(stderr,"indexed n%u mode%u: %s\n",active_n,active_mode,what);exit(1);}}
static void ok(uc_err error){if(error){fprintf(stderr,"CPU setup: %s\n",uc_strerror(error));exit(2);}}
static uint32_t read32(const uint8_t *p){uint32_t x;memcpy(&x,p,4);return x;}
static void write32(uint8_t *p,uint32_t x){memcpy(p,&x,4);}
static void hook(uc_engine *u,uint64_t p,uint32_t n,void *context){(void)u;(void)p;(void)n;(*(unsigned *)context)++;}

static void run(const PCAotReplayBlock *b,unsigned n,unsigned mode){
    active_n=n;active_mode=mode;
    uint8_t data[12288],keys[12288],expected[12288];
    for(unsigned i=0;i<sizeof(data);i+=4){write32(data+i,random32());write32(keys+i,random32());}
    unsigned displacement=mode==7?4094:0,key_offset=mode==5 || mode==6?4092:128;
    uint64_t pointer=DATA+displacement,key_address=mode==4?DATA+128:KEYS+key_offset;
    memcpy(expected,data,sizeof(data));
    uint32_t sum=random32(),e=random32()&3,y=read32(expected+displacement);
    uint64_t initial[16];for(unsigned i=0;i<16;i++)initial[i]=UINT64_C(0x12340000)+i;
    initial[0]=2;initial[3]=pointer;initial[4]=DATA+8000;initial[5]=n-1;initial[6]=key_address;
    initial[7]=y;initial[9]=n-1;initial[11]=sum;initial[12]=e;initial[14]=pointer+4*(n-1);
    for(unsigned p=n-1;p;p--){
        uint32_t z=read32(expected+displacement+4*(p-1)),index=(p&3)^e;
        const uint8_t *key=mode==4?expected+128:keys+key_offset;
        uint32_t mix=((y>>3)^(z<<4))+((z>>5)^(y<<2));
        mix^=((read32(key+4*index)^z)^UINT32_C(0x7b3a207f))+(y^sum);
        y=read32(expected+displacement+4*p)-mix;
        write32(expected+displacement+4*p,y);
    }
    uc_engine *cpu[2]={NULL,NULL};uc_err errors[2];unsigned hook_hits[2]={0};
    PCBlinkExecutionStats stats[2];uint64_t end=b->address+b->code_bytes;
    for(unsigned c=0;c<2;c++){
        ok(uc_open(UC_ARCH_X86,UC_MODE_64,&cpu[c]));ok(uc_blink_require_api_backing_updates(cpu[c]));
        if(c){ok(uc_blink_enable_block_dispatch(cpu[c]));ok(uc_blink_enable_aot_dispatch(cpu[c]));ok(uc_blink_enable_chunked_aot_dispatch(cpu[c]));}
        ok(uc_mem_map(cpu[c],b->address&~UINT64_C(4095),4096,UC_PROT_READ|UC_PROT_EXEC));
        ok(uc_mem_write(cpu[c],b->address,b->code,b->code_bytes));
        ok(uc_mem_map(cpu[c],DATA,sizeof(data),UC_PROT_READ|UC_PROT_WRITE));ok(uc_mem_write(cpu[c],DATA,data,sizeof(data)));
        ok(uc_mem_map(cpu[c],KEYS,sizeof(keys),UC_PROT_READ));ok(uc_mem_write(cpu[c],KEYS,keys,sizeof(keys)));
        if(mode==1)ok(uc_mem_protect(cpu[c],KEYS,sizeof(keys),UC_PROT_NONE));
        if(mode==2)ok(uc_mem_protect(cpu[c],DATA,sizeof(data),UC_PROT_READ));
        if(mode==3)ok(uc_mem_protect(cpu[c],DATA,sizeof(data),UC_PROT_ALL));
        if(mode==6)ok(uc_mem_unmap(cpu[c],KEYS+4096,4096));
        for(unsigned i=0;i<16;i++)ok(uc_reg_write(cpu[c],regs[i],&initial[i]));
        uint32_t flags=0xa97;ok(uc_reg_write(cpu[c],UC_X86_REG_EFLAGS,&flags));
        uc_hook h=0;if(mode==8)ok(uc_hook_add(cpu[c],&h,UC_HOOK_CODE,(void *)hook,&hook_hits[c],b->address,end));
        errors[c]=UC_ERR_OK;
        if(mode==9){
            uint64_t pc=b->address;
            unsigned rounds=0;
            while(pc!=end && !errors[c] && rounds++<b->instructions*n){
                errors[c]=uc_emu_start(cpu[c],pc,end,1000000,13);
                ok(uc_reg_read(cpu[c],UC_X86_REG_RIP,&pc));
            }
            check(rounds<b->instructions*n,"bounded short-slice completion");
        }else errors[c]=uc_emu_start(cpu[c],b->address,end,10000000,(size_t)b->instructions*(n-1));
        ok(uc_blink_execution_stats(cpu[c],&stats[c]));
    }
    check(errors[0]==errors[1],"identical original access faults");
    for(unsigned i=0;i<16;i++){
        uint64_t a=0,bv=0;ok(uc_reg_read(cpu[0],regs[i],&a));ok(uc_reg_read(cpu[1],regs[i],&bv));
        check(a==bv,"all general registers match");
    }
    uint64_t pc[2]={0};uint32_t flags[2]={0};
    for(unsigned c=0;c<2;c++){ok(uc_reg_read(cpu[c],UC_X86_REG_RIP,&pc[c]));ok(uc_reg_read(cpu[c],UC_X86_REG_EFLAGS,&flags[c]));}
    check(pc[0]==pc[1] && flags[0]==flags[1],"exact PC and flags");
    check(stats[0].retired_instructions==stats[1].retired_instructions,"exact retired prefix");
    uint8_t result[2][sizeof(data)];
    for(unsigned c=0;c<2;c++)ok(uc_mem_read(cpu[c],DATA,result[c],sizeof(result[c])));
    check(!memcmp(result[0],result[1],sizeof(result[0])),"all mutable memory matches");
    check(hook_hits[0]==hook_hits[1],"hooks observe same instruction sequence");
    if(!errors[0]){
        check(pc[0]==end,"original loop reaches its actual exit");
        check(stats[0].retired_instructions==(uint64_t)b->instructions*(n-1),"original instruction count");
        check(!memcmp(expected,result[1],sizeof(expected)),"independent C data reference");
        if(mode==0 && n>=63){
            check(stats[1].aot_dispatch_instructions>stats[1].retired_instructions*3/4,"real indexed native execution above75 percent");
            fast_cases++;
        }
    }
    for(unsigned c=0;c<2;c++)ok(uc_close(cpu[c]));cases++;
}
int main(void){
    const PCAotReplayBlock *loop=NULL;
    for(size_t i=0;i<pc_jsnow_signed_block_count;i++)if(pc_jsnow_signed_blocks[i].address==UINT64_C(0x14129b8f6))loop=&pc_jsnow_signed_blocks[i];
    check(loop && loop->instructions==28,"independently decoded indexed loop present");
    static const unsigned lengths[]={2,3,8,63,255,1000,1025,1500};
    for(unsigned repeat=0;repeat<3;repeat++)for(unsigned i=0;i<sizeof(lengths)/sizeof(lengths[0]);i++)
        for(unsigned mode=0;mode<10;mode++)run(loop,lengths[i],mode);
    check(fast_cases>=15,"multiple full native memory cases");
    printf("{\"passed\":true,\"cases\":%u,\"checks\":%u,\"fastCases\":%u,\"gameplayQualified\":false,\"fpsQualified\":false}\n",cases,checks,fast_cases);
    return 0;
}
