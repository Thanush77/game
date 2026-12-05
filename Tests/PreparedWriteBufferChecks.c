#include "PreparedWin32.h"
#include "PreparedAddressSpace.h"
#include <assert.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>
const uint8_t jn_prepared_original[1]={42},jn_prepared_image[8192]={[4096]=0x90};
const size_t jn_prepared_original_size=1,jn_prepared_image_size=8192;
const uint64_t jn_prepared_base=UINT64_C(0x140000000),jn_prepared_entry=UINT64_C(0x140001000);
const uint32_t jn_prepared_guard_version=1;
const JNPreparedSection jn_prepared_sections[]={{0,4096,3},{4096,4096,5}};
const size_t jn_prepared_section_count=2;
const JNPreparedImport jn_prepared_imports[]={{64,1000,"kernel32.dll","FlushProcessWriteBuffers"}};
const size_t jn_prepared_import_count=1;
const char jn_prepared_input_sha256[]="owned-single-serialized-thread-write-buffer-checks";
const uint64_t jn_prepared_return_sites[1]={0},jn_prepared_code_targets[1]={0},jn_prepared_tls_callbacks[1]={0};
const size_t jn_prepared_return_site_count=0,jn_prepared_code_target_count=0,jn_prepared_tls_callback_count=0;
const JNPreparedResource jn_prepared_resources[1]={{0}};
const size_t jn_prepared_resource_count=0;
const uint32_t jn_prepared_tls_template=0,jn_prepared_tls_bytes=0,jn_prepared_tls_zeros=0,jn_prepared_tls_index=0;
static JNPreparedWin32 *windows[2];
static JNPreparedBackend backends[2];
static JNPreparedSession *sessions[2];
static JNPreparedCPU *cpus[2];
static uint64_t heaps[2];
static uint32_t processes[2],threads[2];
static unsigned scenario,phase[2],calls,busy_rejections;
static pthread_mutex_t mutex=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t condition=PTHREAD_COND_INITIALIZER;
static int ready,release_step;
static int invoke(JNPreparedBackend backend,JNPreparedCPU *cpu,uint64_t target) {
    calls++;return backend.invoke(backend.context,cpu,target);
}
static void check_call(JNPreparedBackend backend,JNPreparedCPU *cpu,uint64_t target,int expected) {
    for(unsigned i=0;i<16;i++)if(i!=4)cpu->reg[i]=UINT64_C(0xfedcba9876543210)+i;
    cpu->flags=0x246;JNPreparedCPU before=*cpu;
    assert(invoke(backend,cpu,target)==expected && !memcmp(cpu,&before,sizeof(before)));
}
static void pattern(JNPreparedCPU *cpu,uint64_t address,unsigned value,int write) {
    uint8_t *data=jn_prepared_memory(cpu,address,32,write);assert(data);
    for(unsigned i=0;i<32;i++) { if(write)data[i]=(uint8_t)(value+i);else assert(data[i]==(uint8_t)(value+i)); }
}
int jn_prepared_execute(JNPreparedCPU *cpu) {
    unsigned n=scenario;assert(phase[n]<2);JNPreparedBackend backend=backends[n];
    uint32_t *error=(uint32_t *)jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);assert(error);*error=0x4321;
    if(!phase[n]) {
        cpus[n]=cpu;processes[n]=jn_prepared_process_id(cpu);threads[n]=jn_prepared_thread_id(cpu);
        uint64_t output=JN_PREPARED_STACK_BASE+0x1000;cpu->reg[1]=output;
        assert(invoke(backend,cpu,JN_PREPARED_KERNEL32_BASE+0x1060));
        const uint8_t *info=jn_prepared_memory(cpu,output,48,0);assert(info);
        uint32_t processors=0;memcpy(&processors,info+32,4);uint64_t mask=0;memcpy(&mask,info+24,8);
        assert(processors==1 && mask==1);
        assert(invoke(backend,cpu,JN_PREPARED_KERNEL32_BASE+0x1100));
        cpu->reg[1]=cpu->reg[0];cpu->reg[2]=0;cpu->reg[8]=32;
        assert(invoke(backend,cpu,JN_PREPARED_KERNEL32_BASE+0x1110) && cpu->reg[0]);heaps[n]=cpu->reg[0];
        pattern(cpu,jn_prepared_base+256,n+10,1);pattern(cpu,JN_PREPARED_STACK_BASE+256,n+20,1);pattern(cpu,heaps[n],n+30,1);
    } else {
        assert(cpus[n]==cpu && processes[n]==jn_prepared_process_id(cpu) && threads[n]==jn_prepared_thread_id(cpu));
        pattern(cpu,jn_prepared_base+256,n+10,0);pattern(cpu,JN_PREPARED_STACK_BASE+256,n+20,0);pattern(cpu,heaps[n],n+30,0);
    }
    check_call(backend,cpu,UINT64_C(0x7fff000003e8),1);
    check_call(backend,cpu,JN_PREPARED_KERNEL32_BASE+0x12f0,1);
    assert(!backend.accepts(backend.context,JN_PREPARED_KERNEL32_BASE+0x12f1));
    check_call(backend,cpu,JN_PREPARED_KERNEL32_BASE+0x12f1,0);
    check_call(backend,cpu,UINT64_C(0x7fff000003e9),0);
    if(n) {
        assert(processes[0]!=processes[1] && threads[0]!=threads[1]);
        check_call(backends[0],cpu,JN_PREPARED_KERNEL32_BASE+0x12f0,0);
        check_call(backend,cpus[0],UINT64_C(0x7fff000003e8),0);
        pattern(cpus[0],heaps[0],30,0);
    }
    pattern(cpu,jn_prepared_base+256,n+10,0);pattern(cpu,JN_PREPARED_STACK_BASE+256,n+20,0);pattern(cpu,heaps[n],n+30,0);
    assert(*error==0x4321 && !jn_prepared_memory(cpu,jn_prepared_entry,1,1));
    phase[n]++;
    if(phase[n]==1) {
        assert(!pthread_mutex_lock(&mutex));ready=1;assert(!pthread_cond_signal(&condition));
        while(!release_step)assert(!pthread_cond_wait(&condition,&mutex));
        assert(!pthread_mutex_unlock(&mutex));
        return jn_prepared_stop(cpu,JN_PREPARED_BUDGET,0);
    }
    jn_prepared_exit(cpu,0);return 1;
}
static void *first_step(void *opaque) {
    JNPreparedResult result={0};assert(jn_prepared_session_step(opaque,1000,&result)==JN_PREPARED_BUDGET && !result.exited);return NULL;
}
int main(void) {
    for(scenario=0;scenario<2;scenario++) {
        windows[scenario]=jn_prepared_win32_create();assert(windows[scenario]);backends[scenario]=jn_prepared_win32_backend(windows[scenario]);
        int status=0;sessions[scenario]=jn_prepared_session_create(jn_prepared_original,1,backends+scenario,&status);assert(sessions[scenario] && !status);
        ready=release_step=0;pthread_t worker;assert(!pthread_create(&worker,NULL,first_step,sessions[scenario]));
        assert(!pthread_mutex_lock(&mutex));while(!ready)assert(!pthread_cond_wait(&condition,&mutex));
        JNPreparedResult rejected={0};JNPreparedGuestSnapshot snapshot={0};
        assert(jn_prepared_session_step(sessions[scenario],1000,&rejected)==JN_PREPARED_BUSY);busy_rejections++;
        assert(!jn_prepared_session_inspect(sessions[scenario],&snapshot));busy_rejections++;
        release_step=1;assert(!pthread_cond_signal(&condition));assert(!pthread_mutex_unlock(&mutex));assert(!pthread_join(worker,NULL));
        JNPreparedResult result={0};assert(!jn_prepared_session_step(sessions[scenario],1000,&result) && result.exited && !result.exit_code);
    }
    for(unsigned i=0;i<2;i++) { jn_prepared_session_destroy(sessions[i]);jn_prepared_win32_destroy(windows[i]); }
    printf("{\"sessions\":2,\"backendCalls\":%u,\"busyOrInspectRejections\":%u,\"guestProcessors\":1,\"hostThreadHandoffs\":2,\"registersFlagsLastErrorPreserved\":true,\"checkedMemoryPatternsPreserved\":true,\"foreignBackendAndUnknownEntryRejected\":true,\"concurrentGuestStepRejected\":true,\"concurrentGuestWorkerSupport\":false,\"interprocessorInterruptTested\":false}\n",calls,busy_rejections);
}
