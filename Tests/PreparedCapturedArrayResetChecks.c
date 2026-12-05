/* SPDX-License-Identifier: GPL-3.0-or-later */
/* The original closed nine-record path is compared with Intel. Other branches
 * stop at real callees without substituting their results. */
#include "PreparedPE.h"
#include "CapturedArrayResetInputs.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#if defined(__x86_64__)
#include <sys/mman.h>
#include <unistd.h>
#endif
int captured_array_reset_execute(JNPreparedCPU *);
#define RETURN_ADDRESS UINT64_C(0x7ffd00000000)
#define CALLEE UINT64_C(0x1406b8fc0)
#define OTHER_CALLEE UINT64_C(0x1406aa818)
#define ALLOCATION_CALLEE UINT64_C(0x1417fa3d0)
static uint8_t object[1200];
static _Alignas(16) uint8_t stack_bytes[1024];
static uint64_t stack_base;
static unsigned reason,done,executed,quota,executable,object_read,object_write,stack_read,stack_write;
static size_t object_limit;
static uint64_t get(const void *p,unsigned n){uint64_t v=0;memcpy(&v,p,n);return v;}
static void put(void *p,uint64_t v,unsigned n){memcpy(p,&v,n);}
int jn_prepared_stop(JNPreparedCPU *c,unsigned why,uint64_t at){(void)c;(void)at;reason=why;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return (int)done;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){return executed<=quota&&n<=quota-executed?1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){(void)c;assert(n<=quota-executed);executed+=n;return 1;}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
    if(!executable)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
    for(unsigned i=0;i<3;i++){
        uint64_t lo=code_segments[i].address;size_t size=code_segments[i].bytes;
        if(at>=lo&&at-lo<=size&&n<=size-(size_t)(at-lo)){
            if(memcmp(code_segments[i].data+(size_t)(at-lo),expected,n))return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
            return 1;
        }
    }
    return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
    uint64_t lo=(uintptr_t)(object+8);
    if(at>=lo&&at-lo<=object_limit&&n<=object_limit-(size_t)(at-lo)&&object_read&&(!write||object_write))return object+8+(size_t)(at-lo);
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
static const unsigned offsets[9]={16,144,272,400,528,656,784,912,1040};
static JNPreparedCPU setup(unsigned offset,unsigned variant,unsigned handoff,uint32_t flags){
    JNPreparedCPU c={0};
    for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xabcd123400000000)+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*13+j);}
    for(unsigned i=0;i<sizeof(object);i++)object[i]=(uint8_t)(i*17+variant*31);
    memset(stack_bytes,0x5a,sizeof(stack_bytes));
    c.reg[1]=(uintptr_t)(object+8+offset);c.reg[4]=(uintptr_t)(stack_bytes+648);
    for(unsigned i=0;i<9;i++){
        uint8_t *p=object+8+offset+offsets[i];
        const uint32_t tags[8]={0,1,2,4,UINT32_MAX,0x80000000,16,123};
        put(p+68,tags[(variant+i)%8],4);put(p+72,0,8);
    }
    if(handoff==1)put(object+8+offset+16+68,3,4);
    if(handoff==2)put(object+8+offset+16+72,UINT64_C(0x7feb12340000),8);
    put(stack_bytes+648,RETURN_ADDRESS,8);stack_base=(uintptr_t)stack_bytes;
    c.ip=OBJECT_CODE_ADDRESS;c.flags=flags;c.mxcsr=0x1f80;c.x87_control=0x37f;
    reason=done=executed=0;quota=10000;executable=object_read=object_write=stack_read=stack_write=1;object_limit=1184;return c;
}
static int run(JNPreparedCPU *c){
    for(unsigned i=0;i<2000&&!done&&c->ip!=CALLEE&&c->ip!=OTHER_CALLEE&&c->ip!=ALLOCATION_CALLEE;i++)if(!captured_array_reset_execute(c))return 0;
    assert(done||c->ip==CALLEE||c->ip==OTHER_CALLEE||c->ip==ALLOCATION_CALLEE);return 1;
}
static void leading_model(uint8_t *p){for(unsigned i=0;i<4;i++)memset(p+i*16,0,12);}
static void closed_model(unsigned offset){
    for(unsigned i=0;i<9;i++){
        uint8_t *p=object+8+offset+offsets[i];leading_model(p);
        p[65]=0;put(p+68,0,4);
        put(p+112,get(p+112,4)&UINT32_C(0xfffffff0),4);
        put(p+80,0,8);put(p+88,0,8);put(p+96,0,8);put(p+104,0,4);put(p+116,0,2);put(p+108,2000,4);
    }
}
#if defined(__x86_64__)
static uint64_t native(void *entry,void *target,uint64_t initial,uint64_t flags,uint64_t *afterflags,uint64_t *entry_stack){
    uint64_t value=initial,final_flags;
    __asm__ volatile("subq $32,%%rsp;leaq -8(%%rsp),%%rdx;movq %%rdx,(%6);pushq %5;popfq;"
                     "movq %4,%%rcx;callq *%3;pushfq;popq %1;addq $32,%%rsp"
        : "=&a"(value),"=&r"(final_flags) : "0"(value),"r"(entry),"r"(target),"r"(flags),"r"(entry_stack)
        : "rcx","rdx","r8","r9","r10","r11","memory","cc");
    *afterflags=final_flags;return value;
}
#endif
int main(void){
    unsigned positive=0,handoffs=0,rejected=0;
#if defined(__x86_64__)
    const size_t image_bytes=0x46e000;uint8_t *image=mmap(NULL,image_bytes,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(image!=MAP_FAILED);
    for(unsigned i=0;i<3;i++)memcpy(image+(size_t)(code_segments[i].address-UINT64_C(0x140000000)),code_segments[i].data,code_segments[i].bytes);
    assert(!mprotect(image,image_bytes,PROT_READ|PROT_EXEC));void *code=image+0x46d460;
    for(unsigned offset=0;offset<8;offset++)for(unsigned variant=0;variant<8;variant++)for(unsigned flag=0;flag<2;flag++){
        uint32_t flags=flag?0xa47:0x202;uint64_t hardware_flags,hardware_stack;
        JNPreparedCPU c=setup(offset,variant,0,flags);closed_model(offset);
        uint8_t model[sizeof(object)];memcpy(model,object,sizeof(object));
        c=setup(offset,variant,0,flags);
        uint64_t value=native(code,(void*)(uintptr_t)c.reg[1],c.reg[0],flags,&hardware_flags,&hardware_stack);
        assert(!memcmp(object,model,sizeof(object)));
        c=setup(offset,variant,0,flags);stack_base=hardware_stack-648;c.reg[4]=hardware_stack;JNPreparedCPU before=c;
        assert(run(&c)&&done&&!reason&&c.ip==RETURN_ADDRESS);
        assert(!memcmp(object,model,sizeof(object))&&c.reg[0]==value&&c.reg[4]==before.reg[4]+8&&c.flags==(uint32_t)hardware_flags);
        for(unsigned reg=1;reg<16;reg++)if(reg!=1&&reg!=4)assert(c.reg[reg]==before.reg[reg]);
        assert(c.reg[1]==UINT32_C(0xfffffffd));
        assert(!memcmp(c.xmm,before.xmm,sizeof(c.xmm))&&c.mxcsr==before.mxcsr&&c.x87_control==before.x87_control);
        assert(get(stack_bytes+648,8)==RETURN_ADDRESS);positive++;
    }
    assert(!munmap(image,image_bytes));
#endif
    for(unsigned kind=1;kind<=2;kind++)for(unsigned offset=0;offset<8;offset++)for(unsigned variant=0;variant<4;variant++){
        JNPreparedCPU c=setup(offset,variant,kind,0x247),before=c;
        leading_model(object+8+offset+16);
        if(kind==2){object[8+offset+16+65]=0;put(object+8+offset+16+68,0,4);}
        uint8_t expected[sizeof(object)];memcpy(expected,object,sizeof(object));
        c=setup(offset,variant,kind,0x247);
        assert(run(&c)&&!done&&!reason&&c.ip==(kind==1?CALLEE:ALLOCATION_CALLEE));
        assert(!memcmp(object,expected,sizeof(object))&&c.reg[3]==before.reg[1]+16+64);
        assert(get(stack_bytes+648,8)==RETURN_ADDRESS);
        if(kind==2){assert(c.reg[1]==UINT64_C(0x7feb12340000)&&c.reg[2]==0);assert(c.reg[8]==(uint64_t)object[8+offset+16+64]*64);}
        handoffs++;
    }
    for(unsigned i=0;i<15;i++){
        JNPreparedCPU c=setup(0,1,0,0x247);unsigned expected=JN_PREPARED_ACCESS;
        if(i==0)executable=0;
        if(i>=1&&i<=3){code_segments[i-1].data[0]^=1;expected=JN_PREPARED_CODE_CHANGED;}
        if(i==4){quota=0;expected=JN_PREPARED_BUDGET;}
        if(i==5)stack_write=0;if(i==6)stack_read=0;if(i==7)object_write=0;if(i==8)object_read=0;
        if(i==9)c.reg[1]=0;if(i==10)object_limit=28;if(i==11)object_limit=1100;
        if(i==12){c.ip=OBJECT_CODE_ADDRESS+126;expected=JN_PREPARED_UNSUPPORTED;}
        if(i==13){quota=150;expected=JN_PREPARED_BUDGET;}
        if(i==14)c.reg[4]=0;
        int ok=run(&c);if(ok||done||reason!=expected)fprintf(stderr,"reject %u: %u != %u at %llx\n",i,reason,expected,(unsigned long long)c.ip);
        assert(!ok&&!done&&reason==expected);if(i>=1&&i<=3)code_segments[i-1].data[0]^=1;
        assert(get(stack_bytes+648,8)==RETURN_ADDRESS);rejected++;
    }
    printf("{\"completeOriginalIntelAndOwnedModelCases\":%u,\"boundedExternalHandoffCases\":%u,\"rejectedCases\":%u,\"originalInstructions\":101,\"originalBytes\":352,\"gameplay\":false}\n",positive,handoffs,rejected);
}
