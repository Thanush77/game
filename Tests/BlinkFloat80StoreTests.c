// SPDX-License-Identifier: GPL-2.0-or-later
#include "BlinkUnicornAdapter.h"
#include "BlinkFloat80.h"
#include <unicorn/x86.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CODE UINT64_C(0x140000000)
#define DATA UINT64_C(0x150000000)
static unsigned checks,native_comparisons;
static void check(int c,const char *name) { checks++;if(!c){fprintf(stderr,"FAIL %s\n",name);exit(1);} }
static void ok(uc_err e,const char *name) { if(e)fprintf(stderr,"engine error %d\n",e);check(e==UC_ERR_OK,name); }
typedef struct { _Alignas(16) unsigned char bytes[512]; } FX;
static void native_store(const uint8_t raw[10],unsigned top,uint8_t output[10],uint16_t *status,unsigned char *tags) {
    FX saved={0},input={0},after={0};
    input.bytes[0]=0x7f;input.bytes[1]=3;
    uint16_t sw=(uint16_t)((top<<11)|0x200);memcpy(input.bytes+2,&sw,2);
    input.bytes[4]=(unsigned char)(1U<<top);input.bytes[24]=0x80;input.bytes[25]=0x1f;
    memcpy(input.bytes+32,raw,10);
    __asm__ volatile("fxsave64 %0\n\tfxrstor64 %3\n\tfstpt %1\n\tfxsave64 %2\n\tfxrstor64 %0"
        : "+m"(saved),"=m"(*(uint8_t (*)[10])output),"=m"(after) : "m"(input) : "memory");
    memcpy(status,after.bytes+2,2);*tags=after.bytes[4];native_comparisons++;
}
int main(void) {
    uc_engine *uc=NULL;ok(uc_open(UC_ARCH_X86,UC_MODE_64,&uc),"open interpreter");
    ok(uc_blink_enable_block_dispatch(uc),"signed block dispatch");
    ok(uc_mem_map(uc,CODE,4096,UC_PROT_READ|UC_PROT_EXEC),"code map");
    ok(uc_mem_map(uc,DATA,8192,UC_PROT_READ|UC_PROT_WRITE),"data map");
    uint8_t instruction[]={0xdb,0x3f}; // fstp tbyte [rdi]
    ok(uc_mem_write(uc,CODE,instruction,sizeof(instruction)),"store original opcode");
    uint64_t seed=17;
    for(unsigned i=0;i<2048;i++) {
        uint8_t raw[16]={0},native[10],actual[12];unsigned top=i%8;
        seed=seed*UINT64_C(6364136223846793005)+1;memcpy(raw,&seed,8);
        raw[8]=(uint8_t)(i*17);raw[9]=(uint8_t)(i*29);
        if(i<8) { memset(raw,0,16);raw[9]=(i&1)*128;if(i>=2){raw[7]=128;raw[8]=255;raw[9]|=i>=4 ? 127 : 63;if(i>=6)raw[7]|=64;} }
        uint16_t sw=(uint16_t)((top<<11)|0x200),tw=(uint16_t)((0xffffU&~(3U<<(2*top)))|(pc_blink_f80_tag(raw)<<(2*top))),cw=0x37f;
        ok(uc_reg_write(uc,UC_X86_REG_FPCW,&cw),"control mask");ok(uc_reg_write(uc,UC_X86_REG_FPSW,&sw),"top and C1");
        ok(uc_reg_write(uc,UC_X86_REG_FPTAG,&tw),"physical nonempty tag");ok(uc_reg_write(uc,UC_X86_REG_FP0+(int)top,raw),"raw full precision");
        uint64_t destination=DATA+4091;ok(uc_reg_write(uc,UC_X86_REG_RDI,&destination),"cross-page destination");
        memset(actual,0xa5,sizeof(actual));ok(uc_mem_write(uc,destination-1,actual,sizeof(actual)),"canaries");
        uint16_t expected_sw;unsigned char expected_tags;native_store(raw,top,native,&expected_sw,&expected_tags);
        ok(uc_emu_start(uc,CODE,CODE+2,100000,10),"interpret FSTP80");
        ok(uc_mem_read(uc,destination-1,actual,sizeof(actual)),"read raw store and canaries");
        check(actual[0]==0xa5 && actual[11]==0xa5 && !memcmp(actual+1,native,10),"native x86 exact 80-bit payload");
        ok(uc_reg_read(uc,UC_X86_REG_FPSW,&sw),"result status");ok(uc_reg_read(uc,UC_X86_REG_FPTAG,&tw),"result tags");
        check(sw==expected_sw && tw==0xffff && !expected_tags,"native status and pop match");
    }
    // Load and store canonical values that cannot round-trip through double.
    const uint8_t load_store[]={0xdb,0x2e,0xdb,0x3f}; // fld tbyte [rsi]; fstp tbyte [rdi]
    ok(uc_mem_write(uc,CODE,load_store,sizeof(load_store)),"extended load/store opcode");
    for(unsigned i=0;i<256;i++) {
        uint8_t raw[16]={0},actual[10];seed=seed*UINT64_C(6364136223846793005)+1;
        memcpy(raw,&seed,8);raw[7]|=128;raw[8]=(uint8_t)i;raw[9]=(uint8_t)((i%127)+1);
        uint64_t source=DATA+4089,destination=DATA+64;
        uint16_t cw=0x37f,sw=0,tw=0xffff;
        ok(uc_reg_write(uc,UC_X86_REG_FPCW,&cw),"load cw");ok(uc_reg_write(uc,UC_X86_REG_FPSW,&sw),"load sw");
        ok(uc_reg_write(uc,UC_X86_REG_FPTAG,&tw),"empty load stack");
        ok(uc_reg_write(uc,UC_X86_REG_RSI,&source),"load source");ok(uc_reg_write(uc,UC_X86_REG_RDI,&destination),"load store destination");
        ok(uc_mem_write(uc,source,raw,10),"full precision source");
        ok(uc_emu_start(uc,CODE,CODE+4,100000,10),"FLD80 FSTP80 exact round trip");
        ok(uc_mem_read(uc,destination,actual,10),"raw result");check(!memcmp(raw,actual,10),"all extended bits preserved");
        ok(uc_reg_read(uc,UC_X86_REG_FPSW,&sw),"load/pop sw");ok(uc_reg_read(uc,UC_X86_REG_FPTAG,&tw),"load/pop tags");
        check(sw==0 && tw==0xffff,"load and pop stack balance");
    }
    ok(uc_mem_write(uc,CODE,instruction,sizeof(instruction)),"restore FSTP80 opcode");
    for(unsigned mode=0;mode<2;mode++) {
        uint64_t destination=DATA+4091;uint16_t sw=0x200,tw=0xfffc,cw=0x37f;
        uint8_t raw[16]={0};raw[7]=128;raw[8]=255;raw[9]=63;
        ok(uc_reg_write(uc,UC_X86_REG_RDI,&destination),"failed destination");
        ok(uc_reg_write(uc,UC_X86_REG_FPCW,&cw),"fault control");ok(uc_reg_write(uc,UC_X86_REG_FPSW,&sw),"fault status");
        ok(uc_reg_write(uc,UC_X86_REG_FPTAG,&tw),"fault tags");ok(uc_reg_write(uc,UC_X86_REG_FP0,raw),"fault payload");
        uint8_t before[12];memset(before,0xa5,12);ok(uc_mem_write(uc,destination-1,before,12),"fault canaries");
        ok(uc_mem_protect(uc,DATA+4096,4096,mode==0 ? UC_PROT_READ : UC_PROT_NONE),"protect second page");
        check(uc_emu_start(uc,CODE,CODE+2,100000,10)==UC_ERR_WRITE_PROT,"full 10-byte write permission");
        uint8_t actual[12];ok(uc_mem_read(uc,destination-1,actual,12),"native read protected canaries");
        check(!memcmp(before,actual,12),"fault changes no memory");uint16_t result;
        ok(uc_reg_read(uc,UC_X86_REG_FPSW,&result),"fault result status");check(result==sw,"fault leaves status");
        ok(uc_reg_read(uc,UC_X86_REG_FPTAG,&result),"fault result tags");check(result==tw,"fault does not pop");
        ok(uc_mem_protect(uc,DATA+4096,4096,UC_PROT_READ|UC_PROT_WRITE),"restore memory");
    }
    ok(uc_close(uc),"close");
    printf("{\"passed\":true,\"checks\":%u,\"nativeComparisons\":%u,\"scope\":\"FSTP80 data and fault semantics against native x86; no GTA qualification\"}\n",checks,native_comparisons);
}
