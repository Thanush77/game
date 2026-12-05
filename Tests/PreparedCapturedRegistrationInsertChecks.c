/* Full generated 23-byte insert routine; independent list/count/flag oracle.
 * Owned memory checks retain the original instruction order and partial writes.
 */
#include "PreparedPE.h"
#include "CapturedRegistrationInputs.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

int captured_registration_entry(JNPreparedCPU *);
int prepared_group_122(JNPreparedCPU *);
static uint8_t registry[32],object[64],stack_bytes[1024];
static unsigned reason,done,executable,budget_ok,registry_write,object_write,stack_read,unexpected_services;
static size_t registry_limit,object_limit;
static uint64_t get(const void *p,unsigned n){uint64_t x=0;memcpy(&x,p,n);return x;}
static void put(void *p,uint64_t x,unsigned n){memcpy(p,&x,n);}
int jn_prepared_stop(JNPreparedCPU *c,unsigned why,uint64_t at){(void)c;(void)at;reason=why;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return (int)done;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){(void)n;return budget_ok?1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){(void)c;(void)n;return 1;}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
    if(!executable)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
    if(at<CODE_ADDRESS||at-CODE_ADDRESS>sizeof(code_bytes)||n>sizeof(code_bytes)-(size_t)(at-CODE_ADDRESS)||memcmp(code_bytes+(size_t)(at-CODE_ADDRESS),expected,n))
        return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
    return 1;
}
static uint8_t *range(uint64_t at,size_t n,void *p,size_t size){uint64_t lo=(uintptr_t)p;return at>=lo&&at-lo<=size&&n<=size-(size_t)(at-lo)?(uint8_t *)p+(size_t)(at-lo):NULL;}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
    uint8_t *p;
    if(stack_read&&(p=range(at,n,stack_bytes,sizeof(stack_bytes))))return p;
    if((p=range(at,n,registry,registry_limit))&&(!write||registry_write))return p;
    if((p=range(at,n,object,object_limit))&&(!write||object_write))return p;
    (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_return(JNPreparedCPU *c){
    uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;c->ip=get(p,8);c->reg[4]+=8;
    if(c->ip==UINT64_C(0x7ffd00000000))done=1;return 1;
}
/* Other routines share the generated group. They are not this fixture's
 * execution path: fail explicitly if it accidentally enters one of them. */
int jn_prepared_stack_push(JNPreparedCPU *c,uint64_t value){(void)value;unexpected_services++;return jn_prepared_stop(c,JN_PREPARED_UNSUPPORTED,c->ip);}
int jn_prepared_stack_pop(JNPreparedCPU *c,unsigned reg){(void)reg;unexpected_services++;return jn_prepared_stop(c,JN_PREPARED_UNSUPPORTED,c->ip);}
int jn_prepared_stack_call(JNPreparedCPU *c,uint64_t target,uint64_t next){(void)target;(void)next;unexpected_services++;return jn_prepared_stop(c,JN_PREPARED_UNSUPPORTED,c->ip);}
static JNPreparedCPU setup(unsigned active,uint32_t total,uint32_t enabled,uint64_t head){
    JNPreparedCPU c;memset(&c,0,sizeof(c));memset(registry,0xa5,sizeof(registry));memset(object,0x5a,sizeof(object));memset(stack_bytes,0xa5,sizeof(stack_bytes));
    put(registry,head,8);put(registry+16,total,4);put(registry+20,enabled,4);object[48]=(uint8_t)active;
    for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xabcd123400000000)+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*11+j);}
    c.reg[1]=(uintptr_t)registry;c.reg[2]=(uintptr_t)object;c.reg[4]=(uintptr_t)(stack_bytes+512);put(stack_bytes+512,UINT64_C(0x7ffd00000000),8);
    c.ip=CODE_ADDRESS;c.flags=0x247;c.mxcsr=0x1f80;c.x87_control=0x37f;
    reason=done=unexpected_services=0;executable=budget_ok=registry_write=object_write=stack_read=1;registry_limit=sizeof(registry);object_limit=sizeof(object);return c;
}
static int run(JNPreparedCPU *c){
    for(unsigned step=0;step<40&&!done;step++){
        int accepted=c->ip==CODE_ADDRESS?captured_registration_entry(c):prepared_group_122(c);
        if(!accepted)return 0;
    }
    assert(done);return 1;
}
int main(void){
    unsigned positive=0,rejected=0;const unsigned active[]={0,1,255};const uint32_t totals[]={0,17,0x7fffffffU,0xffffffffU};
    const uint32_t enabled[]={0,17,0xffffffffU};const uint64_t heads[]={0,UINT64_C(0x123456789abcdef0)};
    for(unsigned a=0;a<3;a++)for(unsigned t=0;t<4;t++)for(unsigned n=0;n<3;n++)for(unsigned h=0;h<2;h++){
        JNPreparedCPU c=setup(active[a],totals[t],enabled[n],heads[h]),before=c;
        uint8_t expected_registry[sizeof(registry)],expected_object[sizeof(object)];memcpy(expected_registry,registry,sizeof(registry));memcpy(expected_object,object,sizeof(object));
        uint32_t next=totals[t]+1;put(expected_registry,(uintptr_t)object,8);put(expected_registry+16,next,4);
        put(expected_registry+20,(uint32_t)(enabled[n]+(active[a]!=0)),4);put(expected_object+40,heads[h],8);
        assert(run(&c)&&!reason&&!unexpected_services&&!memcmp(registry,expected_registry,sizeof(registry))&&!memcmp(object,expected_object,sizeof(object)));
        for(unsigned i=0;i<16;i++)assert(c.reg[i]==(i==0?heads[h]:i==4?before.reg[i]+8:before.reg[i]));
        uint32_t flags=(before.flags&~0x8d5U)|((unsigned)!(__builtin_popcount(next&255)&1)<<2)|((unsigned)((totals[t]&15)==15)<<4)|((next==0)<<6)|((next>>31)<<7)|((totals[t]==0x7fffffffU)<<11);
        assert(c.flags==flags&&!memcmp(c.xmm,before.xmm,sizeof(c.xmm))&&c.mxcsr==before.mxcsr&&c.x87_control==before.x87_control);positive++;
    }
    for(unsigned failure=0;failure<10;failure++){
        JNPreparedCPU c=setup(1,17,17,UINT64_C(0x123456789abcdef0));unsigned expected=JN_PREPARED_ACCESS;
        if(failure==0)c.reg[1]=0;
        if(failure==1)c.reg[2]=0;
        if(failure==2)registry_limit=7;
        if(failure==3)object_limit=47;
        if(failure==4)registry_write=0;
        if(failure==5)object_write=0;
        if(failure==6)executable=0;
        if(failure==7){code_bytes[0]^=1;expected=JN_PREPARED_CODE_CHANGED;}
        if(failure==8){budget_ok=0;expected=JN_PREPARED_BUDGET;}
        if(failure==9)stack_read=0;
        assert(!run(&c)&&reason==expected&&!done&&!unexpected_services);if(failure==7)code_bytes[0]^=1;rejected++;
    }
    printf("{\"positiveCases\":%u,\"rejectedCases\":%u,\"fullGeneratedCapturedRoutineExecuted\":true,\"ownedMemoryBackend\":true,\"gameplay\":false}\n",positive,rejected);return 0;
}
