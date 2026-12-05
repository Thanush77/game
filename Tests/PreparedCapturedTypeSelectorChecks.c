/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Original captured selector instructions with owned, bounded stack plumbing.
 * Positive register/flags results are compared with the same unchanged bytes
 * on Intel. This is a routine check, not original-entry GTA or gameplay. */
#include "PreparedPE.h"
#include "CapturedTypeSelectorInputs.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#if defined(__x86_64__)
#include <sys/mman.h>
#include <unistd.h>
#endif

int captured_type_selector_execute(JNPreparedCPU *);
#define RETURN_ADDRESS UINT64_C(0x7ffd00000000)
static uint8_t stack_bytes[512];
static uint64_t stack_base,initial_sp;
static unsigned reason,done,executed,quota,executable,write_allowed,read_allowed;
static uint64_t get(const void *p,unsigned n){uint64_t v=0;memcpy(&v,p,n);return v;}
static void put(void *p,uint64_t v,unsigned n){memcpy(p,&v,n);}
int jn_prepared_stop(JNPreparedCPU *c,unsigned why,uint64_t at){(void)c;(void)at;reason=why;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return (int)done;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){return n<=quota-executed?1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){(void)c;assert(n<=quota-executed);executed+=n;return 1;}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
    if(!executable)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
    if(at<SELECTOR_ADDRESS||at-SELECTOR_ADDRESS>sizeof(selector_code)||n>sizeof(selector_code)-(size_t)(at-SELECTOR_ADDRESS)
       ||memcmp(selector_code+(size_t)(at-SELECTOR_ADDRESS),expected,n))
        return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
    return 1;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
    if(at>=stack_base&&at-stack_base<=sizeof(stack_bytes)&&n<=sizeof(stack_bytes)-(size_t)(at-stack_base)
       &&(write?write_allowed:read_allowed))return stack_bytes+(size_t)(at-stack_base);
    (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_push(JNPreparedCPU *c,uint64_t value){
    if(c->reg[4]<8)return jn_prepared_stop(c,JN_PREPARED_ACCESS,c->reg[4]);
    uint8_t *p=jn_prepared_memory(c,c->reg[4]-8,8,1);if(!p)return 0;put(p,value,8);c->reg[4]-=8;return 1;
}
int jn_prepared_stack_pop(JNPreparedCPU *c,unsigned r){
    uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;c->reg[r]=get(p,8);c->reg[4]+=8;return 1;
}
int jn_prepared_stack_call(JNPreparedCPU *c,uint64_t target,uint64_t ret){
    if(!jn_prepared_stack_push(c,ret))return 0;c->ip=target;return 1;
}
int jn_prepared_stack_return(JNPreparedCPU *c){
    uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;c->ip=get(p,8);c->reg[4]+=8;
    if(c->ip==RETURN_ADDRESS)done=1;return 1;
}
static JNPreparedCPU setup(uint64_t input,uint64_t sp,uint32_t flags){
    JNPreparedCPU c={0};
    for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xabcd123400000000)+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*13+j);}
    c.reg[1]=input;c.reg[4]=sp;c.ip=SELECTOR_ADDRESS;c.flags=flags;c.mxcsr=0x1f80;c.x87_control=0x37f;
    initial_sp=sp;stack_base=sp-256;memset(stack_bytes,0xa5,sizeof(stack_bytes));put(stack_bytes+256,RETURN_ADDRESS,8);
    reason=done=executed=0;quota=1000;executable=write_allowed=read_allowed=1;return c;
}
static int run(JNPreparedCPU *c){
    for(unsigned i=0;i<1000&&!done;i++)if(!captured_type_selector_execute(c))return 0;
    assert(done);return 1;
}
#if defined(__x86_64__)
static uint64_t native(void *entry,uint64_t input,uint64_t flags,uint64_t *sp,uint64_t *afterflags){
    uint64_t value,entry_sp,final_flags;
    __asm__ volatile("subq $32,%%rsp;leaq -8(%%rsp),%2;pushq %5;popfq;movq %4,%%rcx;"
                     "callq *%3;pushfq;popq %1;addq $32,%%rsp"
        : "=&a"(value),"=&r"(final_flags),"=&r"(entry_sp)
        : "r"(entry),"r"(input),"r"(flags)
        : "rcx","rdx","r8","r9","r10","r11","memory","cc");
    *sp=entry_sp;*afterflags=final_flags;return value;
}
#endif
int main(void){
    unsigned positive=0,rejected=0,unknown=0;
#if defined(__x86_64__)
    size_t page=(size_t)sysconf(_SC_PAGESIZE);assert(page>=sizeof(selector_code));
    void *code=mmap(NULL,page,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(code!=MAP_FAILED);
    memcpy(code,selector_code,sizeof(selector_code));assert(!mprotect(code,page,PROT_READ|PROT_EXEC));
    for(unsigned i=0;i<33;i++)for(unsigned flag=0;flag<2;flag++)for(unsigned upper=0;upper<2;upper++){
        uint64_t input=i|(upper?UINT64_C(0xcafe123400000000):0),sp,flags;
        uint64_t expected=native(code,input,flag?0x247:0x202,&sp,&flags)-(uint64_t)(uintptr_t)code+SELECTOR_ADDRESS;
        JNPreparedCPU c=setup(input,sp,flag?0x247:0x202),before=c;
        assert(run(&c)&&done&&!reason&&c.reg[0]==expected&&c.flags==(uint32_t)flags);
        assert(c.reg[4]==sp+8&&c.ip==RETURN_ADDRESS);
        for(unsigned reg=2;reg<16;reg++)if(reg!=4)assert(c.reg[reg]==before.reg[reg]);
        assert(!memcmp(c.xmm,before.xmm,sizeof(c.xmm))&&c.mxcsr==before.mxcsr&&c.x87_control==before.x87_control);
        assert(get(stack_bytes+248,8)==before.reg[3]);
        positive++;
    }
    assert(!munmap(code,page));
#endif
    const uint32_t unsupported[]={33,0xffffffffU,0x80000000U,0x7fffffffU};
    for(unsigned i=0;i<4;i++){
        JNPreparedCPU c=setup(unsupported[i],UINT64_C(0x70001008),0x247);
        assert(!run(&c)&&!done&&reason==JN_PREPARED_UNSUPPORTED&&c.ip==SELECTOR_UNKNOWN_TARGET);
        assert(c.reg[1]==UINT64_C(0x767e49b9));unknown++;
    }
    for(unsigned i=0;i<8;i++){
        JNPreparedCPU c=setup(20,UINT64_C(0x70001008),0x247);unsigned expected=JN_PREPARED_ACCESS;
        if(i==0)write_allowed=0;
        if(i==1)read_allowed=0;
        if(i==2)c.reg[4]=0;
        if(i==3)c.reg[4]=stack_base;
        if(i==4)executable=0;
        if(i==5){selector_code[0]^=1;expected=JN_PREPARED_CODE_CHANGED;}
        if(i==6){quota=0;expected=JN_PREPARED_BUDGET;}
        if(i==7){quota=3;expected=JN_PREPARED_BUDGET;}
        assert(!run(&c)&&reason==expected&&!done);
        if(i==5)selector_code[0]^=1;
        rejected++;
    }
    printf("{\"positiveIntelCases\":%u,\"unknownInputsStopped\":%u,\"rejectedCases\":%u,"
           "\"originalSelectorInstructions\":true,\"ownedStackAndGuardModel\":true,\"gameplay\":false}\n",positive,unknown,rejected);
}
