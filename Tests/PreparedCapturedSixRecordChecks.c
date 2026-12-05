/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Compare the original six-record loop with controlled inherited stack bits.
 * All record/neighbor bytes and the exact legacy MOVSS result are retained. */
#include "PreparedPE.h"
#include "CapturedSixRecordInputs.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define RETURN UINT64_C(0x7ffd00000000)
int captured_six_record_execute(JNPreparedCPU *);
static uint8_t object[144],stack_bytes[256];
static unsigned reason,done,executed,quota,code_execute,object_read,object_write,stack_read;
static size_t object_limit;
static uint64_t stack_base;
static uint64_t get(const void *p,unsigned n){uint64_t v=0;memcpy(&v,p,n);return v;}
static void put(void *p,uint64_t v,unsigned n){memcpy(p,&v,n);}
static int contains(uint64_t at,size_t n,uint64_t lo,size_t size){return at>=lo&&at-lo<=size&&n<=size-(size_t)(at-lo);}
int jn_prepared_stop(JNPreparedCPU *c,unsigned why,uint64_t at){(void)c;(void)at;reason=why;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return done;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){return executed<=quota&&n<=quota-executed?1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){(void)c;assert(executed<=quota&&n<=quota-executed);executed+=n;return 1;}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
    if(!code_execute)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
    if(!contains(at,n,CODE_ADDRESS,sizeof(code_data))||memcmp(code_data+(size_t)(at-CODE_ADDRESS),expected,n))return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);return 1;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
    if(contains(at,n,(uintptr_t)(object+8),object_limit)&&object_read&&(!write||object_write))return object+8+(size_t)(at-(uintptr_t)(object+8));
    if(!write&&stack_read&&contains(at,n,stack_base,sizeof(stack_bytes)))return stack_bytes+(size_t)(at-stack_base);
    (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_return(JNPreparedCPU *c){uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;c->ip=get(p,8);c->reg[4]+=8;if(c->ip==RETURN)done=1;return 1;}
static JNPreparedCPU setup(unsigned offset,uint32_t bits,unsigned flag){
    JNPreparedCPU c={0};for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xabcdef1200000000)+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*13+j);}
    for(unsigned i=0;i<sizeof(object);i++)object[i]=(uint8_t)(i*13+offset*31);
    memset(stack_bytes,0x69,sizeof(stack_bytes));put(stack_bytes+116,bits,4);put(stack_bytes+128,RETURN,8);
    stack_base=(uintptr_t)stack_bytes;c.reg[1]=(uintptr_t)(object+8+offset);c.reg[4]=stack_base+128;
    c.ip=CODE_ADDRESS;c.flags=flag?0xa47:0x202;c.mxcsr=0x1f80;c.x87_control=0x37f;c.gs_base=UINT64_C(0x7ffe00000000);
    reason=done=executed=0;quota=1000;code_execute=object_read=object_write=stack_read=1;object_limit=136;return c;
}
static int run(JNPreparedCPU *c){for(unsigned i=0;i<100&&!done;i++)if(!captured_six_record_execute(c))return 0;assert(done);return 1;}
static void model(unsigned offset,uint32_t bits){
    uint8_t *p=object+8+offset;
    for(unsigned i=0;i<6;i++){memset(p+16*i,0,12);put(p+16*i+12,bits,4);put(p+96+4*i,0,4);}
    put(p+120,0,4);
}
#if defined(__x86_64__)
static uint64_t native(void *entry,void *target,uint32_t bits,uint64_t flags,uint64_t *afterflags,uint64_t *entry_stack,uint8_t *afterxmm){
    uint64_t value,final_flags;
    __asm__ volatile("subq $64,%%rsp;movl %k4,-20(%%rsp);leaq -8(%%rsp),%%rdx;movq %%rdx,(%6);pushq %5;popfq;"
                     "movq %3,%%rcx;callq *%2;pushfq;popq %1;movdqu %%xmm0,(%7);addq $64,%%rsp"
        : "=&a"(value),"=&r"(final_flags) : "r"(entry),"r"(target),"r"((uint64_t)bits),"r"(flags),"r"(entry_stack),"r"(afterxmm)
        : "rcx","rdx","r8","r9","xmm0","memory","cc");*afterflags=final_flags;return value;
}
#endif
int main(void){
    unsigned positive=0,rejected=0;
#if defined(__x86_64__)
    size_t page=(size_t)sysconf(_SC_PAGESIZE);uint8_t *code=mmap(NULL,page,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(code!=MAP_FAILED);memcpy(code,code_data,sizeof(code_data));assert(!mprotect(code,page,PROT_READ|PROT_EXEC));
    const uint32_t values[16]={0,1,0x80000000,0xffffffff,0x3f000000,0x3f800000,0xbf800000,0x7f800000,0xff800000,0x7fc00001,0x7f800001,0x12345678,0xdeadbeef,0x00800000,0x00000001,0x7fffffff};
    for(unsigned offset=0;offset<8;offset++)for(unsigned v=0;v<16;v++)for(unsigned flag=0;flag<2;flag++){
        JNPreparedCPU c=setup(offset,values[v],flag);model(offset,values[v]);uint8_t expected[sizeof(object)];memcpy(expected,object,sizeof(object));
        c=setup(offset,values[v],flag);uint64_t flags,hardware_stack;uint8_t xmm[16];
        uint64_t value=native(code,(void*)(uintptr_t)c.reg[1],values[v],c.flags,&flags,&hardware_stack,xmm);
        assert(!memcmp(expected,object,sizeof(object)));uint8_t expected_xmm[16]={0};put(expected_xmm,values[v],4);assert(!memcmp(xmm,expected_xmm,16));
        c=setup(offset,values[v],flag);stack_base=hardware_stack-128;c.reg[4]=hardware_stack;JNPreparedCPU before=c;uint8_t old_stack[sizeof(stack_bytes)];memcpy(old_stack,stack_bytes,sizeof(stack_bytes));
        assert(run(&c)&&done&&!reason&&executed==57&&c.reg[0]==value&&c.flags==(uint32_t)flags);
        assert(!memcmp(object,expected,sizeof(object))&&c.reg[4]==before.reg[4]+8&&c.ip==RETURN);
        assert(c.reg[2]==before.reg[1]+120&&c.reg[8]==0&&c.reg[9]==0);
        for(unsigned i=1;i<16;i++)if(i!=2&&i!=4&&i!=8&&i!=9)assert(c.reg[i]==before.reg[i]);
        assert(!memcmp(c.xmm[0],expected_xmm,16)&&!memcmp((uint8_t*)c.xmm+16,(uint8_t*)before.xmm+16,15*16));
        assert(c.gs_base==before.gs_base&&c.mxcsr==before.mxcsr&&c.x87_control==before.x87_control);
        assert(!memcmp(old_stack,stack_bytes,sizeof(stack_bytes)));positive++;
    }
    assert(!munmap(code,page));
#endif
    for(unsigned i=0;i<14;i++){
        JNPreparedCPU c=setup(0,0x3f800000,0);unsigned why=JN_PREPARED_ACCESS;
        if(i==0)code_execute=0;if(i==1){code_data[0]^=1;why=JN_PREPARED_CODE_CHANGED;}if(i==2){quota=0;why=JN_PREPARED_BUDGET;}
        if(i==3)object_read=0;if(i==4)object_write=0;if(i==5)stack_read=0;if(i==6)c.reg[1]=0;if(i==7)object_limit=119;
        if(i==8)c.reg[4]=0;if(i==9){c.ip=CODE_ADDRESS+sizeof(code_data);why=JN_PREPARED_UNSUPPORTED;}
        if(i==10){code_data[4]^=1;why=JN_PREPARED_CODE_CHANGED;}if(i==11){code_data[27]^=1;why=JN_PREPARED_CODE_CHANGED;}
        if(i==12){quota=24;why=JN_PREPARED_BUDGET;}if(i==13)object_limit=123;
        int ok=run(&c);if(ok||done||reason!=why)fprintf(stderr,"reject %u ok %u reason %u expected %u ip %llx\n",i,ok,reason,why,(unsigned long long)c.ip);
        assert(!ok&&!done&&reason==why);
        if(i==1)code_data[0]^=1;if(i==10)code_data[4]^=1;if(i==11)code_data[27]^=1;
        assert(get(stack_bytes+128,8)==RETURN&&get(stack_bytes+116,4)==0x3f800000);rejected++;
    }
    printf("{\"completeOriginalIntelAndOwnedModelCases\":%u,\"rejectedCases\":%u,\"originalInstructions\":17,\"originalBytes\":64,\"gameplay\":false}\n",positive,rejected);
}
