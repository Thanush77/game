/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Original captured leaf selector versus Intel; no allocator/game model. */
#include "PreparedPE.h"
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define BASE UINT64_C(0x140000000)
#define START UINT64_C(0x14130f844)
#define RETURN UINT64_C(0x7ffd00000000)
#include "HashSelectorInputs.h"
int captured_hash_selector_execute(JNPreparedCPU *);
JNPreparedCPU jn_owned_native_input,jn_owned_native_output;
uint64_t jn_owned_host_rsp,jn_owned_native_entry,jn_owned_native_flags;
uint32_t jn_owned_initializer_host_mxcsr;
unsigned jn_owned_native_kind;
void jn_owned_initializer_enter(void),jn_owned_initializer_return(void);
_Static_assert(offsetof(JNPreparedCPU,xmm)==160 && offsetof(JNPreparedCPU,mxcsr)==416 && offsetof(JNPreparedCPU,flags)==424,"capture ABI");
static _Alignas(16) uint8_t stack_bytes[8192];
static unsigned reason,done,used,quota,executable,readable;
static uint64_t stale;
static void put(void *p,uint64_t v){memcpy(p,&v,8);}
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned why,uint64_t at){(void)cpu;(void)at;reason=why;return 0;}
int jn_prepared_has_exited(JNPreparedCPU *cpu){(void)cpu;return (int)done;}
int jn_prepared_budget(JNPreparedCPU *cpu,unsigned n){return used<=quota && n<=quota-used ? 1:jn_prepared_stop(cpu,JN_PREPARED_BUDGET,cpu->ip);}
int jn_prepared_account(JNPreparedCPU *cpu,unsigned n){(void)cpu;assert(used<=quota && n<=quota-used);used+=n;return 1;}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *cpu,uint64_t at,unsigned n,const uint8_t *bytes){
    if(!executable)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,at);
    if(at==stale || at<START || at-START>sizeof(original_code) || n>sizeof(original_code)-(size_t)(at-START) || memcmp(original_code+(size_t)(at-START),bytes,n))
        return jn_prepared_stop(cpu,JN_PREPARED_CODE_CHANGED,at);
    return 1;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *cpu,uint64_t at,size_t n,int write){
    uintptr_t base=(uintptr_t)stack_bytes;
    if(readable && !write && at>=base && at-base<=sizeof(stack_bytes) && n<=sizeof(stack_bytes)-(size_t)(at-base))return stack_bytes+(size_t)(at-base);
    jn_prepared_stop(cpu,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_return(JNPreparedCPU *cpu){
    uint8_t *p=jn_prepared_memory(cpu,cpu->reg[4],8,0);if(!p)return 0;
    uint64_t to;memcpy(&to,p,8);if(to!=RETURN)return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,to);
    cpu->reg[4]+=8;cpu->ip=to;done=1;return 1;
}
static JNPreparedCPU setup(unsigned value){
    JNPreparedCPU cpu={0};
    for(unsigned i=0;i<16;i++){
        cpu.reg[i]=UINT64_C(0x9ac3000000000000)+(uint64_t)value*65536+i;
        for(unsigned j=0;j<16;j++)cpu.xmm[i][j]=(uint8_t)(value+i*17+j);
    }
    cpu.ip=START;cpu.reg[1]=UINT64_C(0x8833000000000000)|value;
    cpu.reg[4]=(uintptr_t)(stack_bytes+6152);cpu.flags=value&1 ? 0xad7U:0x202U;
    cpu.mxcsr=0x1f80|(value&63);cpu.x87_control=0x37f;
    memset(stack_bytes,0x5a,sizeof(stack_bytes));put(stack_bytes+6152,RETURN);
    reason=done=used=0;quota=100;executable=readable=1;stale=0;return cpu;
}
int main(void){
    size_t image_bytes=64*1024*1024;
    uint8_t *image=mmap(NULL,image_bytes,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(image!=MAP_FAILED);
    memcpy(image+(START-BASE),original_code,sizeof(original_code));
    size_t page=(size_t)sysconf(_SC_PAGESIZE);assert(!mprotect(image,image_bytes,PROT_READ));
    assert(!mprotect(image+((START-BASE)&~(page-1)),page,PROT_READ|PROT_EXEC));
    for(unsigned v=0;v<65536;v++){
        JNPreparedCPU before=setup(v);
        put(stack_bytes+6152,(uintptr_t)jn_owned_initializer_return);
        jn_owned_native_input=before;memset(&jn_owned_native_output,0,sizeof(jn_owned_native_output));jn_owned_native_kind=0;
        jn_owned_native_entry=(uintptr_t)image+(START-BASE);jn_owned_initializer_enter();
        assert(jn_owned_native_kind==1);
        JNPreparedCPU expected=jn_owned_native_output;expected.flags=(uint32_t)jn_owned_native_flags;
        put(stack_bytes+6152,RETURN);JNPreparedCPU actual=before;assert(captured_hash_selector_execute(&actual));
        assert(done && !reason && actual.ip==RETURN);
        assert(!memcmp(actual.reg,expected.reg,sizeof(actual.reg)) && !memcmp(actual.xmm,expected.xmm,sizeof(actual.xmm)));
        unsigned mask=expected.reg[0] ? 0x8d5U:0x8c5U; /* XOR leaves AF undefined. */
        assert((actual.flags&mask)==(expected.flags&mask) && actual.mxcsr==expected.mxcsr);
        for(size_t i=0;i<sizeof(stack_bytes);i++){
            if(i>=6152 && i<6160)continue;
            assert(stack_bytes[i]==0x5a);
        }
    }
    for(unsigned v=0;v<6;v++){
        JNPreparedCPU cpu=setup(17);unsigned expected=JN_PREPARED_ACCESS;
        if(v==0)executable=0;
        if(v==1){stale=START;expected=JN_PREPARED_CODE_CHANGED;}
        if(v==2){quota=0;expected=JN_PREPARED_BUDGET;}
        if(v==3)readable=0;
        if(v==4){put(stack_bytes+6152,0x1234);expected=JN_PREPARED_CONTROL;}
        if(v==5){cpu.ip=START+1;expected=JN_PREPARED_UNSUPPORTED;}
        assert(!captured_hash_selector_execute(&cpu) && !done && reason==expected);
    }
    assert(!munmap(image,image_bytes));
    puts("{\"originalIntelSelectorCases\":65536,\"rejections\":6,\"wholeInsertionAlgorithmOracled\":false,\"gameplay\":false}");
}
