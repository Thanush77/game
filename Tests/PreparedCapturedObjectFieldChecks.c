/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Execute the reached original DWORD-clear routine on Intel and through
 * generated code. Preserve adjacent bytes, registers and explicit failures. */
#include "PreparedPE.h"
#include "CapturedObjectFieldInputs.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define RETURN UINT64_C(0x7ffd00000000)
int captured_object_field_execute(JNPreparedCPU *);
static uint8_t object[144],stack_bytes[128];
static unsigned reason,done,executed,quota,code_execute,object_read,object_write,stack_read;
static size_t object_limit;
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
    if(!write&&stack_read&&contains(at,n,(uintptr_t)stack_bytes,sizeof(stack_bytes)))return stack_bytes+(size_t)(at-(uintptr_t)stack_bytes);
    (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_return(JNPreparedCPU *c){uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;c->ip=get(p,8);c->reg[4]+=8;if(c->ip==RETURN)done=1;return 1;}
static JNPreparedCPU setup(unsigned offset,unsigned variant,unsigned flags){
    JNPreparedCPU c={0};
    for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xabcdef1200000000)+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*13+j);}
    for(unsigned i=0;i<sizeof(object);i++)object[i]=(uint8_t)(i*17+variant);
    memset(stack_bytes,0x69,sizeof(stack_bytes));
    c.reg[1]=(uintptr_t)(object+8+offset);c.reg[4]=(uintptr_t)(stack_bytes+64);put(stack_bytes+64,RETURN,8);
    c.ip=CODE_ADDRESS;c.flags=flags;c.mxcsr=0x1f80;c.x87_control=0x37f;c.gs_base=UINT64_C(0x7ffe00000000);
    reason=done=executed=0;quota=1000;code_execute=object_read=object_write=stack_read=1;object_limit=128;return c;
}
static int run(JNPreparedCPU *c){for(unsigned i=0;i<8&&!done;i++)if(!captured_object_field_execute(c))return 0;assert(done);return 1;}
#if defined(__x86_64__)
static uint64_t native(void *entry,void *target,uint64_t flags,uint64_t *after){
    uint64_t value,final_flags;
    __asm__ volatile("subq $32,%%rsp;pushq %4;popfq;movq %3,%%rcx;callq *%2;pushfq;popq %1;addq $32,%%rsp"
        :"=&a"(value),"=&r"(final_flags):"r"(entry),"r"(target),"r"(flags):"rcx","memory","cc");
    *after=final_flags;return value;
}
#endif
int main(void){
    unsigned positive=0,rejected=0;
#if defined(__x86_64__)
    size_t page=(size_t)sysconf(_SC_PAGESIZE);
    uint8_t *code=mmap(NULL,page,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(code!=MAP_FAILED);
    memcpy(code,code_data,sizeof(code_data));assert(!mprotect(code,page,PROT_READ|PROT_EXEC));
    for(unsigned offset=0;offset<8;offset++)for(unsigned variant=0;variant<256;variant++)for(unsigned flag=0;flag<2;flag++){
        JNPreparedCPU c=setup(offset,variant,flag?0xa47:0x202);
        uint8_t expected[sizeof(object)];memcpy(expected,object,sizeof(object));memset(expected+8+offset,0,4);
        uint64_t flags;assert(native(code,(void*)(uintptr_t)c.reg[1],c.flags,&flags)==c.reg[1]);
        assert(!memcmp(expected,object,sizeof(object)));
        c=setup(offset,variant,flag?0xa47:0x202);JNPreparedCPU before=c;
        uint8_t saved_stack[sizeof(stack_bytes)];memcpy(saved_stack,stack_bytes,sizeof(stack_bytes));
        assert(run(&c)&&done&&!reason&&executed==3&&c.reg[0]==before.reg[1]&&c.ip==RETURN&&c.reg[4]==before.reg[4]+8);
        assert((c.flags&0x8c5)==(flags&0x8c5)&&(c.flags&0x8c5)==0x44);
        assert((c.flags&~0x8d5U)==(before.flags&~0x8d5U));
        for(unsigned i=1;i<16;i++)if(i!=4)assert(c.reg[i]==before.reg[i]);
        assert(!memcmp(object,expected,sizeof(object))&&!memcmp(stack_bytes,saved_stack,sizeof(stack_bytes)));
        assert(!memcmp(c.xmm,before.xmm,sizeof(c.xmm))&&c.gs_base==before.gs_base&&c.mxcsr==before.mxcsr&&c.x87_control==before.x87_control);positive++;
    }
    assert(!munmap(code,page));
#endif
    for(unsigned i=0;i<13;i++){
        JNPreparedCPU c=setup(0,0xff,0x247);unsigned why=JN_PREPARED_ACCESS;
        if(i==0)code_execute=0;
        if(i==1||i==12){code_data[i==1?0:6]^=1;why=JN_PREPARED_CODE_CHANGED;}
        if(i==2){quota=0;why=JN_PREPARED_BUDGET;}
        if(i==3)object_read=0;if(i==4)object_write=0;if(i==5)stack_read=0;
        if(i==6)c.reg[1]=0;if(i==7)object_limit=3;if(i==8)c.reg[4]=0;
        if(i==9){c.ip=CODE_ADDRESS+7;why=JN_PREPARED_UNSUPPORTED;}
        if(i==10)c.reg[1]=UINT64_MAX-2;if(i==11){quota=2;why=JN_PREPARED_BUDGET;}
        int ok=run(&c);assert(!ok&&!done&&reason==why);
        if(i==1||i==12)code_data[i==1?0:6]^=1;rejected++;
    }
    printf("{\"completeOriginalIntelAndOwnedModelCases\":%u,\"rejectedCases\":%u,\"originalInstructions\":3,\"originalBytes\":7,\"gameplay\":false}\n",positive,rejected);
}
