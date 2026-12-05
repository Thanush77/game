/* SPDX-License-Identifier: GPL-3.0-or-later */
/* The original complete companion-object constructor is compared with Intel. Its existing helper body remain guarded and are not stubbed. */
#include "PreparedPE.h"
#include "CapturedCompanionObjectInputs.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#if defined(__x86_64__)
#include <sys/mman.h>
#include <unistd.h>
#endif
int captured_companion_object_execute(JNPreparedCPU *);
#define RETURN_ADDRESS UINT64_C(0x7ffd00000000)
static _Alignas(16) uint8_t object[2336];
static _Alignas(16) uint8_t stack_bytes[1024];
static uint64_t stack_base;
static unsigned reason,done,executed,quota,executable,object_read,object_write,stack_read,stack_write;
static size_t object_limit;
static uint64_t get(const void *p,unsigned n){uint64_t v=0;memcpy(&v,p,n);return v;}
static void put(void *p,uint64_t v,unsigned n){memcpy(p,&v,n);}
int jn_prepared_stop(JNPreparedCPU *c,unsigned why,uint64_t at){(void)c;(void)at;reason=why;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return (int)done;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){return executed<=quota&&n<=quota-executed?1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){(void)c;assert(n<=quota-executed);executed+=n;return 1;}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
    if(!executable)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
    for(unsigned i=0;i<2;i++){
        uint64_t lo=code_segments[i].address;size_t size=code_segments[i].bytes;
        if(at>=lo&&at-lo<=size&&n<=size-(size_t)(at-lo)){
            if(memcmp(code_segments[i].data+(size_t)(at-lo),expected,n))return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
            return 1;
        }
    }
    return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
    uint64_t lo=(uintptr_t)(object+16);
    if(at>=lo&&at-lo<=object_limit&&n<=object_limit-(size_t)(at-lo)&&object_read&&(!write||object_write))return object+16+(size_t)(at-lo);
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
static JNPreparedCPU setup(unsigned offset,unsigned variant,unsigned flag){
    JNPreparedCPU c={0};
    for(unsigned i=0;i<16;i++){
        c.reg[i]=UINT64_C(0xabcd123400000000)+i;
        for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*13+j);
    }
    for(unsigned i=0;i<sizeof(object);i++)object[i]=(uint8_t)(i*17+variant*31);
    memset(stack_bytes,0x5a,sizeof(stack_bytes));
    c.reg[1]=(uintptr_t)(object+16+offset);c.reg[4]=(uintptr_t)(stack_bytes+648);
    put(stack_bytes+648,RETURN_ADDRESS,8);stack_base=(uintptr_t)stack_bytes;
    c.ip=OBJECT_CODE_ADDRESS;c.flags=flag?0xa47:0x202;
    c.mxcsr=0x1f80;c.x87_control=0x37f;c.gs_base=UINT64_C(0x7ffe00000000);
    reason=done=executed=0;quota=1000;
    executable=object_read=object_write=stack_read=stack_write=1;object_limit=2296;
    return c;
}
static int run(JNPreparedCPU *c){
    for(unsigned i=0;i<100&&!done;i++)if(!captured_companion_object_execute(c))return 0;
    assert(done);return 1;
}
static void model(unsigned offset){
    uint8_t *p=object+16+offset;
    put(p,UINT64_C(0x141b78720),8);
    put(p+8,0,8);put(p+16,0,8);put(p+24,0,8);
    put(p+1056,0,4);put(p+2088,0,4);put(p+2100,UINT32_MAX,4);
    put(p+2096,0,4);put(p+2112,0,8);put(p+2120,0,4);put(p+2128,0,1);
    put(p+2104,UINT32_C(0x03e00000),4);put(p+2108,7,1);put(p+2124,4,4);
    put(p+2178,0,1);put(p+2180,0,4);put(p+2184,0,8);put(p+2176,32,2);
    uint8_t *q=p+2192;
    put(q+8,0,4);put(q+12,0,4);q[16]=(uint8_t)((q[16]&0xfa)|2);
    put(q,UINT32_C(0x3f800000),4);put(q+4,UINT32_C(0x3f800000),4);
}
/* Independent final ADD RSP,32 flags. The initial control flags survive the
 * constructor/helper; the final ADD defines all six arithmetic flag bits. */
static uint32_t model_flags(uint32_t before,uint64_t entry_stack){
    uint64_t left=entry_stack-40,right=32,result=left+right;
    unsigned parity=0;for(unsigned bit=0;bit<8;bit++)parity^=(unsigned)(result>>bit)&1U;
    return (before&~UINT32_C(0x8d5))|(result<left)|((parity^1U)<<2)
        |((uint32_t)((left^right^result)&16))|((result==0)<<6)
        |((uint32_t)(result>>63)<<7)|((uint32_t)((~(left^right)&(left^result))>>63)<<11);
}
static JNPreparedCPU model_cpu(JNPreparedCPU before){
    JNPreparedCPU expected=before;
    expected.reg[0]=before.reg[1];expected.reg[1]=before.reg[1]+2192;
    expected.reg[4]=before.reg[4]+8;expected.ip=RETURN_ADDRESS;
    expected.flags=model_flags(before.flags,before.reg[4]);
    /* The last scalar block publishes one completed instruction. The final
     * POP/RET account through stack helpers without resetting this field. */
    expected.completed=1;
    return expected;
}
#if defined(__x86_64__)
static uint64_t native(void *entry,void *target,uint64_t flags,uint64_t *afterflags,uint64_t *entry_stack,uint64_t *afterrcx){
    uint64_t value,final_flags;
    __asm__ volatile("subq $32,%%rsp;leaq -8(%%rsp),%%rdx;movq %%rdx,(%5);pushq %4;popfq;"
                     "movq %3,%%rcx;callq *%2;pushfq;popq %1;movq %%rcx,(%6);addq $32,%%rsp"
        :"=&a"(value),"=&r"(final_flags):"r"(entry),"r"(target),"r"(flags),"r"(entry_stack),"r"(afterrcx):"rcx","rdx","memory","cc");
    *afterflags=final_flags;return value;
}
#endif
int main(void){
    unsigned positive=0,rejected=0;
#if defined(__x86_64__)
    const size_t image_bytes=0x129d000;
    uint8_t *image=mmap(NULL,image_bytes,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(image!=MAP_FAILED);
    for(unsigned i=0;i<2;i++)memcpy(image+(size_t)(code_segments[i].address-UINT64_C(0x140000000)),code_segments[i].data,code_segments[i].bytes);
    assert(!mprotect(image,image_bytes,PROT_READ|PROT_EXEC));void *code=image+0x333f10;
    for(unsigned offset=0;offset<16;offset++)for(unsigned variant=0;variant<16;variant++)for(unsigned flag=0;flag<2;flag++){
        JNPreparedCPU c=setup(offset,variant,flag);model(offset);
        uint8_t expected[sizeof(object)];memcpy(expected,object,sizeof(object));
        c=setup(offset,variant,flag);uint64_t hardware_flags,hardware_stack,hardware_rcx;
        assert(native(code,(void*)(uintptr_t)c.reg[1],c.flags,&hardware_flags,&hardware_stack,&hardware_rcx)==c.reg[1]);
        uint8_t *p=object+16+offset;
        /* The original RIP-relative LEA uses the relocated test image on Intel. */
        assert(get(p,8)==(uintptr_t)image+0x1b78720);put(p,UINT64_C(0x141b78720),8);
        assert(hardware_rcx==c.reg[1]+2192);
        assert(!memcmp(object,expected,sizeof(object)));
        c=setup(offset,variant,flag);stack_base=hardware_stack-648;c.reg[4]=hardware_stack;JNPreparedCPU before=c;
        uint8_t expected_stack[sizeof(stack_bytes)];memcpy(expected_stack,stack_bytes,sizeof(stack_bytes));
        put(expected_stack+640,before.reg[3],8);put(expected_stack+600,UINT64_C(0x140333fa0),8);
        assert(run(&c)&&done&&!reason&&executed==40&&c.ip==RETURN_ADDRESS);
        assert(!memcmp(object,expected,sizeof(object))&&!memcmp(stack_bytes,expected_stack,sizeof(stack_bytes)));
        assert(c.reg[0]==before.reg[1]&&c.reg[1]==before.reg[1]+2192&&c.reg[4]==before.reg[4]+8);
        assert(c.flags==(uint32_t)hardware_flags);
        JNPreparedCPU expected_cpu=model_cpu(before);
        assert(hardware_flags==expected_cpu.flags);
        /* Compare every CPU field rather than unspecified C structure padding. */
        assert(!memcmp(c.reg,expected_cpu.reg,sizeof(c.reg))&&c.ip==expected_cpu.ip
            &&c.data_address==expected_cpu.data_address&&c.aux_address==expected_cpu.aux_address
            &&c.gs_base==expected_cpu.gs_base&&!memcmp(c.xmm,expected_cpu.xmm,sizeof(c.xmm))
            &&c.mxcsr==expected_cpu.mxcsr&&c.x87_control==expected_cpu.x87_control
            &&c.flags==expected_cpu.flags&&c.data_bytes==expected_cpu.data_bytes
            &&c.aux_bytes==expected_cpu.aux_bytes&&c.completed==expected_cpu.completed
            &&c.data==expected_cpu.data&&c.aux==expected_cpu.aux&&c.context==expected_cpu.context);
        for(unsigned reg=2;reg<16;reg++)if(reg!=4)assert(c.reg[reg]==before.reg[reg]);
        assert(!memcmp(c.xmm,before.xmm,sizeof(c.xmm))&&c.mxcsr==before.mxcsr&&c.x87_control==before.x87_control&&c.gs_base==before.gs_base);
        positive++;
    }
    assert(!munmap(image,image_bytes));
#endif
    for(unsigned i=0;i<19;i++){
        JNPreparedCPU c=setup(3,9,1);unsigned why=JN_PREPARED_ACCESS;
        if(i==0)executable=0;
        if(i==1||i==2){code_segments[i-1].data[0]^=1;why=JN_PREPARED_CODE_CHANGED;}
        if(i==3){quota=0;why=JN_PREPARED_BUDGET;}
        if(i==4){quota=15;why=JN_PREPARED_BUDGET;}
        if(i==5)stack_write=0;if(i==6)stack_read=0;if(i==7)object_read=0;if(i==8)object_write=0;
        if(i==9)c.reg[1]=0;if(i==10)object_limit=2208;if(i==11)object_limit=1058;
        if(i==12)c.reg[1]=UINT64_MAX-24;if(i==13)c.reg[4]=0;
        if(i==14){c.ip=OBJECT_CODE_ADDRESS+153;why=JN_PREPARED_UNSUPPORTED;}
        if(i==15){quota=39;why=JN_PREPARED_BUDGET;}
        if(i==16||i==17){code_segments[0].data[i==16?130:152]^=1;why=JN_PREPARED_CODE_CHANGED;}
        if(i==18)object_limit=2199;
        int ok=run(&c);
        if(ok||done||reason!=why)fprintf(stderr,"reject %u ok=%d reason=%u expected=%u ip=%llx\n",i,ok,reason,why,(unsigned long long)c.ip);
        assert(!ok&&!done&&reason==why);
        if(i==1||i==2)code_segments[i-1].data[0]^=1;
        if(i==16||i==17)code_segments[0].data[i==16?130:152]^=1;
        assert(get(stack_bytes+648,8)==RETURN_ADDRESS);rejected++;
    }
    printf("{\"completeOriginalIntelAndOwnedModelCases\":%u,\"rejectedCases\":%u,\"originalInstructions\":40,\"originalBytes\":185,\"gameplay\":false}\n",positive,rejected);
}
