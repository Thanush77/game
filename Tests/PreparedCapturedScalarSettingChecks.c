/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Original instruction bytes in a relocated, private owned test image.
 * Indirect targets are handoffs only; no synthetic game callee returns. */
#include "PreparedPE.h"
#include "CapturedScalarSettingInputs.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define BASE UINT64_C(0x140000000)
#define RETURN_ADDRESS UINT64_C(0x7ffd00000000)
#define HANDOFF UINT64_C(0x7ffc00000000)
#define IMAGE_BYTES (48U*1024U*1024U)
int captured_scalar_setting_execute(JNPreparedCPU *);
static uint8_t *image;
static uint8_t object[160],stack_bytes[512];
static uint64_t stack_base;
static unsigned reason,done,executed,quota,code_execute,object_write,global_write,read_globals,stack_write,stack_read;
static uint64_t load(const void *p,unsigned n){uint64_t v=0;memcpy(&v,p,n);return v;}
static void store(void *p,uint64_t v,unsigned n){memcpy(p,&v,n);}
static int contains(uint64_t at,size_t n,uint64_t lo,size_t size){return at>=lo&&at-lo<=size&&n<=size-(size_t)(at-lo);}
int jn_prepared_stop(JNPreparedCPU *c,unsigned why,uint64_t at){(void)c;(void)at;reason=why;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return done;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){return executed<=quota&&n<=quota-executed?1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){(void)c;assert(executed<=quota&&n<=quota-executed);executed+=n;return 1;}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
    if(!code_execute)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
    for(unsigned i=0;i<3;i++)if(contains(at,n,code_segments[i].address,code_segments[i].bytes))
        return !memcmp(code_segments[i].data+(size_t)(at-code_segments[i].address),expected,n)?1:jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
    return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
    if(contains(at,n,(uintptr_t)object,sizeof(object))&&(!write||object_write))return object+(size_t)(at-(uintptr_t)object);
    if(contains(at,n,stack_base,sizeof(stack_bytes))&&(write?stack_write:stack_read))return stack_bytes+(size_t)(at-stack_base);
    if(contains(at,n,BASE+0x1e74900,0x200)&&(write?global_write:read_globals))return image+(size_t)(at-BASE);
    if(!write&&(contains(at,n,BASE+0x19c4e78,4)||contains(at,n,BASE+0x19c4e98,4)||contains(at,n,BASE+0x2c528b0,40)))return image+(size_t)(at-BASE);
    (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
static int push(JNPreparedCPU *c,uint64_t v){if(c->reg[4]<8)return jn_prepared_stop(c,JN_PREPARED_ACCESS,c->reg[4]);uint8_t *p=jn_prepared_memory(c,c->reg[4]-8,8,1);if(!p)return 0;store(p,v,8);c->reg[4]-=8;return 1;}
int jn_prepared_stack_push(JNPreparedCPU *c,uint64_t v){return push(c,v);}
int jn_prepared_stack_pop(JNPreparedCPU *c,unsigned reg){uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;c->reg[reg]=load(p,8);c->reg[4]+=8;return 1;}
int jn_prepared_stack_return(JNPreparedCPU *c){uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;c->ip=load(p,8);c->reg[4]+=8;if(c->ip==RETURN_ADDRESS)done=1;return 1;}
int jn_prepared_stack_call(JNPreparedCPU *c,uint64_t target,uint64_t returned){if(!push(c,returned))return 0;c->ip=target;return 1;}
int jn_prepared_indirect_call(JNPreparedCPU *c,uint64_t target,uint64_t returned){assert(target==HANDOFF);return jn_prepared_stack_call(c,target,returned);}
int jn_prepared_indirect_jump(JNPreparedCPU *c,uint64_t target){assert(target==HANDOFF);c->ip=target;return 1;}
static JNPreparedCPU setup(unsigned selection,unsigned unchanged,unsigned variant){
    JNPreparedCPU c={0};for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xabcdef1200000000)+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*11+j);}
    memset(object,0x5a,sizeof(object));memset(stack_bytes,0x69,sizeof(stack_bytes));memset(image+0x1e74900,0x3c,0x200);
    uint32_t bits=selection?0x3dcccccd:0x3f800000;store(object,unchanged?bits:0,4);store(object+40,0,4);
    const uint32_t inputs[4]={0x40000000,0xbf800000,0x40800000,0x3e800000};
    for(unsigned i=0;i<4;i++)store(image+0x1e749f8+4*i,inputs[(i+variant)%4],4);
    for(unsigned i=0;i<5;i++)store(image+0x2c528b0+8*i,UINT64_C(0x123456789abc0000)+i+variant*16,8);
    store(image+0x19c4e78,0x3dcccccd,4);store(image+0x19c4e98,0x3f800000,4);
    c.reg[1]=(uintptr_t)object;c.reg[2]=selection;c.reg[4]=(uintptr_t)(stack_bytes+264);stack_base=(uintptr_t)stack_bytes;
    store(stack_bytes+264,RETURN_ADDRESS,8);c.ip=BASE+0x19f2a4;c.flags=variant&1?0xa47:0x202;c.mxcsr=0x1f80;c.x87_control=0x37f;
    reason=done=executed=0;quota=1000;code_execute=object_write=global_write=read_globals=stack_write=stack_read=1;return c;
}
static int run(JNPreparedCPU *c){for(unsigned i=0;i<100&&!done&&c->ip!=HANDOFF;i++)if(!captured_scalar_setting_execute(c))return 0;assert(done||c->ip==HANDOFF);return 1;}
#if defined(__x86_64__)
typedef struct{uint64_t rax,rcx,rdx,flags,sp;uint32_t mxcsr;uint8_t xmm[3][16];} NativeOutput;
static NativeOutput native(void *entry,JNPreparedCPU *c){
    NativeOutput out={0};uint64_t pointer=c->reg[1],arg=c->reg[2];uint32_t saved;
    __asm__ volatile("stmxcsr %0":"=m"(saved));__asm__ volatile("ldmxcsr %0"::"m"(c->mxcsr));
    __asm__ volatile("movdqu 0(%[x]),%%xmm0;movdqu 16(%[x]),%%xmm1;movdqu 32(%[x]),%%xmm2;"
        "subq $32,%%rsp;leaq -8(%%rsp),%%rax;movq %%rax,32(%%rdi);pushq %[flags];popfq;callq *%%rsi;"
        "movq %%rax,0(%%rdi);movq %%rcx,8(%%rdi);movq %%rdx,16(%%rdi);pushfq;popq %%rax;movq %%rax,24(%%rdi);"
        "stmxcsr 40(%%rdi);movdqu %%xmm0,44(%%rdi);movdqu %%xmm1,60(%%rdi);movdqu %%xmm2,76(%%rdi);addq $32,%%rsp"
        : "+c"(pointer),"+d"(arg):"D"(&out),"S"(entry),[x]"r"(c->xmm),[flags]"r"((uint64_t)c->flags)
        : "rax","r8","xmm0","xmm1","xmm2","memory","cc");
    __asm__ volatile("ldmxcsr %0"::"m"(saved));return out;
}
#endif
int main(void){
    image=mmap(NULL,IMAGE_BYTES,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(image!=MAP_FAILED);
    size_t page=(size_t)sysconf(_SC_PAGESIZE);assert(page==4096);
    for(unsigned i=0;i<3;i++){
        memcpy(image+(size_t)(code_segments[i].address-BASE),code_segments[i].data,code_segments[i].bytes);
        assert(!mprotect(image+((code_segments[i].address-BASE)&~UINT64_C(4095)),page,PROT_READ|PROT_EXEC));
    }
    unsigned positive=0,handoffs=0,rejected=0;
#if defined(__x86_64__)
    for(unsigned selection=0;selection<2;selection++)for(unsigned same=0;same<2;same++)for(unsigned variant=0;variant<16;variant++){
        JNPreparedCPU c=setup(selection,same,variant);NativeOutput hw=native(image+0x19f2a4,&c);
        uint8_t expected_object[sizeof(object)],expected_globals[512];memcpy(expected_object,object,sizeof(object));memcpy(expected_globals,image+0x1e74900,512);
        c=setup(selection,same,variant);stack_base=hw.sp-264;c.reg[4]=hw.sp;JNPreparedCPU before=c;
        assert(run(&c)&&done&&!reason&&c.ip==RETURN_ADDRESS&&c.reg[4]==before.reg[4]+8);
        assert(!memcmp(object,expected_object,sizeof(object))&&!memcmp(image+0x1e74900,expected_globals,512));
        assert(c.reg[0]==hw.rax&&c.reg[1]==hw.rcx&&c.reg[2]==hw.rdx&&c.flags==(uint32_t)hw.flags&&c.mxcsr==hw.mxcsr);
        assert(!memcmp(c.xmm,hw.xmm,sizeof(hw.xmm)));
        for(unsigned i=3;i<16;i++)if(i!=4)assert(c.reg[i]==(i==8&&same?0:before.reg[i]));
        for(unsigned i=3;i<16;i++)assert(!memcmp(c.xmm[i],before.xmm[i],16));
        assert(load(stack_bytes+256,8)==before.reg[3]&&load(stack_bytes+264,8)==RETURN_ADDRESS);positive++;
    }
#endif
    for(unsigned tag=1;tag<=4;tag++)for(unsigned nonnull=0;nonnull<2;nonnull++){
        JNPreparedCPU c=setup(0,1,0);store(object+40,tag,4);store(object+8,nonnull?UINT64_C(0xfeedface):0,8);
        store(object+16,HANDOFF,8);store(object+32,UINT64_C(0xabcdef),8);
        assert(run(&c)&&!done&&!reason&&c.ip==HANDOFF);assert(c.reg[0]==(uintptr_t)(object+8));handoffs++;
    }
    for(unsigned index=0;index<10;index++){
        JNPreparedCPU c=setup(0,0,0);unsigned why=JN_PREPARED_ACCESS;
        if(index==0)code_execute=0;
        if(index==1){code_segments[0].data[0]^=1;why=JN_PREPARED_CODE_CHANGED;}
        if(index==2){quota=0;why=JN_PREPARED_BUDGET;}
        if(index==3)stack_write=0;if(index==4)stack_read=0;if(index==5)object_write=0;
        if(index==6)read_globals=0;if(index==7)global_write=0;
        if(index==8){store(object,0x7fc00000,4);why=JN_PREPARED_UNSUPPORTED;}
        if(index==9){c.mxcsr=0x3f80;why=JN_PREPARED_UNSUPPORTED;}
        assert(!run(&c)&&!done&&reason==why);if(index==1)code_segments[0].data[0]^=1;rejected++;
    }
    assert(!munmap(image,IMAGE_BYTES));
    printf("{\"originalInstructions\":87,\"intelCompleteWrapperCases\":%u,\"boundedIndirectHandoffs\":%u,\"rejectedCases\":%u,\"realGameExecuted\":false}\n",positive,handoffs,rejected);return 0;
}
