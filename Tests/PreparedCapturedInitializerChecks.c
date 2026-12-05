/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Four byte-exact captured original routines on Intel versus generated C.
 * All object/global inputs are owned fixtures. An unknown nested function is
 * observed through a nonreturning gate, never replaced with a success stub.
 * Supplied-return continuations are separately labelled synthetic tests. */
#include "PreparedPE.h"
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define BASE UINT64_C(0x140000000)
#define START UINT64_C(0x140d9f92c)
#define UNKNOWN UINT64_C(0x1413772a8)
#define RETURN UINT64_C(0x7ffd00000000)
#define FIRST UINT64_C(0x140da65a8)
#define SECOND UINT64_C(0x140da5f90)
#define SHARED UINT64_C(0x14024dee0)
#define DECISION UINT64_C(0x142c53a78)
#define INTEGER UINT64_C(0x1422a9a24)
#define SCALE UINT64_C(0x141adaecc)
#define FRACTION UINT64_C(0x1419de85c)
#define CALLEE_OBJECT UINT64_C(0x141fcf800)
#define IMAGE_BYTES ((size_t)64*1024*1024)
#include "CapturedInitializerInputs.h"

int captured_initializer_execute(JNPreparedCPU *);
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

static _Alignas(16) uint8_t object[128],input[16],stack_bytes[4096];
static uint8_t *image;
static unsigned reason,done,executed,quota,terminal_kind;
static unsigned executable,object_read,object_write,input_read,stack_read,stack_write,image_read;
static uint64_t stop_target,stale_address;
static size_t object_limit,input_limit;

static uint64_t get(const void *p,unsigned n) { uint64_t v=0;memcpy(&v,p,n);return v; }
static void put(void *p,uint64_t v,unsigned n) { memcpy(p,&v,n); }
static int contains(uint64_t at,size_t n,uint64_t low,size_t bytes) {
    return at>=low && at-low<=bytes && n<=bytes-(size_t)(at-low);
}
static uint64_t entry_stack(void) { return (uintptr_t)(stack_bytes+3080); }
static void image_put(uint64_t at,uint64_t value,unsigned n) {
    assert(contains(at,n,BASE,IMAGE_BYTES));put(image+(size_t)(at-BASE),value,n);
}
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
    if(image_read && !write && (contains(at,n,DECISION,8) || contains(at,n,INTEGER,4) ||
        contains(at,n,SCALE,4) || contains(at,n,FRACTION,4) || contains(at,n,CALLEE_OBJECT,256)))
        return image+(size_t)(at-BASE);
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
    cpu->ip=target;if(target==UNKNOWN)terminal_kind=4;return 1;
}
int jn_prepared_indirect_call(JNPreparedCPU *cpu,uint64_t target,uint64_t next) {
    (void)next;return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,target);
}
static int run(JNPreparedCPU *cpu) {
    for(unsigned i=0;i<256 && !done && !terminal_kind;i++)
        if(!captured_initializer_execute(cpu))return 0;
    assert(done || terminal_kind);return 1;
}
static void reset_execution(void) {
    reason=done=executed=terminal_kind=0;stop_target=stale_address=0;quota=1000;
    executable=object_read=object_write=input_read=stack_read=stack_write=image_read=1;
    object_limit=sizeof(object);input_limit=sizeof(input);
}
static JNPreparedCPU setup(unsigned variant,uint64_t entry,uint64_t decision,int32_t integer,
                           uint32_t first_float,uint32_t second_float) {
    JNPreparedCPU cpu={0};
    for(unsigned i=0;i<16;i++) {
        cpu.reg[i]=UINT64_C(0xab12340000000000)+(uint64_t)variant*0x1000+i;
        for(unsigned b=0;b<16;b++)cpu.xmm[i][b]=(uint8_t)(variant+i*7+b);
    }
    memset(object,(int)(variant*19),sizeof(object));memset(input,0x6c,sizeof(input));
    memset(stack_bytes,0x5a,sizeof(stack_bytes));
    put(input,first_float,4);put(input+4,second_float,4);
    image_put(DECISION,decision,8);image_put(INTEGER,(uint32_t)integer,4);
    image_put(SCALE,0x3d6353f8,4);image_put(FRACTION,0x3f400000,4);
    cpu.ip=entry;cpu.reg[1]=entry==SHARED ? CALLEE_OBJECT:(uintptr_t)object;
    cpu.reg[2]=(uintptr_t)input;cpu.reg[4]=entry_stack();
    if(entry==SECOND) {
        const uint8_t bytes[]={0,1,0x7f,0x80,0xff,0x55,0xaa,0x10};
        cpu.reg[2]=UINT64_C(0xffeeaabb00000000)|bytes[variant%8];
    }
    put(stack_bytes+3080,RETURN,8);cpu.flags=variant&1 ? 0xa47:0x202;
    cpu.mxcsr=0x1f80|(variant&63);cpu.x87_control=0x37f;
    /* This prepared profile uses checked memory callbacks and rejects inline
     * data/aux views. Keep those view lengths zero, as in the actual runtime. */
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
static unsigned compare_native(JNPreparedCPU before,unsigned expected_kind,unsigned expected_units) {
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
    assert(actual.flags==expected.flags && actual.mxcsr==expected.mxcsr);
    assert(!memcmp(actual.xmm,expected.xmm,sizeof(actual.xmm)));
    assert(!memcmp(stack_bytes,native_stack,sizeof(stack_bytes)) && !memcmp(object,native_object,sizeof(object)));
    assert(!memcmp(input,old_input,sizeof(input)));
    assert(actual.x87_control==before.x87_control && actual.gs_base==before.gs_base &&
           actual.data_address==before.data_address && actual.aux_address==before.aux_address &&
           actual.data==before.data && actual.aux==before.aux && actual.context==before.context &&
           actual.data_bytes==before.data_bytes && actual.aux_bytes==before.aux_bytes);
    assert(actual.ip==(expected_kind==1 ? RETURN:UNKNOWN));
    assert(done==(expected_kind==1));
    if(expected_units)assert(executed==expected_units);
    if(expected_kind==1)assert(actual.reg[4]==entry_stack()+8);
    return executed;
}
static void set_page_permission(uint64_t at,unsigned permission) {
    size_t page=(size_t)sysconf(_SC_PAGESIZE);uint64_t offset=at-BASE;
    assert(!(page&(page-1)) && offset<IMAGE_BYTES);
    assert(!mprotect(image+(offset&~(uint64_t)(page-1)),page,(int)permission));
}
#endif

int main(void) {
    unsigned complete=0,handoffs=0,synthetic=0,rejected=0;
    image=mmap(NULL,IMAGE_BYTES,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(image!=MAP_FAILED);
    assert(segment_count==4);
    for(unsigned i=0;i<segment_count;i++) {
        assert(contains(segments[i].address,segments[i].bytes,BASE,IMAGE_BYTES));
        memcpy(image+(size_t)(segments[i].address-BASE),segments[i].data,segments[i].bytes);
    }
#if defined(__x86_64__)
    /* The gate is owned code outside every original body. It does not return. */
    uint8_t *gate=image+(UNKNOWN-BASE);gate[0]=0xff;gate[1]=0x25;memset(gate+2,0,4);
    put(gate+6,(uintptr_t)jn_owned_initializer_unknown,8);
    assert(!mprotect(image,IMAGE_BYTES,PROT_READ));
    for(unsigned i=0;i<segment_count;i++)set_page_permission(segments[i].address,PROT_READ|PROT_EXEC);
    set_page_permission(UNKNOWN,PROT_READ|PROT_EXEC);
    const uint64_t data_pages[]={DECISION,INTEGER,SCALE,FRACTION,CALLEE_OBJECT};
    for(unsigned i=0;i<sizeof(data_pages)/sizeof(data_pages[0]);i++)set_page_permission(data_pages[i],PROT_READ|PROT_WRITE);
    const uint64_t entries[]={SHARED,FIRST,SECOND,START};
    const unsigned full_units[]={9,29,24,87},handoff_units[]={6,21,13,38};
    const int32_t integers[]={0,1,-1,16777217,-16777217,INT32_MAX,INT32_MIN,1000003};
    const uint32_t floats[]={0x3f800000,0x3fc00000,0xbf800000,0x40800000};
    const uint64_t decisions[]={1,UINT64_C(0x100000000),UINT64_C(0x8000000000000000),UINT64_MAX};
    for(unsigned variant=0;variant<64;variant++)for(unsigned e=0;e<4;e++) {
        JNPreparedCPU cpu=setup(variant,entries[e],0,integers[variant%8],floats[variant%4],floats[(variant+1)%4]);
        compare_native(cpu,1,full_units[e]);complete++;
        cpu=setup(variant,entries[e],decisions[variant%4],integers[variant%8],floats[variant%4],floats[(variant+1)%4]);
        compare_native(cpu,4,handoff_units[e]);handoffs++;
        /* An owned caller supplies UNKNOWN's return. This is not evidence of
         * that original callee's real answer or side effects. Keep the exact
         * shared post-call instructions and enclosing original return paths. */
        const uint64_t answers[]={0,UINT64_C(0x1234567800000000),1,0x80,0x100,UINT64_MAX};
        for(unsigned answer=0;answer<6;answer++) {
            cpu=setup(variant,entries[e],decisions[variant%4],integers[variant%8],floats[variant%4],floats[(variant+1)%4]);
            assert(run(&cpu) && !reason && terminal_kind==4 && cpu.ip==UNKNOWN);
            assert(get((void*)(uintptr_t)cpu.reg[4],8)==SHARED+0x16);
            cpu.reg[4]+=8;cpu.ip=SHARED+0x16;cpu.reg[0]=answers[answer];
            unsigned kind=e==3 ? 4:1;
            compare_native(cpu,kind,0);synthetic++;
        }
    }
#endif
    /* Rejection cases use only the checked generated path. They do not relax
     * native protection and do not run deliberately invalid Intel pointers. */
    for(unsigned n=0;n<16;n++) {
        JNPreparedCPU cpu=setup(3,START,0,16777217,0x3fc00000,0x40800000);
        unsigned expected=JN_PREPARED_ACCESS;
        if(n==0)executable=0;
        if(n==1){stale_address=START;expected=JN_PREPARED_CODE_CHANGED;}
        if(n==2){quota=0;expected=JN_PREPARED_BUDGET;}
        if(n==3)stack_write=0;
        if(n==4)object_write=0;
        if(n==5)object_limit=40;
        if(n==6){cpu=setup(3,FIRST,0,0,0x3f800000,0x3f800000);input_read=0;}
        if(n==7){cpu=setup(3,FIRST,0,0,0x3f800000,0x3f800000);input_limit=7;}
        if(n==8)image_read=0;
        if(n==9){cpu.mxcsr=0x3f80;expected=JN_PREPARED_UNSUPPORTED;}
        if(n==10){cpu.mxcsr=0x1f00;expected=JN_PREPARED_UNSUPPORTED;}
        if(n==11){quota=17;expected=JN_PREPARED_BUDGET;}
        if(n==12){cpu=setup(3,SHARED,0,0,0x3f800000,0x3f800000);stack_read=0;}
        if(n==13){cpu=setup(3,SECOND,0,0,0x3f800000,0x3f800000);object_write=0;}
        if(n==14){cpu=setup(3,FIRST,0,0,0x3f800000,0x3f800000);object_read=0;}
        if(n==15){cpu=setup(3,SHARED,1,0,0x3f800000,0x3f800000);quota=5;expected=JN_PREPARED_BUDGET;}
        JNPreparedCPU before=cpu;uint8_t old_object[sizeof(object)],old_stack[sizeof(stack_bytes)],old_input[sizeof(input)];
        memcpy(old_object,object,sizeof(object));memcpy(old_stack,stack_bytes,sizeof(stack_bytes));memcpy(old_input,input,sizeof(input));
        int successful=run(&cpu);
        if(successful || done || reason!=expected)fprintf(stderr,"rejection%u success=%d done=%u reason=%u expected=%u ip=%llx target=%llx\n",n,successful,done,reason,expected,(unsigned long long)cpu.ip,(unsigned long long)stop_target);
        assert(!successful && !done && reason==expected);
        if(n<=2) {
            unchanged_cpu(&cpu,&before);assert(!executed);
            assert(!memcmp(old_object,object,sizeof(object)) && !memcmp(old_stack,stack_bytes,sizeof(stack_bytes)) && !memcmp(old_input,input,sizeof(input)));
        }
        rejected++;
    }
    assert(!munmap(image,IMAGE_BYTES));
    printf("{\"originalIntelCompleteReturnCases\":%u,\"originalIntelUnknownHandoffCases\":%u,"
           "\"ownedSuppliedReturnContinuationCases\":%u,\"rejectedCheckedCases\":%u,"
           "\"originalBodies\":4,\"originalInstructions\":85,\"originalBytes\":330,"
           "\"allGeneralRegistersXMMFlagsMXCSRAndObjectStackCompared\":true,"
           "\"actualUnknownCalleeExecuted\":false,\"unknownGameReturnsInvented\":false,\"gameplay\":false}\n",
           complete,handoffs,synthetic,rejected);
    return 0;
}
