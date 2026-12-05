/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Three unchanged original empty-format caller ranges on Intel versus native
 * generated C, with CONTROLLED CALLEE CONTRACT MODELS in this fixture only.
 * This does not qualify the real locale/errno/cookie callees. Actual game
 * preparation retains their unchanged original implementations. */
#include "PreparedPE.h"
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define BASE UINT64_C(0x140000000)
#define START UINT64_C(0x14180e830)
#define RETURN UINT64_C(0x7ffd00000000)
#define LOCALE UINT64_C(0x1417fa93c)
#define ERRNO_POINTER UINT64_C(0x141804c48)
#define COOKIE_CHECK UINT64_C(0x14180b850)
#define IMAGE_BYTES ((size_t)64*1024*1024)
#include "CapturedEmptyFormatInputs.h"

int captured_empty_format_execute(JNPreparedCPU *);
JNPreparedCPU jn_owned_native_input,jn_owned_native_output;
uint64_t jn_owned_host_rsp,jn_owned_native_entry,jn_owned_native_flags;
uint32_t jn_owned_initializer_host_mxcsr;
unsigned jn_owned_native_kind;
uint64_t jn_empty_model_saved_rax,jn_empty_locale_local_witness,jn_empty_locale_argument_witness;
uint64_t jn_empty_locale_first,jn_empty_locale_second,jn_empty_locale_ptd,jn_empty_cookie_witness;
uint64_t jn_empty_model_counts[3];
uint32_t jn_empty_errno_value;
uint8_t jn_empty_cleanup_flag;
#if defined(__x86_64__)
void jn_owned_initializer_enter(void),jn_owned_initializer_return(void);
void jn_empty_locale_model(void),jn_empty_errno_model(void),jn_empty_cookie_model(void);
#endif
_Static_assert(offsetof(JNPreparedCPU,reg)==0 && offsetof(JNPreparedCPU,xmm)==160 &&
    offsetof(JNPreparedCPU,mxcsr)==416 && offsetof(JNPreparedCPU,flags)==424,"Owned native capture ABI");

static _Alignas(16) uint8_t stack_bytes[8192],file_bytes[80],format_bytes[16],ptd_bytes[256];
static _Alignas(16) uint8_t locale_bytes[2][64],buffer_bytes[128],arguments_bytes[64];
static uint8_t *image;
static uint64_t fixture_cookie,stop_target,stale_address;
static unsigned reason,done,executed,quota,executable,stack_read,stack_write,file_read,format_read,cookie_read,ptd_write;
static size_t stack_limit,file_limit,format_limit,ptd_limit;
static uint64_t get(const void *pointer,unsigned bytes){uint64_t value=0;memcpy(&value,pointer,bytes);return value;}
static void put(void *pointer,uint64_t value,unsigned bytes){memcpy(pointer,&value,bytes);}
static int contains(uint64_t at,size_t bytes,uint64_t base,size_t capacity) {
    return at>=base && at-base<=capacity && bytes<=capacity-(size_t)(at-base);
}
static uint64_t entry_stack(void){return (uintptr_t)(stack_bytes+6152);}
static uint64_t local_address(void){return entry_stack()-624;}
static uint64_t helper_return_slot(void){return entry_stack()-800;}
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned why,uint64_t target) {
    (void)cpu;reason=why;stop_target=target;return 0;
}
int jn_prepared_has_exited(JNPreparedCPU *cpu){(void)cpu;return (int)done;}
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
    if((write?stack_write:stack_read) && contains(at,n,(uintptr_t)stack_bytes,stack_limit))return stack_bytes+(size_t)(at-(uintptr_t)stack_bytes);
    if(file_read && !write && contains(at,n,(uintptr_t)file_bytes,file_limit))return file_bytes+(size_t)(at-(uintptr_t)file_bytes);
    if(format_read && !write && contains(at,n,(uintptr_t)format_bytes,format_limit))return format_bytes+(size_t)(at-(uintptr_t)format_bytes);
    if((write?ptd_write:1) && contains(at,n,(uintptr_t)ptd_bytes,ptd_limit))return ptd_bytes+(size_t)(at-(uintptr_t)ptd_bytes);
    if(cookie_read && !write && contains(at,n,cookie_address,8))return image+(size_t)(at-BASE);
    (void)jn_prepared_stop(cpu,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_push(JNPreparedCPU *cpu,uint64_t value) {
    if(cpu->reg[4]<8)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,cpu->reg[4]);
    uint8_t *slot=jn_prepared_memory(cpu,cpu->reg[4]-8,8,1);if(!slot)return 0;
    put(slot,value,8);cpu->reg[4]-=8;return 1;
}
int jn_prepared_stack_pop(JNPreparedCPU *cpu,unsigned reg) {
    uint8_t *slot=jn_prepared_memory(cpu,cpu->reg[4],8,0);if(!slot)return 0;
    cpu->reg[reg]=get(slot,8);cpu->reg[4]+=8;return 1;
}
int jn_prepared_stack_return(JNPreparedCPU *cpu) {
    uint8_t *slot=jn_prepared_memory(cpu,cpu->reg[4],8,0);if(!slot)return 0;
    uint64_t next=get(slot,8);
    if(next!=RETURN && next!=UINT64_C(0x14180e896) && next!=UINT64_C(0x14180e89b) && next!=UINT64_C(0x14180f235))
        return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,next);
    cpu->reg[4]+=8;cpu->ip=next;if(next==RETURN)done=1;return 1;
}
int jn_prepared_stack_call(JNPreparedCPU *cpu,uint64_t target,uint64_t next) {
    if(!jn_prepared_stack_push(cpu,next))return 0;cpu->ip=target;return 1;
}
int jn_prepared_indirect_call(JNPreparedCPU *cpu,uint64_t target,uint64_t next) {
    (void)next;return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,target);
}

/* These models supply declared fixture contracts only. Validate all inputs and
 * the real CALL return slot before publishing their specified state changes. */
int captured_empty_format_model_call(JNPreparedCPU *cpu,uint64_t target) {
    unsigned index;uint64_t expected_return;
    if(target==LOCALE){index=0;expected_return=UINT64_C(0x14180e896);}
    else if(target==ERRNO_POINTER){index=1;expected_return=UINT64_C(0x14180e89b);}
    else if(target==COOKIE_CHECK){index=2;expected_return=UINT64_C(0x14180f235);}
    else return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,target);
    uint8_t *slot=jn_prepared_memory(cpu,cpu->reg[4],8,0);if(!slot)return 0;
    if(cpu->ip!=target || cpu->reg[4]!=helper_return_slot() || get(slot,8)!=expected_return)
        return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,target);
    if(index==0) {
        if(cpu->reg[1]!=local_address() || cpu->reg[2]!=0)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,target);
        uint8_t *local=jn_prepared_memory(cpu,cpu->reg[1],25,1);if(!local)return 0;
        put(local,jn_empty_locale_first,8);put(local+8,jn_empty_locale_second,8);
        put(local+16,jn_empty_locale_ptd,8);local[24]=jn_empty_cleanup_flag;
        jn_empty_locale_local_witness=cpu->reg[1];jn_empty_locale_argument_witness=cpu->reg[2];
    } else if(index==1)cpu->reg[0]=(uintptr_t)&jn_empty_errno_value;
    else {
        if(cpu->reg[1]!=fixture_cookie)return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,target);
        jn_empty_cookie_witness=cpu->reg[1];
    }
    jn_empty_model_counts[index]++;return jn_prepared_stack_return(cpu);
}
static void reset_execution(void) {
    reason=done=executed=0;stop_target=stale_address=0;quota=1000;
    executable=stack_read=stack_write=file_read=format_read=cookie_read=ptd_write=1;
    stack_limit=sizeof(stack_bytes);file_limit=sizeof(file_bytes);format_limit=sizeof(format_bytes);ptd_limit=sizeof(ptd_bytes);
    memset(jn_empty_model_counts,0,sizeof(jn_empty_model_counts));
    jn_empty_locale_local_witness=jn_empty_locale_argument_witness=jn_empty_cookie_witness=UINT64_MAX;
}
static int execute(JNPreparedCPU *cpu) {
    for(unsigned i=0;i<256 && !done && !reason;i++)if(!captured_empty_format_execute(cpu))return 0;
    assert(done || reason);return done && !reason;
}
static JNPreparedCPU setup(unsigned variant,unsigned cleanup) {
    JNPreparedCPU cpu={0};
    for(unsigned i=0;i<16;i++) {
        cpu.reg[i]=UINT64_C(0xac12000000000000)+(uint64_t)variant*0x10000+i;
        for(unsigned j=0;j<16;j++)cpu.xmm[i][j]=(uint8_t)(variant*3+i*17+j);
    }
    /* One vector retains the captured guest's non-input registers/vectors;
     * pointers below are remapped to owned data. MXCSR was not captured and
     * therefore remains an explicitly controlled default fixture input. */
    if(!variant){memcpy(cpu.reg,captured_reg,sizeof(cpu.reg));memcpy(cpu.xmm,captured_xmm,sizeof(cpu.xmm));}
    memset(stack_bytes,0x5a,sizeof(stack_bytes));memset(file_bytes,0xa3,sizeof(file_bytes));
    memset(format_bytes,0,sizeof(format_bytes));memset(ptd_bytes,0x7e,sizeof(ptd_bytes));
    memset(locale_bytes,0x31,sizeof(locale_bytes));memset(buffer_bytes,0x47,sizeof(buffer_bytes));memset(arguments_bytes,0x69,sizeof(arguments_bytes));
    memcpy(file_bytes,captured_file,40);put(file_bytes,(uintptr_t)buffer_bytes,8);put(file_bytes+16,(uintptr_t)buffer_bytes,8);
    const uint8_t flags[]={0x42,0x40,0xc2,0xff};file_bytes[24]=flags[variant%4];
    put(ptd_bytes+200,UINT32_C(0xabcd0000)|(variant*13&0xffff),4);
    jn_empty_cleanup_flag=(uint8_t)cleanup;
    jn_empty_locale_first=(uintptr_t)locale_bytes[0];jn_empty_locale_second=(uintptr_t)locale_bytes[1];jn_empty_locale_ptd=(uintptr_t)ptd_bytes;
    jn_empty_errno_value=UINT32_C(0x7af00000)|variant;
    fixture_cookie=captured_cookie^((uint64_t)variant<<32);put(image+(size_t)(cookie_address-BASE),fixture_cookie,8);
    cpu.ip=START;cpu.reg[1]=(uintptr_t)file_bytes;cpu.reg[2]=(uintptr_t)format_bytes;cpu.reg[4]=entry_stack();
    cpu.reg[8]=0;cpu.reg[9]=(uintptr_t)arguments_bytes;put(stack_bytes+6152,RETURN,8);
    cpu.flags=variant ? (variant&1 ? 0xad7:0x202):captured_flags;
    cpu.mxcsr=0x1f80|(variant&63);cpu.x87_control=0x37f;
    cpu.gs_base=0x9988;cpu.data_address=0x5555;cpu.aux_address=0x7777;
    reset_execution();return cpu;
}
static void unchanged(const JNPreparedCPU *a,const JNPreparedCPU *b) {
    assert(!memcmp(a->reg,b->reg,sizeof(a->reg)) && !memcmp(a->xmm,b->xmm,sizeof(a->xmm)));
    assert(a->ip==b->ip && a->flags==b->flags && a->mxcsr==b->mxcsr && a->x87_control==b->x87_control);
    assert(a->gs_base==b->gs_base && a->data_address==b->data_address && a->aux_address==b->aux_address);
    assert(a->data_bytes==b->data_bytes && a->aux_bytes==b->aux_bytes && a->completed==b->completed);
    assert(a->data==b->data && a->aux==b->aux && a->context==b->context);
}
#if defined(__x86_64__)
static uint64_t normalized(uint64_t value) {
    if(contains(value,0,(uintptr_t)image,IMAGE_BYTES))return BASE+value-(uintptr_t)image;
    return value;
}
static void compare_native(JNPreparedCPU before,unsigned cleanup) {
    uint8_t old_stack[sizeof(stack_bytes)],native_stack[sizeof(stack_bytes)],old_file[sizeof(file_bytes)],old_ptd[sizeof(ptd_bytes)],native_ptd[sizeof(ptd_bytes)];
    memcpy(old_stack,stack_bytes,sizeof(stack_bytes));memcpy(old_file,file_bytes,sizeof(file_bytes));memcpy(old_ptd,ptd_bytes,sizeof(ptd_bytes));
    uint32_t errno_before=jn_empty_errno_value;
    put(stack_bytes+6152,(uintptr_t)jn_owned_initializer_return,8);
    jn_owned_native_input=before;memset(&jn_owned_native_output,0,sizeof(jn_owned_native_output));jn_owned_native_kind=0;
    jn_owned_native_entry=(uintptr_t)image+(START-BASE);
    uint32_t host_before,host_after;__asm__ volatile("stmxcsr %0":"=m"(host_before));
    jn_owned_initializer_enter();__asm__ volatile("stmxcsr %0":"=m"(host_after));assert(host_before==host_after && jn_owned_native_kind==1);
    JNPreparedCPU expected=jn_owned_native_output;expected.flags=(uint32_t)jn_owned_native_flags;
    assert(jn_empty_model_counts[0]==1 && jn_empty_model_counts[1]==1 && jn_empty_model_counts[2]==1);
    assert(jn_empty_cookie_witness==fixture_cookie && jn_empty_locale_local_witness==local_address() && !jn_empty_locale_argument_witness);
    memcpy(native_stack,stack_bytes,sizeof(stack_bytes));memcpy(native_ptd,ptd_bytes,sizeof(ptd_bytes));
    /* Only these two known return slots contain rewritten native code tokens.
     * Ordinary stack data is never normalized by a broad pointer sweep. */
    put(native_stack+6152,RETURN,8);
    uint64_t native_return=get(native_stack+(helper_return_slot()-(uintptr_t)stack_bytes),8);
    assert(native_return==(uintptr_t)image+UINT64_C(0x180f235));
    put(native_stack+(helper_return_slot()-(uintptr_t)stack_bytes),UINT64_C(0x14180f235),8);
    assert(!memcmp(file_bytes,old_file,sizeof(file_bytes)) && jn_empty_errno_value==errno_before);
    memcpy(stack_bytes,old_stack,sizeof(stack_bytes));memcpy(ptd_bytes,old_ptd,sizeof(ptd_bytes));reset_execution();
    JNPreparedCPU actual=before;assert(execute(&actual));
    for(unsigned i=0;i<16;i++)assert(actual.reg[i]==normalized(expected.reg[i]));
    assert(!memcmp(actual.xmm,expected.xmm,sizeof(actual.xmm)) && actual.flags==expected.flags && actual.mxcsr==expected.mxcsr);
    assert(actual.ip==RETURN && actual.reg[4]==entry_stack()+8 && actual.reg[0]==0);
    assert(executed==(cleanup ? 65U:63U));
    assert(!memcmp(stack_bytes,native_stack,sizeof(stack_bytes)) && !memcmp(ptd_bytes,native_ptd,sizeof(ptd_bytes)));
    assert(!memcmp(file_bytes,old_file,sizeof(file_bytes)) && jn_empty_errno_value==errno_before);
    assert(get(ptd_bytes+200,4)==(get(old_ptd+200,4)&(cleanup ? UINT32_C(0xfffffffd):UINT32_MAX)));
    assert(jn_empty_model_counts[0]==1 && jn_empty_model_counts[1]==1 && jn_empty_model_counts[2]==1);
    assert(jn_empty_cookie_witness==fixture_cookie && jn_empty_locale_local_witness==local_address() && !jn_empty_locale_argument_witness);
    assert(actual.x87_control==before.x87_control && actual.gs_base==before.gs_base && actual.context==before.context);
    assert(actual.data==before.data && actual.aux==before.aux && actual.data_address==before.data_address && actual.aux_address==before.aux_address);
    assert(actual.data_bytes==before.data_bytes && actual.aux_bytes==before.aux_bytes);
}
static void rx_page(uint64_t at,unsigned permission) {
    size_t page=(size_t)sysconf(_SC_PAGESIZE);assert(!(page&(page-1)));
    assert(contains(at,1,BASE,IMAGE_BYTES));assert(!mprotect(image+((at-BASE)&~(page-1)),page,(int)permission));
}
#endif
int main(void) {
    image=mmap(NULL,IMAGE_BYTES,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(image!=MAP_FAILED);
    assert(segment_count==3 && cookie_address==UINT64_C(0x141e7d680));
    for(unsigned i=0;i<segment_count;i++) {
        assert(contains(segments[i].address,segments[i].bytes,BASE,IMAGE_BYTES));
        memcpy(image+(size_t)(segments[i].address-BASE),segments[i].data,segments[i].bytes);
    }
    unsigned cases=0,rejected=0;
#if defined(__x86_64__)
    const uint64_t callees[]={LOCALE,ERRNO_POINTER,COOKIE_CHECK};
    const uintptr_t models[]={(uintptr_t)jn_empty_locale_model,(uintptr_t)jn_empty_errno_model,(uintptr_t)jn_empty_cookie_model};
    for(unsigned i=0;i<3;i++) {
        for(unsigned j=0;j<segment_count;j++)assert(!contains(callees[i],14,segments[j].address,segments[j].bytes));
        uint8_t *gate=image+(callees[i]-BASE);gate[0]=0xff;gate[1]=0x25;memset(gate+2,0,4);put(gate+6,models[i],8);
    }
    assert(!mprotect(image,IMAGE_BYTES,PROT_READ));
    for(unsigned i=0;i<segment_count;i++)rx_page(segments[i].address,PROT_READ|PROT_EXEC);
    for(unsigned i=0;i<3;i++)rx_page(callees[i],PROT_READ|PROT_EXEC);
    rx_page(cookie_address,PROT_READ|PROT_WRITE);
    for(unsigned variant=0;variant<64;variant++)for(unsigned cleanup=0;cleanup<2;cleanup++) {
        compare_native(setup(variant,cleanup),cleanup);cases++;
    }
#endif
    for(unsigned mode=0;mode<17;mode++) {
        JNPreparedCPU cpu=setup(7,1);unsigned expected=JN_PREPARED_ACCESS;
        if(mode==0)executable=0;
        if(mode==1){stale_address=START;expected=JN_PREPARED_CODE_CHANGED;}
        if(mode==2){quota=0;expected=JN_PREPARED_BUDGET;}
        if(mode==3)stack_write=0;
        if(mode==4)cookie_read=0;
        if(mode==5)file_read=0;
        if(mode==6)format_read=0;
        if(mode==7){format_bytes[0]='X';expected=JN_PREPARED_UNSUPPORTED;}
        if(mode==8){cpu.reg[2]=0;expected=JN_PREPARED_UNSUPPORTED;}
        if(mode==9){file_bytes[24]&=(uint8_t)~0x40U;expected=JN_PREPARED_UNSUPPORTED;}
        if(mode==10){cpu.reg[1]=0;expected=JN_PREPARED_UNSUPPORTED;}
        if(mode==11)ptd_write=0;
        if(mode==12)ptd_limit=203;
        if(mode==13){file_limit=24;}
        if(mode==14){quota=29;expected=JN_PREPARED_BUDGET;}
        if(mode==15)stack_read=0;
        if(mode==16){stale_address=UINT64_C(0x14180e958);expected=JN_PREPARED_CODE_CHANGED;}
        JNPreparedCPU before=cpu;int ok=execute(&cpu);
        if(ok || done || reason!=expected)fprintf(stderr,"empty-format reject%u success=%d reason=%u expected=%u ip=%llx target=%llx\n",mode,ok,reason,expected,(unsigned long long)cpu.ip,(unsigned long long)stop_target);
        assert(!ok && !done && reason==expected);
        if(mode<=2){unchanged(&cpu,&before);assert(!executed);}
        rejected++;
    }
    assert(!munmap(image,IMAGE_BYTES));
    printf("{\"controlledCalleeContractIntelReturnCases\":%u,\"checkedRejections\":%u,"
        "\"callerRanges\":3,\"callerInstructions\":65,\"callerBytes\":246,"
        "\"localeErrnoCookieModelsFixtureOnly\":true,\"actualCalleeImplementationsQualified\":false,"
        "\"fullRegistersXMMDefinedFlagsMXCSRFilePTDAndStackCompared\":true,\"gameplay\":false}\n",cases,rejected);
}
