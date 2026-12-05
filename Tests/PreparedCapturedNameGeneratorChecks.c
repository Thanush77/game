/* Actual generated tail, independent unsigned LCG/modulo oracle, owned memory.
 * The unchanged initial RBX push is pre-established; its guard/routing are
 * checked separately. The existing seed initializer is an explicit owned model.
 */
#include "PreparedPE.h"
#include "CapturedNameInputs.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

int prepared_group_120(JNPreparedCPU *);
static uint8_t globals[64], output[16], stack_bytes[1024];
static const uint8_t alphabet[]="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz";
#define GLOBAL_BASE UINT64_C(0x142c52a50)
#define ALPHABET_BASE UINT64_C(0x141b53088)
static unsigned reason,done,executable,budget_ok,global_write,output_write,alphabet_read,calls;
static uint64_t initial_sp;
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
static uint8_t *range(uint64_t at,size_t n,uint64_t lo,void *p,size_t size){
    return at>=lo&&at-lo<=size&&n<=size-(size_t)(at-lo)?(uint8_t *)p+(size_t)(at-lo):NULL;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
    uint8_t *p;
    if((p=range(at,n,(uintptr_t)stack_bytes,stack_bytes,sizeof(stack_bytes))))return p;
    if((p=range(at,n,GLOBAL_BASE,globals,sizeof(globals)))&&(!write||global_write))return p;
    if((p=range(at,n,(uintptr_t)output,output,sizeof(output)))&&(!write||output_write))return p;
    if(!write&&alphabet_read&&(p=range(at,n,ALPHABET_BASE,(void *)alphabet,62)))return p;
    (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_push(JNPreparedCPU *c,uint64_t value){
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
    if(c->ip==UINT64_C(0x7ffd00000000))done=1;return 1;
}
static JNPreparedCPU setup(unsigned flag,unsigned initialized,uint32_t low,uint32_t high){
    JNPreparedCPU c;memset(&c,0,sizeof(c));memset(globals,0xa5,sizeof(globals));memset(output,0xa5,sizeof(output));memset(stack_bytes,0xa5,sizeof(stack_bytes));
    put(globals+0x20,flag,4);put(globals+0xc,initialized,1);put(globals+0x10,low,4);put(globals+0x14,high,4);
    for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xabcd123400000000)+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*11+j);}
    c.reg[1]=(uintptr_t)output;c.reg[4]=(uintptr_t)(stack_bytes+512);initial_sp=c.reg[4];
    put(stack_bytes+512,UINT64_C(0x7ffd00000000),8);put(stack_bytes+504,c.reg[3],8);c.reg[4]-=8;
    c.ip=CODE_ADDRESS+2;c.flags=0x247;c.mxcsr=0x1f80;c.x87_control=0x37f;
    reason=done=calls=0;executable=budget_ok=global_write=output_write=alphabet_read=1;return c;
}
static int run(JNPreparedCPU *c){
    for(unsigned step=0;step<2000&&!done;step++){
        if(c->ip==UINT64_C(0x1412ea054)){
            assert(c->reg[1]==GLOBAL_BASE+0x10&&c->reg[2]==1&&c->reg[8]==0);calls++;
            uint8_t *p=jn_prepared_memory(c,c->reg[1],16,1);if(!p)return 0;
            put(p,1,4);put(p+4,65537,4);p[8]=0;put(p+12,0,4);
            c->reg[0]=c->reg[1];if(!jn_prepared_stack_return(c))return 0;
        }else if(!prepared_group_120(c))return 0;
    }
    assert(done);return 1;
}
int main(void){
    unsigned positive=0,rejected=0;const uint32_t seeds[]={0,1,0x7fffffffU,0xffffffffU};
    for(unsigned flag=0;flag<2;flag++)for(unsigned initialized=0;initialized<2;initialized++)for(unsigned i=0;i<4;i++){
        uint32_t low=seeds[i],high=seeds[3-i];JNPreparedCPU c=setup(flag,initialized,low,high),before=c;
        uint8_t expected[10];if(!flag){low=1;high=65537;}if(!initialized){low=0x58bd19e0;high=0x415d415d;}
        for(unsigned j=0;j<10;j++){uint64_t next=(uint64_t)low*UINT64_C(1557985959)+high;low=(uint32_t)next;high=(uint32_t)(next>>32);expected[j]=alphabet[(low&0x7fffffffU)%62];}
        assert(run(&c)&&!reason&&calls==!flag);assert(!memcmp(output,expected,10));
        for(unsigned j=10;j<sizeof(output);j++)assert(output[j]==0xa5);
        assert(get(globals+0x10,4)==low&&get(globals+0x14,4)==high&&get(globals+0xc,1)==1&&get(globals+0x20,4)==1);
        assert(c.reg[0]==expected[9]&&c.reg[4]==initial_sp+8);
        const unsigned saved[]={3,5,6,7,12,13,14,15};for(unsigned j=0;j<sizeof(saved)/sizeof(saved[0]);j++)assert(c.reg[saved[j]]==before.reg[saved[j]]);
        assert(!memcmp(c.xmm+1,before.xmm+1,sizeof(c.xmm)-16));
        if(!initialized){uint8_t zero[16]={0};assert(!memcmp(c.xmm[0],zero,16)&&get(globals+0x1c,4)==0);}else assert(!memcmp(c.xmm[0],before.xmm[0],16));
        assert(c.mxcsr==before.mxcsr&&c.x87_control==before.x87_control);positive++;
    }
    for(unsigned failure=0;failure<7;failure++){
        JNPreparedCPU c=setup(1,1,0xffffffffU,0xffffffffU);unsigned expected=JN_PREPARED_ACCESS;
        if(failure==0)c.reg[1]=0;
        if(failure==1)global_write=0;
        if(failure==2)output_write=0;
        if(failure==3)alphabet_read=0;
        if(failure==4)executable=0;
        if(failure==5){code_bytes[2]^=1;expected=JN_PREPARED_CODE_CHANGED;}
        if(failure==6){budget_ok=0;expected=JN_PREPARED_BUDGET;}
        assert(!run(&c)&&reason==expected&&!done);if(failure==5)code_bytes[2]^=1;rejected++;
    }
    printf("{\"positiveCases\":%u,\"rejectedCases\":%u,\"generatedCapturedTailExecuted\":true,\"ownedMemoryAndCallee\":true,\"firstStackPushPreestablished\":true,\"gameplay\":false}\n",positive,rejected);return 0;
}
