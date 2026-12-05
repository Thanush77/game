/* Original settings tail versus Intel with owned varied state. */
#include "PreparedPE.h"
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define BASE UINT64_C(0x140000000)
#define START UINT64_C(0x140505fff)
#define RETURN UINT64_C(0x7ffd00000000)
#define IMAGE_BYTES ((size_t)64*1024*1024)
#include "CapturedSettingsInputs.h"
int captured_settings_execute(JNPreparedCPU *);
JNPreparedCPU jn_owned_native_input,jn_owned_native_output;
uint64_t jn_owned_host_rsp,jn_owned_native_entry,jn_owned_native_flags;
uint32_t jn_owned_initializer_host_mxcsr;
unsigned jn_owned_native_kind;
#if defined(__x86_64__)
void jn_owned_initializer_enter(void),jn_owned_initializer_return(void);
#endif
_Static_assert(offsetof(JNPreparedCPU,reg)==0 && offsetof(JNPreparedCPU,xmm)==160 &&
               offsetof(JNPreparedCPU,mxcsr)==416 && offsetof(JNPreparedCPU,flags)==424,"assembly ABI");
static uint8_t *image;
static _Alignas(16) uint8_t stack_bytes[4096],object[4096];
static size_t object_limit;
static unsigned stopped,done,executed,quota,executable,stale,stack_read,output_write,data_read;
static uint64_t stopped_at;
static int contains(uint64_t at,size_t n,uint64_t base,size_t bytes) {
    return at>=base && at-base<=bytes && n<=bytes-(size_t)(at-base);
}
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned why,uint64_t target) {
    (void)cpu;stopped=why;stopped_at=target;return 0;
}
int jn_prepared_has_exited(JNPreparedCPU *cpu) { (void)cpu;return (int)done; }
int jn_prepared_budget(JNPreparedCPU *cpu,unsigned n) {
    return executed<=quota && n<=quota-executed ? 1:jn_prepared_stop(cpu,JN_PREPARED_BUDGET,cpu->ip);
}
int jn_prepared_account(JNPreparedCPU *cpu,unsigned n) { (void)cpu;assert(n<=quota-executed);executed+=n;return 1; }
int jn_prepared_instruction_guard_expected(JNPreparedCPU *cpu,uint64_t at,unsigned n,const uint8_t *expected) {
    if(!executable)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,at);
    if(stale || !contains(at,n,START,sizeof(original_code)) ||
       memcmp(original_code+(size_t)(at-START),expected,n))return jn_prepared_stop(cpu,JN_PREPARED_CODE_CHANGED,at);
    return 1;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *cpu,uint64_t at,size_t n,int write) {
    if(stack_read && !write && contains(at,n,(uintptr_t)stack_bytes,sizeof(stack_bytes)))return stack_bytes+(at-(uintptr_t)stack_bytes);
    if(output_write && write && contains(at,n,(uintptr_t)object,object_limit))return object+(at-(uintptr_t)object);
    if(data_read && !write)for(unsigned i=0;i<1;i++)if(contains(at,n,literal_addresses[i],16))return image+(at-BASE);
    (void)jn_prepared_stop(cpu,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_return(JNPreparedCPU *cpu) {
    uint8_t *p=jn_prepared_memory(cpu,cpu->reg[4],8,0);if(!p)return 0;
    memcpy(&cpu->ip,p,8);cpu->reg[4]+=8;
    assert(cpu->ip==RETURN);done=1;return 1;
}
static JNPreparedCPU setup(unsigned variant,unsigned sticky) {
    JNPreparedCPU cpu={0};
    for(unsigned i=0;i<16;i++) {
        cpu.reg[i]=UINT64_C(0xba11730000)+((uint64_t)variant<<32)+variant*37+i;
        for(unsigned j=0;j<16;j++)cpu.xmm[i][j]=(uint8_t)(i+j+variant);
    }
    const float values[]={0.0f,1.0f,2.0f,127.5f,254.9f,255.0f};
    for(unsigned i=0;i<4;i++) {
        float v=values[(variant+i)%6];memcpy(cpu.xmm[0]+i*4,&v,4);
        v=values[(variant/6+i)%6];memcpy(cpu.xmm[3]+i*4,&v,4);
    }
    memset(cpu.xmm[2],0,16);cpu.ip=START;cpu.mxcsr=0x1f80|sticky;cpu.flags=0x202;cpu.x87_control=0x37f;
    cpu.reg[4]=(uintptr_t)(stack_bytes+3072);memset(stack_bytes,0x53,sizeof(stack_bytes));
    uint64_t ret=RETURN;memcpy(stack_bytes+3072,&ret,8);
    memset(object,0xa5,sizeof(object));cpu.reg[1]=(uintptr_t)object;object_limit=1136;
    stopped=done=executed=stale=0;stopped_at=0;quota=95;
    executable=stack_read=output_write=data_read=1;
    return cpu;
}
static void execute(JNPreparedCPU *cpu) {
    for(unsigned n=0;n<96 && !done && !stopped;n++)if(!captured_settings_execute(cpu))break;
    assert(done || stopped);
}
#if defined(__x86_64__)
static void compare_native(JNPreparedCPU before) {
    uint8_t old_stack[4096],expected_stack[4096],old_output[4096],expected_output[4096];
    memcpy(old_stack,stack_bytes,4096);memcpy(old_output,object,4096);
    uint64_t ret=(uintptr_t)jn_owned_initializer_return;memcpy(stack_bytes+3072,&ret,8);
    jn_owned_native_input=before;memset(&jn_owned_native_output,0,sizeof(jn_owned_native_output));
    jn_owned_native_kind=0;jn_owned_native_entry=(uintptr_t)image+(START-BASE);
    uint32_t csr_before,csr_after;__asm__ volatile("stmxcsr %0":"=m"(csr_before));
    jn_owned_initializer_enter();__asm__ volatile("stmxcsr %0":"=m"(csr_after));assert(csr_before==csr_after);
    assert(jn_owned_native_kind==1);JNPreparedCPU expected=jn_owned_native_output;
    memcpy(expected_output,object,4096);memcpy(expected_stack,stack_bytes,4096);
    ret=RETURN;memcpy(expected_stack+3072,&ret,8);
    memcpy(stack_bytes,old_stack,4096);memcpy(object,old_output,4096);
    JNPreparedCPU actual=before;execute(&actual);
    assert(!stopped && done && executed==95 && actual.ip==RETURN);
    assert(!memcmp(actual.reg,expected.reg,sizeof(actual.reg)) && !memcmp(actual.xmm,expected.xmm,sizeof(actual.xmm)));
    /* Moves, bitwise vector XOR and shuffles preserve all integer flags. */
    assert(actual.flags==(uint32_t)jn_owned_native_flags && actual.mxcsr==expected.mxcsr);
    assert(!memcmp(expected_output,object,4096) && !memcmp(expected_stack,stack_bytes,4096));
    assert(!memcmp(image+(START-BASE),original_code,sizeof(original_code)));
    for(unsigned i=0;i<1;i++)assert(!memcmp(image+(literal_addresses[i]-BASE),literal_bytes[i],16));
    assert(actual.x87_control==before.x87_control && actual.gs_base==before.gs_base && actual.context==before.context);
    assert(actual.data==before.data && actual.aux==before.aux && actual.data_address==before.data_address && actual.aux_address==before.aux_address);
    assert(actual.data_bytes==before.data_bytes && actual.aux_bytes==before.aux_bytes);
    /* completed is JSNOW's last-block accounting, not a guest register. */
    assert(actual.completed==1);
}
#endif
int main(void) {
    image=mmap(NULL,IMAGE_BYTES,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(image!=MAP_FAILED);
    memcpy(image+(START-BASE),original_code,sizeof(original_code));
    for(unsigned i=0;i<1;i++)memcpy(image+(literal_addresses[i]-BASE),literal_bytes[i],16);
    assert(!mprotect(image,IMAGE_BYTES,PROT_READ));
    size_t page=(size_t)sysconf(_SC_PAGESIZE);
    size_t code_page=(START-BASE)&~(page-1);
    size_t code_end=(START-BASE+sizeof(original_code)+page-1)&~(page-1);
    assert(!mprotect(image+code_page,code_end-code_page,PROT_READ|PROT_EXEC));
    unsigned cases=0,rejected=0;
#if defined(__x86_64__)
    for(unsigned sticky=0;sticky<64;sticky++)for(unsigned variant=0;variant<36;variant++) {
        compare_native(setup(variant,sticky));cases++;
    }
    JNPreparedCPU actual=setup(0,0);memcpy(actual.xmm,captured_xmm,sizeof(captured_xmm));
    compare_native(actual);cases++;
#endif
    for(unsigned mode=0;mode<7;mode++) {
        JNPreparedCPU cpu=setup(1,0);unsigned expected;
        if(mode==0){executable=0;expected=JN_PREPARED_ACCESS;}
        else if(mode==1){stale=1;expected=JN_PREPARED_CODE_CHANGED;}
        else if(mode==2){quota=0;expected=JN_PREPARED_BUDGET;}
        else if(mode==3){object_limit=0x26f;expected=JN_PREPARED_ACCESS;}
        else if(mode==4){data_read=0;expected=JN_PREPARED_ACCESS;}
        else if(mode==5){output_write=0;expected=JN_PREPARED_ACCESS;}
        else{stack_read=0;expected=JN_PREPARED_ACCESS;}
        JNPreparedCPU before=cpu;execute(&cpu);assert(stopped==expected && !done);
        if(mode<4)assert(!executed && !memcmp(cpu.reg,before.reg,sizeof(cpu.reg)) && !memcmp(cpu.xmm,before.xmm,sizeof(cpu.xmm)) && cpu.mxcsr==before.mxcsr);
        /* The first of three stack restores is instruction 68, before RET. */
        if(mode==6)assert(executed==68 && cpu.reg[4]==before.reg[4]);
        rejected++;
    }
    assert(!munmap(image,IMAGE_BYTES));
    printf("{\"originalIntelReturnCases\":%u,\"checkedRejections\":%u,\"originalInstructions\":95,\"gameplay\":false}\n",cases,rejected);
}
