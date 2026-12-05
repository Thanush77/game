/* Current original-title initializer versus Intel, including byte guards. */
#include "PreparedPE.h"
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define START UINT64_C(0x141636304)
#define RETURN UINT64_C(0x7ffd00000000)
#include "CapturedWordInitializerInputs.h"
int captured_word_initializer_execute(JNPreparedCPU *);
JNPreparedCPU jn_owned_native_input,jn_owned_native_output;
uint64_t jn_owned_host_rsp,jn_owned_native_entry,jn_owned_native_flags;
uint32_t jn_owned_initializer_host_mxcsr;
unsigned jn_owned_native_kind;
void jn_owned_initializer_enter(void),jn_owned_initializer_return(void);
_Static_assert(offsetof(JNPreparedCPU,reg)==0 && offsetof(JNPreparedCPU,xmm)==160 &&
               offsetof(JNPreparedCPU,mxcsr)==416 && offsetof(JNPreparedCPU,flags)==424,"assembly ABI");
static uint8_t *image;
static _Alignas(16) uint8_t stack_bytes[4096],object[4096];
static uint8_t live_code[15];
static uint64_t object_base,stopped_at,deny_execute_at,deny_write_at;
static size_t object_limit;
static unsigned stopped,done,executed,quota,executable,stack_read,output_write,object_read;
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
int jn_prepared_account(JNPreparedCPU *cpu,unsigned n) {
    (void)cpu;assert(n<=quota-executed);executed+=n;return 1;
}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *cpu,uint64_t at,unsigned n,const uint8_t *expected) {
    if(!executable || at==deny_execute_at)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,at);
    if(!contains(at,n,START,sizeof(live_code)) || memcmp(live_code+(size_t)(at-START),expected,n))
        return jn_prepared_stop(cpu,JN_PREPARED_CODE_CHANGED,at);
    return 1;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *cpu,uint64_t at,size_t n,int write) {
    if(stack_read && !write && contains(at,n,(uintptr_t)stack_bytes,sizeof(stack_bytes)))
        return stack_bytes+(at-(uintptr_t)stack_bytes);
    if(object_read && (!write || (output_write && cpu->ip!=deny_write_at)) && contains(at,n,object_base,object_limit))
        return (uint8_t *)(uintptr_t)at;
    (void)jn_prepared_stop(cpu,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_return(JNPreparedCPU *cpu) {
    uint8_t *p=jn_prepared_memory(cpu,cpu->reg[4],8,0);if(!p)return 0;
    uint64_t target;memcpy(&target,p,8);
    if(target!=RETURN)return jn_prepared_stop(cpu,JN_PREPARED_ABI,target);
    cpu->ip=target;cpu->reg[4]+=8;done=1;return 1;
}
static JNPreparedCPU setup(unsigned variant,unsigned offset,unsigned flags) {
    JNPreparedCPU cpu={0};
    for(unsigned i=0;i<16;i++) {
        cpu.reg[i]=UINT64_C(0xba11730000000000)+((uint64_t)variant<<32)+variant*37+i;
        for(unsigned j=0;j<16;j++)cpu.xmm[i][j]=(uint8_t)(i*17+j+variant);
    }
    for(unsigned i=0;i<sizeof(object);i++)object[i]=(uint8_t)(i*31+variant);
    cpu.ip=START;cpu.mxcsr=0x1f80|(variant&63);cpu.flags=0x202;cpu.x87_control=0x37f;
    const unsigned bits[]={1,4,16,64,128,2048};
    for(unsigned i=0;i<6;i++)if(flags&(1U<<i))cpu.flags|=bits[i];
    cpu.reg[4]=(uintptr_t)(stack_bytes+3072);memset(stack_bytes,0x53,sizeof(stack_bytes));
    uint64_t ret=RETURN;memcpy(stack_bytes+3072,&ret,8);
    cpu.reg[1]=object_base=(uintptr_t)(object+32+offset);object_limit=4;
    uint32_t input=(variant*UINT32_C(0x9e3779b9))^UINT32_C(0xffff0000);
    memcpy((void *)(uintptr_t)object_base,&input,4);
    memcpy(live_code,original_code,sizeof(live_code));
    stopped=done=executed=0;stopped_at=deny_execute_at=deny_write_at=0;quota=5;
    executable=stack_read=output_write=object_read=1;
    return cpu;
}
static void execute(JNPreparedCPU *cpu) {
    for(unsigned n=0;n<6 && !done && !stopped;n++)if(!captured_word_initializer_execute(cpu))break;
    assert(done || stopped);
}
static void compare_native(JNPreparedCPU before) {
    uint8_t old_stack[4096],expected_stack[4096],old_output[4096],expected_output[4096];
    memcpy(old_stack,stack_bytes,4096);memcpy(old_output,object,4096);
    uint64_t ret=(uintptr_t)jn_owned_initializer_return;memcpy(stack_bytes+3072,&ret,8);
    jn_owned_native_input=before;memset(&jn_owned_native_output,0,sizeof(jn_owned_native_output));
    jn_owned_native_kind=0;jn_owned_native_entry=(uintptr_t)image;
    uint32_t csr_before,csr_after;__asm__ volatile("stmxcsr %0":"=m"(csr_before));
    jn_owned_initializer_enter();__asm__ volatile("stmxcsr %0":"=m"(csr_after));assert(csr_before==csr_after);
    assert(jn_owned_native_kind==1);JNPreparedCPU expected=jn_owned_native_output;
    memcpy(expected_output,object,4096);memcpy(expected_stack,stack_bytes,4096);
    ret=RETURN;memcpy(expected_stack+3072,&ret,8);
    memcpy(stack_bytes,old_stack,4096);memcpy(object,old_output,4096);
    JNPreparedCPU actual=before;execute(&actual);
    assert(!stopped && done && executed==5 && actual.ip==RETURN);
    assert(!memcmp(actual.reg,expected.reg,sizeof(actual.reg)) && !memcmp(actual.xmm,expected.xmm,sizeof(actual.xmm)));
    /* The final OR defines arithmetic flags except AF, which Intel leaves undefined. */
    assert(((actual.flags^(uint32_t)jn_owned_native_flags)&~16U)==0 && actual.mxcsr==expected.mxcsr);
    assert(!memcmp(expected_output,object,4096) && !memcmp(expected_stack,stack_bytes,4096));
    uint32_t word;memcpy(&word,(const void *)(uintptr_t)object_base,4);
    assert(word==UINT32_C(0xfffcffff) && actual.reg[0]==UINT32_C(0xffffffff));
    assert(!memcmp(image,original_code,sizeof(original_code)));
    assert(actual.x87_control==before.x87_control && actual.gs_base==before.gs_base && actual.context==before.context);
    assert(actual.data==before.data && actual.aux==before.aux && actual.data_address==before.data_address && actual.aux_address==before.aux_address);
    assert(actual.data_bytes==before.data_bytes && actual.aux_bytes==before.aux_bytes);
}
int main(void) {
    size_t page=(size_t)sysconf(_SC_PAGESIZE);
    image=mmap(NULL,page,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(image!=MAP_FAILED);
    memcpy(image,original_code,sizeof(original_code));assert(!mprotect(image,page,PROT_READ|PROT_EXEC));
    unsigned cases=0,rejected=0;
    for(unsigned flags=0;flags<64;flags++)for(unsigned variant=0;variant<16;variant++)for(unsigned offset=0;offset<8;offset++) {
        compare_native(setup(variant,offset,flags));cases++;
    }
    JNPreparedCPU captured=setup(0,0,0);
    memcpy(captured.reg,captured_reg,sizeof(captured_reg));memcpy(captured.xmm,captured_xmm,sizeof(captured_xmm));
    captured.reg[1]=object_base;captured.reg[4]=(uintptr_t)(stack_bytes+3072);captured.flags=captured_flags;
    memcpy((void *)(uintptr_t)object_base,captured_object,4);compare_native(captured);cases++;
    for(unsigned mode=0;mode<21;mode++) {
        JNPreparedCPU cpu=setup(1,0,63);unsigned expected=JN_PREPARED_ACCESS,expected_count=0;
        if(mode==0)executable=0;
        else if(mode==1){memcpy(live_code,original_mapped_code,sizeof(live_code));expected=JN_PREPARED_CODE_CHANGED;}
        else if(mode==2){quota=0;expected=JN_PREPARED_BUDGET;}
        else if(mode==3)object_read=0;
        else if(mode==4)output_write=0;
        else if(mode==5)object_limit=3;
        else if(mode==6)cpu.reg[1]=0;
        else if(mode==7){stack_read=0;expected_count=4;}
        else if(mode==8){uint64_t bad=START+1;memcpy(stack_bytes+3072,&bad,8);expected=JN_PREPARED_ABI;expected_count=4;}
        else if(mode==9){live_code[3]^=1;expected=JN_PREPARED_CODE_CHANGED;expected_count=1;}
        else if(mode==10){live_code[11]^=1;expected=JN_PREPARED_CODE_CHANGED;expected_count=3;}
        else if(mode==11){live_code[14]^=1;expected=JN_PREPARED_CODE_CHANGED;expected_count=4;}
        else if(mode>=12 && mode<=15){quota=mode-11;expected=JN_PREPARED_BUDGET;expected_count=quota;}
        else if(mode==16){cpu.ip=START+15;expected=JN_PREPARED_UNSUPPORTED;}
        else if(mode==17)cpu.reg[1]=UINT64_MAX-1;
        else if(mode==18){deny_execute_at=START+3;expected_count=1;}
        else if(mode==19){deny_write_at=START+3;expected_count=1;}
        else{cpu.reg[4]=(uintptr_t)(stack_bytes+4093);expected_count=4;}
        JNPreparedCPU before=cpu;uint8_t before_object[4096];memcpy(before_object,object,4096);
        execute(&cpu);
        if(stopped!=expected || executed!=expected_count)fprintf(stderr,"mode=%u status=%u expected=%u executed=%u expected_count=%u ip=%llx stop=%llx\n",mode,stopped,expected,executed,expected_count,(unsigned long long)cpu.ip,(unsigned long long)stopped_at);
        assert(stopped==expected && !done && executed==expected_count);
        if(!expected_count)assert(!memcmp(cpu.reg,before.reg,sizeof(cpu.reg)) && !memcmp(object,before_object,sizeof(object)));
        assert(!memcmp(cpu.xmm,before.xmm,sizeof(cpu.xmm)) && cpu.mxcsr==before.mxcsr && cpu.reg[4]==before.reg[4]);
        rejected++;
    }
    assert(!munmap(image,page));
    printf("{\"originalIntelReturnCases\":%u,\"checkedRejections\":%u,\"originalInstructions\":5,\"gameplay\":false}\n",cases,rejected);
}
