/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Exact extended header, vector eraser and bounded zero-input helpers versus Intel.
 * Owned varied inputs; no successful results are supplied at error handoffs. */
#include "PreparedPE.h"
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define BASE UINT64_C(0x140000000)
#define START UINT64_C(0x1404f27d8)
#define HEADER UINT64_C(0x14013c00c)
#define VECTOR UINT64_C(0x1403f6f94)
#define EMPTY_STRING UINT64_C(0x14130f5ac)
#define ZERO_LEAF UINT64_C(0x1412f43ac)
#define STRING_UNKNOWN UINT64_C(0x14130f5b5)
#define LEAF_UNKNOWN UINT64_C(0x1412f43b4)
#define FILL UINT64_C(0x1417fa3d0)
#define COPY UINT64_C(0x1417fa8d8)
#define UNKNOWN UINT64_C(0x141804c48)
#define SECOND_UNKNOWN UINT64_C(0x14180a190)
#define FILL_UNKNOWN UINT64_C(0x1417fa467)
#define FEATURE UINT64_C(0x142f7660c)
#define FIRST_STRING UINT64_C(0x1419c5720)
#define SECOND_STRING UINT64_C(0x1419c5730)
#define DWORD_INPUT UINT64_C(0x141f25b28)
#define RETURN UINT64_C(0x7ffd00000000)
#define IMAGE_BYTES ((size_t)64*1024*1024)
#include "CapturedExtendedHeaderInputs.h"

int captured_extended_header_execute(JNPreparedCPU *);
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
static unsigned data_read;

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
    if(data_read && !write && (contains(at,n,DWORD_INPUT,4) || contains(at,n,FEATURE,4) ||
       contains(at,n,FIRST_STRING,12) || contains(at,n,SECOND_STRING,9)))
        return image+(size_t)(at-BASE);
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
    cpu->ip=target;if(target==UNKNOWN || target==SECOND_UNKNOWN || target==FILL_UNKNOWN || target==STRING_UNKNOWN || target==LEAF_UNKNOWN)terminal_kind=4;return 1;
}
int jn_prepared_indirect_call(JNPreparedCPU *cpu,uint64_t target,uint64_t next) {
    (void)next;return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,target);
}
int captured_extended_header_handoff(JNPreparedCPU *cpu,uint64_t target) {
    assert(target==UNKNOWN || target==SECOND_UNKNOWN || target==FILL_UNKNOWN || target==STRING_UNKNOWN || target==LEAF_UNKNOWN);
    cpu->ip=target;terminal_kind=4;return 1;
}
static int run(JNPreparedCPU *cpu) {
    for(unsigned i=0;i<100000 && !done && !terminal_kind;i++)
        if(!captured_extended_header_execute(cpu))return 0;
    assert(done || terminal_kind);return 1;
}
static void reset_execution(void) {
    reason=done=executed=terminal_kind=0;stop_target=stale_address=0;quota=100000;
    executable=object_read=object_write=input_read=stack_read=stack_write=1;
    object_limit=sizeof(object);input_limit=sizeof(input);data_read=1;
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
    if(entry==START)memset(object+0xb28,0,16);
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
        uint64_t wanted=normalized(expected.reg[i]);
        /* Original copier keeps destination minus source in R9. The native
         * image is relocated for this owned fixture; normalize that exact
         * pointer difference as well as ordinary image-valued registers. */
        if(i==9 && (before.ip==START || before.ip==COPY)) {
            uint64_t source=before.ip==START ? SECOND_STRING:before.reg[8];
            uint64_t destination=before.reg[1]+(before.ip==START ? 28:0);
            if(source && expected.reg[i]==destination-native_address(source))wanted=destination-source;
        }
        if(actual.reg[i]!=wanted)fprintf(stderr,"reg%u actual=%llx expected=%llx entry=%llx\n",i,(unsigned long long)actual.reg[i],(unsigned long long)wanted,(unsigned long long)before.ip);
        assert(actual.reg[i]==wanted);
    }
    /* Handoffs follow TEST or XOR: Intel leaves AF undefined. The complete
     * return path ends with ADD RSP and defines every compared flag. */
    uint32_t defined_flags=before.ip==EMPTY_STRING || before.ip==ZERO_LEAF ? ~UINT32_C(0x10) : before.ip==FILL ?
        (before.reg[8]==0 ? ~UINT32_C(0x10):before.reg[8]<8 ? UINT32_MAX:
         get(image+(FEATURE-BASE),4)&2 ? ~UINT32_C(0x894):
         expected_kind==1 ? (before.reg[8]%8 ? UINT32_MAX:~UINT32_C(0x10)):~UINT32_C(0x810)) :
        (expected_kind==1 ? UINT32_MAX:~UINT32_C(0x10));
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

static void set_data(uint64_t at,const void *data,size_t bytes) {
    set_page_permission(at,PROT_READ|PROT_WRITE);
    memcpy(image+(size_t)(at-BASE),data,bytes);
    set_page_permission(at,PROT_READ);
}
static void owned_inputs(unsigned variant,unsigned feature,unsigned first_length,unsigned second_length) {
    uint8_t a[12],b[9];uint32_t v=variant*UINT32_C(0x1234567)+19;
    assert(first_length<sizeof(a) && second_length<sizeof(b));
    for(size_t i=0;i<sizeof(a);i++)a[i]=(uint8_t)('A'+(variant+i)%26);
    for(size_t i=0;i<sizeof(b);i++)b[i]=(uint8_t)('a'+(variant+i)%26);
    a[first_length]=0;b[second_length]=0;
    set_data(FIRST_STRING,a,sizeof(a));set_data(SECOND_STRING,b,sizeof(b));
    set_data(DWORD_INPUT,&v,4);set_data(FEATURE,&feature,4);
}
static void gate(uint64_t at) {
    /* These bytes are an OWNED nonreturning observation gate outside the
     * qualified original segments. No original instruction is replaced. */
    set_page_permission(at,PROT_READ|PROT_WRITE);
    uint8_t *p=image+(at-BASE);const uint8_t jump[]={0xff,0x25,0,0,0,0};
    memcpy(p,jump,sizeof(jump));put(p+6,(uintptr_t)jn_owned_initializer_unknown,8);
    set_page_permission(at,PROT_READ|PROT_EXEC);
}
int main(void) {
    unsigned complete=0,handoffs=0,rejected=0;
    image=mmap(NULL,IMAGE_BYTES,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(image!=MAP_FAILED);
    assert(segment_count==8 && segments[0].address==START && segments[0].bytes==211);
    assert(segments[1].address==HEADER && segments[1].bytes==403);
    assert(segments[2].address==FILL && segments[2].bytes==135);
    assert(segments[3].address==COPY && segments[3].bytes==97);
    assert(segments[4].address==VECTOR && segments[4].bytes==58);
    for(unsigned i=0;i<segment_count;i++)memcpy(image+(segments[i].address-BASE),segments[i].data,segments[i].bytes);
#if defined(__x86_64__)
    assert(!mprotect(image,IMAGE_BYTES,PROT_READ));
    for(unsigned i=0;i<segment_count;i++)set_page_permission(segments[i].address,PROT_READ|PROT_EXEC);
    gate(UNKNOWN);gate(SECOND_UNKNOWN);gate(FILL_UNKNOWN);gate(STRING_UNKNOWN);gate(LEAF_UNKNOWN);
    for(unsigned variant=0;variant<256;variant++) {
        JNPreparedCPU cpu=setup(variant,START);
        owned_inputs(variant,2,variant%12,variant%9);
        compare_native(cpu,1,0,0,NULL);complete++;
        assert(get(object,4)==UINT32_C(0x52504c59) && get(object+8,4)==2768);
        assert(get(object+4,4)==variant*UINT32_C(0x1234567)+19);
        for(unsigned i=0;i<32;i++)assert(!object[64+i]);
        for(unsigned i=0;i<128;i++)assert(!object[96+i] && !object[224+i] && !object[393+i] && !object[521+i]);
        for(unsigned i=0;i<2048;i++)assert(!object[668+i]);
    }
    {
        JNPreparedCPU cpu=setup(71,START);
        assert(sizeof(captured_object)==2912 && sizeof(captured_first_string)==12 && sizeof(captured_second_string)==9);
        memcpy(object,captured_object,sizeof(captured_object));
        set_data(FIRST_STRING,captured_first_string,sizeof(captured_first_string));
        set_data(SECOND_STRING,captured_second_string,sizeof(captured_second_string));
        set_data(DWORD_INPUT,captured_dword,sizeof(captured_dword));
        set_data(FEATURE,captured_feature,sizeof(captured_feature));
        compare_native(cpu,1,0,0,NULL);complete++;
    }
    const unsigned sizes[]={0,1,7,8,9,15,31,32,63,64,127,128,2048};
    for(unsigned variant=0;variant<32;variant++)for(unsigned feature=0;feature<2;feature++)
        for(unsigned i=0;i<sizeof(sizes)/sizeof(sizes[0]);i++) {
            unsigned n=sizes[i];JNPreparedCPU cpu=setup(variant,FILL);
            owned_inputs(variant,feature?2:0,1,1);
            cpu.reg[1]=(uintptr_t)(object+128+(variant%8));cpu.reg[2]=(uint64_t)variant*53+0xab00;
            cpu.reg[8]=n;
            unsigned alignment=(unsigned)((8-(cpu.reg[1]&7))&7);
            unsigned kind=!feature && n>=64 && n-alignment>=64 ? 4:1;
            compare_native(cpu,kind,0,FILL_UNKNOWN,NULL);
            if(kind==1)complete++;else handoffs++;
        }
    for(unsigned variant=0;variant<128;variant++) {
        JNPreparedCPU cpu=setup(variant,COPY);owned_inputs(variant,2,variant%12,1);
        cpu.reg[2]=12;cpu.reg[8]=FIRST_STRING;
        compare_native(cpu,1,0,0,NULL);complete++;
    }
    for(unsigned variant=0;variant<128;variant++) {
        JNPreparedCPU cpu=setup(variant,VECTOR);unsigned count=variant%32;
        unsigned first=variant%(count+1),last=first+(variant/(count+1))%(count-first+1);
        put(object,(uintptr_t)(object+4096),8);put(object+8,count,2);
        cpu.reg[2]=(uintptr_t)(object+4096+first*8);cpu.reg[8]=(uintptr_t)(object+4096+last*8);
        compare_native(cpu,1,0,0,NULL);complete++;
        assert(get(object+8,2)==count-(last-first));
    }
    {
        JNPreparedCPU cpu=setup(0,VECTOR);put(object,0,8);put(object+8,0,2);cpu.reg[2]=cpu.reg[8]=0;
        compare_native(cpu,1,0,0,NULL);complete++;
    }
    for(unsigned variant=0;variant<32;variant++)for(unsigned leaf=0;leaf<2;leaf++) {
        uint64_t entry=leaf?ZERO_LEAF:EMPTY_STRING,target=leaf?LEAF_UNKNOWN:STRING_UNKNOWN;
        JNPreparedCPU cpu=setup(variant,entry);cpu.reg[2]=leaf?0:FIRST_STRING;cpu.reg[8]=0;
        compare_native(cpu,1,0,0,NULL);complete++;
        cpu=setup(variant,entry);cpu.reg[2]=leaf?1:FIRST_STRING;cpu.reg[8]=leaf?0:1;
        compare_native(cpu,4,0,target,NULL);handoffs++;
    }
    for(unsigned mode=0;mode<4;mode++) {
        JNPreparedCPU cpu=setup(mode,COPY);owned_inputs(2,2,3,1);cpu.reg[2]=12;cpu.reg[8]=FIRST_STRING;
        if(mode==0)cpu.reg[1]=0;
        if(mode==1)cpu.reg[2]=0;
        if(mode==2)cpu.reg[8]=0;
        if(mode==3)cpu.reg[2]=2; /* Original source exceeds capacity; observe its error helper. */
        compare_native(cpu,4,0,UNKNOWN,NULL);handoffs++;
    }
#endif
    const uint64_t entries[]={START,FILL,COPY};
    for(unsigned entry=0;entry<3;entry++)for(unsigned n=0;n<10;n++) {
        JNPreparedCPU cpu=setup(7,entries[entry]);owned_inputs(7,2,3,2);
        if(entry==1){cpu.reg[2]=0x5a;cpu.reg[8]=32;}
        if(entry==2){cpu.reg[2]=12;cpu.reg[8]=FIRST_STRING;}
        unsigned expected=JN_PREPARED_ACCESS;
        if(n==0)executable=0;
        if(n==1){stale_address=cpu.ip;expected=JN_PREPARED_CODE_CHANGED;}
        if(n==2){quota=0;expected=JN_PREPARED_BUDGET;}
        if(n==3)stack_read=0;
        if(n==4)stack_write=0;
        if(n==5)object_write=0;
        if(n==6)object_limit=1;
        if(n==7){stale_address=entry==0?START+5:entry==1?FILL+3:COPY+2;expected=JN_PREPARED_CODE_CHANGED;}
        if(n==8){quota=3;expected=JN_PREPARED_BUDGET;}
        if(n==9)data_read=0;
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
    for(unsigned n=0;n<3;n++) {
        JNPreparedCPU cpu=setup(n,VECTOR);put(object,(uintptr_t)(object+4096),8);put(object+8,4,2);
        cpu.reg[2]=(uintptr_t)(object+4096);cpu.reg[8]=cpu.reg[2]+8;
        if(n==0)object_read=0;
        if(n==1)object_write=0;
        if(n==2)quota=0;
        assert(!run(&cpu) && !done && reason==(n==2?JN_PREPARED_BUDGET:JN_PREPARED_ACCESS));rejected++;
    }
    assert(!munmap(image,IMAGE_BYTES));
    printf("{\"originalIntelCompleteReturnCases\":%u,\"originalIntelBoundedHandoffs\":%u,"
           "\"rejectedCheckedCases\":%u,\"wholeObjectGapsGeneralRegistersXMMDefinedFlagsMXCSRAndStackCompared\":true,"
           "\"currentObjectWithPriorHeaderLiteralFixtureCompared\":true,\"ownedGuardScaffoldingNotRealCoreQualification\":true,"
           "\"unknownGameReturnsInvented\":false,\"gameplay\":false}\n",complete,handoffs,rejected);
    return 0;
}
