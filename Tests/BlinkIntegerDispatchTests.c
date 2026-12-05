// SPDX-License-Identifier: GPL-2.0-or-later
// Authored instruction encodings checked against the physical AMD64 host.
// No game code, initialization shortcut, native code emission or JIT.
#include "BlinkUnicornAdapter.h"
#include <unicorn/x86.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#if !defined(__x86_64__)
#error This differential test requires a physical AMD64 reference CPU.
#endif
#define CODE UINT64_C(0x140000000)
#define DATA UINT64_C(0x180000000)
#define STACK UINT64_C(0x70000000)
#define GATE UINT64_C(0x71000000)
static unsigned cases;
static void scalar_hook(uc_engine *uc,uint64_t pc,uint32_t size,void *opaque) {
    (void)uc;(void)pc;(void)size;(void)opaque;
}
static void ok(uc_err e) { if(e) { fprintf(stderr,"CPU error %s after %u cases\n",uc_strerror(e),cases);exit(1); } }
static void check(int value,const char *what) { if(!value) { fprintf(stderr,"FAIL %s case=%u\n",what,cases);exit(1); } }
static void put(uc_engine *uc,int reg,uint64_t v) { ok(uc_reg_write(uc,reg,&v)); }
static uint64_t get(uc_engine *uc,int reg) { uint64_t v=0;ok(uc_reg_read(uc,reg,&v));return v; }
static uint32_t native_alu(unsigned kind,uint32_t x,uint32_t y,uint64_t carry,uint64_t *flags) {
    uint32_t z=x;uint64_t f=0;
#define NATIVE(OP) __asm__ volatile("btq $0,%2\n\t" OP " %3,%0\n\tpushfq\n\tpopq %1" : "+r"(z),"=r"(f) : "r"(carry),"r"(y) : "cc","memory")
    switch(kind) {
    case 0:NATIVE("addl");break;case 1:NATIVE("orl");break;
    case 2:NATIVE("adcl");break;case 3:NATIVE("sbbl");break;
    case 4:NATIVE("andl");break;case 5:NATIVE("subl");break;
    case 6:NATIVE("xorl");break;case 7:NATIVE("cmpl");break;
    }
#undef NATIVE
    *flags=f;return z;
}
static uint32_t native_shift(unsigned kind,uint32_t x,uint8_t count,uint64_t carry,uint64_t *flags) {
    uint32_t z=x;uint64_t f=0;
#define SHIFT(OP) __asm__ volatile("btq $0,%2\n\t" OP " %%cl,%0\n\tpushfq\n\tpopq %1" : "+r"(z),"=r"(f) : "r"(carry),"c"(count) : "cc","memory")
    if(kind==5) { SHIFT("shrl"); } else if(kind==7) { SHIFT("sarl"); } else { SHIFT("shll"); }
#undef SHIFT
    *flags=f;return z;
}
static uint64_t native_alu64(unsigned kind,uint64_t x,uint64_t y,uint64_t carry,uint64_t *flags) {
    uint64_t z=x,f=0;
#define NATIVE64(OP) __asm__ volatile("btq $0,%2\n\t" OP " %3,%0\n\tpushfq\n\tpopq %1" : "+r"(z),"=r"(f) : "r"(carry),"r"(y) : "cc","memory")
    switch(kind) {
    case 0:NATIVE64("addq");break;case 1:NATIVE64("orq");break;
    case 2:NATIVE64("adcq");break;case 3:NATIVE64("sbbq");break;
    case 4:NATIVE64("andq");break;case 5:NATIVE64("subq");break;
    case 6:NATIVE64("xorq");break;case 7:NATIVE64("cmpq");break;
    }
#undef NATIVE64
    *flags=f;return z;
}
static uint32_t native_imul32(uint32_t x,uint32_t y,uint64_t *flags) {
    uint32_t z=x;uint64_t f;
    __asm__ volatile("imull %2,%0\n\tpushfq\n\tpopq %1" : "+r"(z),"=r"(f) : "r"(y) : "cc","memory");
    *flags=f;return z;
}
static uint64_t native_signed_byte(uint8_t byte,int wide) {
    uint64_t result;
    if(wide)__asm__ volatile("movsbq %1,%0" : "=r"(result) : "q"(byte));
    else __asm__ volatile("movsbl %1,%k0" : "=r"(result) : "q"(byte));
    return result;
}
static uc_err run(uc_engine *uc,const uint8_t *code,size_t bytes) {
    uint64_t sp=STACK+4096-40,stop=GATE;
    ok(uc_mem_write(uc,CODE,code,bytes));ok(uc_mem_write(uc,sp,&stop,8));put(uc,UC_X86_REG_RSP,sp);
    return uc_emu_start(uc,CODE,GATE,1000000,100);
}
static uint32_t value_at(uc_engine *uc,uint64_t address) { uint32_t v=0;ok(uc_mem_read(uc,address,&v,4));return v; }
static uint32_t random_word(uint32_t *seed) { uint32_t x=*seed;x^=x<<13;x^=x>>17;x^=x<<5;return *seed=x; }
int main(void) {
    uc_engine *uc=NULL;ok(uc_open(UC_ARCH_X86,UC_MODE_64,&uc));ok(uc_blink_enable_block_dispatch(uc));
    ok(uc_blink_require_api_backing_updates(uc));
    ok(uc_mem_map(uc,CODE,4096,UC_PROT_READ|UC_PROT_WRITE|UC_PROT_EXEC));
    ok(uc_mem_map(uc,DATA,8192,UC_PROT_READ|UC_PROT_WRITE));
    ok(uc_mem_map(uc,STACK,4096,UC_PROT_READ|UC_PROT_WRITE));ok(uc_mem_map(uc,GATE,4096,UC_PROT_READ|UC_PROT_EXEC));
    const uint32_t edges[]={0,1,15,16,127,128,255,256,0x7fffffff,0x80000000,0xfffffffe,0xffffffff};
    uint32_t seed=0x63421789;
    const uint64_t wide_edges[]={0,1,15,16,127,128,UINT64_C(0xffffffff),UINT64_C(0x100000000),
        UINT64_C(0x7fffffffffffffff),UINT64_C(0x8000000000000000),UINT64_MAX-1,UINT64_MAX};
    // Each case runs the tested instruction and the final RET, both on the
    // pre-decoded path: exactly two per case.
    PCBlinkExecutionStats before,after;ok(uc_blink_execution_stats(uc,&before));
    unsigned first=cases;
    // Every signed byte, legacy AH and REX aliases, memory at the last byte
    // of a page, and both destination widths compared with real Intel MOVSX.
    for(unsigned wide=0;wide<2;wide++)for(unsigned form=0;form<4;form++)for(unsigned byte=0;byte<256;byte++) {
        uint8_t value=(uint8_t)byte;ok(uc_mem_write(uc,DATA+4095,&value,1));
        put(uc,UC_X86_REG_RDI,DATA+4095);put(uc,UC_X86_REG_RAX,UINT64_C(0x123456789abc00ff)|((uint64_t)byte<<8));
        put(uc,UC_X86_REG_R9,UINT64_C(0x8765432100000000)|byte);put(uc,UC_X86_REG_RSI,byte);
        put(uc,UC_X86_REG_R8,UINT64_MAX);put(uc,UC_X86_REG_EFLAGS,0xed7);
        uint8_t code[]={0x90,(uint8_t)(wide ? 0x4d : 0x45),0x0f,0xbe,0xc1,0xc3};
        int destination=UC_X86_REG_R8;
        if(form==1) { code[1]=(uint8_t)(wide ? 0x4c : 0x44);code[4]=0x07; } // [rdi]
        if(form==2) { code[1]=(uint8_t)(wide ? 0x48 : 0x90);code[4]=(uint8_t)(wide ? 0xc6 : 0xc4);destination=UC_X86_REG_RAX; } // SIL/AH
        if(form==3) { code[1]=(uint8_t)(wide ? 0x48 : 0x40);code[4]=0xf6;destination=UC_X86_REG_RSI; } // alias SIL -> RSI
        ok(run(uc,code,sizeof(code)));
        check(get(uc,destination)==native_signed_byte(value,(int)wide),"signed byte matches physical Intel extension and alias rules");
        check(get(uc,UC_X86_REG_EFLAGS)==0xed7,"MOVSX preserves all input flags");cases++;
    }
    ok(uc_blink_execution_stats(uc,&after));
    check(after.integer_dispatch_instructions-before.integer_dispatch_instructions==2*(cases-first),"all signed-byte cases use integer fast path");
    before=after;first=cases;
    // Two/three-operand IMUL, imm8 sign-extension and full imm32, register
    // aliasing and read-only memory operands. CF/OF come from physical Intel.
    for(unsigned form=0;form<6;form++)for(unsigned i=0;i<256;i++) {
        uint32_t x=i<12 ? edges[i] : random_word(&seed),y=i<12 ? edges[11-i] : random_word(&seed);
        uint8_t code[12]={0x90,0x45,0x0f,0xaf,0xc1,0xc3};size_t length=6;
        if(form>=2 && form<=3) {
            code[1]=(uint8_t)(form==2 ? 0x45 : 0x44);code[2]=0x69;code[3]=(uint8_t)(form==2 ? 0xc1 : 0x07);
            memcpy(code+4,&y,4);code[8]=0xc3;length=9;
        } else if(form>=4) {
            y=(uint32_t)(int32_t)(int8_t)y;code[1]=(uint8_t)(form==4 ? 0x45 : 0x44);
            code[2]=0x6b;code[3]=(uint8_t)(form==4 ? 0xc1 : 0x07);code[4]=(uint8_t)y;code[5]=0xc3;
        } else if(form==1) { code[1]=0x44;code[4]=0x07; }
        put(uc,UC_X86_REG_R8,UINT64_C(0xffffffff00000000)|y);put(uc,UC_X86_REG_R9,x);put(uc,UC_X86_REG_RDI,DATA+61);
        ok(uc_mem_write(uc,DATA+61,&x,4));put(uc,UC_X86_REG_EFLAGS,0xed7);
        uint64_t flags;uint32_t expected=native_imul32(x,y,&flags);ok(run(uc,code,length));
        check(get(uc,UC_X86_REG_R8)==expected && !((get(uc,UC_X86_REG_EFLAGS)^flags)&0x801),"IMUL32 product, zero-extension and overflow match physical Intel");
        check((get(uc,UC_X86_REG_EFLAGS)&~UINT64_C(0x801))==(0xed7&~UINT64_C(0x801)),"IMUL32 retains original undefined-flag policy");cases++;
    }
    ok(uc_blink_execution_stats(uc,&after));
    check(after.integer_dispatch_instructions-before.integer_dispatch_instructions==2*(cases-first),"all multiply cases use integer fast path");
    for(unsigned form=0;form<2;form++)for(unsigned i=0;i<256;i++) {
        uint32_t x=i<12 ? edges[i] : random_word(&seed),y=form ? 0x401 : x;uint64_t flags;
        uint8_t code[]={0x90,0x0f,0xaf,0xc0,0xc3,0,0,0};size_t length=5;
        if(form) { code[1]=0x69;code[2]=0xc0;memcpy(code+3,&y,4);code[7]=0xc3;length=8; }
        put(uc,UC_X86_REG_RAX,UINT64_C(0xffffffff00000000)|x);put(uc,UC_X86_REG_EFLAGS,0xed7);
        uint32_t expected=native_imul32(x,y,&flags);ok(run(uc,code,length));
        check(get(uc,UC_X86_REG_RAX)==expected && !((get(uc,UC_X86_REG_EFLAGS)^flags)&0x801),"IMUL32 destination/source alias matches physical Intel");cases++;
    }
    ok(uc_blink_execution_stats(uc,&after));
    check(after.integer_dispatch_instructions-before.integer_dispatch_instructions==2*(cases-first),"aliased multiply cases use integer fast path");
    before=after;first=cases;
    for(unsigned wide=0;wide<2;wide++)for(unsigned decrement=0;decrement<2;decrement++)
    for(unsigned memory=0;memory<2;memory++)for(unsigned carry=0;carry<2;carry++)for(unsigned i=0;i<96;i++) {
        uint64_t x=i<12 ? wide_edges[i] : ((uint64_t)random_word(&seed)<<32)|random_word(&seed),flags;
        if(!wide)x=(uint32_t)x;
        uint64_t expected=wide ? native_alu64(decrement ? 5 : 0,x,1,0,&flags) : native_alu(decrement ? 5 : 0,(uint32_t)x,1,0,&flags);
        uint8_t code[]={0x90,(uint8_t)(wide ? (memory ? 0x48 : 0x49) : (memory ? 0x90 : 0x41)),0xff,
            (uint8_t)((memory ? 0x07 : 0xc0)|(decrement<<3)),0xc3};
        put(uc,UC_X86_REG_R8,wide ? x : UINT64_C(0xffffffff00000000)|x);put(uc,UC_X86_REG_RDI,DATA+61);
        ok(uc_mem_write(uc,DATA+61,&x,8));put(uc,UC_X86_REG_EFLAGS,0x602|carry);ok(run(uc,code,sizeof(code)));
        uint64_t actual=get(uc,UC_X86_REG_R8);
        if(memory) { actual=0;ok(uc_mem_read(uc,DATA+61,&actual,wide ? 8 : 4)); }
        check(actual==expected && !((get(uc,UC_X86_REG_EFLAGS)^flags)&0x8d4),"INC/DEC result and defined arithmetic flags match Intel");
        check((get(uc,UC_X86_REG_EFLAGS)&0x601)==(0x600|carry),"INC/DEC preserve carry, DF and IF");cases++;
        // A code hook forces the ordinary instruction path. Check it against
        // Intel too: agreement between two fast paths alone misses core bugs.
        uc_hook hook;ok(uc_hook_add(uc,&hook,UC_HOOK_CODE,(void *)scalar_hook,NULL,CODE,CODE+32));
        put(uc,UC_X86_REG_R8,wide ? x : UINT64_C(0xffffffff00000000)|x);
        ok(uc_mem_write(uc,DATA+61,&x,8));put(uc,UC_X86_REG_EFLAGS,0x602|carry);ok(run(uc,code,sizeof(code)));
        actual=get(uc,UC_X86_REG_R8);
        if(memory) { actual=0;ok(uc_mem_read(uc,DATA+61,&actual,wide ? 8 : 4)); }
        check(actual==expected && !((get(uc,UC_X86_REG_EFLAGS)^flags)&0x8d4) &&
            (get(uc,UC_X86_REG_EFLAGS)&0x601)==(0x600|carry),"scalar INC/DEC defined flags match Intel, including low-nibble carry");
        ok(uc_hook_del(uc,hook));
    }
    ok(uc_blink_execution_stats(uc,&after));
    check(after.integer_dispatch_instructions-before.integer_dispatch_instructions==2*(cases-first),"all increment/decrement cases use integer fast path");
    // New paths must not suppress memory faults or partially update registers.
    const uint8_t sx_load[]={0x90,0x48,0x0f,0xbe,0x07,0xc3};
    const uint8_t mul_load[]={0x90,0x0f,0xaf,0x07,0xc3};
    put(uc,UC_X86_REG_RDI,DATA+61);put(uc,UC_X86_REG_RAX,UINT64_C(0x12345678deadbeef));put(uc,UC_X86_REG_EFLAGS,0xed7);
    ok(uc_mem_protect(uc,DATA,4096,0));
    check(run(uc,sx_load,sizeof(sx_load))==UC_ERR_READ_PROT,"MOVSX honors read protection");cases++;
    check(get(uc,UC_X86_REG_RIP)==CODE+1 && get(uc,UC_X86_REG_RAX)==UINT64_C(0x12345678deadbeef) && get(uc,UC_X86_REG_EFLAGS)==0xed7,"MOVSX fault is precise");
    check(run(uc,mul_load,sizeof(mul_load))==UC_ERR_READ_PROT,"IMUL honors read protection");cases++;
    check(get(uc,UC_X86_REG_RIP)==CODE+1 && get(uc,UC_X86_REG_RAX)==UINT64_C(0x12345678deadbeef) && get(uc,UC_X86_REG_EFLAGS)==0xed7,"IMUL fault is precise");
    ok(uc_mem_protect(uc,DATA,4096,UC_PROT_READ));
    const uint8_t increment[]={0x90,0x48,0xff,0x07,0xc3};
    check(run(uc,increment,sizeof(increment))==UC_ERR_WRITE_PROT && get(uc,UC_X86_REG_RIP)==CODE+1 && get(uc,UC_X86_REG_EFLAGS)==0xed7,"INC retains write protection and fault flags");cases++;
    ok(uc_mem_protect(uc,DATA,4096,UC_PROT_READ|UC_PROT_WRITE));
    uint32_t cross=0x80000000;ok(uc_mem_write(uc,DATA+4094,&cross,4));put(uc,UC_X86_REG_RDI,DATA+4094);put(uc,UC_X86_REG_RAX,0xffffffff);
    uint64_t cross_flags;uint32_t cross_expected=native_imul32(cross,0xffffffff,&cross_flags);
    ok(run(uc,mul_load,sizeof(mul_load)));
    check(get(uc,UC_X86_REG_RAX)==cross_expected && !((get(uc,UC_X86_REG_EFLAGS)^cross_flags)&0x801),"cross-page IMUL uses original precise fallback");cases++;
    for(unsigned kind=0;kind<8;kind++)for(unsigned form=0;form<4;form++)for(unsigned carry=0;carry<2;carry++)for(unsigned i=0;i<96;i++) {
        uint64_t x=i<12 ? wide_edges[i] : ((uint64_t)random_word(&seed)<<32)|random_word(&seed);
        uint64_t y=i<12 ? wide_edges[11-i] : ((uint64_t)random_word(&seed)<<32)|random_word(&seed),flags=0;
        uint64_t expected=native_alu64(kind,x,y,carry,&flags);
        uint8_t code[]={0x90,0x4d,(uint8_t)((kind<<3)+((form&1) ? 3 : 1)),(uint8_t)((form&1) ? 0xc1 : 0xc8),0xc3};
        put(uc,UC_X86_REG_R8,x);put(uc,UC_X86_REG_R9,y);put(uc,UC_X86_REG_RDI,DATA+61);put(uc,UC_X86_REG_EFLAGS,0x602|carry);
        if(form>=2) {
            code[1]=0x4c;code[3]=0x07;uint64_t memory=form==2 ? x : y;
            ok(uc_mem_write(uc,DATA+61,&memory,8));if(form==2)put(uc,UC_X86_REG_R8,y);
        }
        ok(run(uc,code,sizeof(code)));uint64_t actual;
        if(form==2)ok(uc_mem_read(uc,DATA+61,&actual,8));else actual=get(uc,UC_X86_REG_R8);
        uint64_t mask=(kind==1 || kind==4 || kind==6) ? 0x8c5 : 0x8d5;
        check(actual==(kind==7 ? x : expected) && !((get(uc,UC_X86_REG_EFLAGS)^flags)&mask),"64-bit native arithmetic/register/memory and flags");
        check((get(uc,UC_X86_REG_EFLAGS)&0x600)==0x600,"64-bit arithmetic preserves DF/IF");cases++;
    }
    for(unsigned kind=0;kind<8;kind++)for(unsigned carry=0;carry<2;carry++)for(unsigned i=0;i<12;i++)for(unsigned full=0;full<2;full++)for(unsigned j=0;j<5;j++) {
        const uint8_t immediates[]={0,1,127,128,255};const uint32_t long_immediates[]={0,1,0x7fffffff,0x80000000,0xffffffff};
        uint64_t x=wide_edges[i],y=full ? (uint64_t)(int64_t)(int32_t)long_immediates[j] : (uint64_t)(int64_t)(int8_t)immediates[j],flags=0;
        uint64_t expected=native_alu64(kind,x,y,carry,&flags);
        uint8_t code[]={0x90,0x49,(uint8_t)(full ? 0x81 : 0x83),(uint8_t)(0xc0|(kind<<3)),0,0,0,0,0xc3};
        if(full)memcpy(code+4,&long_immediates[j],4);else { code[4]=immediates[j];code[5]=0xc3; }
        put(uc,UC_X86_REG_R8,x);put(uc,UC_X86_REG_EFLAGS,0x602|carry);ok(run(uc,code,full ? 9 : 6));
        uint64_t mask=(kind==1 || kind==4 || kind==6) ? 0x8c5 : 0x8d5;
        check(get(uc,UC_X86_REG_R8)==(kind==7 ? x : expected) && !((get(uc,UC_X86_REG_EFLAGS)^flags)&mask),"64-bit native signed immediate and flags");cases++;
    }
    // Legacy high-byte registers and REX low/extended registers must retain
    // their distinct aliasing; MOVZX clears the complete 32-bit destination.
    struct { uint8_t code[8];unsigned length;int reg;uint64_t expected; } byte_cases[]={
        {{0x90,0x88,0xe0,0xc3},4,UC_X86_REG_RAX,UINT64_C(0xabcdef0123456767)}, // AL=AH
        {{0x90,0x8a,0xe0,0xc3},4,UC_X86_REG_RAX,UINT64_C(0xabcdef0123458989)}, // AH=AL
        {{0x90,0x0f,0xb6,0xc4,0xc3},5,UC_X86_REG_RAX,0x67},
        {{0x90,0x8a,0x27,0xc3},4,UC_X86_REG_RAX,UINT64_C(0xabcdef012345ab89)},
        {{0x90,0x44,0x8a,0x07,0xc3},5,UC_X86_REG_R8,UINT64_C(0x10203040506070ab)},
        {{0x90,0x45,0x0f,0xb6,0xc1,0xc3},6,UC_X86_REG_R8,0xfe},
        {{0x90,0x48,0x0f,0xb6,0x07,0xc3},6,UC_X86_REG_RAX,0xab},
    };
    for(unsigned i=0;i<sizeof(byte_cases)/sizeof(byte_cases[0]);i++) {
        uint8_t byte=0xab;ok(uc_mem_write(uc,DATA+61,&byte,1));put(uc,UC_X86_REG_RDI,DATA+61);
        put(uc,UC_X86_REG_RAX,UINT64_C(0xabcdef0123456789));put(uc,UC_X86_REG_R8,UINT64_C(0x1020304050607080));put(uc,UC_X86_REG_R9,0xfe);
        put(uc,UC_X86_REG_EFLAGS,0x6d7);ok(run(uc,byte_cases[i].code,byte_cases[i].length));
        check(get(uc,byte_cases[i].reg)==byte_cases[i].expected,"byte register aliases/memory and MOVZX zero extension");
        check(get(uc,UC_X86_REG_EFLAGS)==0x6d7,"byte MOV/MOVZX preserve flags");cases++;
    }
    put(uc,UC_X86_REG_RDI,DATA+61);put(uc,UC_X86_REG_RAX,0x6789);
    const uint8_t byte_store[]={0x90,0x88,0x27,0xc3};ok(run(uc,byte_store,sizeof(byte_store)));
    uint8_t stored=0;ok(uc_mem_read(uc,DATA+61,&stored,1));check(stored==0x67,"byte store uses legacy high register");cases++;
    ok(uc_mem_protect(uc,DATA,4096,UC_PROT_READ));
    check(run(uc,byte_store,sizeof(byte_store))==UC_ERR_WRITE_PROT && get(uc,UC_X86_REG_RIP)==CODE+1,"byte store obeys current permission and fault PC");cases++;
    ok(uc_mem_protect(uc,DATA,4096,UC_PROT_READ|UC_PROT_WRITE));
    for(unsigned kind=0;kind<8;kind++)for(unsigned form=0;form<4;form++)for(unsigned carry=0;carry<2;carry++)for(unsigned i=0;i<96;i++) {
        uint32_t x=i<12 ? edges[i] : random_word(&seed),y=i<12 ? edges[11-i] : random_word(&seed);
        uint64_t flags=0;uint32_t expected=native_alu(kind,x,y,carry,&flags);
        uint8_t code[]={0x90,0x45,(uint8_t)((kind<<3)+((form&1) ? 3 : 1)),(uint8_t)((form&1) ? 0xc1 : 0xc8),0xc3};
        uint64_t before=UINT64_C(0xfedcba9800000000)|x;
        put(uc,UC_X86_REG_R8,before);put(uc,UC_X86_REG_R9,UINT64_C(0x7654321000000000)|y);
        put(uc,UC_X86_REG_EFLAGS,0x602|carry);put(uc,UC_X86_REG_RDI,DATA+61);
        if(form>=2) {
            code[1]=0x44;code[3]=0x07;
            uint32_t memory=form==2 ? x : y;ok(uc_mem_write(uc,DATA+61,&memory,4));
            if(form==2)put(uc,UC_X86_REG_R8,UINT64_C(0xfedcba9800000000)|y);
        }
        ok(run(uc,code,sizeof(code)));
        uint64_t actual=form==2 ? value_at(uc,DATA+61) : get(uc,UC_X86_REG_R8);
        uint64_t wanted=kind==7 && form!=2 ? before : expected;
        uint64_t mask=(kind==1 || kind==4 || kind==6) ? 0x8c5 : 0x8d5;
        if(actual!=wanted || ((get(uc,UC_X86_REG_EFLAGS)^flags)&mask)) {
            fprintf(stderr,"alu kind=%u form=%u carry=%u x=%x y=%x actual=%llx expected=%llx flags=%llx native=%llx\n",
                kind,form,carry,x,y,(unsigned long long)actual,(unsigned long long)wanted,
                (unsigned long long)get(uc,UC_X86_REG_EFLAGS),(unsigned long long)flags);return 1;
        }
        check((get(uc,UC_X86_REG_EFLAGS)&0x600)==0x600,"ALU preserves DF/IF");cases++;
    }
    // Signed imm8, full imm32, all arithmetic operations and carry inputs.
    const uint8_t immediates[]={0,1,127,128,255};
    for(unsigned kind=0;kind<8;kind++)for(unsigned carry=0;carry<2;carry++)for(unsigned i=0;i<12;i++)for(unsigned j=0;j<5;j++)for(unsigned full=0;full<2;full++) {
        uint32_t x=edges[i],y=full ? edges[j+7] : (uint32_t)(int32_t)(int8_t)immediates[j];uint64_t flags;
        uint32_t expected=native_alu(kind,x,y,carry,&flags);
        uint8_t code[9]={0x90,0x41,(uint8_t)(full ? 0x81 : 0x83),(uint8_t)(0xc0|(kind<<3)),0,0,0,0,0xc3};
        if(full)memcpy(code+4,&y,4);else { code[4]=immediates[j];code[5]=0xc3; }
        uint64_t before=UINT64_C(0x9876543200000000)|x;put(uc,UC_X86_REG_R8,before);put(uc,UC_X86_REG_EFLAGS,0x602|carry);
        ok(run(uc,code,full ? 9 : 6));uint64_t actual=get(uc,UC_X86_REG_R8),wanted=kind==7 ? before : expected;
        uint64_t mask=(kind==1 || kind==4 || kind==6) ? 0x8c5 : 0x8d5;
        check(actual==wanted && !((get(uc,UC_X86_REG_EFLAGS)^flags)&mask),"native ALU signed/full immediate result and flags");cases++;
    }
    const uint8_t counts[]={0,1,7,31,32,33,63};
    for(unsigned kind=4;kind<=7;kind++)for(unsigned i=0;i<12;i++)for(unsigned j=0;j<7;j++)for(unsigned carry=0;carry<2;carry++) {
        uint64_t flags;uint32_t expected=native_shift(kind,edges[i],counts[j],carry,&flags);
        uint8_t code[]={0x90,0x41,0xc1,(uint8_t)(0xc0|(kind<<3)),counts[j],0xc3};
        put(uc,UC_X86_REG_R8,UINT64_C(0x9876543200000000)|edges[i]);put(uc,UC_X86_REG_EFLAGS,0x602|carry);
        ok(run(uc,code,sizeof(code)));unsigned masked=counts[j]&31;
        uint64_t mask=masked==0 ? 1 : masked==1 ? 0x8c5 : 0xc5;
        check(get(uc,UC_X86_REG_R8)==expected && !((get(uc,UC_X86_REG_EFLAGS)^flags)&mask),"native shift result, masked count and defined flags");cases++;
    }
    // Cached same-page write operands must still enforce write protection.
    put(uc,UC_X86_REG_RDI,DATA+61);uint32_t original=0x87654321;ok(uc_mem_write(uc,DATA+61,&original,4));
    ok(uc_mem_protect(uc,DATA,4096,UC_PROT_READ));
    const uint8_t sar[]={0x90,0xc1,0x3f,1,0xc3};
    check(run(uc,sar,sizeof(sar))==UC_ERR_WRITE_PROT,"SAR memory refuses read-only data");
    check(value_at(uc,DATA+61)==original && get(uc,UC_X86_REG_RIP)==CODE+1,"fault leaves original data and faulting PC");cases++;
    ok(uc_mem_protect(uc,DATA,4096,UC_PROT_READ|UC_PROT_WRITE));
    uint64_t word=UINT64_C(0x9876543210abcdef);ok(uc_mem_write(uc,DATA+4093,&word,8));put(uc,UC_X86_REG_RDI,DATA+4093);
    const uint8_t load[]={0x90,0x48,0x8b,0x07,0xc3};ok(run(uc,load,sizeof(load)));
    check(get(uc,UC_X86_REG_RAX)==word,"cross-page 64-bit load retains original fallback semantics");cases++;
    // Original effective-address semantics, with checked native data caching.
    struct { uint8_t code[12];size_t bytes; } addresses[]={
        {{0x90,0x48,0x8b,0x07,0xc3},5}, // [rdi]
        {{0x90,0x48,0x8b,0x45,0x18,0xc3},6}, // [rbp+24]
        {{0x90,0x49,0x8b,0x45,0x18,0xc3},6}, // [r13+24]
        {{0x90,0x48,0x8b,0x44,0x97,0x10,0xc3},7}, // [rdi+rdx*4+16]
        {{0x90,0x4a,0x8b,0x44,0xa7,0x10,0xc3},7}, // [rdi+r12*4+16]
        {{0x90,0x65,0x48,0x8b,0x07,0xc3},6}, // gs:[rdi], original fallback
    };
    for(unsigned i=0;i<sizeof(addresses)/sizeof(addresses[0]);i++) {
        put(uc,UC_X86_REG_RDI,i==5 ? 0x80 : DATA+0x80);
        put(uc,UC_X86_REG_RBP,DATA+0x80-24);put(uc,UC_X86_REG_R13,DATA+0x80-24);
        put(uc,UC_X86_REG_RDX,3);put(uc,UC_X86_REG_R12,3);
        put(uc,UC_X86_REG_GS_BASE,DATA);
        uint64_t address=DATA+0x80+((i==3 || i==4) ? 28 : 0);
        word=UINT64_C(0xdeadbeef87654321)+i;ok(uc_mem_write(uc,address,&word,8));
        ok(run(uc,addresses[i].code,addresses[i].bytes));
        check(get(uc,UC_X86_REG_RAX)==word,"64-bit register/displacement/SIB/segment address");cases++;
    }
    // RIP-relative displacement resolves from the actual end of this MOV.
    const uint8_t rip[]={0x90,0x48,0x8b,0x05,0x20,0,0,0,0xc3};
    word=UINT64_C(0x1020304087654321);ok(uc_mem_write(uc,CODE+40,&word,8));ok(run(uc,rip,sizeof(rip)));
    check(get(uc,UC_X86_REG_RAX)==word,"RIP-relative 64-bit load uses current instruction length");cases++;
    ok(uc_mem_unmap(uc,DATA,8192));
    uint8_t *replacement=calloc(1,4096);check(replacement!=NULL,"replacement owner allocation");
    word=UINT64_C(0x8765432101020304);memcpy(replacement+128,&word,8);
    ok(uc_mem_map_ptr(uc,DATA,4096,UC_PROT_READ,replacement));put(uc,UC_X86_REG_RDI,DATA+128);
    ok(run(uc,addresses[0].code,addresses[0].bytes));
    check(get(uc,UC_X86_REG_RAX)==word,"same virtual address now reads new independent backing");cases++;
    check(run(uc,sar,sizeof(sar))==UC_ERR_WRITE_PROT,"remapped read-only backing keeps its new permissions");cases++;
    PCBlinkExecutionStats stats;ok(uc_blink_execution_stats(uc,&stats));
    // Eight original fallback/fault cases are intentional: the four added
    // above plus cross-page load and three protected stores below them.
    check(stats.integer_dispatch_instructions>=cases-8,"authored cases actually enter the signed integer path");
    ok(uc_close(uc));free(replacement);printf("{\"passed\":true,\"nativeAMD64Reference\":true,\"cases\":%u,\"integerDispatchInstructions\":%llu,\"jitEnabled\":false,\"gtaVTested\":false}\n",cases,(unsigned long long)stats.integer_dispatch_instructions);
    return 0;
}
