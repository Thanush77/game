#ifdef JN_GENERATED_OWNED_MAC_PREPARATION
/* Generated-fixture proof driver. Owned code only, no artifact loading. */
#include <stdint.h>
static uint64_t generated_now_ns=100;
static int generated_now(uint64_t *value) { *value=generated_now_ns;return 1; }
#define JN_PREPARED_MAC_PREPARATION_NOW_NS generated_now
#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
#include "GeneratedDescriptors.inc"
typedef struct { JNPreparedSession *session;JNPreparedWin32 *windows; } GeneratedFixture;
static uint64_t generated_token(const char *name) {
    for(unsigned n=0;n<KERNEL_EXPORT_COUNT;n++)if(!strcmp(kernel_exports[n].name,name))return JN_PREPARED_KERNEL32_BASE+kernel_exports[n].rva;
    assert(0);return 0;
}
static void generated_create(GeneratedFixture *fixture,int preparation) {
    /* Deterministic, explicit fixture inputs: fresh isolated process identity,
     * pointer encoding secret and monotonic clock. No guest result is injected. */
    atomic_store_explicit(&next_identity,1,memory_order_relaxed);generated_now_ns=100;
    memset(fixture,0,sizeof(*fixture));fixture->windows=jn_prepared_win32_create();assert(fixture->windows);
    JNPreparedWin32 *windows=fixture->windows;windows->pointer_secret=UINT64_C(0x123456789abcdef0);
    assert(jn_prepared_win32_configure_modern_critical_sections(windows));
    assert(jn_prepared_win32_configure_primary_fls(windows));
    JNPreparedBackend backend=jn_prepared_win32_backend(windows);int error;
    fixture->session=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&error);
    assert(fixture->session && !error);JNPreparedCPU *cpu=&fixture->session->cpu;
    assert(invoke(windows,cpu,generated_token("GetProcessHeap")));uint64_t heap=cpu->reg[0];
    cpu->reg[1]=heap;cpu->reg[2]=8;cpu->reg[8]=8192;
    assert(invoke(windows,cpu,generated_token("HeapAlloc")) && cpu->reg[0]);uint64_t allocation=cpu->reg[0];
    for(unsigned n=0;n<65;n++) {
        cpu->reg[1]=allocation+n*48;
        assert(invoke(windows,cpu,generated_token("InitializeCriticalSection")));
    }
    assert(windows->critical_count==65 && windows->critical_capacity==128 && windows->critical!=windows->critical_inline);
    cpu->reg[1]=0;assert(invoke(windows,cpu,generated_token("FlsAlloc")) && cpu->reg[0]==1);
    cpu->reg[1]=1;cpu->reg[2]=allocation;assert(invoke(windows,cpu,generated_token("FlsSetValue")));
    assert(invoke(windows,cpu,generated_token("TlsAlloc")) && cpu->reg[0]==0);
    cpu->reg[1]=0;cpu->reg[2]=allocation+16;assert(invoke(windows,cpu,generated_token("TlsSetValue")));
    cpu->reg[1]=0;cpu->reg[2]=2;cpu->reg[8]=7;cpu->reg[9]=0;
    assert(invoke(windows,cpu,generated_token("CreateSemaphoreA")) && cpu->reg[0]);
    assert(windows->semaphores[0].active && windows->semaphores[0].count==2);
    for(unsigned n=0;n<16;n++)if(n!=4)cpu->reg[n]=UINT64_C(0x12340000)+n;
    memset(cpu->xmm,0x7d,sizeof(cpu->xmm));cpu->flags=0x202;cpu->completed=0x91;
    if(preparation) {
        JNPreparedMacPreparationConfig config={JN_MAC_PREPARATION_ABI,sizeof(*cpu),
            JN_MAC_PREPARATION_RUNTIME_BINDING,jn_prepared_input_sha256,JN_MAC_PREPARATION_FIXTURE_SHA256,
            generated_roots,sizeof(generated_roots)/sizeof(*generated_roots),100,100000,110000,100,0,100};
        assert(!jn_prepared_mac_preparation_configure_owned(fixture->session,&config));
    }
}
static void generated_destroy(GeneratedFixture *fixture) {
    jn_prepared_session_destroy(fixture->session);jn_prepared_win32_destroy(fixture->windows);
}
static int generated_step(GeneratedFixture *fixture) {
    JNPreparedResult result;int status=jn_prepared_session_step(fixture->session,3,&result);
    assert(!memcmp(&result,&fixture->session->result,sizeof(result)) && !result.interpreter_instructions);return status;
}
static void generated_pause(GeneratedFixture *fixture,uint64_t ip) {
    uint64_t paused=0;unsigned count=0;
    do { assert(generated_step(fixture)==JN_PREPARED_BUDGET && ++count<100); }
    while(!jn_prepared_mac_preparation_paused(fixture->session,&paused));
    assert(paused==ip);
}
static void generated_finish(GeneratedFixture *fixture) {
    unsigned count=0;while(generated_step(fixture)==JN_PREPARED_BUDGET)assert(++count<100);
    JNPreparedSession *session=fixture->session;uint64_t value;
    memcpy(&value,session->context.image+GENERATED_DATA-jn_prepared_base,8);
    assert(session->result.status==JN_PREPARED_OK && session->result.exited && session->result.exit_code==42);
    assert(session->result.native_instructions==21 && session->result.api_calls==1 && value==42);
}
/* Owned populated state snapshot across admission. No pointer normalization:
 * it is the SAME live guest/backend, with deep copies of dynamic buffers. */
typedef struct {
    JNPreparedCPU cpu;JNPreparedContext context;JNPreparedResult result;JNPreparedProcess process;
    JNPreparedWin32 windows;JNPreparedMacPreparationState preparation;
    JNMacPreparationEntry *entries;uint64_t *returns;CriticalSection *critical;
    uint8_t *image,*stack,*thread,*heap,*pages,*dirty;
} GeneratedSnapshot;
static void generated_snapshot(GeneratedFixture *fixture,GeneratedSnapshot *snapshot) {
    JNPreparedSession *session=fixture->session;memset(snapshot,0,sizeof(*snapshot));
    snapshot->cpu=session->cpu;snapshot->context=session->context;snapshot->result=session->result;
    snapshot->process=*session->context.process;snapshot->windows=*fixture->windows;
    snapshot->preparation=*session->context.process->mac_preparation;
#define COPY(field,source,bytes) snapshot->field=malloc(bytes);assert(snapshot->field);memcpy(snapshot->field,source,bytes)
    COPY(entries,snapshot->preparation.entries,snapshot->preparation.count*sizeof(*snapshot->entries));
    COPY(returns,snapshot->preparation.returns,snapshot->preparation.return_count*sizeof(*snapshot->returns));
    COPY(critical,fixture->windows->critical,fixture->windows->critical_capacity*sizeof(*snapshot->critical));
    COPY(image,session->context.image,mapped_image_bytes());COPY(stack,session->context.stack,STACK_SIZE);
    COPY(thread,session->context.thread,THREAD_SIZE);COPY(heap,fixture->windows->heap,HEAP_BYTES);
    COPY(pages,session->context.image_pages,mapped_image_bytes()/PAGE_BYTES);
    COPY(dirty,session->context.image_dirty,mapped_image_bytes()/PAGE_BYTES);
#undef COPY
}
static void generated_install(GeneratedFixture *fixture,const JNPreparedMacPreparationModule *module) {
    GeneratedSnapshot snapshot;generated_snapshot(fixture,&snapshot);JNPreparedSession *session=fixture->session;
    assert(!jn_prepared_mac_preparation_install_static_owned(session,module));
    assert(!memcmp(&snapshot.cpu,&session->cpu,sizeof(snapshot.cpu)) && !memcmp(&snapshot.context,&session->context,sizeof(snapshot.context)));
    assert(!memcmp(&snapshot.result,&session->result,sizeof(snapshot.result)) && !memcmp(&snapshot.process,session->context.process,sizeof(snapshot.process)));
    assert(!memcmp(&snapshot.windows,fixture->windows,sizeof(snapshot.windows)));
#define SAME(field,source,bytes) assert(!memcmp(snapshot.field,source,bytes));free(snapshot.field)
    SAME(critical,fixture->windows->critical,fixture->windows->critical_capacity*sizeof(*snapshot.critical));
    SAME(image,session->context.image,mapped_image_bytes());SAME(stack,session->context.stack,STACK_SIZE);
    SAME(thread,session->context.thread,THREAD_SIZE);SAME(heap,fixture->windows->heap,HEAP_BYTES);
    SAME(pages,session->context.image_pages,mapped_image_bytes()/PAGE_BYTES);
    SAME(dirty,session->context.image_dirty,mapped_image_bytes()/PAGE_BYTES);
#undef SAME
    JNPreparedMacPreparationState *now=session->context.process->mac_preparation;
    assert(now->modules==snapshot.preparation.modules+1 && now->generation==snapshot.preparation.generation+1);
    assert(now->native_deadline_ns==snapshot.preparation.native_deadline_ns && now->process_deadline_ns==snapshot.preparation.process_deadline_ns);
    assert(now->maximum_native_instructions==snapshot.preparation.maximum_native_instructions && now->post_anchor_allowance==snapshot.preparation.post_anchor_allowance);
    for(size_t n=0;n<snapshot.preparation.count;n++) {
        JNMacPreparationEntry *entry=mac_preparation_find(now,snapshot.entries[n].instruction.address);assert(entry);
        if(!(snapshot.entries[n].instruction.flags&JN_MAC_PREPARATION_UNSUPPORTED))assert(!memcmp(entry,snapshot.entries+n,sizeof(*entry)));
    }
    for(size_t n=0;n<snapshot.preparation.return_count;n++)assert(jn_prepared_targets_contain(now->returns,now->return_count,snapshot.returns[n],1));
    free(snapshot.entries);free(snapshot.returns);
}
static void generated_compare_final(GeneratedFixture *reference,GeneratedFixture *incremental) {
    JNPreparedSession *left=reference->session,*right=incremental->session;
    JNPreparedCPU a=left->cpu,b=right->cpu;a.context=b.context=NULL;
    assert(!memcmp(&a,&b,sizeof(a)) && !memcmp(&left->result,&right->result,sizeof(left->result)));
    assert(left->context.remaining==right->context.remaining && left->context.callback_depth==right->context.callback_depth);
#define SAME(field,bytes) assert(!memcmp(left->context.field,right->context.field,bytes))
    SAME(image,mapped_image_bytes());SAME(stack,STACK_SIZE);SAME(thread,THREAD_SIZE);
    SAME(image_pages,mapped_image_bytes()/PAGE_BYTES);SAME(image_dirty,mapped_image_bytes()/PAGE_BYTES);
#undef SAME
    JNPreparedWin32 wa=*reference->windows,wb=*incremental->windows;
    assert(!wa.registry && !wb.registry && wa.files->count==1 && wb.files->count==1);
    assert(!memcmp(wa.files->nodes,wb.files->nodes,sizeof(JNFileNode)));
    assert(!wa.files->provider.read && !wb.files->provider.read);
    /* GDI/files stay unused in this fixture; their pointer identities differ.
     * This is NOT a populated GDI/file/registry/callback preservation proof. */
    wa.heap=wb.heap=NULL;wa.critical=wb.critical=NULL;wa.gdi=wb.gdi=NULL;wa.files=wb.files=NULL;
    assert(!memcmp(&wa,&wb,sizeof(wa)));
    assert(!memcmp(reference->windows->heap,incremental->windows->heap,HEAP_BYTES));
    assert(!memcmp(reference->windows->critical,incremental->windows->critical,
                   reference->windows->critical_capacity*sizeof(CriticalSection)));
}
int main(void) {
    GeneratedFixture normal,incremental;generated_create(&normal,0);generated_finish(&normal);
    generated_create(&incremental,1);generated_pause(&incremental,GENERATED_LOAD);
    generated_install(&incremental,&generated_first);generated_pause(&incremental,GENERATED_INCREMENT);
    generated_install(&incremental,&generated_second);generated_finish(&incremental);
    assert(incremental.session->context.process->mac_preparation->handoffs>0);
    assert(!incremental.session->context.process->mac_preparation->paused);
    generated_compare_final(&normal,&incremental);
    generated_destroy(&normal);generated_destroy(&incremental);
    puts("{\"normalFullStaticGeneratedOracle\":true,\"genuineGeneratedLocalGotos\":true,\"typedOwnerHandoffObserved\":true,\"nativeInstructions\":21,\"apiCalls\":1,\"deepAdmissionStateCompared\":true,\"finalCPUResultAndPopulatedMemoryCompared\":true,\"grownCriticalRegistryTLSFLSSemaphoreStateCompared\":true,\"nativeArtifactAdmissionComplete\":false,\"mechanismUsableForGTA\":false,\"phoneUsed\":false,\"gameplay\":false}");
}

#else
/* V2 OWNED synthetic native program + actual staged PE/Win32 core. Not GTA.
 * Generated-group/full-static oracle is a separate required owned fixture.
 * No SDK/decoder/compiler is invoked by this fixture. Static effect handlers
 * represent the exact bytes below. This qualifies the seam, not instruction
 * translation or loadable/generated native-artifact admission. */
#include <stdint.h>
#include <stddef.h>
static uint64_t fixture_now_ns=100;
static unsigned before_commit_action;
static void fixture_before_commit(void *session);
#define JN_PREPARED_MAC_PREPARATION_BEFORE_COMMIT(s) fixture_before_commit((void *)(s))
static void *cancel_on_clock;
static void fixture_cancel_clock(void *);
static int fixture_now(uint64_t *value) {
    if(cancel_on_clock) { void *session=cancel_on_clock;cancel_on_clock=NULL;fixture_cancel_clock(session); }
    *value=fixture_now_ns;return 1;
}
#define JN_PREPARED_MAC_PREPARATION_NOW_NS fixture_now
#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>

static void fixture_cancel_clock(void *opaque) { jn_prepared_session_cancel(opaque); }
static void fixture_before_commit(void *opaque) {
    JNPreparedSession *session=opaque;
    if(before_commit_action==1)jn_prepared_session_cancel(session);
    if(before_commit_action==2)fixture_now_ns=session->context.process->mac_preparation->native_deadline_ns;
    /* The next clock read occurs in final bounds validation, after the first
     * cancellation acquire load. Only the last pre-commit load can catch it. */
    if(before_commit_action==3)cancel_on_clock=session;
}
#define PC(offset) (UINT64_C(0x140000000)+(offset))
#define DATA PC(0x1100)
const uint8_t jn_prepared_original[64]={0};
const size_t jn_prepared_original_size=64,jn_prepared_image_size=8192;
const uint64_t jn_prepared_base=PC(0),jn_prepared_entry=PC(0x100);
const uint32_t jn_prepared_guard_version=2;
const char jn_prepared_input_sha256[]=JN_MAC_PREPARATION_INPUT_SHA256;
const uint8_t jn_prepared_image[8192]={
    [0x100]=0x48,0x83,0xec,0x28,                 /* sub rsp,40 */
    [0x104]=0xb9,0x78,0x56,0x34,0x12,           /* mov ecx,0x12345678 */
    [0x109]=0xff,0x15,0xf1,0x0e,0,0,            /* call [IAT] */
    [0x10f]=0xe8,0x6c,0,0,0,                    /* call 180 */
    [0x114]=0xe8,0x67,0,0,0,                    /* call 180 again */
    [0x119]=0x48,0x83,0xc4,0x28,                 /* add rsp,40 */
    [0x11d]=0xc3,
    [0x180]=0x48,0x8b,0x05,0x79,0x0f,0,0,       /* mov rax,[DATA] */
    [0x187]=0xe8,0x34,0,0,0,                    /* call 1c0 */
    [0x18c]=0x48,0x89,0x05,0x6d,0x0f,0,0,       /* mov [DATA],rax */
    [0x193]=0xc3,
    [0x1c0]=0x48,0x8d,0x40,0x01,                /* lea rax,[rax+1] */
    [0x1c4]=0x48,0x89,0xc3,                     /* mov rbx,rax */
    [0x1c7]=0xc3,
    [0x1100]=40,
};
const JNPreparedSection jn_prepared_sections[]={{0,4096,5},{4096,4096,3}};
const size_t jn_prepared_section_count=2;
const JNPreparedImport jn_prepared_imports[]={{0x1000,4,"kernel32.dll","SetLastError"}};
const size_t jn_prepared_import_count=1;
const uint64_t jn_prepared_code_targets[]={PC(0x100),PC(0x104),PC(0x109),PC(0x10f),PC(0x114),PC(0x119),PC(0x11d),PC(0x180)};
const size_t jn_prepared_code_target_count=8;
const uint64_t jn_prepared_return_sites[]={PC(0x10f),PC(0x114),PC(0x119),PC(0x1ff)};
const size_t jn_prepared_return_site_count=4;
const uint32_t jn_prepared_tls_template=0,jn_prepared_tls_bytes=0,jn_prepared_tls_zeros=0,jn_prepared_tls_index=0;
const uint64_t jn_prepared_tls_callbacks[]={0};
const size_t jn_prepared_tls_callback_count=0;
const JNPreparedResource jn_prepared_resources[]={{0}};
const size_t jn_prepared_resource_count=0;

static int effect_load(JNPreparedCPU *cpu) {
    const uint8_t *p=jn_prepared_memory(cpu,DATA,8,0);if(!p)return 0;
    memcpy(&cpu->reg[0],p,8);cpu->ip=PC(0x187);return 1;
}
static int effect_call(JNPreparedCPU *cpu) { return jn_prepared_stack_call(cpu,PC(0x1c0),PC(0x18c)); }
static int effect_store(JNPreparedCPU *cpu) {
    uint8_t *p=jn_prepared_memory(cpu,DATA,8,1);if(!p)return 0;
    memcpy(p,&cpu->reg[0],8);cpu->ip=PC(0x193);return 1;
}
static int effect_return(JNPreparedCPU *cpu) { return jn_prepared_stack_return(cpu); }
static int effect_lea(JNPreparedCPU *cpu) { cpu->reg[0]++;cpu->ip=PC(0x1c4);return 1; }
static int effect_mov(JNPreparedCPU *cpu) { cpu->reg[3]=cpu->reg[0];cpu->ip=PC(0x1c7);return 1; }
static const JNPreparedMacPreparationInstruction roots[]={
    {PC(0x100),4,0,{0x48,0x83,0xec,0x28},NULL},
    {PC(0x104),5,0,{0xb9,0x78,0x56,0x34,0x12},NULL},
    {PC(0x109),6,0,{0xff,0x15,0xf1,0x0e,0,0},NULL},
    {PC(0x10f),5,JN_MAC_PREPARATION_DIRECT_CALL,{0xe8,0x6c,0,0,0},NULL},
    {PC(0x114),5,JN_MAC_PREPARATION_DIRECT_CALL,{0xe8,0x67,0,0,0},NULL},
    {PC(0x119),4,0,{0x48,0x83,0xc4,0x28},NULL},
    {PC(0x11d),1,0,{0xc3},NULL},
    {PC(0x180),7,JN_MAC_PREPARATION_UNSUPPORTED,{0x48,0x8b,0x05,0x79,0x0f,0,0},NULL},
};
static const JNPreparedMacPreparationInstruction first_instructions[]={
    {PC(0x180),7,0,{0x48,0x8b,0x05,0x79,0x0f,0,0},effect_load},
    {PC(0x187),5,JN_MAC_PREPARATION_DIRECT_CALL,{0xe8,0x34,0,0,0},effect_call},
    {PC(0x18c),7,0,{0x48,0x89,0x05,0x6d,0x0f,0,0},effect_store},
    {PC(0x193),1,0,{0xc3},effect_return},
    {PC(0x1c0),4,JN_MAC_PREPARATION_UNSUPPORTED,{0x48,0x8d,0x40,0x01},NULL},
};
static const uint64_t first_returns[]={PC(0x18c)};
static const JNPreparedMacPreparationInstruction second_instructions[]={
    {PC(0x1c0),4,0,{0x48,0x8d,0x40,0x01},effect_lea},
    {PC(0x1c4),3,0,{0x48,0x89,0xc3},effect_mov},
    {PC(0x1c7),1,0,{0xc3},effect_return},
};
#define BINDINGS JN_MAC_PREPARATION_ABI,sizeof(JNPreparedCPU),JN_MAC_PREPARATION_RUNTIME_BINDING,jn_prepared_input_sha256,JN_MAC_PREPARATION_FIXTURE_SHA256
static const JNPreparedMacPreparationModule first_module={BINDINGS,first_instructions,5,first_returns,1};
static const JNPreparedMacPreparationModule second_module={BINDINGS,second_instructions,3,NULL,0};
static void fixture_rsp(JNPreparedCPU *cpu,int subtract) {
    uint64_t before=cpu->reg[4],operand=40,result=subtract ? before-operand:before+operand;
    unsigned parity=(unsigned)(result&255);parity^=parity>>4;parity^=parity>>2;parity^=parity>>1;
    uint32_t flags=(!result ? 64U:0U)|(uint32_t)((result>>63)<<7)|(!(parity&1U) ? 4U:0U)|
        ((before^operand^result)&16 ? 16U:0U);
    if(subtract ? before<operand:result<before)flags|=1;
    if((subtract ? (before^operand)&(before^result):~(before^operand)&(before^result))>>63)flags|=2048;
    cpu->flags=(cpu->flags&~0x8d5U)|flags;cpu->reg[4]=result;
}

/* Same local-jump shape as generated groups: outer hooks alone cannot catch
 * the inline transfer to 180. Its budget hook must pause before the old stop. */
int jn_prepared_execute(JNPreparedCPU *cpu) {
    for(;;) {
        if(jn_prepared_has_exited(cpu))return 1;
        if(jn_prepared_dispatch_transfer(cpu))return 2;
        const JNPreparedMacPreparationInstruction *instruction=NULL;
        for(size_t n=0;n<sizeof(roots)/sizeof(*roots);n++)if(roots[n].address==cpu->ip)instruction=roots+n;
        if(!instruction)return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,cpu->ip);
        if(!jn_prepared_mac_preparation_budget(cpu,1) ||
           !jn_prepared_instruction_guard_expected(cpu,cpu->ip,instruction->length,instruction->expected))return 0;
        switch(cpu->ip-jn_prepared_base) {
        case 0x100:fixture_rsp(cpu,1);cpu->ip=PC(0x104);break;
        case 0x104:cpu->reg[1]=0x12345678;cpu->ip=PC(0x109);break;
        case 0x109:if(!jn_prepared_import_call(cpu,PC(0x1000),PC(0x10f)))return 0;break;
        case 0x10f:if(!jn_prepared_stack_call(cpu,PC(0x180),PC(0x114)))return 0;break;
        case 0x114:if(!jn_prepared_stack_call(cpu,PC(0x180),PC(0x119)))return 0;break;
        case 0x119:fixture_rsp(cpu,0);cpu->ip=PC(0x11d);break;
        case 0x11d:if(!jn_prepared_stack_return(cpu))return 0;break;
        default:return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,0);
        }
        if(!jn_prepared_account(cpu,1))return 0;
    }
}
typedef struct {
    JNPreparedBackend actual;
    JNPreparedSession *session;
    unsigned calls,busy_rejections,reject_backend;
    uint64_t ip,argument,returned;
} FixtureObserver;
static int fixture_accepts(void *context,uint64_t target) {
    FixtureObserver *observer=context;
    return observer->actual.accepts(observer->actual.context,target);
}
static uint8_t *fixture_memory(void *context,uint64_t address,size_t bytes,int write) {
    FixtureObserver *observer=context;
    return observer->actual.memory(observer->actual.context,address,bytes,write);
}
static int fixture_invoke(void *context,JNPreparedCPU *cpu,uint64_t target) {
    FixtureObserver *observer=context;
    assert(jn_prepared_mac_preparation_install_static_owned(observer->session,&first_module)==JN_PREPARED_BUSY);
    observer->busy_rejections++;observer->calls++;observer->ip=cpu->ip;observer->argument=cpu->reg[1];
    if(observer->reject_backend)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,target);
    int result=observer->actual.invoke(observer->actual.context,cpu,target);observer->returned=cpu->reg[0];return result;
}
static uint64_t fixture_token(const char *name) {
    for(unsigned n=0;n<KERNEL_EXPORT_COUNT;n++)if(!strcmp(kernel_exports[n].name,name))return JN_PREPARED_KERNEL32_BASE+kernel_exports[n].rva;
    assert(0);return 0;
}
typedef struct { JNPreparedSession *session;JNPreparedWin32 *windows;FixtureObserver observer; } Fixture;
static void fixture_create(Fixture *fixture,uint64_t maximum,uint64_t anchor,uint64_t allowance) {
    memset(fixture,0,sizeof(*fixture));fixture_now_ns=100;
    fixture->windows=jn_prepared_win32_create();assert(fixture->windows);
    assert(jn_prepared_win32_configure_modern_critical_sections(fixture->windows));
    assert(jn_prepared_win32_configure_primary_fls(fixture->windows));
    fixture->observer.actual=jn_prepared_win32_backend(fixture->windows);
    JNPreparedBackend backend={&fixture->observer,fixture_memory,fixture_accepts,fixture_invoke};int error;
    fixture->session=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&error);
    assert(fixture->session && !error);fixture->observer.session=fixture->session;
    JNPreparedSession *session=fixture->session;JNPreparedWin32 *windows=fixture->windows;
    assert(invoke(windows,&session->cpu,fixture_token("GetProcessHeap")));
    uint64_t heap=session->cpu.reg[0];session->cpu.reg[1]=heap;session->cpu.reg[2]=8;session->cpu.reg[8]=128;
    assert(invoke(windows,&session->cpu,fixture_token("HeapAlloc")) && session->cpu.reg[0]);
    uint64_t allocation=session->cpu.reg[0];memset(windows->heap+allocation-HEAP_BASE,0x9b,128);
    session->cpu.reg[1]=DATA+64;assert(invoke(windows,&session->cpu,fixture_token("InitializeCriticalSection")));
    session->cpu.reg[1]=0;assert(invoke(windows,&session->cpu,fixture_token("FlsAlloc")) && session->cpu.reg[0]==1);
    session->cpu.reg[1]=1;session->cpu.reg[2]=allocation;assert(invoke(windows,&session->cpu,fixture_token("FlsSetValue")));
    assert(invoke(windows,&session->cpu,fixture_token("TlsAlloc")) && session->cpu.reg[0]==0);
    session->cpu.reg[1]=0;session->cpu.reg[2]=allocation+16;assert(invoke(windows,&session->cpu,fixture_token("TlsSetValue")));
    for(unsigned n=0;n<16;n++)if(n!=4)session->cpu.reg[n]=UINT64_C(0x12340000)+n;
    memset(session->cpu.xmm,0x7d,sizeof(session->cpu.xmm));session->cpu.flags=0x202;session->cpu.completed=0x91;
    uint64_t vm;assert(!jn_prepared_allocate_memory(&session->cpu,0,4096,0x3000,4,&vm));
    memset(jn_prepared_memory(&session->cpu,vm,4096,1),0xab,4096);
    JNPreparedMacPreparationConfig config={BINDINGS,roots,8,100,100000,110000,maximum,anchor,allowance};
    assert(!jn_prepared_mac_preparation_configure_owned(session,&config));
}
static void fixture_destroy(Fixture *fixture) {
    jn_prepared_session_destroy(fixture->session);jn_prepared_win32_destroy(fixture->windows);
}
typedef struct {
    JNPreparedMacPreparationState preparation;
    JNMacPreparationEntry *entries;
    uint64_t *returns;
    CriticalSection *critical;
    JNPreparedCPU cpu;JNPreparedContext context;JNPreparedProcess process;
    JNPreparedResult result;JNPreparedBackend backend;JNPreparedWin32 windows;FixtureObserver observer;
    uint8_t virtual_protection;
    uint8_t *image,*stack,*thread,*heap,*pages,*dirty,*virtual_data;
} AdmissionSnapshot;
static void snapshot_take(Fixture *fixture,AdmissionSnapshot *snapshot) {
    JNPreparedSession *session=fixture->session;JNPreparedContext *context=&session->context;
    memset(snapshot,0,sizeof(*snapshot));snapshot->cpu=session->cpu;snapshot->context=*context;
    snapshot->process=*context->process;snapshot->result=session->result;snapshot->backend=session->backend;
    snapshot->windows=*fixture->windows;snapshot->observer=fixture->observer;
    snapshot->preparation=*context->process->mac_preparation;
#define COPY(field,source,bytes) snapshot->field=malloc(bytes);assert(snapshot->field);memcpy(snapshot->field,source,bytes)
    COPY(entries,snapshot->preparation.entries,snapshot->preparation.count*sizeof(*snapshot->entries));
    COPY(returns,snapshot->preparation.returns,snapshot->preparation.return_count*sizeof(*snapshot->returns));
    COPY(critical,fixture->windows->critical,fixture->windows->critical_capacity*sizeof(*snapshot->critical));
    COPY(image,context->image,mapped_image_bytes());COPY(stack,context->stack,STACK_SIZE);
    COPY(thread,context->thread,THREAD_SIZE);COPY(heap,fixture->windows->heap,HEAP_BYTES);
    COPY(pages,context->image_pages,mapped_image_bytes()/PAGE_BYTES);
    COPY(dirty,context->image_dirty,mapped_image_bytes()/PAGE_BYTES);
    COPY(virtual_data,context->process->virtual_allocations[0].data,4096);
    snapshot->virtual_protection=context->process->virtual_allocations[0].pages[0];
#undef COPY
}
static void snapshot_check(Fixture *fixture,AdmissionSnapshot *snapshot) {
    JNPreparedSession *session=fixture->session;JNPreparedContext *context=&session->context;
    assert(!memcmp(&snapshot->cpu,&session->cpu,sizeof(session->cpu)));
    assert(!memcmp(&snapshot->context,context,sizeof(*context)));
    assert(!memcmp(&snapshot->process,context->process,sizeof(*context->process)));
    assert(!memcmp(&snapshot->result,&session->result,sizeof(session->result)));
    assert(!memcmp(&snapshot->backend,&session->backend,sizeof(session->backend)));
    assert(!memcmp(&snapshot->windows,fixture->windows,sizeof(*fixture->windows)));
    assert(!memcmp(&snapshot->observer,&fixture->observer,sizeof(fixture->observer)));
#define CHECK(field,source,bytes) assert(!memcmp(snapshot->field,source,bytes));free(snapshot->field)
    CHECK(critical,fixture->windows->critical,fixture->windows->critical_capacity*sizeof(*snapshot->critical));
    CHECK(image,context->image,mapped_image_bytes());CHECK(stack,context->stack,STACK_SIZE);
    CHECK(thread,context->thread,THREAD_SIZE);CHECK(heap,fixture->windows->heap,HEAP_BYTES);
    CHECK(pages,context->image_pages,mapped_image_bytes()/PAGE_BYTES);
    CHECK(dirty,context->image_dirty,mapped_image_bytes()/PAGE_BYTES);
    CHECK(virtual_data,context->process->virtual_allocations[0].data,4096);
    assert(snapshot->virtual_protection==context->process->virtual_allocations[0].pages[0]);
    if(snapshot->entries) {
        JNPreparedMacPreparationState *state=context->process->mac_preparation;
        assert(state->count==snapshot->preparation.count && state->return_count==snapshot->preparation.return_count);
        CHECK(entries,state->entries,state->count*sizeof(*state->entries));
        CHECK(returns,state->returns,state->return_count*sizeof(*state->returns));
    }
#undef CHECK
}
static unsigned admission_checks,rejection_checks;
static void install_check(Fixture *fixture,const JNPreparedMacPreparationModule *module,int expected,int baseline) {
    AdmissionSnapshot snapshot;snapshot_take(fixture,&snapshot);
    int status=baseline ? jn_prepared_mac_preparation_install_static_baseline_owned(fixture->session,module):
                          jn_prepared_mac_preparation_install_static_owned(fixture->session,module);
    assert(status==expected);
    JNPreparedMacPreparationState *now=fixture->session->context.process->mac_preparation;
    const JNPreparedMacPreparationState *before=&snapshot.preparation;
    assert(now->started_ns==before->started_ns && now->native_deadline_ns==before->native_deadline_ns &&
           now->process_deadline_ns==before->process_deadline_ns && now->maximum_native_instructions==before->maximum_native_instructions &&
           now->anchor_address==before->anchor_address && now->anchor_units==before->anchor_units &&
           now->post_anchor_allowance==before->post_anchor_allowance && now->anchor_hit==before->anchor_hit);
    if(status) {
        assert(now->count==before->count && now->return_count==before->return_count &&
               now->modules==before->modules && now->generation==before->generation);
        assert(!memcmp(snapshot.entries,now->entries,now->count*sizeof(*now->entries)));
        assert(!memcmp(snapshot.returns,now->returns,now->return_count*sizeof(*now->returns)));
    } else {
        assert(now->modules==before->modules+1 && now->generation==before->generation+1);
        for(size_t n=0;n<before->count;n++) {
            JNMacPreparationEntry *entry=mac_preparation_find(now,snapshot.entries[n].instruction.address);assert(entry);
            if(!(snapshot.entries[n].instruction.flags&JN_MAC_PREPARATION_UNSUPPORTED))
                assert(!memcmp(entry,snapshot.entries+n,sizeof(*entry)));
        }
        for(size_t n=0;n<before->return_count;n++)
            assert(jn_prepared_targets_contain(now->returns,now->return_count,snapshot.returns[n],1));
    }
    free(snapshot.entries);free(snapshot.returns);snapshot.entries=NULL;snapshot.returns=NULL;
    snapshot_check(fixture,&snapshot);admission_checks++;
    if(expected)rejection_checks++;
}
static int fixture_step(Fixture *fixture,unsigned quota) {
    JNPreparedResult result;int status=jn_prepared_session_step(fixture->session,quota,&result);
    assert(!memcmp(&result,&fixture->session->result,sizeof(result)) && !result.interpreter_instructions);
    return status;
}
static void fixture_pause(Fixture *fixture,uint64_t expected) {
    unsigned steps=0;uint64_t paused=0;
    do { assert(fixture_step(fixture,3)==JN_PREPARED_BUDGET);assert(++steps<100); }
    while(!jn_prepared_mac_preparation_paused(fixture->session,&paused));
    assert(paused==expected);
}
typedef struct { JNPreparedCPU cpu;JNPreparedResult result;uint64_t value;unsigned calls,busy; } Outcome;
static Outcome finish(Fixture *fixture) {
    unsigned steps=0;while(fixture_step(fixture,3)==JN_PREPARED_BUDGET)assert(++steps<100);
    JNPreparedSession *session=fixture->session;
    assert(!session->result.status && session->result.exited && session->result.exit_code==42);
    assert(session->result.native_instructions==21 && session->result.api_calls==1);
    assert(session->cpu.completed==0x91 && session->cpu.mxcsr==0x1f80 && session->cpu.x87_control==0x37f);
    uint64_t value;memcpy(&value,session->context.image+0x1100,8);assert(value==42 && session->cpu.reg[3]==42);
    uint32_t error;memcpy(&error,session->context.thread+0x68,4);assert(error==0x12345678);
    assert(fixture->observer.calls==1 && fixture->observer.busy_rejections==1 && fixture->windows->critical_count==1);
    assert(fixture->windows->thread_values[0].fls[1] && fixture->windows->thread_values[0].tls[0]);
    Outcome outcome={session->cpu,session->result,value,fixture->observer.calls,fixture->observer.busy_rejections};
    outcome.cpu.context=NULL;return outcome;
}
static void corruption_checks(Fixture *fixture) {
    JNPreparedMacPreparationModule bad=first_module;
#define REJECT(field,value) bad=first_module;bad.field=value;install_check(fixture,&bad,JN_PREPARED_INPUT,0)
    REJECT(version,99);REJECT(cpu_bytes,1);REJECT(runtime_binding,"wrong-runtime");
    REJECT(input_sha256,"wrong-input");REJECT(fixture_source_sha256,"wrong-source");
    REJECT(return_count,0);REJECT(instruction_count,0);
#undef REJECT
    uint64_t wrong_return=PC(0x193);bad=first_module;bad.return_sites=&wrong_return;install_check(fixture,&bad,JN_PREPARED_INPUT,0);
    JNPreparedMacPreparationInstruction instructions[5];memcpy(instructions,first_instructions,sizeof(instructions));
    bad=first_module;bad.instructions=instructions;
    instructions[0].expected[0]^=1;install_check(fixture,&bad,JN_PREPARED_INPUT,0);
    memcpy(instructions,first_instructions,sizeof(instructions));instructions[0]=roots[0];instructions[0].effect=effect_load;
    install_check(fixture,&bad,JN_PREPARED_INPUT,0);
    memcpy(instructions,first_instructions,sizeof(instructions));instructions[1].address=PC(0x181);instructions[1].length=1;
    instructions[1].flags=0;instructions[1].expected[0]=0x8b;instructions[1].effect=effect_mov;
    install_check(fixture,&bad,JN_PREPARED_INPUT,0);
    bad=first_module;bad.instruction_count=4;install_check(fixture,&bad,JN_PREPARED_INPUT,0); /* missing CALL target */
    uint32_t old;assert(!jn_prepared_protect_memory(&fixture->session->cpu,PC(0x180),1,2,&old));
    install_check(fixture,&first_module,JN_PREPARED_INPUT,0);
    assert(!jn_prepared_protect_memory(&fixture->session->cpu,PC(0x180),1,old,&old));
}
static void guard_terminal_check(int stale) {
    Fixture fixture;fixture_create(&fixture,100,0,100);fixture_pause(&fixture,PC(0x180));
    install_check(&fixture,&first_module,0,0);
    uint32_t old;
    if(stale)fixture.session->context.image[0x180]^=1;
    else assert(!jn_prepared_protect_memory(&fixture.session->cpu,PC(0x180),1,2,&old));
    int expected=stale ? JN_PREPARED_CODE_CHANGED:JN_PREPARED_ACCESS;
    assert(fixture_step(&fixture,100)==expected);
    AdmissionSnapshot snapshot;snapshot_take(&fixture,&snapshot);
    assert(fixture_step(&fixture,100)==expected);snapshot_check(&fixture,&snapshot);
    install_check(&fixture,&second_module,JN_PREPARED_INPUT,0);fixture_destroy(&fixture);
}
static void cancelled_pause_check(int budget_hook) {
    Fixture fixture;fixture_create(&fixture,100,0,100);fixture_pause(&fixture,PC(0x180));
    /* Cancellation must win even if the preparation deadline also expired.
     * Expected terminal result changes are explicit; every other guest/core/
     * backend byte, completed field, quota and preparation field must match. */
    fixture_now_ns=100000;jn_prepared_session_cancel(fixture.session);
    JNPreparedMacPreparationState preparation=*fixture.session->context.process->mac_preparation;
    AdmissionSnapshot snapshot;snapshot_take(&fixture,&snapshot);
    snapshot.result.status=JN_PREPARED_CANCELLED;
    if(budget_hook)assert(!jn_prepared_mac_preparation_budget(&fixture.session->cpu,1));
    else {
        snapshot.result.stop_address=fixture.session->cpu.ip;
        unsigned quota=(unsigned)fixture.session->context.remaining;assert(quota);
        assert(fixture_step(&fixture,quota)==JN_PREPARED_CANCELLED);
    }
    snapshot_check(&fixture,&snapshot);
    assert(!memcmp(&preparation,fixture.session->context.process->mac_preparation,sizeof(preparation)));
    snapshot_take(&fixture,&snapshot);
    assert(fixture_step(&fixture,100)==JN_PREPARED_CANCELLED);
    assert(fixture_step(&fixture,100)==JN_PREPARED_CANCELLED);
    snapshot_check(&fixture,&snapshot);
    assert(!memcmp(&preparation,fixture.session->context.process->mac_preparation,sizeof(preparation)));
    install_check(&fixture,&first_module,JN_PREPARED_INPUT,0);fixture_destroy(&fixture);
}
static void final_commit_checks(void) {
    for(unsigned action=1;action<=3;action++) {
        Fixture fixture;fixture_create(&fixture,100,0,100);fixture_pause(&fixture,PC(0x180));
        JNPreparedCPU cpu=fixture.session->cpu;JNPreparedResult result=fixture.session->result;
        JNPreparedMacPreparationState old=*fixture.session->context.process->mac_preparation;
        JNMacPreparationEntry entries[8];memcpy(entries,old.entries,sizeof(entries));
        uint64_t returns[4];memcpy(returns,old.returns,sizeof(returns));
        before_commit_action=action;
        int status=jn_prepared_mac_preparation_install_static_owned(fixture.session,&first_module);
        before_commit_action=0;
        assert(status==(action==2 ? JN_PREPARED_BUDGET:JN_PREPARED_CANCELLED));
        JNPreparedMacPreparationState *now=fixture.session->context.process->mac_preparation;
        assert(!memcmp(&cpu,&fixture.session->cpu,sizeof(cpu)) && !memcmp(&result,&fixture.session->result,sizeof(result)));
        assert(now->generation==old.generation && now->count==old.count && now->return_count==old.return_count && now->modules==old.modules);
        assert(!memcmp(entries,now->entries,sizeof(entries)) && !memcmp(returns,now->returns,sizeof(returns)));
        assert(now->native_deadline_ns==old.native_deadline_ns && now->process_deadline_ns==old.process_deadline_ns);
        assert(fixture_step(&fixture,100)==(action==2 ? JN_PREPARED_BUDGET:JN_PREPARED_CANCELLED));
        fixture_destroy(&fixture);
    }
}
static void return_token_only_check(void) {
    Fixture fixture;fixture_create(&fixture,100,0,100);
    JNPreparedCPU *cpu=&fixture.session->cpu;
    assert(jn_prepared_mac_preparation_contains(cpu,PC(0x1ff),1));
    assert(!jn_prepared_mac_preparation_contains(cpu,PC(0x1ff),0));
    assert(!code_target(cpu,PC(0x1ff)));
    uint8_t *slot=jn_prepared_memory(cpu,cpu->reg[4],8,1);assert(slot);
    uint64_t token=PC(0x1ff);memcpy(slot,&token,8);cpu->ip=PC(0x11d);
    assert(fixture_step(&fixture,100)==JN_PREPARED_CONTROL);
    assert(cpu->ip==token && fixture.session->result.native_instructions==1);
    assert(fixture_step(&fixture,100)==JN_PREPARED_CONTROL);
    fixture_destroy(&fixture);
}
int main(void) {
    final_commit_checks();return_token_only_check();
    Fixture baseline;fixture_create(&baseline,100,0,100);
    install_check(&baseline,&first_module,JN_PREPARED_INPUT,0); /* no pre-effect pause */
    install_check(&baseline,&first_module,0,1);install_check(&baseline,&second_module,0,1);
    Outcome reference=finish(&baseline);
    jn_prepared_session_cancel(baseline.session);
    AdmissionSnapshot exited_snapshot;snapshot_take(&baseline,&exited_snapshot);
    assert(fixture_step(&baseline,100)==JN_PREPARED_OK);
    assert(!jn_prepared_budget(&baseline.session->cpu,0) && baseline.session->result.status==JN_PREPARED_OK);
    snapshot_check(&baseline,&exited_snapshot);fixture_destroy(&baseline);
    Fixture incremental;fixture_create(&incremental,100,0,100);
    fixture_pause(&incremental,PC(0x180));corruption_checks(&incremental);
    JNPreparedMacPreparationInstruction copied[5];memcpy(copied,first_instructions,sizeof(copied));
    JNPreparedMacPreparationModule module=first_module;module.instructions=copied;
    install_check(&incremental,&module,0,0);memset(copied,0,sizeof(copied)); /* deep ownership */
    fixture_pause(&incremental,PC(0x1c0));
    assert(incremental.session->context.callback_depth==0 && incremental.session->context.remaining==1);
    install_check(&incremental,&first_module,JN_PREPARED_INPUT,0); /* existing supported module ownership */
    install_check(&incremental,&second_module,0,0);
    Outcome actual=finish(&incremental);
    assert(!memcmp(&reference.cpu,&actual.cpu,sizeof(reference.cpu)) && !memcmp(&reference.result,&actual.result,sizeof(reference.result)));
    assert(reference.value==actual.value && reference.calls==actual.calls && reference.busy==actual.busy);
    JNPreparedCallback callback={PC(0x100),{0}};int error;
    assert(!jn_prepared_worker_create(incremental.session,&callback,&error) && error==JN_PREPARED_UNSUPPORTED);
    fixture_destroy(&incremental);
    guard_terminal_check(1);guard_terminal_check(0);
    cancelled_pause_check(0);cancelled_pause_check(1);
    Fixture rejected;fixture_create(&rejected,100,0,100);rejected.observer.reject_backend=1;
    assert(fixture_step(&rejected,100)==JN_PREPARED_UNSUPPORTED && rejected.observer.calls==1);
    AdmissionSnapshot snapshot;snapshot_take(&rejected,&snapshot);
    assert(fixture_step(&rejected,100)==JN_PREPARED_UNSUPPORTED);snapshot_check(&rejected,&snapshot);
    install_check(&rejected,&first_module,JN_PREPARED_INPUT,0);fixture_destroy(&rejected);
    Fixture expired;fixture_create(&expired,100,0,100);fixture_pause(&expired,PC(0x180));fixture_now_ns=100000;
    install_check(&expired,&first_module,JN_PREPARED_BUDGET,0);
    uint64_t units=expired.session->result.native_instructions;
    assert(fixture_step(&expired,100)==JN_PREPARED_BUDGET && expired.session->result.native_instructions==units);
    fixture_now_ns=101;install_check(&expired,&first_module,JN_PREPARED_BUDGET,0);fixture_destroy(&expired);
    fixture_create(&expired,100,0,100);fixture_pause(&expired,PC(0x180));fixture_now_ns=99;
    install_check(&expired,&first_module,JN_PREPARED_BUDGET,0);fixture_destroy(&expired);
    Fixture limited;fixture_create(&limited,3,0,100);
    assert(fixture_step(&limited,100)==JN_PREPARED_BUDGET && limited.session->result.native_instructions==3);
    assert(fixture_step(&limited,100)==JN_PREPARED_BUDGET && limited.session->result.native_instructions==3);fixture_destroy(&limited);
    fixture_create(&limited,100,PC(0x100),2);
    assert(fixture_step(&limited,100)==JN_PREPARED_BUDGET && limited.session->result.native_instructions==2 && !limited.observer.calls);
    fixture_destroy(&limited);
    printf("{\"ownedStaticModulesBeforeEntryVsIncremental\":true,\"finalCommitCancellationAndDeadlineChecks\":3,\"separateReturnValidationToken\":true,\"deepCatalogAndCriticalRegistryCompared\":true,\"nativeInstructions\":21,\"apiCalls\":1,\"admissionChecks\":%u,\"rejections\":%u,\"fullStateAndMemoryPreservedAcrossAdmission\":true,\"repeatedCallsAndCrossModuleReturns\":true,\"terminalGuardsAndBackendErrorsLatched\":true,\"cancelledAtPauseAndBudgetHookLatched\":true,\"cancellationPrecedesPreparationBounds\":true,\"exitedOrderingUnchanged\":true,\"cumulativeDeadlinesAndBudgets\":true,\"bakingWaitCountsTowardDeadline\":true,\"rootDescriptorTrust\":\"sealed-owned-source-only-no-manifest-reader\",\"instructionCeilingMaximum\":18000000000,\"staticInstructionCeiling\":131072,\"nativeWallSecondsMaximum\":1485,\"processSecondsMaximum\":1500,\"nativeArtifactAdmissionComplete\":false,\"qualificationReceiptAdmissionComplete\":false,\"dlopenImplemented\":false,\"mechanismUsableForGTA\":false,\"gameplay\":false}\n",admission_checks,rejection_checks);
}

#endif
