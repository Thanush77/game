/* Private assertions compile the exact production source; no guest diagnostic API. */
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
#include <pthread.h>
const uint8_t jn_prepared_original[1]={42},jn_prepared_image[8192]={[4096]=0x90};
const size_t jn_prepared_original_size=1,jn_prepared_image_size=8192;
#ifdef JN_WAIT_OVERLAP_CASE
#define TEST_IMAGE_BASE WAIT_BASE
#else
#define TEST_IMAGE_BASE UINT64_C(0x140000000)
#endif
const uint64_t jn_prepared_base=TEST_IMAGE_BASE,jn_prepared_entry=TEST_IMAGE_BASE+4096;
const uint32_t jn_prepared_guard_version=1;
const JNPreparedSection jn_prepared_sections[]={{0,4096,1},{4096,4096,5}};
const size_t jn_prepared_section_count=2;
const JNPreparedImport jn_prepared_imports[]={
    {64,1000,"kernel32.dll","CreateThreadpoolWait"},{72,1001,"kernel32.dll","SetThreadpoolWait"},
    {80,1002,"kernel32.dll","WaitForThreadpoolWaitCallbacks"},{88,1003,"kernel32.dll","CloseThreadpoolWait"}};
const size_t jn_prepared_import_count=4;
const char jn_prepared_input_sha256[]="owned-never-bound-threadpool-wait-checks";
const uint64_t jn_prepared_return_sites[1]={0},jn_prepared_code_targets[1]={0},jn_prepared_tls_callbacks[1]={0};
const size_t jn_prepared_return_site_count=0,jn_prepared_code_target_count=0,jn_prepared_tls_callback_count=0;
const JNPreparedResource jn_prepared_resources[1]={{0}};
const size_t jn_prepared_resource_count=0;
const uint32_t jn_prepared_tls_template=0,jn_prepared_tls_bytes=0,jn_prepared_tls_zeros=0,jn_prepared_tls_index=0;
static JNPreparedWin32 *owned[2];
static JNPreparedCPU *first_cpu;
static JNPreparedBackend current;
static unsigned scenario,calls;
static uint64_t retained[2],identities[4][1024];
static int ask(JNPreparedCPU *cpu,unsigned id,int native,uint64_t a,uint64_t b,uint64_t c) {
    cpu->reg[0]=UINT64_C(0x123456789abcdef0);cpu->reg[1]=a;cpu->reg[2]=b;cpu->reg[8]=c;cpu->reg[9]=UINT64_MAX;calls++;
    return current.invoke(current.context,cpu,native ? JN_PREPARED_KERNEL32_BASE+0x12b0+id*16:UINT64_C(0x7fff000003e8)+id);
}
static uint64_t create_wait(JNPreparedCPU *cpu,uint64_t context,int native) {
    assert(ask(cpu,0,native,jn_prepared_entry,context,0));return cpu->reg[0];
}
static unsigned live_count(JNPreparedWin32 *state) {
    unsigned count=0;for(unsigned i=0;i<32;i++)count+=!!state->waits[i].active;return count;
}
static void *identity_worker(void *context) {
    uint64_t *row=context;for(unsigned i=0;i<1024;i++) { row[i]=allocate_wait_identity();assert(row[i]); }return NULL;
}
int jn_prepared_execute(JNPreparedCPU *cpu) {
    JNPreparedWin32 *state=owned[scenario];uint32_t *error=(uint32_t *)jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);assert(error);*error=0x4321;
    if(jn_prepared_base==WAIT_BASE) {
        uint64_t before=atomic_load(&next_wait_identity);
        assert(!ask(cpu,0,scenario,jn_prepared_entry,0,0));
        assert(cpu->reg[0]==UINT64_C(0x123456789abcdef0) && *error==0x4321 && !live_count(state));
        assert(atomic_load(&next_wait_identity)==before);jn_prepared_exit(cpu,0);return 1;
    }
    uint64_t token=create_wait(cpu,UINT64_C(0x1234567887654321),0);assert(token && *error==0x4321);
    ThreadpoolWait *object=find_wait(state,token);assert(object && object->callback==jn_prepared_entry && object->context==UINT64_C(0x1234567887654321));
    assert(!jn_prepared_memory(cpu,token,1,0) && !jn_prepared_memory(cpu,token,1,1));
    ThreadpoolWait snapshot=*object;
    for(unsigned i=0;i<2;i++) {
        assert(ask(cpu,1,i,token,0,0) && cpu->reg[0]==UINT64_C(0x123456789abcdef0) && *error==0x4321);
        assert(ask(cpu,2,i,token,i ? UINT64_MAX:0,0) && cpu->reg[0]==UINT64_C(0x123456789abcdef0));
        assert(!memcmp(object,&snapshot,sizeof(snapshot)));
    }
    /* An actual signaled semaphore must not be consumed by a rejected binding. */
    uint64_t saved_rsp=cpu->reg[4];cpu->reg[4]=JN_PREPARED_STACK_BASE+0x1000; /* Owned test's six-argument call frame. */
    uint64_t args[2]={0,0x100002};uint8_t *slots=jn_prepared_memory(cpu,cpu->reg[4]+40,16,1);assert(slots);memcpy(slots,args,16);
    cpu->reg[1]=0;cpu->reg[2]=1;cpu->reg[8]=1;cpu->reg[9]=0;
    assert(current.invoke(current.context,cpu,JN_PREPARED_KERNEL32_BASE+0x1200));calls++;
    cpu->reg[4]=saved_rsp;
    uint64_t signal=cpu->reg[0];Semaphore *sem=find_semaphore(state,signal);assert(sem && sem->count==1);*error=0x4321;
    uint64_t due=JN_PREPARED_STACK_BASE+100;uint8_t *date=jn_prepared_memory(cpu,due,8,1);assert(date);
    const uint64_t dates[]={0,1,UINT64_MAX};
    for(unsigned i=0;i<3;i++) {
        memcpy(date,dates+i,8);
        assert(!ask(cpu,1,i%2,token,signal,due) && !ask(cpu,1,i%2,token,0,due));
        assert(cpu->reg[0]==UINT64_C(0x123456789abcdef0) && *error==0x4321);
        assert(!memcmp(object,&snapshot,sizeof(snapshot)) && !memcmp(date,dates+i,8) && sem->count==1);
    }
    assert(!ask(cpu,1,1,token,signal,0) && !ask(cpu,1,0,token,UINT64_MAX,0) && !ask(cpu,1,1,token,0,UINT64_MAX));
    uint64_t identity_before=atomic_load(&next_wait_identity);
    assert(!ask(cpu,0,0,jn_prepared_entry,0,due));
    const uint64_t bad[]={0,1,UINT64_MAX,JN_PREPARED_STACK_BASE,jn_prepared_base+100,jn_prepared_base+jn_prepared_image_size};
    for(unsigned i=0;i<6;i++)assert(!ask(cpu,0,i%2,bad[i],0,0));
    uint32_t old=0;assert(!jn_prepared_protect_memory(cpu,jn_prepared_entry,4096,2,&old) && old==0x20);
    assert(!ask(cpu,0,1,jn_prepared_entry,0,0));
    assert(!jn_prepared_protect_memory(cpu,jn_prepared_entry,4096,0x20,&old) && old==2);
    assert(atomic_load(&next_wait_identity)==identity_before && live_count(state)==1 && *error==0x4321);
    cpu->reg[1]=jn_prepared_entry;cpu->reg[2]=9;cpu->reg[8]=0;
    assert(current.invoke(current.context,cpu,JN_PREPARED_KERNEL32_BASE+0x1260));calls++;
    uint64_t timer=cpu->reg[0];assert(timer!=token && find_timer(state,timer));
    for(unsigned i=1;i<4;i++) {
        assert(!ask(cpu,i,i%2,timer,0,0) && !ask(cpu,i,i%2,signal,0,0));
        assert(!ask(cpu,i,i%2,token+1,0,0) && !ask(cpu,i,i%2,0,0,0));
    }
    cpu->reg[1]=token;cpu->reg[0]=77;
    assert(!current.invoke(current.context,cpu,JN_PREPARED_KERNEL32_BASE+0x1290) && cpu->reg[0]==77);calls++; /* Timer close. */
    assert(!current.invoke(current.context,cpu,JN_PREPARED_KERNEL32_BASE+0x1240) && cpu->reg[0]==77);calls++; /* CloseHandle. */
    assert(!memcmp(object,&snapshot,sizeof(snapshot)) && sem->count==1 && find_timer(state,timer) && *error==0x4321);
    assert(ask(cpu,3,1,token,0,0) && !find_wait(state,token));
    assert(!ask(cpu,2,0,token,0,0) && !ask(cpu,3,1,token,0,0));
    uint64_t replacement=create_wait(cpu,0,1);assert(replacement && replacement!=token);
    assert(!ask(cpu,1,0,token,0,0) && ask(cpu,3,0,replacement,0,0));
    uint64_t tokens[32];for(unsigned i=0;i<32;i++) {
        tokens[i]=create_wait(cpu,i+1,i%2);assert(tokens[i]);
        for(unsigned j=0;j<i;j++)assert(tokens[i]!=tokens[j]);
    }
    assert(!create_wait(cpu,0,1) && *error==8 && live_count(state)==32);
    for(unsigned i=0;i<32;i++) {
        object=find_wait(state,tokens[i]);assert(object && object->context==i+1 && object->callback==jn_prepared_entry);
        assert(ask(cpu,3,i%2,tokens[i],0,0));
    }
    *error=0x4321;retained[scenario]=create_wait(cpu,scenario,0);assert(retained[scenario]);
    if(!scenario)first_cpu=cpu;
    else {
        assert(retained[0]!=retained[1] && !ask(cpu,2,1,retained[0],0,0));
        assert(!ask(cpu,3,0,retained[0],0,0) && find_wait(owned[0],retained[0]));
        JNPreparedBackend prior=jn_prepared_win32_backend(owned[0]);
        cpu->reg[1]=retained[0];assert(!prior.invoke(prior.context,cpu,JN_PREPARED_KERNEL32_BASE+0x12d0));
        first_cpu->reg[1]=retained[1];assert(!current.invoke(current.context,first_cpu,JN_PREPARED_KERNEL32_BASE+0x12d0));
        assert(ask(cpu,2,0,retained[1],0,0));
        pthread_t threads[4];for(unsigned i=0;i<4;i++)assert(!pthread_create(threads+i,NULL,identity_worker,identities[i]));
        for(unsigned i=0;i<4;i++)assert(!pthread_join(threads[i],NULL));
        for(unsigned i=0;i<4096;i++)for(unsigned j=0;j<i;j++)
            assert(identities[i/1024][i%1024]!=identities[j/1024][j%1024]);
        atomic_store(&next_wait_identity,UINT32_MAX);
        uint64_t last=create_wait(cpu,99,1);assert(last==WAIT_BASE+(uint64_t)UINT32_MAX*16);
        assert(!create_wait(cpu,100,0) && *error==8 && find_wait(state,last)->context==99);
        assert(ask(cpu,3,0,last,0,0));
        assert(!create_wait(cpu,101,1) && *error==8 && atomic_load(&next_wait_identity)==UINT64_C(0x100000000));
        assert(find_wait(owned[0],retained[0]) && find_wait(state,retained[1]));
    }
    jn_prepared_exit(cpu,0);return 1;
}
int main(void) {
    JNPreparedSession *sessions[2];
    for(scenario=0;scenario<2;scenario++) {
        owned[scenario]=jn_prepared_win32_create();assert(owned[scenario]);current=jn_prepared_win32_backend(owned[scenario]);
        int status=0;sessions[scenario]=jn_prepared_session_create(jn_prepared_original,1,&current,&status);assert(sessions[scenario]);
        JNPreparedResult result={0};assert(!jn_prepared_session_step(sessions[scenario],1000,&result));assert(result.exited && !result.exit_code);
    }
    for(unsigned i=0;i<2;i++) { jn_prepared_session_destroy(sessions[i]);jn_prepared_win32_destroy(owned[i]); }
    if(jn_prepared_base==WAIT_BASE) { puts("{\"sessions\":2,\"backendCalls\":2,\"imageNamespaceOverlapRejected\":true,\"failureAtomicity\":true}");return 0; }
    printf("{\"sessions\":2,\"backendCalls\":%u,\"retainedCallbackAndContext\":true,\"neverBoundLifecycle\":true,\"noCallbackExecuted\":true,\"bindingTimeoutEnvironmentRejected\":true,\"signaledSemaphoreUnchanged\":true,\"failureAtomicity\":true,\"recordExhaustion\":true,\"identityCeilingFaultInjected\":true,\"identityExhaustionSaturates\":true,\"allocatorHostThreads\":4,\"allocatorConcurrentIdentities\":4096,\"staleForeignAndWrongKindObjectsRejected\":true,\"guestWorkerThreadsImplemented\":false}\n",calls);
}
