/* Original generated initializer + original generated seed/random helpers.
 * Only the thread-data getter is an owned model. No game data or API result
 * is substituted in production. Compare every output/TLS byte to a separate
 * unsigned arithmetic oracle, with strict memory/code/budget rejections.
 */
#include "PreparedPE.h"
#include "CapturedRandomTableInputs.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

int captured_random_table_execute(JNPreparedCPU *);
#define OUTPUT_BYTES (4096U*4U+8U)
#define RETURN_ADDRESS UINT64_C(0x7ffd00000000)
#define THREAD_GETTER UINT64_C(0x1418087a8)
static uint8_t output_bytes[OUTPUT_BYTES+16],tls_bytes[64],stack_bytes[4096];
static unsigned reason,done,executable,output_write,tls_write,stack_write;
static unsigned getter_null,deny_return_read,getter_calls,executed,budget_limit;
static size_t output_limit,tls_limit;
static uint64_t initial_sp;
static uint64_t get(const void *p,unsigned n){uint64_t x=0;memcpy(&x,p,n);return x;}
static void put(void *p,uint64_t x,unsigned n){memcpy(p,&x,n);}
int jn_prepared_stop(JNPreparedCPU *c,unsigned why,uint64_t at){(void)c;(void)at;reason=why;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return (int)done;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){return n<=budget_limit-executed?1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){(void)c;assert(n<=budget_limit-executed);executed+=n;return 1;}
static uint8_t *range(uint64_t at,size_t n,void *p,size_t size){
    uint64_t lo=(uintptr_t)p;
    return at>=lo&&at-lo<=size&&n<=size-(size_t)(at-lo)?(uint8_t *)p+(size_t)(at-lo):NULL;
}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
    if(!executable)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
    uint8_t *p=NULL;
    if(at>=TABLE_CODE_ADDRESS&&at-TABLE_CODE_ADDRESS<=sizeof(table_code)&&n<=sizeof(table_code)-(size_t)(at-TABLE_CODE_ADDRESS))p=table_code+(size_t)(at-TABLE_CODE_ADDRESS);
    if(at>=CRT_CODE_ADDRESS&&at-CRT_CODE_ADDRESS<=sizeof(crt_code)&&n<=sizeof(crt_code)-(size_t)(at-CRT_CODE_ADDRESS))p=crt_code+(size_t)(at-CRT_CODE_ADDRESS);
    if(!p||memcmp(p,expected,n))return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
    return 1;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
    uint8_t *p;
    if((p=range(at,n,stack_bytes,sizeof(stack_bytes)))&&(!write||stack_write)&&!(!write&&deny_return_read&&at==initial_sp))return p;
    if((p=range(at,n,output_bytes+8,output_limit))&&(!write||output_write))return p;
    if((p=range(at,n,tls_bytes,tls_limit))&&(!write||tls_write))return p;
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
static JNPreparedCPU setup(uint32_t seed,unsigned fill){
    JNPreparedCPU c;memset(&c,0,sizeof(c));memset(output_bytes,fill,sizeof(output_bytes));
    memset(tls_bytes,0xa5,sizeof(tls_bytes));memset(stack_bytes,0x5a,sizeof(stack_bytes));
    for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xabcd123400000000)+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*11+j);}
    c.reg[2]=(uintptr_t)(output_bytes+8);c.reg[8]=UINT64_C(0xfedcba9800000000)|seed;
    c.reg[4]=(uintptr_t)(stack_bytes+2048);initial_sp=c.reg[4];put(stack_bytes+2048,RETURN_ADDRESS,8);
    c.ip=TABLE_CODE_ADDRESS;c.flags=0x247;c.mxcsr=0x1f80;c.x87_control=0x37f;
    reason=done=getter_null=deny_return_read=getter_calls=executed=0;
    executable=output_write=tls_write=stack_write=1;budget_limit=1000000;
    output_limit=OUTPUT_BYTES;tls_limit=sizeof(tls_bytes);return c;
}
static int run(JNPreparedCPU *c){
    for(unsigned step=0;step<100000&&!done;step++){
        if(c->ip==THREAD_GETTER){
            /* Owned TLS address only; original generated seed/rand arithmetic
             * and the entire table initializer still execute unmodified. */
            getter_calls++;c->reg[0]=getter_null?0:(uintptr_t)tls_bytes;
            if(!jn_prepared_stack_return(c))return 0;
        }else if(!captured_random_table_execute(c))return 0;
    }
    assert(done);return 1;
}
static uint32_t next_random(uint32_t *state){
    /* Independent fixed-width arithmetic, not emitted x64 operations. */
    *state=(uint32_t)((uint64_t)*state*UINT64_C(214013)+UINT64_C(2531011));
    return (*state>>16)&0x7fffU;
}
int main(void){
    const uint32_t seeds[]={0,1,0x7fffffffU,0x80000000U,0xffffffffU,0x12345678U};
    unsigned positive=0,rejected=0,total_retry=0;
    for(unsigned s=0;s<6;s++)for(unsigned fill=0;fill<2;fill++){
        JNPreparedCPU c=setup(seeds[s],fill?0xff:0),before=c;
        uint8_t expected[sizeof(output_bytes)],expected_tls[sizeof(tls_bytes)];
        memcpy(expected,output_bytes,sizeof(expected));memcpy(expected_tls,tls_bytes,sizeof(expected_tls));
        uint32_t state=seeds[s],last=0,word;unsigned calls=0,retries=0;
        for(unsigned i=0;i<4096;i++){uint32_t high=next_random(&state);last=next_random(&state);calls+=2;put(expected+8+i*4,(high<<16)|last,4);}
        do{uint32_t high=next_random(&state);last=next_random(&state);calls+=2;word=(high<<16)|last;retries++;}while(word>=UINT32_C(0x303eee84));
        put(expected+8+4096*4,word,4);put(expected+8+4096*4+4,4095,4);put(expected_tls+28,state,4);
        assert(run(&c)&&!reason&&getter_calls==calls+1);
        assert(!memcmp(output_bytes,expected,sizeof(expected))&&!memcmp(tls_bytes,expected_tls,sizeof(expected_tls)));
        assert(c.reg[0]==word&&c.reg[4]==initial_sp+8&&c.ip==RETURN_ADDRESS);
        const unsigned saved[]={3,5,6,7,12,13,14,15};
        for(unsigned i=0;i<sizeof(saved)/sizeof(saved[0]);i++)assert(c.reg[saved[i]]==before.reg[saved[i]]);
        assert(!memcmp(c.xmm,before.xmm,sizeof(c.xmm))&&c.mxcsr==before.mxcsr&&c.x87_control==before.x87_control);
        uint64_t old_sp=initial_sp-40,new_sp=initial_sp-8;
        uint32_t flags=(before.flags&~0x8d5U)|((unsigned)!(__builtin_popcount((unsigned)new_sp&255)&1)<<2)|((unsigned)(((old_sp^32U^new_sp)>>4)&1)<<4);
        assert(c.flags==flags);positive++;total_retry+=retries-1;
    }
    assert(total_retry>0);
    for(unsigned failure=0;failure<14;failure++){
        JNPreparedCPU c=setup(1,0xa5);unsigned expected=JN_PREPARED_ACCESS;
        if(failure==0)c.reg[2]=0;
        if(failure==1)output_limit=OUTPUT_BYTES-1;
        if(failure==2)output_write=0;
        if(failure==3)tls_write=0;
        if(failure==4)tls_limit=31;
        if(failure==5)getter_null=1;
        if(failure==6)executable=0;
        if(failure==7){table_code[0]^=1;expected=JN_PREPARED_CODE_CHANGED;}
        if(failure==8){crt_code[SEED_CODE_OFFSET]^=1;expected=JN_PREPARED_CODE_CHANGED;}
        if(failure==9){crt_code[0]^=1;expected=JN_PREPARED_CODE_CHANGED;}
        if(failure==10){budget_limit=0;expected=JN_PREPARED_BUDGET;}
        if(failure==11){budget_limit=100;expected=JN_PREPARED_BUDGET;}
        if(failure==12)stack_write=0;
        if(failure==13)deny_return_read=1;
        assert(!run(&c)&&reason==expected&&!done);
        if(failure==7)table_code[0]^=1;
        if(failure==8)crt_code[SEED_CODE_OFFSET]^=1;
        if(failure==9)crt_code[0]^=1;
        rejected++;
    }
    printf("{\"positiveCases\":%u,\"rejectedCases\":%u,\"extraTailRetries\":%u,\"fullGeneratedInitializerAndCRTArithmeticExecuted\":true,\"ownedTLSGetterOnly\":true,\"gameplay\":false}\n",positive,rejected,total_retry);
    return 0;
}
