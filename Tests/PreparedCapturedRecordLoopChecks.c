/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Original slot loop; the Intel return and memory/guard plumbing are owned. */
#include "PreparedPE.h"
#include "CapturedRecordLoopInputs.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#if defined(__x86_64__)
#include <sys/mman.h>
#include <unistd.h>
#endif

int captured_record_loop_execute(JNPreparedCPU *);
static uint8_t object[512+32];
static unsigned reason,done,executed,quota,executable,object_write;
static size_t object_limit;
static uint64_t get(const void *p,unsigned n){uint64_t v=0;memcpy(&v,p,n);return v;}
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
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
    uint64_t lo=(uintptr_t)(object+8);
    if(at>=lo&&at-lo<=object_limit&&n<=object_limit-(size_t)(at-lo)&&(!write||object_write))return object+8+(size_t)(at-lo);
    (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
static JNPreparedCPU setup(unsigned offset,unsigned fill,uint32_t flags,unsigned count){
    JNPreparedCPU c={0};
    for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xabcd123400000000)+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*13+j);}
    memset(object,fill,sizeof(object));
    c.reg[0]=(uintptr_t)(object+8+offset+0x40);c.reg[2]=count;c.reg[8]=0;c.reg[9]=UINT32_MAX;
    c.ip=OBJECT_CODE_ADDRESS;c.flags=flags;c.mxcsr=0x1f80;c.x87_control=0x37f;
    reason=done=executed=0;quota=200;executable=object_write=1;object_limit=512;return c;
}
int captured_record_loop_finish(JNPreparedCPU *c){assert(c->ip==OBJECT_CODE_END);done=1;return 1;}
static int run(JNPreparedCPU *c){
    for(unsigned i=0;i<200&&!done;i++)if(!captured_record_loop_execute(c))return 0;
    assert(done);return 1;
}
#if defined(__x86_64__)
static void native(void *entry,void *target,uint64_t count,uint64_t flags,uint64_t out[3]) {
    uint64_t a,d,f;
    __asm__ volatile("subq $32,%%rsp;movq %4,%%rax;movq %5,%%rdx;movl $0,%%r8d;movl $-1,%%r9d;pushq %6;popfq;callq *%3;pushfq;popq %2;addq $32,%%rsp"
        : "=&a"(a),"=&d"(d),"=&r"(f)
        : "r"(entry),"r"(target),"r"(count),"r"(flags)
        : "r8","r9","memory","cc");
    out[0]=a;out[1]=d;out[2]=f;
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
    const unsigned counts[]={1,2,9,10};
    for(unsigned offset=0;offset<4;offset++)for(unsigned fill=0;fill<2;fill++)for(unsigned flag=0;flag<2;flag++)for(unsigned j=0;j<4;j++) {
        unsigned count=counts[j];uint32_t flags=flag?0xa47:0x202;uint64_t hardware[3];
        JNPreparedCPU c=setup(offset,fill?0xa5:0x00,flags,count),before=c;
        native(code,(void*)(uintptr_t)c.reg[0],count,flags,hardware);
        uint8_t expected[sizeof(object)];memcpy(expected,object,sizeof(object));
        for(unsigned i=0;i<count;i++){assert(get(expected+8+offset+0x40+8*i,4)==UINT32_MAX);assert(get(expected+8+offset+0x44+8*i,4)==0);}
        memset(object,fill?0xa5:0x00,sizeof(object));
        assert(run(&c)&&done&&!reason&&executed==5*count);
        assert(!memcmp(object,expected,sizeof(object)));
        assert(c.reg[0]==hardware[0]&&c.reg[2]==hardware[1]&&c.flags==(uint32_t)hardware[2]);
        assert(c.reg[0]==before.reg[0]+8*count&&c.reg[2]==0&&c.ip==OBJECT_CODE_END);
        for(unsigned reg=0;reg<16;reg++)if(reg!=0&&reg!=2)assert(c.reg[reg]==before.reg[reg]);
        assert(!memcmp(c.xmm,before.xmm,sizeof(c.xmm))&&c.mxcsr==before.mxcsr&&c.x87_control==before.x87_control);
        positive++;
    }
    assert(!munmap(code,page));
#endif
    for(unsigned i=0;i<9;i++){
        JNPreparedCPU c=setup(0,0xa5,0x247,10);unsigned expected=JN_PREPARED_ACCESS;
        if(i==0)c.reg[0]=0;
        if(i==1)object_limit=0;
        if(i==2)object_limit=0x44;
        if(i==3)object_limit=0x8f;
        if(i==4)object_write=0;
        if(i==5){quota=49;expected=JN_PREPARED_BUDGET;}
        if(i==6)executable=0;
        if(i==7){object_code[0]^=1;expected=JN_PREPARED_CODE_CHANGED;}
        if(i==8){quota=0;expected=JN_PREPARED_BUDGET;}
        assert(!run(&c)&&!done&&reason==expected);
        if(i==7)object_code[0]^=1;
        for(unsigned j=0;j<8;j++)assert(object[j]==0xa5);
        for(unsigned j=8+object_limit;j<sizeof(object);j++)assert(object[j]==0xa5);
        rejected++;
    }
    printf("{\"positiveIntelCases\":%u,\"rejectedCases\":%u,\"selectedLoopInstructions\":5,"
           "\"ownedReturnOnlyInIntelHarness\":true,\"wholeConstructorOracle\":false,\"gameplay\":false}\n",positive,rejected);
}
