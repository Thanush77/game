/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Exact unchanged six-instruction caller on Intel versus generated native C.
 * The declared LeaveCriticalSection contract model is fixture-only. It does
 * not implement or independently qualify the actual retained Win32 backend. */
#include "PreparedPE.h"
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#define BASE UINT64_C(0x140000000)
#define START UINT64_C(0x1412e7f98)
#define IMPORT_PC UINT64_C(0x1412e7fa2)
#define IMPORT_NEXT UINT64_C(0x1412e7fa8)
#define SLOT UINT64_C(0x1418d43a4)
#define TARGET UINT64_C(0x7fff00001066)
#define RETURN UINT64_C(0x7ffd00000000)
#define IMAGE_BYTES ((size_t)64*1024*1024)
#include "CapturedConditionalLockInputs.h"

int captured_conditional_lock_execute(JNPreparedCPU *);
JNPreparedCPU jn_owned_native_input,jn_owned_native_output;
uint64_t jn_owned_host_rsp,jn_owned_native_entry,jn_owned_native_flags;
uint32_t jn_owned_initializer_host_mxcsr;
unsigned jn_owned_native_kind;
uint64_t jn_lock_model_saved_rax,jn_lock_model_rcx,jn_lock_model_rsp,jn_lock_model_return,jn_lock_model_count;
#if defined(__x86_64__)
void jn_owned_initializer_enter(void),jn_owned_initializer_return(void),jn_lock_import_model(void);
#endif
_Static_assert(offsetof(JNPreparedCPU,reg)==0 && offsetof(JNPreparedCPU,xmm)==160 &&
    offsetof(JNPreparedCPU,mxcsr)==416 && offsetof(JNPreparedCPU,flags)==424,"Owned native capture ABI");

static _Alignas(16) uint8_t stack_bytes[8192],object_bytes[80],iat_bytes[8];
static uint8_t *image;
static unsigned reason,done,executed,quota,executable,stack_read,stack_write,object_read,iat_read;
static size_t stack_limit,object_limit;
static uint64_t stop_target,stale_address;
static uint64_t get(const void *ptr,unsigned n){uint64_t v=0;memcpy(&v,ptr,n);return v;}
static void put(void *ptr,uint64_t v,unsigned n){memcpy(ptr,&v,n);}
static int contains(uint64_t at,size_t n,uint64_t base,size_t cap) {
    return at>=base && at-base<=cap && n<=cap-(size_t)(at-base);
}
static uint64_t entry_stack(void){return (uintptr_t)(stack_bytes+6152);}
static uint64_t object_address(void){return (uintptr_t)(object_bytes+16);}
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned why,uint64_t at) {
    (void)cpu;reason=why;stop_target=at;return 0;
}
int jn_prepared_has_exited(JNPreparedCPU *cpu){(void)cpu;return (int)done;}
int jn_prepared_budget(JNPreparedCPU *cpu,unsigned n) {
    return executed<=quota && n<=quota-executed ? 1:jn_prepared_stop(cpu,JN_PREPARED_BUDGET,cpu->ip);
}
int jn_prepared_account(JNPreparedCPU *cpu,unsigned n) {
    (void)cpu;assert(executed<=quota && n<=quota-executed);executed+=n;return 1;
}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *cpu,uint64_t at,unsigned n,const uint8_t *bytes) {
    if(!executable)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,at);
    if(at==stale_address)return jn_prepared_stop(cpu,JN_PREPARED_CODE_CHANGED,at);
    if(contains(at,n,START,sizeof(original_code)) && !memcmp(original_code+(size_t)(at-START),bytes,n))return 1;
    return jn_prepared_stop(cpu,JN_PREPARED_CODE_CHANGED,at);
}
uint8_t *jn_prepared_memory(JNPreparedCPU *cpu,uint64_t at,size_t n,int write) {
    if((write ? stack_write:stack_read) && contains(at,n,(uintptr_t)stack_bytes,stack_limit))return stack_bytes+(size_t)(at-(uintptr_t)stack_bytes);
    if(object_read && !write && contains(at,n,object_address(),object_limit))return object_bytes+16+(size_t)(at-object_address());
    if(iat_read && !write && contains(at,n,SLOT,sizeof(iat_bytes)))return iat_bytes+(size_t)(at-SLOT);
    (void)jn_prepared_stop(cpu,JN_PREPARED_ACCESS,at);return NULL;
}
int jn_prepared_stack_return(JNPreparedCPU *cpu) {
    uint8_t *slot=jn_prepared_memory(cpu,cpu->reg[4],8,0);if(!slot)return 0;
    uint64_t next=get(slot,8);
    if(next!=RETURN && next!=IMPORT_NEXT)return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,next);
    cpu->reg[4]+=8;cpu->ip=next;if(next==RETURN)done=1;return 1;
}
int jn_prepared_import_call(JNPreparedCPU *cpu,uint64_t slot,uint64_t next) {
    if(slot!=SLOT || next!=IMPORT_NEXT)return jn_prepared_stop(cpu,JN_PREPARED_ABI,slot);
    uint8_t *cell=jn_prepared_memory(cpu,slot,8,0);if(!cell)return 0;
    if(get(cell,8)!=TARGET || (cpu->reg[4]&15) || cpu->reg[4]<8)
        return jn_prepared_stop(cpu,JN_PREPARED_ABI,(cpu->reg[4]&15) || cpu->reg[4]<8 ? cpu->reg[4]:get(cell,8));
    uint8_t *frame=jn_prepared_memory(cpu,cpu->reg[4]-8,48,1);if(!frame)return 0;
    put(frame,next,8);cpu->reg[4]-=8;
    /* Controlled callee contract: preserve all CPU fields, flags and memory;
     * observe the argument and actual pushed return, then checked normal RET. */
    jn_lock_model_rcx=cpu->reg[1];jn_lock_model_rsp=cpu->reg[4];
    jn_lock_model_return=get(frame,8);jn_lock_model_count++;
    return jn_prepared_stack_return(cpu);
}
static void reset_execution(void) {
    reason=done=executed=0;quota=100;stop_target=stale_address=0;
    executable=stack_read=stack_write=object_read=iat_read=1;
    stack_limit=sizeof(stack_bytes);object_limit=40;
    jn_lock_model_count=0;jn_lock_model_rcx=jn_lock_model_rsp=jn_lock_model_return=UINT64_MAX;
}
static JNPreparedCPU setup(unsigned variant,unsigned pattern) {
    JNPreparedCPU cpu={0};
    for(unsigned i=0;i<16;i++) {
        cpu.reg[i]=UINT64_C(0x9ac3000000000000)+(uint64_t)variant*0x10000+i;
        for(unsigned j=0;j<16;j++)cpu.xmm[i][j]=(uint8_t)(variant*5+i*17+j);
    }
    if(!variant){memcpy(cpu.reg,captured_reg,sizeof(cpu.reg));memcpy(cpu.xmm,captured_xmm,sizeof(cpu.xmm));}
    memset(stack_bytes,0x5a,sizeof(stack_bytes));memset(object_bytes,0xa3,sizeof(object_bytes));
    memcpy(object_bytes+16,captured_object,40);
    if(pattern==0)put(object_bytes+16,0,8);
    if(pattern==2)put(object_bytes+16,UINT64_C(0x8000000000000000),8);
    if(pattern==3)put(object_bytes+16,UINT64_C(0x0000000100000000),8);
    put(iat_bytes,TARGET,8);
    cpu.ip=START;cpu.reg[1]=object_address();cpu.reg[4]=entry_stack();put(stack_bytes+6152,RETURN,8);
    cpu.flags=variant ? (variant&1 ? 0xad7U:0x202U):captured_flags;
    cpu.mxcsr=0x1f80|(variant&63);cpu.x87_control=0x37f;
    cpu.gs_base=0x9922;cpu.data_address=0x5555;cpu.aux_address=0x7777;
    reset_execution();return cpu;
}
static int execute(JNPreparedCPU *cpu) {
    for(unsigned i=0;i<16 && !done && !reason;i++)if(!captured_conditional_lock_execute(cpu))return 0;
    assert(done || reason);return done && !reason;
}
static void unchanged(const JNPreparedCPU *a,const JNPreparedCPU *b) {
    assert(!memcmp(a->reg,b->reg,sizeof(a->reg)) && !memcmp(a->xmm,b->xmm,sizeof(a->xmm)));
    assert(a->ip==b->ip && a->flags==b->flags && a->mxcsr==b->mxcsr && a->x87_control==b->x87_control);
    assert(a->gs_base==b->gs_base && a->data_address==b->data_address && a->aux_address==b->aux_address);
    assert(a->data_bytes==b->data_bytes && a->aux_bytes==b->aux_bytes && a->completed==b->completed);
    assert(a->data==b->data && a->aux==b->aux && a->context==b->context);
}
#if defined(__x86_64__)
static void compare_native(JNPreparedCPU before,unsigned calls) {
    uint8_t old_stack[sizeof(stack_bytes)],native_stack[sizeof(stack_bytes)],old_object[sizeof(object_bytes)],old_iat[sizeof(iat_bytes)];
    memcpy(old_stack,stack_bytes,sizeof(stack_bytes));memcpy(old_object,object_bytes,sizeof(object_bytes));memcpy(old_iat,iat_bytes,sizeof(iat_bytes));
    put(stack_bytes+6152,(uintptr_t)jn_owned_initializer_return,8);
    jn_owned_native_input=before;memset(&jn_owned_native_output,0,sizeof(jn_owned_native_output));jn_owned_native_kind=0;
    jn_owned_native_entry=(uintptr_t)image+(START-BASE);
    uint32_t host_before,host_after;__asm__ volatile("stmxcsr %0":"=m"(host_before));
    jn_owned_initializer_enter();__asm__ volatile("stmxcsr %0":"=m"(host_after));
    assert(host_before==host_after && jn_owned_native_kind==1);
    JNPreparedCPU expected=jn_owned_native_output;expected.flags=(uint32_t)jn_owned_native_flags;
    assert(jn_lock_model_count==calls);
    if(calls)assert(jn_lock_model_rcx==object_address() && jn_lock_model_rsp==entry_stack()-48 &&
                    jn_lock_model_return==(uintptr_t)image+(IMPORT_NEXT-BASE));
    else assert(jn_lock_model_rcx==UINT64_MAX && jn_lock_model_rsp==UINT64_MAX && jn_lock_model_return==UINT64_MAX);
    assert(!memcmp(object_bytes,old_object,sizeof(object_bytes)) && !memcmp(iat_bytes,old_iat,sizeof(iat_bytes)));
    memcpy(native_stack,stack_bytes,sizeof(stack_bytes));
    /* Normalize only the two known code return tokens in their exact slots. */
    put(native_stack+6152,RETURN,8);
    if(calls) {
        assert(get(native_stack+6104,8)==(uintptr_t)image+(IMPORT_NEXT-BASE));
        put(native_stack+6104,IMPORT_NEXT,8);
    }
    memcpy(stack_bytes,old_stack,sizeof(stack_bytes));reset_execution();
    JNPreparedCPU actual=before;assert(execute(&actual));
    assert(!memcmp(actual.reg,expected.reg,sizeof(actual.reg)) && !memcmp(actual.xmm,expected.xmm,sizeof(actual.xmm)));
    assert(actual.flags==expected.flags && actual.mxcsr==expected.mxcsr);
    assert(actual.ip==RETURN && actual.reg[4]==entry_stack()+8 && executed==(calls ? 6U:5U));
    assert(!memcmp(stack_bytes,native_stack,sizeof(stack_bytes)) && !memcmp(object_bytes,old_object,sizeof(object_bytes)));
    assert(!memcmp(iat_bytes,old_iat,sizeof(iat_bytes)) && jn_lock_model_count==calls);
    if(calls)assert(jn_lock_model_rcx==object_address() && jn_lock_model_rsp==entry_stack()-48 && jn_lock_model_return==IMPORT_NEXT);
    else assert(jn_lock_model_rcx==UINT64_MAX && jn_lock_model_rsp==UINT64_MAX && jn_lock_model_return==UINT64_MAX);
    assert(actual.x87_control==before.x87_control && actual.gs_base==before.gs_base && actual.context==before.context);
    assert(actual.data==before.data && actual.aux==before.aux && actual.data_address==before.data_address && actual.aux_address==before.aux_address);
    assert(actual.data_bytes==before.data_bytes && actual.aux_bytes==before.aux_bytes && actual.completed==1);
}
#endif
int main(void) {
    static const uint8_t exact[21]={0x48,0x83,0xec,0x28,0x48,0x83,0x39,0x00,0x74,0x06,0xff,0x15,0xfc,0xc3,0x5e,0x00,0x48,0x83,0xc4,0x28,0xc3};
    assert(sizeof(original_code)==sizeof(exact) && !memcmp(original_code,exact,sizeof(exact)));
    image=mmap(NULL,IMAGE_BYTES,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANON,-1,0);assert(image!=MAP_FAILED);
    memcpy(image+(START-BASE),original_code,sizeof(original_code));
    unsigned cases=0,rejected=0;
#if defined(__x86_64__)
    put(image+(SLOT-BASE),(uintptr_t)jn_lock_import_model,8);
    size_t page=(size_t)sysconf(_SC_PAGESIZE);assert(page && !(page&(page-1)));
    assert(!mprotect(image,IMAGE_BYTES,PROT_READ));
    assert(!mprotect(image+((START-BASE)&~(page-1)),page,PROT_READ|PROT_EXEC));
    for(unsigned variant=0;variant<64;variant++)for(unsigned pattern=0;pattern<4;pattern++) {
        compare_native(setup(variant,pattern),pattern!=0);cases++;
    }
#endif
    for(unsigned mode=0;mode<24;mode++) {
        JNPreparedCPU cpu=setup(7,1);unsigned expected=JN_PREPARED_ACCESS;
        if(mode==0)executable=0;
        if(mode==1){stale_address=START;expected=JN_PREPARED_CODE_CHANGED;}
        if(mode==2){quota=0;expected=JN_PREPARED_BUDGET;}
        if(mode==3)object_read=0;
        if(mode==4)object_limit=7;
        if(mode==5)cpu.reg[1]=0;
        if(mode==6)iat_read=0;
        if(mode==7){put(iat_bytes,0,8);expected=JN_PREPARED_ABI;}
        if(mode==8)stack_write=0;
        if(mode==9)stack_limit=6151;
        if(mode==10)stack_read=0;
        if(mode==11){cpu.reg[4]++;expected=JN_PREPARED_ABI;}
        if(mode==12){quota=3;expected=JN_PREPARED_BUDGET;}
        if(mode==13){quota=4;expected=JN_PREPARED_BUDGET;}
        if(mode==14){quota=5;expected=JN_PREPARED_BUDGET;}
        if(mode==15){stale_address=IMPORT_PC;expected=JN_PREPARED_CODE_CHANGED;}
        if(mode==16){stale_address=START+20;expected=JN_PREPARED_CODE_CHANGED;}
        if(mode==17){put(stack_bytes+6152,UINT64_C(0x1234),8);expected=JN_PREPARED_CONTROL;}
        if(mode==18){cpu.ip=START+1;expected=JN_PREPARED_UNSUPPORTED;}
        if(mode>=19 && mode<=22){cpu.ip=IMPORT_PC;cpu.reg[4]-=40;expected=JN_PREPARED_ABI;}
        if(mode==21)cpu.reg[4]=7;
        if(mode==22){cpu.reg[4]=16;expected=JN_PREPARED_ACCESS;}
        if(mode==23){stale_address=START+4;expected=JN_PREPARED_CODE_CHANGED;}
        JNPreparedCPU before=cpu;uint8_t object_before[sizeof(object_bytes)],stack_before[sizeof(stack_bytes)];
        memcpy(object_before,object_bytes,sizeof(object_bytes));memcpy(stack_before,stack_bytes,sizeof(stack_bytes));
        int ok;
        if(mode>=19 && mode<=22)ok=jn_prepared_import_call(&cpu,mode==19 ? SLOT+8:SLOT,mode==20 ? IMPORT_NEXT+1:IMPORT_NEXT);
        else ok=execute(&cpu);
        if(ok || done || reason!=expected)fprintf(stderr,"conditional-lock reject%u ok=%d reason=%u expected=%u ip=%llx target=%llx\n",mode,ok,reason,expected,(unsigned long long)cpu.ip,(unsigned long long)stop_target);
        assert(!ok && !done && reason==expected && !memcmp(object_bytes,object_before,sizeof(object_bytes)));
        if(mode<=2 || mode==18 || (mode>=19 && mode<=22)) {
            unchanged(&cpu,&before);assert(!executed && !jn_lock_model_count && !memcmp(stack_bytes,stack_before,sizeof(stack_bytes)));
        }
        if(mode==12 || mode==15)assert(executed==3 && !jn_lock_model_count);
        if(mode==13)assert(executed==4 && jn_lock_model_count==1);
        if(mode==14 || mode==16)assert(executed==5 && jn_lock_model_count==1);
        rejected++;
    }
    assert(!munmap(image,IMAGE_BYTES));
    printf("{\"controlledImportIntelReturnCases\":%u,\"checkedRejections\":%u,"
        "\"callerInstructions\":6,\"callerBytes\":21,\"importModelFixtureOnly\":true,"
        "\"actualBackendQualified\":false,\"fullRegistersXMMDefinedFlagsMXCSRObjectGapsAndStackCompared\":true,"
        "\"actualMXCSRNotCaptured\":true,\"gameplay\":false}\n",cases,rejected);
}
