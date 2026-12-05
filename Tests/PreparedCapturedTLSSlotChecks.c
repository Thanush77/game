/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Full routine: independent owned TLS/slot model. Intel oracle: the original
 * 34-byte unsegmented iteration slice only, ending at a fixture return boundary.
 * No host GS base is changed. Unknown fixup callees are never executed/returned. */
#include "PreparedPE.h"
#include "CapturedTLSSlotInputs.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define BASE UINT64_C(0x140000000)
#define TEB UINT64_C(0x7ffe00000000)
#define ARRAY UINT64_C(0x7ffe01000000)
#define BLOCK UINT64_C(0x7ffe02000000)
#define CONTEXT UINT64_C(0x7ffc12340000)
#define RETURN UINT64_C(0x7ffd00000000)
#define CALLEE UINT64_C(0x1412eb86c)
#define BODY_END UINT64_C(0x1402badb3)
int captured_tls_slot_execute(JNPreparedCPU *);
int captured_tls_slot_body_execute(JNPreparedCPU *);
static uint8_t object[128],stack_bytes[512],index_bytes[4],teb_slot[8],tls_array[64],tls_context[8];
static uint64_t stack_base;
static unsigned reason,done,executed,quota,code_execute,object_write,stack_read,stack_write,index_read,teb_read,array_read,tls_read;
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
    if(contains(at,n,(uintptr_t)(object+8),object_limit)&&(!write||object_write))return object+8+(size_t)(at-(uintptr_t)(object+8));
    if(contains(at,n,stack_base,sizeof(stack_bytes))&&(write?stack_write:stack_read))return stack_bytes+(size_t)(at-stack_base);
    if(!write&&index_read&&contains(at,n,BASE+0x2f75b60,4))return index_bytes+(size_t)(at-BASE-0x2f75b60);
    if(!write&&teb_read&&contains(at,n,TEB+0x58,8))return teb_slot+(size_t)(at-TEB-0x58);
    if(!write&&array_read&&contains(at,n,ARRAY,64))return tls_array+(size_t)(at-ARRAY);
    if(!write&&tls_read&&contains(at,n,BLOCK+0x190,8))return tls_context+(size_t)(at-BLOCK-0x190);
    (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_push(JNPreparedCPU *c,uint64_t v){if(c->reg[4]<8)return jn_prepared_stop(c,JN_PREPARED_ACCESS,c->reg[4]);uint8_t *p=jn_prepared_memory(c,c->reg[4]-8,8,1);if(!p)return 0;put(p,v,8);c->reg[4]-=8;return 1;}
int jn_prepared_stack_pop(JNPreparedCPU *c,unsigned reg){uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;c->reg[reg]=get(p,8);c->reg[4]+=8;return 1;}
int jn_prepared_stack_return(JNPreparedCPU *c){uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;c->ip=get(p,8);c->reg[4]+=8;if(c->ip==RETURN)done=1;return 1;}
int jn_prepared_stack_call(JNPreparedCPU *c,uint64_t at,uint64_t returned){if(!jn_prepared_stack_push(c,returned))return 0;c->ip=at;return 1;}
static JNPreparedCPU setup(unsigned index,unsigned offset,unsigned kind,unsigned variant){
    JNPreparedCPU c={0};for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xabcdef1200000000)+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*13+j);}
    memset(object,0x5a,sizeof(object));memset(stack_bytes,0x69,sizeof(stack_bytes));memset(tls_array,0,sizeof(tls_array));
    c.reg[1]=(uintptr_t)(object+8+offset);c.reg[4]=(uintptr_t)(stack_bytes+264);stack_base=(uintptr_t)stack_bytes;
    for(unsigned i=0;i<3;i++)put(object+8+offset+i*8,kind==0|| (kind==2&&i==variant%3)?UINT64_C(0x7feb12340000)+i*16:0,8);
    put(index_bytes,index,4);put(teb_slot,ARRAY,8);if(index<8)put(tls_array+index*8,BLOCK,8);put(tls_context,kind==0?0:CONTEXT,8);
    put(stack_bytes+264,RETURN,8);c.ip=CODE_ADDRESS;c.gs_base=TEB;c.flags=variant&1?0xa47:0x202;c.mxcsr=0x1f80;c.x87_control=0x37f;
    reason=done=executed=0;quota=1000;code_execute=object_write=stack_read=stack_write=index_read=teb_read=array_read=tls_read=1;object_limit=112;return c;
}
static int run(JNPreparedCPU *c){for(unsigned i=0;i<100&&!done&&c->ip!=CALLEE;i++)if(!captured_tls_slot_execute(c))return 0;assert(done||c->ip==CALLEE);return 1;}
#if defined(__x86_64__)
static uint64_t add_flags(uint64_t value,uint64_t initial){uint64_t flags;__asm__ volatile("pushq %2;popfq;addq $32,%0;pushfq;popq %1":"+r"(value),"=&r"(flags):"r"(initial):"cc","memory");return flags;}
typedef struct{uint64_t rax,rcx,rdx,flags;} Native;
static Native native_body(void *entry,void *target,unsigned index,uint64_t table,uint64_t initial){
    register uint64_t flags __asm__("r8")=initial;uint64_t rcx=(uintptr_t)entry,rdx;
    __asm__ volatile("pushq %%rbp;pushq %%rbx;pushq %%r14;movq %%rsi,%%rbp;movq %%rdi,%%rbx;movl $400,%%r14d;pushq %%r8;popfq;callq *%%rcx;pushfq;popq %%r8;popq %%r14;popq %%rbx;popq %%rbp"
        :"+a"(table),"+c"(rcx),"=d"(rdx),"+r"(flags):"D"(target),"S"((uint64_t)index):"rbx","r14","memory","cc");
    return(Native){table,rcx,rdx,flags};
}
#endif
int main(void){
    unsigned closed=0,hardware=0,handoffs=0,rejected=0;
#if defined(__x86_64__)
    for(unsigned index=0;index<8;index++)for(unsigned offset=0;offset<4;offset++)for(unsigned kind=0;kind<2;kind++)for(unsigned variant=0;variant<2;variant++){
        JNPreparedCPU c=setup(index,offset,kind,variant),before=c;uint8_t expected[sizeof(object)];memcpy(expected,object,sizeof(object));if(!kind)memset(expected+8+offset,0,24);
        assert(run(&c)&&done&&!reason&&c.reg[0]==before.reg[1]&&c.reg[4]==before.reg[4]+8&&c.ip==RETURN);
        assert(!memcmp(object,expected,sizeof(object))&&c.flags==(uint32_t)add_flags(before.reg[4]-40,before.flags));
        assert(c.reg[1]==(kind?CONTEXT:0)&&c.reg[2]==(kind?0:BLOCK));
        for(unsigned i=3;i<16;i++)if(i!=4)assert(c.reg[i]==before.reg[i]);
        assert(!memcmp(c.xmm,before.xmm,sizeof(c.xmm))&&c.gs_base==before.gs_base&&c.mxcsr==before.mxcsr);
        assert(get(stack_bytes+256,8)==before.reg[14]&&get(stack_bytes+272,8)==before.reg[3]&&get(stack_bytes+280,8)==before.reg[5]);
        assert(get(stack_bytes+288,8)==before.reg[6]&&get(stack_bytes+296,8)==before.reg[7]);closed++;
    }
    size_t page=(size_t)sysconf(_SC_PAGESIZE);uint8_t *code=mmap(NULL,page,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(code!=MAP_FAILED);
    memcpy(code,code_data+0x39,34);code[34]=0xc3;assert(!mprotect(code,page,PROT_READ|PROT_EXEC));
    uint8_t native_tls[408]={0};uint64_t native_array[8];
    for(unsigned index=0;index<8;index++)for(unsigned offset=0;offset<4;offset++)for(unsigned kind=0;kind<2;kind++)for(unsigned variant=0;variant<2;variant++){
        JNPreparedCPU c=setup(index,offset,kind,variant);memset(native_array,0,sizeof(native_array));native_array[index]=(uintptr_t)native_tls;put(native_tls+400,kind?CONTEXT:0,8);
        Native hw=native_body(code,(void*)(uintptr_t)c.reg[1],index,(uintptr_t)native_array,c.flags);uint8_t expected[sizeof(object)];memcpy(expected,object,sizeof(object));
        c=setup(index,offset,kind,variant);c.ip=BASE+0x2bad91;c.reg[0]=ARRAY;c.reg[3]=c.reg[1];c.reg[5]=index;c.reg[14]=400;
        assert(captured_tls_slot_body_execute(&c)&&!reason&&!done&&c.ip==BODY_END);
        assert(!memcmp(object,expected,sizeof(object))&&c.reg[0]==ARRAY&&hw.rax==(uintptr_t)native_array);
        assert(c.reg[1]==hw.rcx&&c.reg[2]==(hw.rdx==(uintptr_t)native_tls?BLOCK:hw.rdx)&&c.flags==(uint32_t)hw.flags);hardware++;
    }
    assert(!munmap(code,page));
#endif
    for(unsigned index=0;index<8;index++)for(unsigned offset=0;offset<4;offset++)for(unsigned slot=0;slot<3;slot++){
        JNPreparedCPU c=setup(index,offset,2,slot),before=c;uint8_t expected[sizeof(object)];memcpy(expected,object,sizeof(object));
        assert(run(&c)&&!done&&!reason&&c.ip==CALLEE&&c.reg[1]==CONTEXT&&c.reg[2]==UINT64_C(0x7feb12340000)+slot*16);
        assert(c.reg[3]==before.reg[1]+slot*8&&c.reg[4]==before.reg[4]-48&&c.reg[6]==2-slot&&c.reg[14]==400);
        assert(get(stack_bytes+216,8)==BASE+0x2badb0&&!memcmp(object,expected,sizeof(object)));handoffs++;
    }
    for(unsigned i=0;i<15;i++){
        JNPreparedCPU c=setup(i==10?8:0,0,0,0);unsigned why=JN_PREPARED_ACCESS;
        if(i==0)code_execute=0;if(i==1){code_data[0]^=1;why=JN_PREPARED_CODE_CHANGED;}if(i==2){quota=0;why=JN_PREPARED_BUDGET;}
        if(i==3)stack_read=0;if(i==4)stack_write=0;if(i==5)object_write=0;if(i==6)index_read=0;if(i==7)teb_read=0;if(i==8)array_read=0;if(i==9)tls_read=0;
        if(i==11){c.ip=CODE_ADDRESS+sizeof(code_data)+1;why=JN_PREPARED_UNSUPPORTED;}if(i==12)object_limit=8;if(i==13)put(teb_slot,0,8);if(i==14){code_data[48]^=1;why=JN_PREPARED_CODE_CHANGED;}
        assert(!run(&c)&&!done&&reason==why);if(i==1)code_data[0]^=1;if(i==14)code_data[48]^=1;rejected++;
    }
    printf("{\"ownedCompleteLoopCases\":%u,\"intelOriginalIterationSliceCases\":%u,\"boundedFixupHandoffs\":%u,\"rejectedCases\":%u,\"originalInstructions\":35,\"wholeRoutineIntelOracle\":false,\"gameplay\":false}\n",closed,hardware,handoffs,rejected);
}
