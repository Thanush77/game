/* Paired original-title object initializer versus unpatched Intel bytes.
 * The rejection memory/guard hooks below are owned scaffolding, not a
 * qualification of the complete prepared runtime or of GTA gameplay. */
#include "PreparedPE.h"
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

#define START UINT64_C(0x140813d5c)
#define RETURN UINT64_C(0x7ffd00000000)
#define VTABLE UINT64_C(0x141a61128)
#define STACK_SLOT 3080
#include "CapturedObject16Inputs.h"

int captured_object16_execute(JNPreparedCPU *);
JNPreparedCPU jn_owned_native_input,jn_owned_native_output;
uint64_t jn_owned_host_rsp,jn_owned_native_entry,jn_owned_native_flags;
uint32_t jn_owned_initializer_host_mxcsr;
unsigned jn_owned_native_kind;
void jn_owned_initializer_enter(void),jn_owned_initializer_return(void);
_Static_assert(offsetof(JNPreparedCPU,reg)==0 && offsetof(JNPreparedCPU,xmm)==160 &&
               offsetof(JNPreparedCPU,mxcsr)==416 && offsetof(JNPreparedCPU,flags)==424,"assembly ABI");
_Static_assert(sizeof(original_code)==26 && sizeof(captured_object)==16,"paired capture sizes");
_Static_assert(sizeof(original_mapped_code)>0 && sizeof(original_mapped_code)<=26,"old mapped prefix size");

static const unsigned instruction_offsets[]={0,7,9,12,15,22,25};
static uint8_t *image,*object_storage;
static _Alignas(16) uint8_t stack_bytes[4096],object[4096];
static uint8_t live_code[26];
static uint64_t object_base,stopped_at,deny_execute_at,deny_write_at;
static size_t object_limit;
static unsigned stopped,done,executed,quota,executable,stack_read,output_write,object_read;

static int contains(uint64_t at,size_t n,uint64_t base,size_t bytes) {
    return (!n || at<=UINT64_MAX-(n-1)) && at>=base && at-base<=bytes &&
           n<=bytes-(size_t)(at-base);
}
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned why,uint64_t target) {
    (void)cpu;stopped=why;stopped_at=target;return 0;
}
int jn_prepared_has_exited(JNPreparedCPU *cpu) { (void)cpu;return (int)done; }
int jn_prepared_budget(JNPreparedCPU *cpu,unsigned n) {
    return executed<=quota && n<=quota-executed ? 1:jn_prepared_stop(cpu,JN_PREPARED_BUDGET,cpu->ip);
}
int jn_prepared_account(JNPreparedCPU *cpu,unsigned n) {
    (void)cpu;assert(executed<=quota && n<=quota-executed);executed+=n;return 1;
}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *cpu,uint64_t at,unsigned n,const uint8_t *expected) {
    if(!executable || at==deny_execute_at)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,at);
    if(!contains(at,n,START,sizeof(live_code)) || memcmp(live_code+(size_t)(at-START),expected,n))
        return jn_prepared_stop(cpu,JN_PREPARED_CODE_CHANGED,at);
    return 1;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *cpu,uint64_t at,size_t n,int write) {
    if(stack_read && !write && contains(at,n,(uintptr_t)stack_bytes,sizeof(stack_bytes)))
        return stack_bytes+(size_t)(at-(uintptr_t)stack_bytes);
    if((write ? output_write && cpu->ip!=deny_write_at : object_read) &&
       contains(at,n,object_base,object_limit))
        return object_storage+(size_t)(at-object_base);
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
    memset(stack_bytes,0x53,sizeof(stack_bytes));
    cpu.reg[4]=(uintptr_t)(stack_bytes+STACK_SLOT);
    uint64_t ret=RETURN;memcpy(stack_bytes+STACK_SLOT,&ret,8);
    object_storage=object+32+offset;
    cpu.reg[1]=object_base=(uintptr_t)object_storage;object_limit=16;
    memcpy(live_code,original_code,sizeof(live_code));
    stopped=done=executed=0;stopped_at=deny_execute_at=deny_write_at=0;quota=7;
    executable=stack_read=output_write=object_read=1;
    return cpu;
}
static void execute(JNPreparedCPU *cpu) {
    /* A selected block may yield at a translation-unit boundary. */
    for(unsigned n=0;n<8 && !done && !stopped;n++)if(!captured_object16_execute(cpu))break;
    assert(done || stopped);
}
static void check_unchanged_fields(const JNPreparedCPU *actual,const JNPreparedCPU *before) {
    assert(!memcmp(actual->xmm,before->xmm,sizeof(actual->xmm)) && actual->mxcsr==before->mxcsr);
    assert(actual->x87_control==before->x87_control && actual->gs_base==before->gs_base && actual->context==before->context);
    assert(actual->data==before->data && actual->aux==before->aux && actual->data_address==before->data_address && actual->aux_address==before->aux_address);
    assert(actual->data_bytes==before->data_bytes && actual->aux_bytes==before->aux_bytes);
}
static void object_prefix(uint8_t *bytes,unsigned completed) {
    size_t offset=(size_t)(object_storage-object);
    uint64_t pointer=VTABLE;uint32_t zero=0,eight=8;
    if(completed>=3)memcpy(bytes+offset,&pointer,8);
    if(completed>=4)memcpy(bytes+offset+8,&zero,4);
    if(completed>=5)memcpy(bytes+offset+12,&eight,4);
}
static void compare_native(JNPreparedCPU before) {
    uint8_t old_stack[sizeof(stack_bytes)],expected_stack[sizeof(stack_bytes)];
    uint8_t old_object[sizeof(object)],expected_object[sizeof(object)],math_object[sizeof(object)];
    memcpy(old_stack,stack_bytes,sizeof(stack_bytes));memcpy(old_object,object,sizeof(object));
    uint64_t ret=(uintptr_t)jn_owned_initializer_return;memcpy(stack_bytes+STACK_SLOT,&ret,8);
    jn_owned_native_input=before;memset(&jn_owned_native_output,0,sizeof(jn_owned_native_output));
    jn_owned_native_kind=0;jn_owned_native_entry=(uintptr_t)image;
    uint32_t csr_before,csr_after;__asm__ volatile("stmxcsr %0":"=m"(csr_before));
    jn_owned_initializer_enter();__asm__ volatile("stmxcsr %0":"=m"(csr_after));
    assert(csr_before==csr_after && jn_owned_native_kind==1);
    JNPreparedCPU expected=jn_owned_native_output;
    uint32_t expected_flags=(uint32_t)jn_owned_native_flags;
    memcpy(expected_object,object,sizeof(object));memcpy(expected_stack,stack_bytes,sizeof(stack_bytes));
    ret=RETURN;memcpy(expected_stack+STACK_SLOT,&ret,8);
    memcpy(math_object,old_object,sizeof(object));object_prefix(math_object,7);
    assert(!memcmp(expected_object,math_object,sizeof(object)) && !memcmp(expected_stack,old_stack,sizeof(stack_bytes)));
    memcpy(stack_bytes,old_stack,sizeof(stack_bytes));memcpy(object,old_object,sizeof(object));
    JNPreparedCPU actual=before;execute(&actual);
    assert(!stopped && done && executed==7 && actual.ip==RETURN);
    assert(!memcmp(actual.reg,expected.reg,sizeof(actual.reg)) && !memcmp(actual.xmm,expected.xmm,sizeof(actual.xmm)));
    /* XOR EDX,EDX defines all arithmetic flags except AF; later operations
     * preserve them. Compare every other captured RFLAGS bit. */
    assert(((actual.flags^expected_flags)&~16U)==0 && actual.mxcsr==expected.mxcsr);
    assert(!memcmp(expected_object,object,sizeof(object)) && !memcmp(expected_stack,stack_bytes,sizeof(stack_bytes)));
    assert(actual.reg[0]==before.reg[1] && actual.reg[2]==0 && actual.reg[4]==before.reg[4]+8);
    assert(!memcmp(image,original_code,sizeof(original_code)));
    check_unchanged_fields(&actual,&before);
}

static void check_rejected(JNPreparedCPU cpu,unsigned status,unsigned completed,uint64_t ip,uint64_t target) {
    JNPreparedCPU before=cpu,expected=cpu;
    uint8_t expected_object[sizeof(object)],old_stack[sizeof(stack_bytes)];
    memcpy(expected_object,object,sizeof(object));memcpy(old_stack,stack_bytes,sizeof(stack_bytes));
    assert(completed<7);
    if(completed>=1)expected.reg[0]=VTABLE;
    if(completed>=2) {
        expected.reg[2]=0;
        expected.flags=(expected.flags&~(1U|4U|64U|128U|2048U))|4U|64U;
    }
    if(completed>=6)expected.reg[0]=before.reg[1];
    object_prefix(expected_object,completed);
    execute(&cpu);
    if(stopped!=status || executed!=completed || cpu.ip!=ip || stopped_at!=target)
        fprintf(stderr,"rejection status=%u/%u count=%u/%u ip=%llx/%llx target=%llx/%llx\n",
                stopped,status,executed,completed,(unsigned long long)cpu.ip,(unsigned long long)ip,
                (unsigned long long)stopped_at,(unsigned long long)target);
    assert(stopped==status && !done && executed==completed && cpu.ip==ip && stopped_at==target);
    assert(!memcmp(cpu.reg,expected.reg,sizeof(cpu.reg)));
    assert(((cpu.flags^expected.flags)&(completed>=2 ? ~16U:UINT32_MAX))==0);
    assert(!memcmp(object,expected_object,sizeof(object)) && !memcmp(stack_bytes,old_stack,sizeof(stack_bytes)));
    check_unchanged_fields(&cpu,&before);
}

int main(void) {
    long page_value=sysconf(_SC_PAGESIZE);assert(page_value>0);
    size_t page=(size_t)page_value;assert(!(page&(page-1)));
    uintptr_t page_start=(uintptr_t)START&~(uintptr_t)(page-1);
    size_t code_offset=(size_t)((uintptr_t)START-page_start);
    assert(code_offset<=page && sizeof(original_code)<=page-code_offset);
    /* A hint cannot replace an existing mapping. Do not relocate or patch
     * the RIP-relative LEA to make a failed exact-address oracle appear valid. */
    void *mapping=mmap((void *)page_start,page,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);
    if(mapping==MAP_FAILED || (uintptr_t)mapping!=page_start) {
        fprintf(stderr,"exact owned Intel code mapping unavailable at %llx\n",(unsigned long long)page_start);
        if(mapping!=MAP_FAILED)assert(!munmap(mapping,page));
        return 1;
    }
    image=(uint8_t *)mapping+code_offset;
    memcpy(image,original_code,sizeof(original_code));
    assert(!mprotect(mapping,page,PROT_READ|PROT_EXEC));
    assert((uintptr_t)image==(uintptr_t)START && !memcmp(image,original_code,sizeof(original_code)));
    unsigned cases=0,rejected=0;
    for(unsigned flags=0;flags<64;flags++)for(unsigned variant=0;variant<16;variant++)for(unsigned offset=0;offset<8;offset++) {
        compare_native(setup(variant,offset,flags));cases++;
    }
    JNPreparedCPU captured=setup(0,0,0);
    memcpy(captured.reg,captured_reg,sizeof(captured_reg));memcpy(captured.xmm,captured_xmm,sizeof(captured_xmm));
    captured.reg[1]=object_base;captured.reg[4]=(uintptr_t)(stack_bytes+STACK_SLOT);captured.flags=captured_flags;
    memcpy(object_storage,captured_object,sizeof(captured_object));compare_native(captured);cases++;

    JNPreparedCPU cpu=setup(1,0,63);
    assert(original_mapped_code[0]!=original_code[0]);
    /* The retained old unsupported instruction contains only a bounded prefix,
     * currently one byte. It is not a captured old 26-byte function body. */
    memcpy(live_code,original_mapped_code,sizeof(original_mapped_code));
    check_rejected(cpu,JN_PREPARED_CODE_CHANGED,0,START,START);rejected++;
    for(unsigned i=0;i<7;i++) {
        cpu=setup(1,0,63);uint64_t at=START+instruction_offsets[i];
        if(i)deny_execute_at=at;else executable=0;
        check_rejected(cpu,JN_PREPARED_ACCESS,i,at,at);rejected++;
    }
    for(unsigned i=0;i<7;i++) {
        cpu=setup(1,0,63);uint64_t at=START+instruction_offsets[i];
        live_code[instruction_offsets[i]]^=1;
        check_rejected(cpu,JN_PREPARED_CODE_CHANGED,i,at,at);rejected++;
    }
    for(unsigned i=0;i<7;i++) {
        cpu=setup(1,0,63);quota=i;uint64_t at=START+instruction_offsets[i];
        check_rejected(cpu,JN_PREPARED_BUDGET,i,at,at);rejected++;
    }
    cpu=setup(1,0,63);output_write=0;
    check_rejected(cpu,JN_PREPARED_ACCESS,2,START+9,object_base);rejected++;
    /* Each scalar store is atomic in this scaffold. Earlier successful stores
     * remain visible when a later instruction cannot access its complete span. */
    for(unsigned limit=0;limit<16;limit++) {
        cpu=setup(1,0,63);object_limit=limit;
        unsigned prefix=limit<8 ? 2:limit<12 ? 3:4;
        unsigned displacement=prefix==2 ? 0:prefix==3 ? 8:12;
        check_rejected(cpu,JN_PREPARED_ACCESS,prefix,START+instruction_offsets[prefix],object_base+displacement);rejected++;
    }
    for(unsigned i=2;i<5;i++) {
        cpu=setup(1,0,63);deny_write_at=START+instruction_offsets[i];
        unsigned displacement=i==2 ? 0:i==3 ? 8:12;
        check_rejected(cpu,JN_PREPARED_ACCESS,i,deny_write_at,object_base+displacement);rejected++;
    }
    cpu=setup(1,0,63);cpu.reg[1]=0;
    check_rejected(cpu,JN_PREPARED_ACCESS,2,START+9,0);rejected++;
    cpu=setup(1,0,63);stack_read=0;
    check_rejected(cpu,JN_PREPARED_ACCESS,6,START+25,cpu.reg[4]);rejected++;
    cpu=setup(1,0,63);uint64_t bad=START+1;memcpy(stack_bytes+STACK_SLOT,&bad,8);
    check_rejected(cpu,JN_PREPARED_ABI,6,START+25,bad);rejected++;
    cpu=setup(1,0,63);cpu.reg[4]=(uintptr_t)(stack_bytes+4093);
    check_rejected(cpu,JN_PREPARED_ACCESS,6,START+25,cpu.reg[4]);rejected++;
    cpu=setup(1,0,63);cpu.reg[4]=UINT64_MAX-3;
    check_rejected(cpu,JN_PREPARED_ACCESS,6,START+25,cpu.reg[4]);rejected++;
    for(unsigned i=0;i<2;i++) {
        cpu=setup(1,0,63);cpu.ip=START+(i ? 26:1);
        check_rejected(cpu,JN_PREPARED_UNSUPPORTED,0,cpu.ip,cpu.ip);rejected++;
    }
    for(unsigned i=0;i<3;i++) {
        cpu=setup(1,0,63);cpu.reg[1]=object_base=UINT64_MAX-(3+4*i);
        unsigned prefix=2+i;
        uint64_t target=i ? 0:object_base;
        /* Virtual addresses map only to owned object_storage; no host pointer
         * near UINT64_MAX is dereferenced and no native oracle uses this input. */
        check_rejected(cpu,JN_PREPARED_ACCESS,prefix,START+instruction_offsets[prefix],target);rejected++;
    }
    assert(cases==8193 && rejected==52 && !memcmp(image,original_code,sizeof(original_code)));
    assert(!munmap(mapping,page));
    printf("{\"originalIntelReturnCases\":%u,\"checkedRejections\":%u,\"originalInstructions\":7,\"gameplay\":false}\n",cases,rejected);
}
