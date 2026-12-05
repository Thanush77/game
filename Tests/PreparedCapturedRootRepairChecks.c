/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Original instruction bytes run on Intel; translated CPU state and memory
 * are independently modeled. Test-only RETs close one-instruction probes. */
#include "PreparedPE.h"
#include "CapturedRootRepairInputs.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define BASE UINT64_C(0x140000000)
#define RETURN_ADDRESS UINT64_C(0x7ffd00000000)
#define ROOT_ADDRESS UINT64_C(0x1419ae000)
#define DATA_ADDRESS UINT64_C(0x1419af000)
#define MOV_TARGET UINT64_C(0x142c52cb8)
int captured_root_repairs_execute(JNPreparedCPU *);
static uint8_t data[128],stack_bytes[128],value_bytes[8];
static unsigned done,reason,executed,quota,code_execute,readable,writable,stack_read;
static uint64_t terminal;
static unsigned active;
static uint64_t get(const void *p,unsigned n){uint64_t v=0;memcpy(&v,p,n);return v;}
static void put(void *p,uint64_t v,unsigned n){memcpy(p,&v,n);}
static int within(uint64_t at,size_t n,uint64_t lo,size_t size){return at>=lo&&at-lo<=size&&n<=size-(size_t)(at-lo);}
int jn_prepared_stop(JNPreparedCPU *c,unsigned why,uint64_t at){(void)c;(void)at;reason=why;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *c){(void)c;return done;}
int jn_prepared_budget(JNPreparedCPU *c,unsigned n){return executed<=quota&&n<=quota-executed?1:jn_prepared_stop(c,JN_PREPARED_BUDGET,c->ip);}
int jn_prepared_account(JNPreparedCPU *c,unsigned n){(void)c;assert(executed<=quota&&n<=quota-executed);executed+=n;return 1;}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *c,uint64_t at,unsigned n,const uint8_t *expected){
    if(!code_execute)return jn_prepared_stop(c,JN_PREPARED_ACCESS,at);
    for(unsigned i=0;i<4;i++)if(within(at,n,code_segments[i].address,code_segments[i].bytes)){
        if(memcmp(code_segments[i].data+(size_t)(at-code_segments[i].address),expected,n))return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
        return 1;
    }
    return jn_prepared_stop(c,JN_PREPARED_CODE_CHANGED,at);
}
uint8_t *jn_prepared_memory(JNPreparedCPU *c,uint64_t at,size_t n,int write){
    if(readable&&(!write||writable)&&within(at,n,DATA_ADDRESS,sizeof(data)))return data+(size_t)(at-DATA_ADDRESS);
    if(readable&&!write&&within(at,n,MOV_TARGET,sizeof(value_bytes)))return value_bytes+(size_t)(at-MOV_TARGET);
    if(stack_read&&!write&&within(at,n,(uintptr_t)stack_bytes,sizeof(stack_bytes)))return stack_bytes+(size_t)(at-(uintptr_t)stack_bytes);
    (void)jn_prepared_stop(c,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_return(JNPreparedCPU *c){
    uint8_t *p=jn_prepared_memory(c,c->reg[4],8,0);if(!p)return 0;
    c->ip=get(p,8);c->reg[4]+=8;if(c->ip==RETURN_ADDRESS)done=1;return 1;
}
static JNPreparedCPU setup(unsigned which,unsigned variant,unsigned flag){
    JNPreparedCPU c={0};
    for(unsigned i=0;i<16;i++){c.reg[i]=UINT64_C(0xfedcba9800000000)+variant*37+i;for(unsigned j=0;j<16;j++)c.xmm[i][j]=(uint8_t)(i*13+j+variant);}
    for(unsigned i=0;i<sizeof(data);i++)data[i]=(uint8_t)(i*17+variant*31);
    memset(stack_bytes,0x5a,sizeof(stack_bytes));put(stack_bytes+64,RETURN_ADDRESS,8);
    c.reg[4]=(uintptr_t)(stack_bytes+64);c.ip=code_segments[which].address;
    c.flags=flag?0xa47:0x202;c.mxcsr=0x1f80;c.x87_control=0x37f;c.gs_base=UINT64_C(0x7ffe00000000);
    put(value_bytes,UINT64_C(0xdeadbeef12345678)^variant,8);
    active=which;terminal=which<3?c.ip+code_segments[which].bytes:RETURN_ADDRESS;
    done=reason=executed=0;quota=1000;code_execute=readable=writable=stack_read=1;return c;
}
static int run(JNPreparedCPU *c){
    for(unsigned i=0;i<100&&!done;i++){
        if(!captured_root_repairs_execute(c))return 0;
        if(active<3&&c->ip==terminal){done=1;break;}
    }
    assert(done);return 1;
}
#if defined(__x86_64__)
static void native(void *entry,uint64_t before_rax,uint64_t before_rcx,uint64_t flags,uint64_t *after){
    uint64_t a,c,f;
    __asm__ volatile("pushq %6;popfq;movq %4,%%rax;movq %5,%%rcx;callq *%3;pushfq;popq %2"
        :"=&a"(a),"=&c"(c),"=&r"(f):"r"(entry),"r"(before_rax),"r"(before_rcx),"r"(flags):"memory","cc");
    after[0]=a;after[1]=c;after[2]=f;
}
#endif
int main(void){
    unsigned positives=0,rejected=0;
#if defined(__x86_64__)
    size_t bytes=0x2c54000;
    uint8_t *image=mmap(NULL,bytes,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(image!=MAP_FAILED);
    for(unsigned i=0;i<4;i++){
        size_t offset=(size_t)(code_segments[i].address-BASE);
        memcpy(image+offset,code_segments[i].data,code_segments[i].bytes);
        if(i<3)image[offset+code_segments[i].bytes]=0xc3;
    }
    assert(!mprotect(image,bytes,PROT_READ|PROT_EXEC));
    assert(!mprotect(image+0x19af000,4096,PROT_READ|PROT_WRITE));
    assert(!mprotect(image+0x2c52000,4096,PROT_READ|PROT_WRITE));
    for(unsigned which=0;which<4;which++)for(unsigned variant=0;variant<32;variant++)for(unsigned flag=0;flag<2;flag++){
        JNPreparedCPU c=setup(which,variant,flag),before=c,expected=c;
        uint8_t expected_data[sizeof(data)];memcpy(expected_data,data,sizeof(data));
        memcpy(image+0x19af000,data,sizeof(data));memcpy(image+0x2c52cb8,value_bytes,8);
        uint64_t hardware[3];native(image+(size_t)(c.ip-BASE),c.reg[0],c.reg[1],c.flags,hardware);
        if(which==0)expected.reg[0]=get(value_bytes,8);
        if(which==1)expected.reg[1]=UINT64_C(0x1419a78e4);
        if(which==2)expected.reg[1]=0;
        if(which==3){
            for(unsigned i=0;i<4;i++)put(expected_data+12+24*i,UINT32_MAX,4);
            expected.reg[0]=DATA_ADDRESS+108;expected.reg[1]=UINT32_MAX;
            expected.reg[4]+=8;
        }
        expected.ip=terminal;
        uint32_t defined=which==2?~UINT32_C(0x10):UINT32_MAX;
        if(which<2)expected.flags=before.flags;
        else if(which==2)expected.flags=(before.flags&~UINT32_C(0x8d5))|0x44;
        else expected.flags=(before.flags&~UINT32_C(0x8d5))|0x94;
        uint64_t hardware_rax=hardware[0],hardware_rcx=hardware[1];
        if(which==1)assert(hardware_rcx==(uintptr_t)image+0x19a78e4);
        else assert(hardware_rcx==expected.reg[1]);
        if(which==3)assert(hardware_rax==(uintptr_t)image+0x19af06c);
        else assert(hardware_rax==expected.reg[0]);
        assert(!memcmp(image+0x19af000,expected_data,sizeof(data)));
        assert(((uint32_t)hardware[2]&defined)==(expected.flags&defined));
        assert(run(&c)&&done&&!reason&&executed==(which==3?19U:1U));
        assert(!memcmp(c.reg,expected.reg,sizeof(c.reg))&&c.ip==expected.ip);
        assert((c.flags&defined)==(expected.flags&defined)&&!memcmp(data,expected_data,sizeof(data)));
        assert(!memcmp(c.xmm,before.xmm,sizeof(c.xmm))&&c.mxcsr==before.mxcsr&&c.x87_control==before.x87_control&&c.gs_base==before.gs_base);
        assert(get(stack_bytes+64,8)==RETURN_ADDRESS);positives++;
    }
    assert(!munmap(image,bytes));
#endif
    for(unsigned which=0;which<4;which++)for(unsigned mode=0;mode<5;mode++){
        JNPreparedCPU c=setup(which,9,1);unsigned why=JN_PREPARED_ACCESS;
        if(mode==0)code_execute=0;
        if(mode==1){code_segments[which].data[0]^=1;why=JN_PREPARED_CODE_CHANGED;}
        if(mode==2){quota=0;why=JN_PREPARED_BUDGET;}
        if(mode==3){c.ip=UINT64_MAX;why=JN_PREPARED_UNSUPPORTED;}
        if(mode==4){
            if(which==0)readable=0;
            else if(which==3)writable=0;
            else{quota=0;why=JN_PREPARED_BUDGET;}
        }
        int ok=run(&c);if(ok||done||reason!=why)fprintf(stderr,"reject %u/%u ok=%d reason=%u expected=%u\n",which,mode,ok,reason,why);
        assert(!ok&&!done&&reason==why);
        if(mode==1)code_segments[which].data[0]^=1;rejected++;
    }
    {JNPreparedCPU c=setup(3,9,1);stack_read=0;assert(!run(&c)&&!done&&reason==JN_PREPARED_ACCESS);rejected++;}
    {JNPreparedCPU c=setup(3,9,1);quota=18;assert(!run(&c)&&!done&&reason==JN_PREPARED_BUDGET);rejected++;}
    printf("{\"originalIntelAndOwnedModelCases\":%u,\"rejectedCases\":%u,\"originalBytes\":41,\"rootLoopIterations\":4,\"gameplay\":false}\n",positives,rejected);
}
