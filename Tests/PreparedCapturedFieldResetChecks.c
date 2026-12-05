/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Byte-exact reached field reset on Intel versus generated C. Unknown helper
 * entries are nonreturning owned observation gates, never fake game returns.
 * Every scalar is copied bit-exactly, including the actual captured value1. */
#include "PreparedPE.h"
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define BASE UINT64_C(0x140000000)
#define START UINT64_C(0x14035d0c4)
#define UNKNOWN UINT64_C(0x1412d18d0)
#define SECOND_UNKNOWN UINT64_C(0x14001e60c)
#define RETURN UINT64_C(0x7ffd00000000)
#define IMAGE_BYTES ((size_t)64*1024*1024)
#include "CapturedFieldResetInputs.h"

int captured_field_reset_execute(JNPreparedCPU *);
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

static _Alignas(16) uint8_t object[256],input[16],stack_bytes[4096];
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
    for(unsigned i=0;i<256 && !done && !terminal_kind;i++)
        if(!captured_field_reset_execute(cpu))return 0;
    assert(done || terminal_kind);return 1;
}
static void reset_execution(void) {
    reason=done=executed=terminal_kind=0;stop_target=stale_address=0;quota=1000;
    executable=object_read=object_write=input_read=stack_read=stack_write=1;
    object_limit=sizeof(object);input_limit=sizeof(input);
}
static JNPreparedCPU setup(unsigned variant,uint32_t float_bits) {
    JNPreparedCPU cpu={0};
    for(unsigned i=0;i<16;i++) {
        cpu.reg[i]=UINT64_C(0xab12340000000000)+(uint64_t)variant*0x1000+i;
        for(unsigned b=0;b<16;b++)cpu.xmm[i][b]=(uint8_t)(variant+i*7+b);
    }
    memset(object,(int)(variant*19),sizeof(object));memset(input,0x6c,sizeof(input));
    memset(stack_bytes,0x5a,sizeof(stack_bytes));
    const unsigned pointer_offsets[]={0x20,0x28,0x30,0x38,0x40,0x48};
    for(unsigned i=0;i<6;i++)put(object+pointer_offsets[i],0,8);
    cpu.ip=START;cpu.reg[1]=(uintptr_t)object;cpu.reg[4]=entry_stack();
    put(stack_bytes+3080,RETURN,8);put(stack_bytes+3080-44,float_bits,4);
    cpu.flags=variant&1 ? 0xa47:0x202;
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
    unsigned complete=0,handoffs=0,rejected=0;unsigned units=0;
    image=mmap(NULL,IMAGE_BYTES,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(image!=MAP_FAILED);
    assert(segment_count==1 && segments[0].address==START && segments[0].bytes==252);
    memcpy(image+(START-BASE),segments[0].data,segments[0].bytes);
#if defined(__x86_64__)
    const uint64_t gates[]={UNKNOWN,SECOND_UNKNOWN};
    for(unsigned i=0;i<2;i++) {
        uint8_t *gate=image+(gates[i]-BASE);gate[0]=0xff;gate[1]=0x25;memset(gate+2,0,4);
        put(gate+6,(uintptr_t)jn_owned_initializer_unknown,8);
    }
    assert(!mprotect(image,IMAGE_BYTES,PROT_READ));
    set_page_permission(START,PROT_READ|PROT_EXEC);
    for(unsigned i=0;i<2;i++)set_page_permission(gates[i],PROT_READ|PROT_EXEC);
    const uint32_t floats[]={0,1,0x3f800000,0xbf800000,0x7fc12345,0x7f800001,0x80000000,0xffffffff};
    const unsigned pointer_offsets[]={0x20,0x28,0x30,0x38,0x40,0x48};
    const unsigned handoff_units[]={39,64,26,51,29,54};
    for(unsigned variant=0;variant<256;variant++) {
        JNPreparedCPU cpu=setup(variant,floats[variant%8]);
        if(!variant)memset(object,0,sizeof(object));
        unsigned count=compare_native(cpu,1,83,0,NULL);if(!units)units=count;assert(count==units);complete++;
        assert(get(object+0x0c,4)==floats[variant%8] && get(object+0x1c,4)==floats[variant%8]);
        for(unsigned which=0;which<6;which++) {
            cpu=setup(variant,floats[(variant+which)%8]);
            put(object+pointer_offsets[which],UINT64_C(0x1234567890),8);
            uint64_t target=which<2 ? SECOND_UNKNOWN:UNKNOWN;
            JNPreparedCPU observed;compare_native(cpu,4,handoff_units[which],target,&observed);
            /* The original gate does not execute either helper. Verify the
             * exact edge/argument/stack contract as well as all Intel state. */
            assert(observed.ip==target && observed.reg[1]==UINT64_C(0x1234567890));
            assert(observed.reg[2]==(which<2 ? (uintptr_t)object+pointer_offsets[which]:0));
            assert(observed.reg[4]==entry_stack()-96);handoffs++;
        }
    }
#endif
    /* Owned checked scaffolding tests. Real permission lifecycle remains a
     * separate real-core qualification, not established by these callbacks. */
    for(unsigned n=0;n<10;n++) {
        JNPreparedCPU cpu=setup(7,1);unsigned expected=JN_PREPARED_ACCESS;
        if(n==0)executable=0;
        if(n==1){stale_address=START;expected=JN_PREPARED_CODE_CHANGED;}
        if(n==2){quota=0;expected=JN_PREPARED_BUDGET;}
        if(n==3)stack_write=0;
        if(n==4)object_write=0;
        if(n==5)object_limit=100;
        if(n==6)object_read=0;
        if(n==7)stack_read=0;
        if(n==8){stale_address=START+3;expected=JN_PREPARED_CODE_CHANGED;}
        if(n==9){quota=17;expected=JN_PREPARED_BUDGET;}
        JNPreparedCPU before=cpu;uint8_t old_object[sizeof(object)],old_stack[sizeof(stack_bytes)];
        memcpy(old_object,object,sizeof(object));memcpy(old_stack,stack_bytes,sizeof(stack_bytes));
        int ok=run(&cpu);
        if(ok || done || reason!=expected)fprintf(stderr,"rejection%u success=%d reason=%u expected=%u ip=%llx\n",n,ok,reason,expected,(unsigned long long)cpu.ip);
        assert(!ok && !done && reason==expected);
        if(n<=2) {
            unchanged_cpu(&cpu,&before);assert(!executed);
            assert(!memcmp(old_object,object,sizeof(object)) && !memcmp(old_stack,stack_bytes,sizeof(stack_bytes)));
        }
        rejected++;
    }
    assert(!munmap(image,IMAGE_BYTES));
    printf("{\"originalIntelCompleteReturnCases\":%u,\"originalIntelUnknownHandoffCases\":%u,"
           "\"rejectedCheckedCases\":%u,\"completePathInstructions\":%u,\"originalBodies\":1,"
           "\"originalInstructions\":65,\"originalBytes\":252,"
           "\"allGeneralRegistersXMMFlagsMXCSRAndObjectStackCompared\":true,"
           "\"actualUnknownCalleeExecuted\":false,\"unknownGameReturnsInvented\":false,\"gameplay\":false}\n",
           complete,handoffs,rejected,units);
    return 0;
}
