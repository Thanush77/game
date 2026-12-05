/* Private inspection of actual production code and owned SDK fixture only. */
#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
#ifndef THREAD_WORKER
#error Fixture symbols required
#endif
typedef struct { uint64_t ready,release,heartbeat,pid,tid,initial_tls,initial_fls,final_tls,final_fls,last_error,magic,action,done; } Record;
static unsigned slices;
#if !THREAD_BAD
static unsigned raw_calls;
#endif
static uint8_t *bytes(JNPreparedSession *s,uint64_t address,size_t count,int write) {
    uint8_t *p=jn_prepared_memory(&s->cpu,address,count,write);assert(p);return p;
}
static Record record(JNPreparedSession *s,unsigned i) {
    Record r;memcpy(&r,bytes(s,THREAD_RECORDS+i*sizeof(r),sizeof(r),0),sizeof(r));return r;
}
#if !THREAD_BAD
static void set_field(JNPreparedSession *s,unsigned i,unsigned field,uint64_t value) {
    memcpy(bytes(s,THREAD_RECORDS+i*sizeof(Record)+field*8,8,1),&value,8);
}
#endif
static void check_payload(JNPreparedSession *s) {
    uint64_t value;memcpy(&value,bytes(s,THREAD_PAYLOAD,8,0),8);assert(value==UINT64_C(0x1234567887654321));
}
static void run_until(JNPreparedSession *s,unsigned i,int done) {
    for(unsigned n=0;n<1000;n++) {
        JNPreparedResult result={0};int status=jn_prepared_session_step(s,32,&result);slices++;
        assert(!status || status==JN_PREPARED_BUDGET);assert(!result.interpreter_instructions);
        Record r=record(s,i);
        if(done ? (result.worker_returned || result.exited):r.heartbeat!=0) {
            if(done)assert(r.done);else assert(r.ready);return;
        }
    }
    assert(0);
}
static JNPreparedSession *make_root(JNPreparedWin32 **state) {
    *state=jn_prepared_win32_create();assert(*state);JNPreparedBackend backend=jn_prepared_win32_backend(*state);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(s && !status);
    run_until(s,3,0);return s;
}
static JNPreparedSession *make_worker(JNPreparedSession *root,JNPreparedWin32 *state,unsigned i,uint64_t magic) {
    JNPreparedWorkerServices services;assert(jn_prepared_win32_worker_services(state,&services));
    JNPreparedCallback call={THREAD_WORKER,{THREAD_RECORDS+i*sizeof(Record),magic,0,0}};int status;
    JNPreparedWorkerStack stack={0x100000,0x18000};
    JNPreparedSession *w=i==1 ? jn_prepared_worker_create_with_stack(root,&call,&stack,&services,&status):
        jn_prepared_worker_create_with_services(root,&call,&services,&status);
    assert(w && !status);return w;
}
static unsigned rows(JNPreparedWin32 *state) {
    unsigned count=0;for(unsigned i=0;i<4;i++)count+=state->thread_values[i].id!=0;return count;
}
#if !THREAD_BAD
static int ask(JNPreparedSession *s,JNPreparedBackend backend,const char *name,uint64_t first,uint64_t second) {
    uint64_t token=0;
    for(unsigned i=0;i<KERNEL_EXPORT_COUNT;i++)if(!strcmp(kernel_exports[i].name,name))token=JN_PREPARED_KERNEL32_BASE+kernel_exports[i].rva;
    assert(token);s->cpu.reg[0]=0x98765432;s->cpu.reg[1]=first;s->cpu.reg[2]=second;raw_calls++;
    return backend.invoke(backend.context,&s->cpu,token);
}
static int reserve_failure(void *context,uint32_t process,uint32_t thread) {
    (void)context;(void)process;(void)thread;return JN_PREPARED_MEMORY;
}
static int release_failure(void *context,uint32_t process,uint32_t thread) {
    (void)context;(void)process;(void)thread;return JN_PREPARED_UNSUPPORTED;
}
#endif
int main(void) {
    JNPreparedWin32 *state;JNPreparedSession *parent=make_root(&state);
    assert(rows(state)==1 && state->tls_active[0] && state->fls_active[1]);
    JNPreparedSession *w=make_worker(parent,state,0,10);
#if THREAD_BAD
    JNPreparedResult result={0};int status;
    do { status=jn_prepared_session_step(w,32,&result); }while(status==JN_PREPARED_BUDGET);
    assert(status==JN_PREPARED_UNSUPPORTED && !result.worker_returned && !result.exited);
    assert(!record(parent,0).ready);check_payload(parent);
    assert(!jn_prepared_session_release(w) && rows(state)==1);
    jn_prepared_session_cancel(parent);assert(!jn_prepared_session_release(parent));jn_prepared_win32_destroy(state);
    printf("{\"rejectedCase\":%d,\"unsupportedBeforeReady\":true,\"workerRowReleased\":true,\"gameExecuted\":false}\n",THREAD_BAD);return 0;
#else
    unsigned root_tid=parent->context.thread_id;
    JNPreparedSession *workers[3]={w,NULL,NULL};
    for(unsigned i=0;i<3;i++) {
        if(i)workers[i]=make_worker(parent,state,i,10+i);
        run_until(workers[i],i,0);Record r=record(parent,i);
        assert(!r.initial_tls && !r.initial_fls && !r.last_error && r.magic==10+i);
        assert(r.pid==parent->context.process_id && r.tid==workers[i]->context.thread_id && r.tid!=root_tid);
        assert(find_thread_values(state,(uint32_t)r.tid,0)->tls[0]==10+i && find_thread_values(state,(uint32_t)r.tid,0)->fls[1]==110+i);
    }
    assert(rows(state)==4);
    JNPreparedWorkerServices services;assert(jn_prepared_win32_worker_services(state,&services));
    /* Reject an explicitly restricted-away API even through a native address. */
    uint64_t before_error;memcpy(&before_error,bytes(workers[0],workers[0]->cpu.gs_base+0x68,8,0),8);
    JNPreparedCPU saved_worker=workers[0]->cpu;
    assert(!ask(workers[0],services.backend,"QueryPerformanceCounter",UINT64_MAX,0));
    assert(workers[0]->cpu.reg[0]==0x98765432 && !memcmp(&before_error,bytes(workers[0],workers[0]->cpu.gs_base+0x68,8,0),8));
    workers[0]->cpu=saved_worker; /* Restore the owned live fixture CPU after direct probes. */
    /* Free/reallocate from one worker clears values for every process thread. */
    set_field(workers[0],0,11,1);set_field(workers[0],0,1,1);run_until(workers[0],0,1);
    assert(!record(parent,0).final_tls && !record(parent,0).final_fls);
    for(unsigned i=0;i<4;i++)assert(!state->thread_values[i].tls[0] && !state->thread_values[i].fls[1]);
    check_payload(parent);
    unsigned old_tid=workers[0]->context.thread_id;
    assert(!jn_prepared_session_release(workers[0]) && !find_thread_values(state,old_tid,0) && rows(state)==3);
    set_field(parent,0,0,0);set_field(parent,0,1,0);set_field(parent,0,2,0);set_field(parent,0,12,0);
    workers[0]=make_worker(parent,state,0,44);run_until(workers[0],0,0);
    assert(workers[0]->context.thread_id!=old_tid && !record(parent,0).initial_tls && !record(parent,0).initial_fls);
    check_payload(parent);
    set_field(workers[0],0,11,0);
    for(unsigned i=0;i<3;i++) { set_field(workers[i],i,1,1);run_until(workers[i],i,1);assert(!jn_prepared_session_release(workers[i])); }
    assert(rows(state)==1);
    /* Index capacity, low-DWORD ABI, invalid-index/foreign rejection. */
    JNPreparedBackend full=jn_prepared_win32_backend(state);
    JNPreparedCPU saved_parent=parent->cpu;
    for(unsigned i=1;i<128;i++) { assert(ask(parent,full,"TlsAlloc",0,0) && parent->cpu.reg[0]==i); }
    assert(ask(parent,full,"TlsAlloc",0,0) && parent->cpu.reg[0]==UINT32_MAX);
    assert(!ask(parent,full,"TlsGetValue",128,0) && parent->cpu.reg[0]==0x98765432);
    for(unsigned i=1;i<128;i++)assert(ask(parent,full,"TlsFree",i,0));
    for(unsigned i=2;i<128;i++) { assert(ask(parent,full,"FlsAlloc",0,0) && parent->cpu.reg[0]==i); }
    assert(ask(parent,full,"FlsAlloc",0,0) && parent->cpu.reg[0]==UINT32_MAX);
    for(unsigned i=2;i<128;i++)assert(ask(parent,full,"FlsFree",i,0));
    parent->cpu=saved_parent;
    JNPreparedWin32 *other_state;JNPreparedSession *other=make_root(&other_state);
    JNPreparedWorkerServices foreign;assert(jn_prepared_win32_worker_services(other_state,&foreign));
    JNPreparedCallback call={THREAD_WORKER,{0}};int status;
    assert(!jn_prepared_worker_create_with_services(parent,&call,&foreign,&status) && status==JN_PREPARED_UNSUPPORTED);
    assert(!ask(other,full,"FlsGetValue",1,0) && other->cpu.reg[0]==0x98765432);
    jn_prepared_session_cancel(other);assert(!jn_prepared_session_release(other));jn_prepared_win32_destroy(other_state);
    /* The core enforces descriptor ranges before calling memory providers. */
    JNPreparedWorkerServices bad=services;bad.ranges[0].base=JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES;
    assert(!jn_prepared_worker_create_with_services(parent,&call,&bad,&status) && status==JN_PREPARED_UNSUPPORTED && rows(state)==1);
    bad=services;bad.ranges[0].base=JN_PREPARED_WORKER_STACK_BASE;
    assert(!jn_prepared_worker_create_with_services(parent,&call,&bad,&status) && status==JN_PREPARED_UNSUPPORTED && rows(state)==1);
    bad=services;bad.ranges[0].bytes=UINT64_MAX;
    assert(!jn_prepared_worker_create_with_services(parent,&call,&bad,&status) && status==JN_PREPARED_UNSUPPORTED && rows(state)==1);
    bad=services;bad.range_count=1;bad.release=release_failure;
    JNPreparedSession *limited=jn_prepared_worker_create_with_services(parent,&call,&bad,&status);assert(limited && !status);
    assert(!jn_prepared_memory(&limited->cpu,JN_PREPARED_KERNEL32_BASE,1,0) && jn_prepared_memory(&parent->cpu,JN_PREPARED_KERNEL32_BASE,1,0));
    jn_prepared_session_cancel(limited);
    assert(jn_prepared_session_release(limited)==JN_PREPARED_UNSUPPORTED && rows(state)==2);
    limited->context.worker_services.release=services.release; /* Owned failing-provider fixture only. */
    assert(!jn_prepared_session_release(limited) && rows(state)==1);
    bad=services;bad.reserve=reserve_failure;
    assert(!jn_prepared_worker_create_with_services(parent,&call,&bad,&status) && status==JN_PREPARED_MEMORY && rows(state)==1);
    set_field(parent,3,1,1);run_until(parent,3,1);assert(!record(parent,3).final_tls && !record(parent,3).final_fls);
    assert(!jn_prepared_session_release(parent));jn_prepared_win32_destroy(state);
    printf("{\"realWorkersCalledImportedAndNativeThreadServices\":true,\"perThreadValues\":true,\"processWideIndexes\":true,\"freeReuseClearsAllThreads\":true,\"applicationPayloadPreserved\":true,\"workerTeardownScrubsRows\":true,\"tls128AndFls127Exhaustion\":true,\"foreignAndDescriptorRangesRejected\":true,\"unsupportedWorkerServicesRejected\":true,\"executionSlices\":%u,\"directBackendChecks\":%u,\"windowsThreadpoolImplemented\":false,\"gameExecuted\":false}\n",slices,raw_calls);
#endif
}
