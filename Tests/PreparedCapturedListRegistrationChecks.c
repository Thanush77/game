/* Full captured generated routine, including its actual guarded entry load.
 * Guest memory and permission checks use owned storage. No GTA process runs.
 */
#include "PreparedPE.h"
#include "CapturedListInputs.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

int captured_list_entry(JNPreparedCPU *);
int prepared_group_121(JNPreparedCPU *);
static uint8_t globals[40],object[64],stack_bytes[1024];
#define GLOBAL_BASE UINT64_C(0x142c52a40)
static unsigned reason,done,executable,budget_ok,global_read,global_write,object_write,stack_read;
static size_t object_limit;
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
    if(stack_read&&(p=range(at,n,(uintptr_t)stack_bytes,stack_bytes,sizeof(stack_bytes))))return p;
    if(global_read&&(p=range(at,n,GLOBAL_BASE,globals,sizeof(globals)))&&(!write||global_write))return p;
    if((p=range(at,n,(uintptr_t)object,object,object_limit))&&(!write||object_write))return p;
    (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_return(JNPreparedCPU *c){
    uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;c->ip=get(p,8);c->reg[4]+=8;
    if(c->ip==UINT64_C(0x7ffd00000000))done=1;return 1;
}
static JNPreparedCPU setup(uint32_t flag,uint32_t count,uint64_t head){
    JNPreparedCPU c;memset(&c,0,sizeof(c));memset(globals,0xa5,sizeof(globals));memset(object,0x5a,sizeof(object));memset(stack_bytes,0xa5,sizeof(stack_bytes));
    put(globals+8,head,8);put(globals+16,count,4);put(globals+24,flag,4);
    for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xabcd123400000000)+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*11+j);}
    c.reg[1]=(uintptr_t)object;c.reg[4]=(uintptr_t)(stack_bytes+512);put(stack_bytes+512,UINT64_C(0x7ffd00000000),8);
    c.ip=CODE_ADDRESS;c.flags=0x247;c.mxcsr=0x1f80;c.x87_control=0x37f;
    reason=done=0;executable=budget_ok=global_read=global_write=object_write=stack_read=1;object_limit=sizeof(object);return c;
}
static int run(JNPreparedCPU *c){
    for(unsigned step=0;step<200&&!done;step++){
        int accepted=c->ip==CODE_ADDRESS?captured_list_entry(c):prepared_group_121(c);
        if(!accepted)return 0;
    }
    assert(done);return 1;
}
int main(void){
    unsigned positive=0,rejected=0;const uint32_t flags[]={0,1,2,0x80,0x81,0xffffffffU};
    const uint32_t counts[]={0,17,0xffffffffU};const uint64_t heads[]={0,UINT64_C(0x123456789abcdef0)};
    for(unsigned f=0;f<6;f++)for(unsigned n=0;n<3;n++)for(unsigned h=0;h<2;h++){
        uint32_t flag=flags[f],count=counts[n];uint64_t head=heads[h];JNPreparedCPU c=setup(flag,count,head),before=c;
        uint8_t expected_globals[sizeof(globals)],expected_object[sizeof(object)];memcpy(expected_globals,globals,sizeof(globals));memcpy(expected_object,object,sizeof(object));
        put(expected_globals+8,(uintptr_t)object,8);put(expected_globals+16,(flag&1)?(uint32_t)(count+1):1,4);put(expected_globals+24,flag|1,4);
        put(expected_object+32,(flag&1)?head:0,8);
        assert(run(&c)&&!reason);assert(!memcmp(globals,expected_globals,sizeof(globals))&&!memcmp(object,expected_object,sizeof(object)));
        assert(c.reg[0]==(flag|1)&&c.reg[1]==((flag&1)?(uint32_t)(count+1):1)&&c.reg[2]==(uintptr_t)object&&c.reg[8]==1);
        assert(c.reg[4]==before.reg[4]+8);const unsigned saved[]={3,5,6,7,12,13,14,15};
        for(unsigned j=0;j<sizeof(saved)/sizeof(saved[0]);j++)assert(c.reg[saved[j]]==before.reg[saved[j]]);
        assert(!memcmp(c.xmm,before.xmm,sizeof(c.xmm))&&c.mxcsr==before.mxcsr&&c.x87_control==before.x87_control);positive++;
    }
    for(unsigned failure=0;failure<9;failure++){
        JNPreparedCPU c=setup(0,17,UINT64_C(0x123456789abcdef0));unsigned expected=JN_PREPARED_ACCESS;
        if(failure==0)c.reg[1]=0;
        if(failure==1)object_limit=39;
        if(failure==2)object_write=0;
        if(failure==3)global_read=0;
        if(failure==4)global_write=0;
        if(failure==5)executable=0;
        if(failure==6){code_bytes[0]^=1;expected=JN_PREPARED_CODE_CHANGED;}
        if(failure==7){budget_ok=0;expected=JN_PREPARED_BUDGET;}
        if(failure==8)stack_read=0;
        assert(!run(&c)&&reason==expected&&!done);if(failure==6)code_bytes[0]^=1;rejected++;
    }
    printf("{\"positiveCases\":%u,\"rejectedCases\":%u,\"fullGeneratedCapturedRoutineExecuted\":true,\"ownedMemoryBackend\":true,\"gameplay\":false}\n",positive,rejected);return 0;
}
