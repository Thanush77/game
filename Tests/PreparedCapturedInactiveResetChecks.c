/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Intel covers NULL/inactive reset paths. Other paths stop at real external callees;
 * no substitute or synthetic successful return is supplied for that callee. */
#include "PreparedPE.h"
#include "CapturedInactiveResetInputs.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#if defined(__x86_64__)
#include <sys/mman.h>
#include <unistd.h>
#endif
int captured_inactive_reset_execute(JNPreparedCPU *);
#define RETURN_ADDRESS UINT64_C(0x7ffd00000000)
#define CALLEE UINT64_C(0x14001e60c)
#define TAG_CALLEE UINT64_C(0x1402bf54c)
#define CALL_RETURN UINT64_C(0x14019f38d)
static uint8_t object[256];
static _Alignas(16) uint8_t stack_bytes[512];
static uint64_t stack_base;
static unsigned reason,done,executed,quota,executable,object_write,stack_read,stack_write;
static size_t object_limit;
static uint64_t get(const void *p,unsigned n){uint64_t v=0;memcpy(&v,p,n);return v;}
static void put(void *p,uint64_t v,unsigned n){memcpy(p,&v,n);}
int jn_prepared_stop(JNPreparedCPU *c,unsigned why,uint64_t at){(void)c;(void)at;reason=why;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return (int)done;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){return n<=quota-executed?1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){(void)c;assert(n<=quota-executed);executed+=n;return 1;}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
    if(!executable)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
    if(at>=OBJECT_CODE_ADDRESS&&at-OBJECT_CODE_ADDRESS<=sizeof(object_code)&&n<=sizeof(object_code)-(size_t)(at-OBJECT_CODE_ADDRESS)) {
        if(memcmp(object_code+(size_t)(at-OBJECT_CODE_ADDRESS),expected,n))return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
    } else if(at>=OBJECT_TAIL_ADDRESS&&at-OBJECT_TAIL_ADDRESS<=sizeof(object_tail)&&n<=sizeof(object_tail)-(size_t)(at-OBJECT_TAIL_ADDRESS)) {
        if(memcmp(object_tail+(size_t)(at-OBJECT_TAIL_ADDRESS),expected,n))return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
    } else return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
    return 1;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
    uint64_t lo=(uintptr_t)(object+8);
    if(at>=lo&&at-lo<=object_limit&&n<=object_limit-(size_t)(at-lo)&&(!write||object_write))return object+8+(size_t)(at-lo);
    if(at>=stack_base&&at-stack_base<=sizeof(stack_bytes)&&n<=sizeof(stack_bytes)-(size_t)(at-stack_base)
       &&(write?stack_write:stack_read))return stack_bytes+(size_t)(at-stack_base);
    (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_push(JNPreparedCPU *c,uint64_t value){
    if(c->reg[4]<8)return jn_prepared_stop(c,JN_PREPARED_ACCESS,c->reg[4]);
    uint8_t *p=jn_prepared_memory(c,c->reg[4]-8,8,1);if(!p)return 0;
    put(p,value,8);c->reg[4]-=8;return 1;
}
int jn_prepared_stack_pop(JNPreparedCPU *c,unsigned reg){
    uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;
    uint64_t v=get(p,8);c->reg[4]+=8;c->reg[reg]=v;return 1;
}
int jn_prepared_stack_return(JNPreparedCPU *c){
    uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;c->ip=get(p,8);c->reg[4]+=8;
    if(c->ip==RETURN_ADDRESS)done=1;return 1;
}
int jn_prepared_stack_call(JNPreparedCPU *c,uint64_t target,uint64_t returned){
    if(!jn_prepared_stack_push(c,returned))return 0;c->ip=target;return 1;
}
static JNPreparedCPU setup(unsigned offset,unsigned variant,unsigned call,uint32_t flags){
    JNPreparedCPU c={0};
    for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xabcd123400000000)+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*13+j);}
    memset(object,variant*0x22,sizeof(object));memset(stack_bytes,0x5a,sizeof(stack_bytes));
    c.reg[1]=(uintptr_t)(object+8+offset);c.reg[2]=call;c.reg[4]=(uintptr_t)(stack_bytes+264);
    put(object+8+offset,call==1?UINT64_C(0x7feb12340000):0,8);
    const unsigned tags[3]={0,2,UINT32_MAX};put(object+8+offset+52,call==2?1:tags[variant%3],4);
    put(stack_bytes+264,RETURN_ADDRESS,8);stack_base=(uintptr_t)stack_bytes;
    c.ip=OBJECT_CODE_ADDRESS;c.flags=flags;c.mxcsr=0x1f80;c.x87_control=0x37f;
    reason=done=executed=0;quota=1000;executable=object_write=stack_read=stack_write=1;object_limit=192;return c;
}
static int run(JNPreparedCPU *c){
    for(unsigned i=0;i<100&&!done&&c->ip!=CALLEE&&c->ip!=TAG_CALLEE;i++)if(!captured_inactive_reset_execute(c))return 0;
    assert(done||c->ip==CALLEE||c->ip==TAG_CALLEE);return 1;
}
#if defined(__x86_64__)
static uint64_t native(void *entry,void *target,uint64_t flags,uint64_t *afterflags,uint64_t *entry_stack){
    uint64_t value,final_flags;
    __asm__ volatile("subq $32,%%rsp;leaq -8(%%rsp),%%rdx;movq %%rdx,(%5);pushq %4;popfq;"
                     "movq %3,%%rcx;movl $0,%%edx;callq *%2;pushfq;popq %1;addq $32,%%rsp"
        : "=&a"(value),"=&r"(final_flags) : "r"(entry),"r"(target),"r"(flags),"r"(entry_stack)
        : "rcx","rdx","r8","r9","r10","r11","memory","cc");
    *afterflags=final_flags;return value;
}
#endif
int main(void){
    unsigned positive=0,handoffs=0,rejected=0;
#if defined(__x86_64__)
    size_t page=(size_t)sysconf(_SC_PAGESIZE);assert(page>=sizeof(object_code));
    void *code=mmap(NULL,page,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(code!=MAP_FAILED);
    memcpy(code,object_code,sizeof(object_code));memcpy((uint8_t*)code+(size_t)(OBJECT_TAIL_ADDRESS-OBJECT_CODE_ADDRESS),object_tail,sizeof(object_tail));assert(!mprotect(code,page,PROT_READ|PROT_EXEC));
    for(unsigned offset=0;offset<8;offset++)for(unsigned variant=0;variant<8;variant++)for(unsigned flag=0;flag<2;flag++){
        uint32_t flags=flag?0xa47:0x202;uint64_t hardware_flags,hardware_stack;
        JNPreparedCPU c=setup(offset,variant,0,flags);
        assert(native(code,(void*)(uintptr_t)c.reg[1],flags,&hardware_flags,&hardware_stack)==UINT32_MAX);
        uint8_t expected[sizeof(object)];memcpy(expected,object,sizeof(object));
        c=setup(offset,variant,0,flags);stack_base=hardware_stack-264;c.reg[4]=hardware_stack;
        JNPreparedCPU before=c;
        assert(run(&c)&&done&&!reason);
        assert(!memcmp(object,expected,sizeof(object))&&c.reg[0]==UINT32_MAX);
        assert(c.reg[4]==before.reg[4]+8&&c.ip==RETURN_ADDRESS&&c.flags==(uint32_t)hardware_flags);
        assert(get(stack_bytes+256,8)==before.reg[3]&&get(stack_bytes+264,8)==RETURN_ADDRESS);
        assert(get(stack_bytes+272,4)==UINT32_C(0xc1200000)&&get(stack_bytes+276,4)==UINT32_C(0xc1200000));
        for(unsigned i=0;i<512;i++)if(i<256||i>=280)assert(stack_bytes[i]==0x5a);
        for(unsigned reg=1;reg<16;reg++)if(reg!=4)assert(c.reg[reg]==before.reg[reg]);
        assert(!memcmp(c.xmm,before.xmm,sizeof(c.xmm))&&c.mxcsr==before.mxcsr&&c.x87_control==before.x87_control);positive++;
    }
    assert(!munmap(code,page));
#endif
    for(unsigned offset=0;offset<8;offset++)for(unsigned variant=0;variant<4;variant++){
        JNPreparedCPU c=setup(offset,variant,1,0x247),before=c;uint8_t expected[sizeof(object)];memcpy(expected,object,sizeof(object));
        /* The external cleanup handoff occurs before the first object write. */
        assert(run(&c)&&!done&&!reason&&executed==8&&c.ip==CALLEE);
        assert(!memcmp(object,expected,sizeof(object))&&c.reg[1]==UINT64_C(0x7feb12340000)&&c.reg[2]==before.reg[1]&&c.reg[3]==before.reg[1]);
        assert(c.reg[0]==before.reg[0]&&c.reg[4]==before.reg[4]-48);
        assert(get(stack_bytes+216,8)==CALL_RETURN&&get(stack_bytes+256,8)==before.reg[3]&&get(stack_bytes+264,8)==RETURN_ADDRESS);
        for(unsigned reg=5;reg<16;reg++)assert(c.reg[reg]==before.reg[reg]);
        assert((c.flags&~0x10U)==0x206&&!memcmp(c.xmm,before.xmm,sizeof(c.xmm)));handoffs++;
    }
    for(unsigned offset=0;offset<8;offset++)for(unsigned variant=0;variant<2;variant++){
        JNPreparedCPU c=setup(offset,variant,2,0x247),before=c;
        assert(run(&c)&&!done&&!reason&&c.ip==TAG_CALLEE);
        assert(c.reg[1]==14&&c.reg[2]==UINT64_C(0x1419dabc0)&&c.reg[3]==before.reg[1]);
        assert(c.reg[4]==before.reg[4]-48&&get(stack_bytes+216,8)==UINT64_C(0x14019f700));
        assert(get(stack_bytes+256,8)==before.reg[3]&&get(stack_bytes+264,8)==RETURN_ADDRESS);
        uint8_t *p=object+8+offset;
        assert(get(p,8)==0&&get(p+8,4)==UINT32_C(0xc1200000)&&get(p+12,4)==UINT32_C(0xc1200000));
        assert(get(p+16,4)==UINT32_MAX&&get(p+20,4)==0&&get(p+24,4)==UINT32_MAX&&get(p+28,4)==UINT32_C(0xbf800000));
        assert(get(p+40,4)==0&&get(p+44,4)==UINT32_MAX&&get(p+48,4)==UINT32_MAX&&get(p+52,4)==1);
        assert(!memcmp(c.xmm,before.xmm,sizeof(c.xmm)));handoffs++;
    }
    for(unsigned i=0;i<12;i++){
        JNPreparedCPU c=setup(0,5,0,0x247);unsigned expected=JN_PREPARED_ACCESS;
        if(i==0)executable=0;
        if(i==1){object_code[0]^=1;expected=JN_PREPARED_CODE_CHANGED;}
        if(i==2){quota=0;expected=JN_PREPARED_BUDGET;}
        if(i==3)stack_write=0;
        if(i==4)stack_read=0;
        if(i==5)c.reg[1]=0;
        if(i==6)object_write=0;
        if(i==7)object_limit=19;
        if(i==8)object_limit=55;
        if(i==9){c.ip=OBJECT_CODE_END+1;expected=JN_PREPARED_UNSUPPORTED;}
        if(i==10){quota=11;expected=JN_PREPARED_BUDGET;}
        if(i==11){object_tail[0]^=1;expected=JN_PREPARED_CODE_CHANGED;}
        assert(!run(&c)&&!done&&reason==expected);
        if(i==1)object_code[0]^=1;if(i==11)object_tail[0]^=1;
        assert(get(stack_bytes+264,8)==RETURN_ADDRESS);rejected++;
    }
    printf("{\"positiveIntelClosedBranchCases\":%u,\"boundedExternalHandoffCases\":%u,\"rejectedCases\":%u,"
           "\"matchedResetAndTailInstructions\":43,\"unknownCalleeExecuted\":false,\"gameplay\":false}\n",positive,handoffs,rejected);
}
