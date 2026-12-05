/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Exact captured32-record initializer/wrapper versus Intel, with owned varied
 * object bytes. Gaps, register/flag/vector state and stack must all agree. */
#include "PreparedPE.h"
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define BASE UINT64_C(0x140000000)
#define START UINT64_C(0x14049e7d0)
#define WRAPPER UINT64_C(0x14049e808)
#define UNKNOWN UINT64_C(0x1412d18d0)
#define SECOND_UNKNOWN UINT64_C(0x14001e60c)
#define RETURN UINT64_C(0x7ffd00000000)
#define IMAGE_BYTES ((size_t)64*1024*1024)
#include "CapturedRecordArrayInputs.h"

int captured_record_array_execute(JNPreparedCPU *);
JNPreparedCPU jn_owned_native_input,jn_owned_native_output;
uint64_t jn_owned_host_rsp,jn_owned_native_entry,jn_owned_native_flags;
uint32_t jn_owned_initializer_host_mxcsr;
unsigned jn_owned_native_kind;
#if defined(__x86_64__)
void jn_owned_initializer_enter(void),jn_owned_initializer_return(void),jn_owned_initializer_unknown(void);
#endif
_Static_assert(offsetof(JNPreparedCPU,reg)==0 && offsetof(JNPreparedCPU,xmm)==160 &&
               offsetof(JNPreparedCPU,mxcsr)==416 && offsetof(JNPreparedCPU,flags)==424,
               "Owned assembly CPU layout");

static _Alignas(16) uint8_t object[8192],input[16],stack_bytes[4096];
static uint8_t *image;
static unsigned reason,done,executed,quota,terminal_kind;
static unsigned executable,object_read,object_write,input_read,stack_read,stack_write;
static uint64_t stop_target,stale_address;
static size_t object_limit,input_limit;

static uint64_t get(const void *p,unsigned n) { uint64_t v=0;memcpy(&v,p,n);return v; }
static void put(void *p,uint64_t v,unsigned n) { memcpy(p,&v,n); }
static int contains(uint64_t at,size_t n,uint64_t low,size_t bytes) {
    return at>=low && at-low<=bytes && n<=bytes-(size_t)(at-low);
}
static uint64_t entry_stack(void) { return (uintptr_t)(stack_bytes+3080); }
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned why,uint64_t at) {
    (void)cpu;reason=why;stop_target=at;return 0;
}
int jn_prepared_has_exited(JNPreparedCPU *cpu) { (void)cpu;return (int)done; }
int jn_prepared_budget(JNPreparedCPU *cpu,unsigned n) {
    return executed<=quota && n<=quota-executed ? 1:jn_prepared_stop(cpu,JN_PREPARED_BUDGET,cpu->ip);
}
int jn_prepared_account(JNPreparedCPU *cpu,unsigned n) {
    (void)cpu;assert(executed<=quota && n<=quota-executed);executed+=n;return 1;
}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *cpu,uint64_t at,unsigned n,const uint8_t *expected) {
    if(!executable)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,at);
    if(stale_address==at)return jn_prepared_stop(cpu,JN_PREPARED_CODE_CHANGED,at);
    for(unsigned i=0;i<segment_count;i++)
        if(contains(at,n,segments[i].address,segments[i].bytes) &&
           !memcmp(segments[i].data+(size_t)(at-segments[i].address),expected,n))return 1;
    return jn_prepared_stop(cpu,JN_PREPARED_CODE_CHANGED,at);
}
uint8_t *jn_prepared_memory(JNPreparedCPU *cpu,uint64_t at,size_t n,int write) {
    if((write?object_write:object_read) && contains(at,n,(uintptr_t)object,object_limit))
        return object+(size_t)(at-(uintptr_t)object);
    if(input_read && !write && contains(at,n,(uintptr_t)input,input_limit))
        return input+(size_t)(at-(uintptr_t)input);
    if((write?stack_write:stack_read) && contains(at,n,(uintptr_t)stack_bytes,sizeof(stack_bytes)))
        return stack_bytes+(size_t)(at-(uintptr_t)stack_bytes);
    (void)jn_prepared_stop(cpu,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_push(JNPreparedCPU *cpu,uint64_t value) {
    if(cpu->reg[4]<8)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,cpu->reg[4]);
    uint8_t *p=jn_prepared_memory(cpu,cpu->reg[4]-8,8,1);if(!p)return 0;
    put(p,value,8);cpu->reg[4]-=8;return 1;
}
int jn_prepared_stack_pop(JNPreparedCPU *cpu,unsigned reg) {
    uint8_t *p=jn_prepared_memory(cpu,cpu->reg[4],8,0);if(!p)return 0;
    cpu->reg[reg]=get(p,8);cpu->reg[4]+=8;return 1;
}
int jn_prepared_stack_return(JNPreparedCPU *cpu) {
    uint8_t *p=jn_prepared_memory(cpu,cpu->reg[4],8,0);if(!p)return 0;
    cpu->ip=get(p,8);cpu->reg[4]+=8;
    if(cpu->ip==RETURN){done=1;terminal_kind=1;}return 1;
}
int jn_prepared_stack_call(JNPreparedCPU *cpu,uint64_t target,uint64_t next) {
    if(!jn_prepared_stack_push(cpu,next))return 0;
    cpu->ip=target;if(target==UNKNOWN || target==SECOND_UNKNOWN)terminal_kind=4;return 1;
}
int jn_prepared_indirect_call(JNPreparedCPU *cpu,uint64_t target,uint64_t next) {
    (void)next;return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,target);
}
static int run(JNPreparedCPU *cpu) {
    for(unsigned i=0;i<1000 && !done && !terminal_kind;i++)
        if(!captured_record_array_execute(cpu))return 0;
    assert(done || terminal_kind);return 1;
}
static void reset_execution(void) {
    reason=done=executed=terminal_kind=0;stop_target=stale_address=0;quota=1000;
    executable=object_read=object_write=input_read=stack_read=stack_write=1;
    object_limit=sizeof(object);input_limit=sizeof(input);
}
static JNPreparedCPU setup(unsigned variant,uint64_t entry) {
    JNPreparedCPU cpu={0};
    for(unsigned i=0;i<16;i++) {
        cpu.reg[i]=UINT64_C(0xab12340000000000)+(uint64_t)variant*0x1000+i;
        for(unsigned b=0;b<16;b++)cpu.xmm[i][b]=(uint8_t)(variant+i*7+b);
    }
    for(size_t i=0;i<sizeof(object);i++)object[i]=(uint8_t)(variant*19+i*13);
    memset(input,0x6c,sizeof(input));memset(stack_bytes,0x5a,sizeof(stack_bytes));
    cpu.ip=entry;cpu.reg[1]=(uintptr_t)object;cpu.reg[4]=entry_stack();
    put(stack_bytes+3080,RETURN,8);cpu.flags=variant&1 ? 0xa47:0x202;
    cpu.mxcsr=0x1f80|(variant&63);cpu.x87_control=0x37f;
    cpu.data_address=0x777;cpu.aux_address=0x999;cpu.gs_base=0x1234;
    reset_execution();return cpu;
}
static void unchanged_cpu(const JNPreparedCPU *a,const JNPreparedCPU *b) {
    assert(!memcmp(a->reg,b->reg,sizeof(a->reg)) && !memcmp(a->xmm,b->xmm,sizeof(a->xmm)));
    assert(a->ip==b->ip && a->flags==b->flags && a->mxcsr==b->mxcsr && a->x87_control==b->x87_control);
    assert(a->gs_base==b->gs_base && a->data_address==b->data_address && a->aux_address==b->aux_address);
    assert(a->data_bytes==b->data_bytes && a->aux_bytes==b->aux_bytes && a->completed==b->completed);
    assert(a->data==b->data && a->aux==b->aux && a->context==b->context);
}
#if defined(__x86_64__)
static uint64_t normalized(uint64_t value) {
    if(contains(value,0,(uintptr_t)image,IMAGE_BYTES))return BASE+value-(uintptr_t)image;
    if(value==(uintptr_t)jn_owned_initializer_return)return RETURN;
    return value;
}
static uint64_t native_address(uint64_t value) {
    if(contains(value,0,BASE,IMAGE_BYTES))return (uintptr_t)image+(value-BASE);
    if(value==RETURN)return (uintptr_t)jn_owned_initializer_return;
    return value;
}
static void native_run(JNPreparedCPU cpu) {
    for(unsigned i=0;i<16;i++)cpu.reg[i]=native_address(cpu.reg[i]);
    for(unsigned i=0;i+8<=sizeof(stack_bytes);i+=8)put(stack_bytes+i,native_address(get(stack_bytes+i,8)),8);
    jn_owned_native_input=cpu;memset(&jn_owned_native_output,0,sizeof(jn_owned_native_output));jn_owned_native_kind=0;
    jn_owned_native_entry=(uintptr_t)image+(cpu.ip-BASE);jn_owned_initializer_enter();
    assert(jn_owned_native_kind);jn_owned_native_output.flags=(uint32_t)jn_owned_native_flags;
}
static unsigned compare_native(JNPreparedCPU before,unsigned expected_kind,unsigned expected_units,
                               uint64_t expected_handoff,JNPreparedCPU *observed_output) {
    uint8_t old_stack[sizeof(stack_bytes)],native_stack[sizeof(stack_bytes)];
    uint8_t old_object[sizeof(object)],native_object[sizeof(object)],old_input[sizeof(input)];
    memcpy(old_stack,stack_bytes,sizeof(stack_bytes));memcpy(old_object,object,sizeof(object));memcpy(old_input,input,sizeof(input));
    uint32_t host_before,host_after;__asm__ volatile("stmxcsr %0":"=m"(host_before));
    native_run(before);__asm__ volatile("stmxcsr %0":"=m"(host_after));assert(host_before==host_after);
    JNPreparedCPU expected=jn_owned_native_output;assert(jn_owned_native_kind==expected_kind);
    memcpy(native_stack,stack_bytes,sizeof(stack_bytes));memcpy(native_object,object,sizeof(object));
    assert(!memcmp(input,old_input,sizeof(input)));
    for(unsigned i=0;i+8<=sizeof(stack_bytes);i+=8)put(native_stack+i,normalized(get(native_stack+i,8)),8);
    memcpy(stack_bytes,old_stack,sizeof(stack_bytes));memcpy(object,old_object,sizeof(object));
    reset_execution();JNPreparedCPU actual=before;assert(run(&actual) && !reason && terminal_kind==expected_kind);
    for(unsigned i=0;i<16;i++) {
        if(actual.reg[i]!=normalized(expected.reg[i]))fprintf(stderr,"reg%u actual=%llx expected=%llx entry=%llx\n",i,(unsigned long long)actual.reg[i],(unsigned long long)normalized(expected.reg[i]),(unsigned long long)before.ip);
        assert(actual.reg[i]==normalized(expected.reg[i]));
    }
    /* Handoffs follow TEST or XOR: Intel leaves AF undefined. The complete
     * return path ends with ADD RSP and defines every compared flag. */
    uint32_t defined_flags=expected_kind==1 ? UINT32_MAX:~UINT32_C(0x10);
    assert((actual.flags&defined_flags)==(expected.flags&defined_flags) && actual.mxcsr==expected.mxcsr);
    assert(!memcmp(actual.xmm,expected.xmm,sizeof(actual.xmm)));
    assert(!memcmp(stack_bytes,native_stack,sizeof(stack_bytes)) && !memcmp(object,native_object,sizeof(object)));
    assert(!memcmp(input,old_input,sizeof(input)));
    assert(actual.x87_control==before.x87_control && actual.gs_base==before.gs_base &&
           actual.data_address==before.data_address && actual.aux_address==before.aux_address &&
           actual.data==before.data && actual.aux==before.aux && actual.context==before.context &&
           actual.data_bytes==before.data_bytes && actual.aux_bytes==before.aux_bytes);
    assert(expected_kind==1 ? actual.ip==RETURN:actual.ip==expected_handoff);
    assert(done==(expected_kind==1));
    if(expected_units)assert(executed==expected_units);
    if(expected_kind==1)assert(actual.reg[4]==entry_stack()+8);
    if(observed_output)*observed_output=actual;
    return executed;
}
static void set_page_permission(uint64_t at,unsigned permission) {
    size_t page=(size_t)sysconf(_SC_PAGESIZE);uint64_t offset=at-BASE;
    assert(!(page&(page-1)) && offset<IMAGE_BYTES);
    assert(!mprotect(image+(offset&~(uint64_t)(page-1)),page,(int)permission));
}
#endif

int main(void) {
    unsigned complete=0,rejected=0;
    image=mmap(NULL,IMAGE_BYTES,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(image!=MAP_FAILED);
    assert(segment_count==2 && segments[0].address==START && segments[0].bytes==56);
    assert(segments[1].address==WRAPPER && segments[1].bytes==79);
    for(unsigned i=0;i<segment_count;i++)memcpy(image+(segments[i].address-BASE),segments[i].data,segments[i].bytes);
#if defined(__x86_64__)
    assert(!mprotect(image,IMAGE_BYTES,PROT_READ));set_page_permission(START,PROT_READ|PROT_EXEC);
    const uint64_t entries[]={START,WRAPPER};const unsigned units[]={293,311};
    for(unsigned variant=0;variant<256;variant++)for(unsigned entry=0;entry<2;entry++) {
        JNPreparedCPU cpu=setup(variant,entries[entry]);
        compare_native(cpu,1,units[entry],0,NULL);complete++;
        for(unsigned record=0;record<32;record++) {
            unsigned at=16+record*156;
            assert(get(object+at+12,4)==UINT32_MAX && get(object+at-8,8)==0 && get(object+at,8)==0);
            assert(get(object+at+8,4)==0 && get(object+at+16,2)==0 && object[at+81]==0);
        }
        assert(!object[5000]);
        if(entry) {
            assert(get(object+5044,4)==UINT32_MAX && get(object+5052,4)==UINT32_MAX && get(object+5056,4)==UINT32_MAX);
            assert(get(object+5076,4)==0 && get(object+5040,4)==0 && get(object+5048,4)==0);
            assert(!object[5008] && !object[5080] && get(object+5084,4)==0);
        }
    }
#endif
    for(unsigned entry=0;entry<2;entry++)for(unsigned n=0;n<10;n++) {
        JNPreparedCPU cpu=setup(7,entry?WRAPPER:START);unsigned expected=JN_PREPARED_ACCESS;
        if(n==0)executable=0;
        if(n==1){stale_address=cpu.ip;expected=JN_PREPARED_CODE_CHANGED;}
        if(n==2){quota=0;expected=JN_PREPARED_BUDGET;}
        if(n==3)stack_read=0;
        if(n==4){if(entry)stack_write=0;else object_write=0;}
        if(n==5)object_write=0;
        if(n==6)object_limit=entry?5079:4999;
        if(n==7){stale_address=START+12;expected=JN_PREPARED_CODE_CHANGED;}
        if(n==8){quota=17;expected=JN_PREPARED_BUDGET;}
        if(n==9)object_limit=16;
        JNPreparedCPU before=cpu;uint8_t old_object[sizeof(object)],old_stack[sizeof(stack_bytes)];
        memcpy(old_object,object,sizeof(object));memcpy(old_stack,stack_bytes,sizeof(stack_bytes));
        int ok=run(&cpu);
        if(ok || done || reason!=expected)fprintf(stderr,"entry%u rejection%u success=%d reason=%u expected=%u ip=%llx\n",entry,n,ok,reason,expected,(unsigned long long)cpu.ip);
        assert(!ok && !done && reason==expected);
        if(n<=2) {
            unchanged_cpu(&cpu,&before);assert(!executed);
            assert(!memcmp(old_object,object,sizeof(object)) && !memcmp(old_stack,stack_bytes,sizeof(stack_bytes)));
        }
        rejected++;
    }
    assert(!munmap(image,IMAGE_BYTES));
    printf("{\"originalIntelCompleteReturnCases\":%u,\"rejectedCheckedCases\":%u,"
           "\"firstRoutineInstructions\":293,\"wrapperPlusFirstInstructions\":311,"
           "\"originalBodies\":2,\"originalInstructions\":32,\"originalBytes\":135,"
           "\"wholeObjectGapsGeneralRegistersXMMFlagsMXCSRAndStackCompared\":true,"
           "\"unknownGameReturnsInvented\":false,\"gameplay\":false}\n",complete,rejected);
    return 0;
}
