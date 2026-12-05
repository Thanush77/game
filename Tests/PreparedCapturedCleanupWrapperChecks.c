/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Intel covers the complete NULL/inactive cleanup wrapper including the original NULL free path. Other paths stop at real external callees;
 * no substitute or synthetic successful return is supplied for that callee. */
#include "PreparedPE.h"
#include "CapturedCleanupWrapperInputs.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#if defined(__x86_64__)
#include <sys/mman.h>
#include <unistd.h>
#endif
int captured_cleanup_wrapper_execute(JNPreparedCPU *);
#define RETURN_ADDRESS UINT64_C(0x7ffd00000000)
#define CALLEE UINT64_C(0x14056a3fc)
#define RESET_CALLEE UINT64_C(0x14001e60c)
#define FREE_CONTINUATION UINT64_C(0x140001324)
#define TAG_CALLEE UINT64_C(0x1402bf54c)
#define CALL_RETURN UINT64_C(0x14019f34b)
static uint8_t object[256];
static _Alignas(16) uint8_t stack_bytes[512];
static uint64_t stack_base;
static unsigned reason,done,executed,quota,executable,object_write,stack_read,stack_write;
static size_t object_limit;
static uint64_t get(const void *p,unsigned n){uint64_t v=0;memcpy(&v,p,n);return v;}
static void put(void *p,uint64_t v,unsigned n){memcpy(p,&v,n);}
int jn_prepared_stop(JNPreparedCPU *c,unsigned why,uint64_t at){(void)c;(void)at;reason=why;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return (int)done;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){return executed<=quota&&n<=quota-executed?1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){(void)c;assert(n<=quota-executed);executed+=n;return 1;}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
    if(!executable)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
    for(unsigned i=0;i<5;i++){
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
    if(at>=lo&&at-lo<=object_limit&&n<=object_limit-(size_t)(at-lo)&&(!write||object_write))return object+8+(size_t)(at-lo);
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
static JNPreparedCPU setup(unsigned offset,unsigned variant,unsigned call,uint32_t flags){
    JNPreparedCPU c={0};
    for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xabcd123400000000)+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*13+j);}
    memset(object,variant*0x22,sizeof(object));memset(stack_bytes,0x5a,sizeof(stack_bytes));
    c.reg[1]=(uintptr_t)(object+8+offset);c.reg[2]=0;c.reg[4]=(uintptr_t)(stack_bytes+264);
    put(object+8+offset,call==2?UINT64_C(0x7feb12340000):0,8);
    put(object+8+offset+68,call==1?variant+1:0,4);put(object+8+offset+80,call==4?UINT64_C(0x7fed12340000):0,8);
    const unsigned tags[3]={0,2,UINT32_MAX};put(object+8+offset+52,call==3?1:tags[variant%3],4);
    put(stack_bytes+264,RETURN_ADDRESS,8);stack_base=(uintptr_t)stack_bytes;
    c.ip=OBJECT_CODE_ADDRESS;c.flags=flags;c.mxcsr=0x1f80;c.x87_control=0x37f;
    reason=done=executed=0;quota=1000;executable=object_write=stack_read=stack_write=1;object_limit=192;return c;
}
static int run(JNPreparedCPU *c){
    for(unsigned i=0;i<100&&!done&&c->ip!=CALLEE&&c->ip!=TAG_CALLEE&&c->ip!=RESET_CALLEE&&c->ip!=FREE_CONTINUATION;i++)if(!captured_cleanup_wrapper_execute(c))return 0;
    assert(done||c->ip==CALLEE||c->ip==TAG_CALLEE||c->ip==RESET_CALLEE||c->ip==FREE_CONTINUATION);return 1;
}
#if defined(__x86_64__)
static uint64_t native(void *entry,void *target,uint64_t flags,uint64_t *afterflags,uint64_t *entry_stack){
    uint64_t value,final_flags;
    __asm__ volatile("subq $32,%%rsp;leaq -8(%%rsp),%%rdx;movq %%rdx,(%5);pushq %4;popfq;"
                     "movq %3,%%rcx;movl $0,%%edx;callq *%2;pushfq;popq %1;addq $32,%%rsp"
        : "=&a"(value),"=&r"(final_flags) : "r"(entry),"r"(target),"r"(flags),"r"(entry_stack)
        : "rcx","rdx","r8","r9","r10","r11","memory","cc");
    *afterflags=final_flags;return value;
}
#endif
int main(void){
    unsigned positive=0,handoffs=0,rejected=0;
#if defined(__x86_64__)
    size_t page=(size_t)sysconf(_SC_PAGESIZE);assert(page==4096);
    size_t image_bytes=0x1a0000;uint8_t *image=mmap(NULL,image_bytes,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(image!=MAP_FAILED);
    for(unsigned i=0;i<5;i++)memcpy(image+(size_t)(code_segments[i].address-UINT64_C(0x140000000)),code_segments[i].data,code_segments[i].bytes);
    assert(!mprotect(image,image_bytes,PROT_READ|PROT_EXEC));void *code=image+0x19f314;
    for(unsigned offset=0;offset<8;offset++)for(unsigned variant=0;variant<8;variant++)for(unsigned flag=0;flag<2;flag++){
        uint32_t flags=flag?0xa47:0x202;uint64_t hardware_flags,hardware_stack;
        JNPreparedCPU c=setup(offset,variant,0,flags);
        assert(native(code,(void*)(uintptr_t)c.reg[1],flags,&hardware_flags,&hardware_stack)==UINT32_MAX);
        uint8_t expected[sizeof(object)];memcpy(expected,object,sizeof(object));
        c=setup(offset,variant,0,flags);stack_base=hardware_stack-264;c.reg[4]=hardware_stack;
        JNPreparedCPU before=c;
        assert(run(&c)&&done&&!reason);
        assert(!memcmp(object,expected,sizeof(object))&&c.reg[0]==UINT32_MAX);
        assert(c.reg[4]==before.reg[4]+8&&c.ip==RETURN_ADDRESS&&c.flags==(uint32_t)hardware_flags);
        assert(get(stack_bytes+256,8)==before.reg[7]&&get(stack_bytes+280,8)==before.reg[3]&&get(stack_bytes+264,8)==RETURN_ADDRESS);
        assert(get(stack_bytes+272,8)==0&&get(stack_bytes+216,8)==UINT64_C(0x14019f35f));
        for(unsigned i=0;i<512;i++)if(i<168||i>=288)assert(stack_bytes[i]==0x5a);
        for(unsigned reg=1;reg<16;reg++)if(reg!=4&&reg!=1&&reg!=8)assert(c.reg[reg]==before.reg[reg]);
        assert(c.reg[1]==0&&c.reg[8]==0);
        assert(!memcmp(c.xmm,before.xmm,sizeof(c.xmm))&&c.mxcsr==before.mxcsr&&c.x87_control==before.x87_control);positive++;
    }
    assert(!munmap(image,image_bytes));
#endif
    for(unsigned kind=1;kind<=4;kind++)for(unsigned offset=0;offset<8;offset++)for(unsigned variant=0;variant<4;variant++){
        JNPreparedCPU c=setup(offset,variant,kind,0x247),before=c;uint8_t expected[sizeof(object)];memcpy(expected,object,sizeof(object));
        uint8_t *p=expected+8+offset;
        assert(run(&c)&&!done&&!reason);assert(c.reg[3]==before.reg[1]&&c.reg[7]==0);
        assert(get(stack_bytes+256,8)==before.reg[7]&&get(stack_bytes+280,8)==before.reg[3]&&get(stack_bytes+264,8)==RETURN_ADDRESS);
        if(kind==1){
            assert(c.ip==CALLEE&&executed==17&&c.reg[1]==variant+1&&c.reg[2]==0&&c.reg[4]==before.reg[4]-48);
            assert(get(stack_bytes+216,8)==CALL_RETURN&&c.reg[0]==0);
        }else if(kind==2){
            assert(c.ip==RESET_CALLEE&&c.reg[1]==UINT64_C(0x7feb12340000)&&c.reg[2]==before.reg[1]&&c.reg[4]==before.reg[4]-96);
            assert(get(stack_bytes+168,8)==UINT64_C(0x14019f38d)&&get(stack_bytes+216,8)==UINT64_C(0x14019f356));
        }else{
            put(p,0,8);put(p+8,UINT32_C(0xc1200000),4);put(p+12,UINT32_C(0xc1200000),4);
            put(p+16,UINT32_MAX,4);put(p+20,0,4);put(p+24,UINT32_MAX,4);put(p+28,UINT32_C(0xbf800000),4);
            put(p+40,0,4);put(p+44,UINT32_MAX,4);put(p+48,UINT32_MAX,4);
            if(kind==3){
                assert(c.ip==TAG_CALLEE&&c.reg[1]==14&&c.reg[2]==UINT64_C(0x1419dabc0)&&c.reg[4]==before.reg[4]-96);
                assert(get(stack_bytes+168,8)==UINT64_C(0x14019f700));
            }else{
                put(p+52,UINT32_MAX,4);
                assert(c.ip==FREE_CONTINUATION&&c.reg[1]==UINT64_C(0x7fed12340000)&&c.reg[8]==c.reg[1]&&c.reg[4]==before.reg[4]-88);
                assert(get(stack_bytes+216,8)==UINT64_C(0x14019f35f));
            }
        }
        put(p+56,0,8);put(p+64,0,4);put(p+72,0,4);put(p+76,0,1);
        assert(!memcmp(object,expected,sizeof(object))&&!memcmp(c.xmm,before.xmm,sizeof(c.xmm)));handoffs++;
    }
    for(unsigned i=0;i<15;i++){
        JNPreparedCPU c=setup(0,5,0,0x247);unsigned expected=JN_PREPARED_ACCESS;
        if(i==0)executable=0;
        if(i==1){code_segments[0].data[0]^=1;expected=JN_PREPARED_CODE_CHANGED;}
        if(i==2){quota=0;expected=JN_PREPARED_BUDGET;}
        if(i==3)stack_write=0;
        if(i==4)stack_read=0;
        if(i==5)c.reg[1]=0;
        if(i==6)object_write=0;
        if(i==7)object_limit=76;
        if(i==8)object_limit=80;
        if(i==9){c.ip=OBJECT_CODE_END+1;expected=JN_PREPARED_UNSUPPORTED;}
        if(i==10){quota=11;expected=JN_PREPARED_BUDGET;}
        if(i==11){code_segments[2].data[0]^=1;expected=JN_PREPARED_CODE_CHANGED;}
        if(i==12){code_segments[1].data[0]^=1;expected=JN_PREPARED_CODE_CHANGED;}
        if(i==13){code_segments[3].data[0]^=1;expected=JN_PREPARED_CODE_CHANGED;}
        if(i==14){code_segments[4].data[0]^=1;expected=JN_PREPARED_CODE_CHANGED;}
        assert(!run(&c)&&!done&&reason==expected);
        if(i==1)code_segments[0].data[0]^=1;if(i==11)code_segments[2].data[0]^=1;
        if(i==12)code_segments[1].data[0]^=1;if(i==13)code_segments[3].data[0]^=1;if(i==14)code_segments[4].data[0]^=1;
        assert(get(stack_bytes+264,8)==RETURN_ADDRESS);rejected++;
    }
    printf("{\"positiveIntelClosedBranchCases\":%u,\"boundedExternalHandoffCases\":%u,\"rejectedCases\":%u,"
           "\"matchedWrapperResetTailAndNullFreeInstructions\":78,\"unknownCalleeExecuted\":false,\"gameplay\":false}\n",positive,handoffs,rejected);
}
