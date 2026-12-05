/* SPDX-License-Identifier: GPL-3.0-or-later */
/* The original closed nine-record path is compared with Intel. Other branches
 * stop at real callees without substituting their results. */
#include "PreparedPE.h"
#include "CapturedObjectClearInputs.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#if defined(__x86_64__)
#include <sys/mman.h>
#include <unistd.h>
#endif
int captured_object_clear_execute(JNPreparedCPU *);
#define RETURN_ADDRESS UINT64_C(0x7ffd00000000)
#define CALLEE UINT64_C(0x1412d18d0)
static _Alignas(16) uint8_t object[256],referenced[96];
static _Alignas(16) uint8_t stack_bytes[1024];
static uint64_t stack_base;
static unsigned reason,done,executed,quota,executable,object_read,object_write,stack_read,stack_write;
static size_t object_limit;
static unsigned referenced_write;
static uint64_t get(const void *p,unsigned n){uint64_t v=0;memcpy(&v,p,n);return v;}
static void put(void *p,uint64_t v,unsigned n){memcpy(p,&v,n);}
int jn_prepared_stop(JNPreparedCPU *c,unsigned why,uint64_t at){(void)c;(void)at;reason=why;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return (int)done;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){return executed<=quota&&n<=quota-executed?1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){(void)c;assert(n<=quota-executed);executed+=n;return 1;}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
    if(!executable)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
    for(unsigned i=0;i<2;i++){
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
    uint64_t linked=(uintptr_t)referenced;
    if(at>=linked&&at-linked<=sizeof(referenced)&&n<=sizeof(referenced)-(size_t)(at-linked)&&(!write||referenced_write))return referenced+(size_t)(at-linked);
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
static JNPreparedCPU setup(unsigned offset,unsigned variant,unsigned mode,unsigned handoff,uint32_t flags){
    JNPreparedCPU c={0};
    for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xabcd123400000000)+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*13+j);}
    for(unsigned i=0;i<sizeof(object);i++)object[i]=(uint8_t)(i*17+variant*31);
    for(unsigned i=0;i<sizeof(referenced);i++)referenced[i]=(uint8_t)(i*13+variant);
    memset(stack_bytes,0x5a,sizeof(stack_bytes));uint8_t *p=object+8+offset;
    c.reg[1]=(uintptr_t)p;c.reg[4]=(uintptr_t)(stack_bytes+648);
    put(p+24,handoff?UINT64_C(0x7feb12340000):0,8);
    put(p+32,mode==1?(uintptr_t)(referenced+8):mode==2?(uintptr_t)p:mode==3?(uintptr_t)(p+16):0,8);
    put(stack_bytes+648,RETURN_ADDRESS,8);stack_base=(uintptr_t)stack_bytes;
    c.ip=OBJECT_CODE_ADDRESS;c.flags=flags;c.mxcsr=0x1f80;c.x87_control=0x37f;
    reason=done=executed=0;quota=1000;executable=object_read=object_write=stack_read=stack_write=referenced_write=1;object_limit=232;return c;
}
static int run(JNPreparedCPU *c){
    for(unsigned i=0;i<100&&!done&&c->ip!=CALLEE;i++)if(!captured_object_clear_execute(c))return 0;
    assert(done||c->ip==CALLEE);return 1;
}
static void model(unsigned offset){
    uint8_t *p=object+8+offset;uint64_t ptr=get(p+32,8);
    if(ptr){put((void*)(uintptr_t)(ptr+56),2,1);put(p+32,0,8);}
    memset(p,0,48);put(p+48,UINT32_C(0xe38fcf16),4);memset(p+52,0,9);
}
#if defined(__x86_64__)
static uint64_t native(void *entry,void *target,uint64_t flags,uint64_t *afterflags,uint64_t *entry_stack,uint8_t *afterxmm){
    uint64_t value,final_flags;
    __asm__ volatile("subq $32,%%rsp;leaq -8(%%rsp),%%rdx;movq %%rdx,(%5);pushq %4;popfq;"
                     "movq %3,%%rcx;callq *%2;pushfq;popq %1;movdqu %%xmm0,(%6);addq $32,%%rsp"
        : "=&a"(value),"=&r"(final_flags) : "r"(entry),"r"(target),"r"(flags),"r"(entry_stack),"r"(afterxmm)
        : "rcx","rdx","r8","r9","r10","r11","xmm0","memory","cc");
    *afterflags=final_flags;return value;
}
#endif
int main(void){
    unsigned positive=0,handoffs=0,rejected=0;
#if defined(__x86_64__)
    const size_t image_bytes=0x3a7000;uint8_t *image=mmap(NULL,image_bytes,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(image!=MAP_FAILED);
    for(unsigned i=0;i<2;i++)memcpy(image+(size_t)(code_segments[i].address-UINT64_C(0x140000000)),code_segments[i].data,code_segments[i].bytes);
    assert(!mprotect(image,image_bytes,PROT_READ|PROT_EXEC));void *code=image+0x396ef8;
    for(unsigned offset=8;offset<=56;offset+=16)for(unsigned variant=0;variant<8;variant++)for(unsigned mode=0;mode<4;mode++)for(unsigned flag=0;flag<2;flag++){
        uint32_t flags=flag?0xa47:0x202;uint64_t hardware_flags,hardware_stack;uint8_t xmm[16];
        JNPreparedCPU c=setup(offset,variant,mode,0,flags);assert(!(c.reg[1]&15));model(offset);
        uint8_t expected[sizeof(object)],expected_link[sizeof(referenced)];memcpy(expected,object,sizeof(object));memcpy(expected_link,referenced,sizeof(referenced));
        c=setup(offset,variant,mode,0,flags);
        assert(native(code,(void*)(uintptr_t)c.reg[1],flags,&hardware_flags,&hardware_stack,xmm)==0);
        assert(!memcmp(object,expected,sizeof(object))&&!memcmp(referenced,expected_link,sizeof(referenced)));
        c=setup(offset,variant,mode,0,flags);stack_base=hardware_stack-648;c.reg[4]=hardware_stack;JNPreparedCPU before=c;
        assert(run(&c)&&done&&!reason&&c.ip==RETURN_ADDRESS);
        assert(!memcmp(object,expected,sizeof(object))&&!memcmp(referenced,expected_link,sizeof(referenced))&&c.reg[0]==0&&c.reg[4]==before.reg[4]+8&&c.flags==(uint32_t)hardware_flags);
        assert(c.reg[1]==0);
        for(unsigned reg=2;reg<16;reg++)if(reg!=4)assert(c.reg[reg]==before.reg[reg]);
        assert(!memcmp(c.xmm[0],xmm,16));for(unsigned byte=0;byte<16;byte++)assert(c.xmm[0][byte]==0);
        assert(!memcmp((uint8_t*)c.xmm+16,(uint8_t*)before.xmm+16,15*16)&&c.mxcsr==before.mxcsr&&c.x87_control==before.x87_control);
        assert(get(stack_bytes+648,8)==RETURN_ADDRESS);positive++;
    }
    assert(!munmap(image,image_bytes));
#endif
    for(unsigned offset=0;offset<8;offset++)for(unsigned variant=0;variant<4;variant++){
        JNPreparedCPU c=setup(offset,variant,0,1,0x247),before=c;uint8_t expected[sizeof(object)];memcpy(expected,object,sizeof(object));
        assert(run(&c)&&!done&&!reason&&c.ip==CALLEE);
        assert(!memcmp(object,expected,sizeof(object))&&c.reg[1]==UINT64_C(0x7feb12340000)&&c.reg[2]==0&&c.reg[3]==before.reg[1]);
        assert(c.reg[4]==before.reg[4]-96&&get(stack_bytes+552,8)==UINT64_C(0x1403a6a05));
        assert(get(stack_bytes+648,8)==RETURN_ADDRESS);handoffs++;
    }
    for(unsigned i=0;i<16;i++){
        JNPreparedCPU c=setup(i==13?9:i==14?10:i==15?12:8,1,i==11?1:0,0,0x247);unsigned why=JN_PREPARED_ACCESS;
        if(i==0)executable=0;
        if(i==1||i==2){code_segments[i-1].data[0]^=1;why=JN_PREPARED_CODE_CHANGED;}
        if(i==3){quota=0;why=JN_PREPARED_BUDGET;}
        if(i==4)stack_write=0;if(i==5)stack_read=0;if(i==6)object_write=0;if(i==7)object_read=0;
        if(i==8)c.reg[1]=0;if(i==9)object_limit=63;
        if(i==10){c.ip=OBJECT_CODE_ADDRESS+58;why=JN_PREPARED_UNSUPPORTED;}
        if(i==11)referenced_write=0;if(i==12){quota=20;why=JN_PREPARED_BUDGET;}
        int ok=run(&c);if(ok||done||reason!=why)fprintf(stderr,"reject %u ok=%d reason=%u expected=%u ip=%llx\n",i,ok,reason,why,(unsigned long long)c.ip);
        assert(!ok&&!done&&reason==why);if(i==1||i==2)code_segments[i-1].data[0]^=1;
        assert(get(stack_bytes+648,8)==RETURN_ADDRESS);rejected++;
    }
    printf("{\"completeOriginalIntelAndOwnedModelCases\":%u,\"boundedExternalHandoffCases\":%u,\"rejectedCases\":%u,\"originalInstructions\":33,\"originalBytes\":107,\"gameplay\":false}\n",positive,handoffs,rejected);
}
