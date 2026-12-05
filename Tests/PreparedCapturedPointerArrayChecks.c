/* Execute the newly captured generated helper tail with owned memory/callees.
 * Entry+0's unchanged stack save is pre-established; execution starts at PUSH.
 * This tests data/control behavior, not GTA, its allocator or full core guards.
 */
#include "PreparedPE.h"
#include "CapturedArrayInputs.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

int prepared_group_119(JNPreparedCPU *);
static uint8_t object[16], stack_bytes[1024];
static uint64_t old_array[65536], new_array[65536];
static size_t old_limit, new_limit;
static unsigned reason, done, executable, budget_ok, object_write, new_write, calls, frees;
static uint64_t requested, initial_sp, original_pointer;
static uint16_t initial_count, initial_capacity, growth;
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
static uint8_t *range(uint64_t at,size_t n,void *p,size_t size){
    uint64_t lo=(uintptr_t)p;
    return at>=lo&&at-lo<=size&&n<=size-(size_t)(at-lo)?(uint8_t *)(uintptr_t)at:NULL;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
    uint8_t *p;
    if((p=range(at,n,stack_bytes,sizeof(stack_bytes))))return p;
    if((p=range(at,n,object,sizeof(object)))&&(!write||object_write))return p;
    if(!write&&(p=range(at,n,old_array,old_limit)))return p;
    if((p=range(at,n,new_array,new_limit))&&(!write||new_write))return p;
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
static JNPreparedCPU setup(uint16_t count,uint16_t capacity,uint16_t increment){
    JNPreparedCPU c;memset(&c,0,sizeof(c));memset(object,0,sizeof(object));memset(stack_bytes,0xa5,sizeof(stack_bytes));
    for(unsigned i=0;i<65536;i++){old_array[i]=UINT64_C(0x1234000000000000)+i;new_array[i]=UINT64_C(0xdeadbeefdeadbeef);}
    initial_count=count;initial_capacity=capacity;growth=increment;old_limit=sizeof(old_array);new_limit=sizeof(new_array);
    original_pointer=(uintptr_t)old_array;put(object,original_pointer,8);put(object+8,count,2);put(object+10,capacity,2);
    for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xabcd123400000000)+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*11+j);}
    c.reg[1]=(uintptr_t)object;c.reg[2]=UINT64_C(0x1234000000000000)|increment;
    c.reg[4]=(uintptr_t)(stack_bytes+512);initial_sp=c.reg[4];
    put(stack_bytes+512,UINT64_C(0x7ffd00000000),8);put(stack_bytes+520,c.reg[3],8);
    c.ip=CODE_ADDRESS+5;c.flags=0x247;c.mxcsr=0x1f80;c.x87_control=0x37f;
    reason=done=calls=frees=0;executable=budget_ok=object_write=new_write=1;requested=0;return c;
}
static int run(JNPreparedCPU *c){
    for(unsigned step=0;step<655500&&!done;step++){
        if(c->ip==UINT64_C(0x140001050)){
            assert(c->reg[2]==16);requested=c->reg[1];calls++;
            assert(requested==(uint64_t)(uint16_t)(initial_capacity+growth)*8);
            c->reg[0]=(uintptr_t)new_array;if(!jn_prepared_stack_return(c))return 0;
        }else if(c->ip==UINT64_C(0x14000101c)){
            assert(c->reg[1]==original_pointer);frees++;if(!jn_prepared_stack_return(c))return 0;
        }else if(!prepared_group_119(c))return 0;
    }
    assert(done);return 1;
}
int main(void){
    unsigned positive=0,rejected=0;
    const uint16_t cases[][3]={{0,1,16},{1,2,16},{15,16,16},{65534,65535,16},{65535,0,16},
                              {0,0,16},{1,1,16},{2,2,16},{15,15,16},{32,32,16}};
    for(unsigned i=0;i<sizeof(cases)/sizeof(cases[0]);i++){
        JNPreparedCPU c=setup(cases[i][0],cases[i][1],cases[i][2]),before=c;
        assert(run(&c)&&!reason);unsigned grows=initial_count==initial_capacity;
        uint64_t pointer=grows?(uintptr_t)new_array:original_pointer;
        assert(c.reg[0]==pointer+(uint64_t)initial_count*8&&c.reg[4]==initial_sp+8);
        assert(get(object,8)==pointer&&get(object+8,2)==(uint16_t)(initial_count+1));
        assert(get(object+10,2)==(uint16_t)(initial_capacity+(grows?growth:0)));
        assert(calls==grows&&frees==grows);
        for(unsigned j=0;j<65536;j++){
            assert(old_array[j]==UINT64_C(0x1234000000000000)+j);
            assert(new_array[j]==(grows&&j<initial_count?old_array[j]:UINT64_C(0xdeadbeefdeadbeef)));
        }
        const unsigned saved[]={3,5,6,7,12,13,14,15};
        for(unsigned j=0;j<sizeof(saved)/sizeof(saved[0]);j++)assert(c.reg[saved[j]]==before.reg[saved[j]]);
        assert(!memcmp(c.xmm,before.xmm,sizeof(c.xmm))&&c.mxcsr==before.mxcsr&&c.x87_control==before.x87_control);positive++;
    }
    for(unsigned failure=0;failure<7;failure++){
        JNPreparedCPU c=setup(2,2,16);unsigned expected=JN_PREPARED_ACCESS;
        if(failure==0)c.reg[1]=0;
        if(failure==1)object_write=0;
        if(failure==2)old_limit=8;
        if(failure==3)new_limit=8;
        if(failure==4)executable=0;
        if(failure==5){code_bytes[5]^=1;expected=JN_PREPARED_CODE_CHANGED;}
        if(failure==6){budget_ok=0;expected=JN_PREPARED_BUDGET;}
        assert(!run(&c)&&reason==expected&&!done);
        if(failure==5)code_bytes[5]^=1;
        assert(get(object,8)==original_pointer&&get(object+8,2)==2&&frees==0);rejected++;
    }
    printf("{\"positiveCases\":%u,\"rejectedCases\":%u,\"generatedCapturedTailExecuted\":true,\"ownedMemoryAndCallees\":true,\"firstStackSavePreestablished\":true,\"gameplay\":false}\n",positive,rejected);
    return 0;
}
