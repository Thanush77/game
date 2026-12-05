/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Unchanged closed index loop; separate owned Intel return and memory/guard plumbing. */
#include "PreparedPE.h"
#include "CapturedCompactPoolLoopInputs.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#if defined(__x86_64__)
#include <sys/mman.h>
#include <unistd.h>
#endif

int captured_compact_pool_loop_execute(JNPreparedCPU *);
#define RETURN_ADDRESS UINT64_C(0x7ffd00000000)
static uint8_t object[0xe000+32],stack_bytes[512];
static unsigned reason,done,executed,quota,executable,object_write,stack_read;
static size_t object_limit;
static uint64_t get(const void *p,unsigned n){uint64_t v=0;memcpy(&v,p,n);return v;}
static void put(void *p,uint64_t v,unsigned n){memcpy(p,&v,n);}
int jn_prepared_stop(JNPreparedCPU *c,unsigned why,uint64_t at){(void)c;(void)at;reason=why;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return (int)done;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){return n<=quota-executed?1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){(void)c;assert(n<=quota-executed);executed+=n;return 1;}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
    if(!executable)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
    if(at<OBJECT_CODE_ADDRESS||at-OBJECT_CODE_ADDRESS>sizeof(object_code)||n>sizeof(object_code)-(size_t)(at-OBJECT_CODE_ADDRESS)
       ||memcmp(object_code+(size_t)(at-OBJECT_CODE_ADDRESS),expected,n))return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
    return 1;
}
static uint8_t *range(uint64_t at,size_t n,void *p,size_t size){
    uint64_t lo=(uintptr_t)p;return at>=lo&&at-lo<=size&&n<=size-(size_t)(at-lo)?(uint8_t*)p+(size_t)(at-lo):NULL;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
    uint8_t *p;
    if((p=range(at,n,object+8,object_limit))&&(!write||object_write))return p;
    if((p=range(at,n,stack_bytes,sizeof(stack_bytes)))&&(write||stack_read))return p;
    (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_return(JNPreparedCPU *c){
    uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;c->ip=get(p,8);c->reg[4]+=8;
    if(c->ip==RETURN_ADDRESS)done=1;return 1;
}
static JNPreparedCPU setup(unsigned offset,unsigned fill,uint32_t flags,unsigned start){
    JNPreparedCPU c={0};
    for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xabcd123400000000)+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*13+j);}
    memset(object,fill,sizeof(object));memset(stack_bytes,0x5a,sizeof(stack_bytes));
    c.reg[3]=(uintptr_t)(object+8+offset);c.reg[6]=start;c.reg[4]=(uintptr_t)(stack_bytes+256);put(stack_bytes+256,RETURN_ADDRESS,8);
    c.ip=OBJECT_CODE_ADDRESS;c.flags=flags;c.mxcsr=0x1f80;c.x87_control=0x37f;
    reason=done=executed=0;quota=2000;executable=object_write=stack_read=1;object_limit=0xe000;return c;
}
int captured_compact_pool_loop_finish(JNPreparedCPU *c){assert(c->ip==OBJECT_CODE_END);done=1;return 1;}
static int run(JNPreparedCPU *c){
    for(unsigned i=0;i<2000&&!done;i++)if(!captured_compact_pool_loop_execute(c))return 0;
    assert(done);return 1;
}
#if defined(__x86_64__)
static void native(void *entry,void *target,uint64_t start,uint64_t flags,uint64_t out[5]) {
    uint64_t a,c,d,e,f;
    __asm__ volatile("subq $32,%%rsp;pushq %8;popfq;movq %6,%%rbx;movq %7,%%rsi;callq *%5;movq %%r8,%3;pushfq;popq %4;addq $32,%%rsp"
        : "=&a"(a),"=&c"(c),"=&d"(d),"=&r"(e),"=&r"(f)
        : "r"(entry),"r"(target),"r"(start),"r"(flags)
        : "rbx","rsi","r8","memory","cc");
    out[0]=a;out[1]=c;out[2]=d;out[3]=e;out[4]=f;
}
#endif
int main(void){
    unsigned positive=0,rejected=0;
#if defined(__x86_64__)
    size_t page=(size_t)sysconf(_SC_PAGESIZE);assert(page>sizeof(object_code));
    void *code=mmap(NULL,page,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(code!=MAP_FAILED);
    memcpy(code,object_code,sizeof(object_code));
    /* Owned test return follows the unchanged original closed-loop bytes. */
    ((uint8_t *)code)[sizeof(object_code)]=0xc3;
    assert(!mprotect(code,page,PROT_READ|PROT_EXEC));
    const unsigned starts[]={0,7,254,255};
    for(unsigned offset=0;offset<4;offset++)for(unsigned fill=0;fill<2;fill++)for(unsigned flag=0;flag<2;flag++)for(unsigned j=0;j<4;j++) {
        unsigned start=starts[j];uint32_t flags=flag?0xa47:0x202;uint64_t hardware[5];
        JNPreparedCPU c=setup(offset,fill?0xa5:0x00,flags,start),before=c;
        native(code,(void*)(uintptr_t)c.reg[3],start,flags,hardware);
        uint8_t expected[sizeof(object)];memcpy(expected,object,sizeof(object));
        for(unsigned i=0;i<256-start;i++)assert(get(expected+8+offset+0xc022+2*i,2)==start+i+1);
        memset(object,fill?0xa5:0x00,sizeof(object));
        assert(run(&c)&&done&&!reason&&executed==3+6*(256-start));
        assert(!memcmp(object,expected,sizeof(object)));
        assert(c.reg[0]==hardware[0]&&c.reg[1]==hardware[1]&&c.reg[2]==hardware[2]&&c.reg[8]==hardware[3]);
        assert(c.flags==(uint32_t)hardware[4]);
        assert(c.reg[0]==256&&c.reg[1]==256&&c.reg[8]==1);
        assert(c.reg[2]==before.reg[3]+0xc022+2*(256-start)&&c.ip==OBJECT_CODE_END);
        for(unsigned reg=0;reg<16;reg++)if(reg!=0&&reg!=1&&reg!=2&&reg!=8)assert(c.reg[reg]==before.reg[reg]);
        assert(!memcmp(c.xmm,before.xmm,sizeof(c.xmm))&&c.mxcsr==before.mxcsr&&c.x87_control==before.x87_control);
        positive++;
    }
    assert(!munmap(code,page));
#endif
    for(unsigned i=0;i<9;i++){
        JNPreparedCPU c=setup(0,0xa5,0x247,0);unsigned expected=JN_PREPARED_ACCESS;
        if(i==0)c.reg[3]=0;
        if(i==1)object_limit=0;
        if(i==2)object_limit=0xc022;
        if(i==3)object_limit=0xc221;
        if(i==4)object_write=0;
        if(i==5){quota=1538;expected=JN_PREPARED_BUDGET;}
        if(i==6)executable=0;
        if(i==7){object_code[0]^=1;expected=JN_PREPARED_CODE_CHANGED;}
        if(i==8){quota=0;expected=JN_PREPARED_BUDGET;}
        assert(!run(&c)&&!done&&reason==expected);
        if(i==7)object_code[0]^=1;
        for(unsigned j=0;j<8;j++)assert(object[j]==0xa5);
        for(unsigned j=8+object_limit;j<sizeof(object);j++)assert(object[j]==0xa5);
        rejected++;
    }
    printf("{\"positiveIntelCases\":%u,\"rejectedCases\":%u,\"selectedLoopInstructions\":9,"
           "\"ownedReturnOnlyInIntelHarness\":true,\"wholeConstructorOracle\":false,\"gameplay\":false}\n",positive,rejected);
}
