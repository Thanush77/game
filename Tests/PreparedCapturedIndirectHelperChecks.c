/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Original helper bytes. Intel oracle covers the closed NULL branch only.
 * Non-NULL cases stop at the real callee, checking the Win64 call handoff.
 * They do not replace, invoke, or claim to qualify that callee. */
#include "PreparedPE.h"
#include "CapturedCodeBandLeafInputs.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#if defined(__x86_64__)
#include <sys/mman.h>
#include <unistd.h>
#endif

int captured_code_band_leaf_execute(JNPreparedCPU *);
#define RETURN_ADDRESS UINT64_C(0x7ffd00000000)
#define CALLEE UINT64_C(0x1412f167c)
#define CALL_RETURN UINT64_C(0x141302166)
static _Alignas(16) uint8_t stack_bytes[512];
static uint64_t stack_base;
static unsigned reason,done,executed,quota,executable,stack_write,stack_read;
static uint64_t get(const void *p){uint64_t v;memcpy(&v,p,8);return v;}
static void put(void *p,uint64_t v){memcpy(p,&v,8);}
int jn_prepared_stop(JNPreparedCPU *c,unsigned why,uint64_t at){(void)c;(void)at;reason=why;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return (int)done;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){return n<=quota-executed?1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){(void)c;assert(n<=quota-executed);executed+=n;return 1;}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
    if(!executable)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
    if(at<OBJECT_CODE_ADDRESS||at-OBJECT_CODE_ADDRESS>sizeof(object_code)||n>sizeof(object_code)-(size_t)(at-OBJECT_CODE_ADDRESS)
       ||memcmp(object_code+(size_t)(at-OBJECT_CODE_ADDRESS),expected,n))return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
    return 1;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
    uint64_t lo=stack_base;
    if(at>=lo&&at-lo<=sizeof(stack_bytes)&&n<=sizeof(stack_bytes)-(size_t)(at-lo)
       &&(write?stack_write:stack_read))return stack_bytes+(size_t)(at-lo);
    (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_return(JNPreparedCPU *c){
    uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;c->ip=get(p);c->reg[4]+=8;
    if(c->ip==RETURN_ADDRESS)done=1;return 1;
}
int jn_prepared_stack_call(JNPreparedCPU *c,uint64_t target,uint64_t returned){
    if(c->reg[4]<8)return jn_prepared_stop(c,JN_PREPARED_ACCESS,c->reg[4]);
    uint8_t *p=jn_prepared_memory(c,c->reg[4]-8,8,1);if(!p)return 0;
    put(p,returned);c->reg[4]-=8;c->ip=target;return 1;
}
static JNPreparedCPU setup(unsigned nonnull,unsigned fill,uint32_t flags){
    JNPreparedCPU c={0};
    for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xabcd123400000000)+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*13+j);}
    memset(stack_bytes,fill,sizeof(stack_bytes));
    stack_base=(uintptr_t)stack_bytes;
    c.reg[1]=nonnull?UINT64_C(0x1419c2240):0;c.reg[4]=(uintptr_t)(stack_bytes+264);put(stack_bytes+264,RETURN_ADDRESS);
    c.ip=OBJECT_CODE_ADDRESS;c.flags=flags;c.mxcsr=0x1f80;c.x87_control=0x37f;
    reason=done=executed=0;quota=1000;executable=stack_write=stack_read=1;return c;
}
static int run(JNPreparedCPU *c){
    for(unsigned i=0;i<100&&!done&&c->ip!=CALLEE;i++)if(!captured_code_band_leaf_execute(c))return 0;
    assert(done||c->ip==CALLEE);return 1;
}
#if defined(__x86_64__)
static uint64_t native(void *entry,uint64_t flags,uint64_t *afterflags,uint64_t *entry_stack){
    uint64_t value=UINT64_C(0xabcd123400000000),final_flags;
    __asm__ volatile("subq $32,%%rsp;leaq -8(%%rsp),%%rdx;movq %%rdx,(%4);pushq %3;popfq;movq $0,%%rcx;callq *%2;pushfq;popq %1;addq $32,%%rsp"
        : "+a"(value),"=&r"(final_flags) : "r"(entry),"r"(flags),"r"(entry_stack)
        : "rcx","rdx","r8","r9","r10","r11","memory","cc");
    *afterflags=final_flags;return value;
}
#endif
int main(void){
    unsigned positive=0,handoffs=0,rejected=0;
#if defined(__x86_64__)
    size_t page=(size_t)sysconf(_SC_PAGESIZE);assert(page>=sizeof(object_code));
    void *code=mmap(NULL,page,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(code!=MAP_FAILED);
    memcpy(code,object_code,sizeof(object_code));assert(!mprotect(code,page,PROT_READ|PROT_EXEC));
    for(unsigned fill=0;fill<32;fill++)for(unsigned flag=0;flag<2;flag++){
        uint32_t flags=flag?0xa47:0x202;uint64_t hardware_flags,hardware_stack;
        uint64_t hardware_value=native(code,flags,&hardware_flags,&hardware_stack);
        JNPreparedCPU c=setup(0,fill*7,flags);
        /* ADD RSP sets parity from RSP's actual low byte. Match the native
         * entry address in our owned virtual stack mapping; do not mask PF. */
        stack_base=hardware_stack-264;c.reg[4]=hardware_stack;
        JNPreparedCPU before=c;uint8_t original[512];memcpy(original,stack_bytes,512);
        assert(run(&c)&&done&&!reason&&executed==6);
        assert(!memcmp(stack_bytes,original,512)&&c.reg[0]==hardware_value&&c.reg[0]==0);
        assert(c.reg[4]==before.reg[4]+8&&c.ip==RETURN_ADDRESS&&c.flags==(uint32_t)hardware_flags);
        for(unsigned reg=1;reg<16;reg++)if(reg!=4)assert(c.reg[reg]==before.reg[reg]);
        assert(!memcmp(c.xmm,before.xmm,sizeof(c.xmm))&&c.mxcsr==before.mxcsr&&c.x87_control==before.x87_control);
        positive++;
    }
    assert(!munmap(code,page));
#endif
    for(unsigned fill=0;fill<16;fill++)for(unsigned flag=0;flag<2;flag++){
        JNPreparedCPU c=setup(1,fill*17,flag?0xa47:0x202),before=c;
        assert(run(&c)&&!done&&!reason&&executed==6&&c.ip==CALLEE);
        assert(c.reg[0]==0&&c.reg[2]==0&&c.reg[4]==before.reg[4]-48);
        assert(get(stack_bytes+216)==CALL_RETURN&&get(stack_bytes+264)==RETURN_ADDRESS);
        for(unsigned i=0;i<512;i++)if(!((216<=i&&i<224)||(264<=i&&i<272)))assert(stack_bytes[i]==(uint8_t)(fill*17));
        for(unsigned reg=1;reg<16;reg++)if(reg!=2&&reg!=4)assert(c.reg[reg]==before.reg[reg]);
        assert((c.flags&~0x10U)==0x246&& !memcmp(c.xmm,before.xmm,sizeof(c.xmm)));
        handoffs++;
    }
    for(unsigned i=0;i<9;i++){
        JNPreparedCPU c=setup(i>=4,0xa5,0x247);unsigned expected=JN_PREPARED_ACCESS;
        if(i==0)executable=0;
        if(i==1){object_code[0]^=1;expected=JN_PREPARED_CODE_CHANGED;}
        if(i==2){quota=0;expected=JN_PREPARED_BUDGET;}
        if(i==3)stack_read=0;
        if(i==4)stack_write=0;
        if(i==5)c.reg[4]=(uintptr_t)stack_bytes+40;
        if(i==6){quota=5;expected=JN_PREPARED_BUDGET;}
        if(i==7){object_code[13]^=1;expected=JN_PREPARED_CODE_CHANGED;}
        if(i==8){c.ip=OBJECT_CODE_END+1;expected=JN_PREPARED_UNSUPPORTED;}
        assert(!run(&c)&&!done&&reason==expected);
        if(i==1)object_code[0]^=1;
        if(i==7)object_code[13]^=1;
        assert(get(stack_bytes+264)==RETURN_ADDRESS);rejected++;
    }
    printf("{\"positiveIntelNullBranchCases\":%u,\"boundedNonNullHandoffCases\":%u,\"rejectedCases\":%u,"
           "\"originalHelperInstructions\":8,\"realCalleeExecuted\":false,\"gameplay\":false}\n",positive,handoffs,rejected);
}
