/* Inspect only owned fixture state. Compile the actual core, never a mock CPU. */
#include "../jsnow/Windows/PreparedPE.c"
#include <assert.h>
#include <pthread.h>
#include <stdio.h>
#ifndef WORKER_ENTRY
#error Fixture export addresses must come from the built PE
#endif
typedef struct { uint64_t ready,release,pid,tid,teb,stack,local_value,before,after,magic,third,fourth,heartbeat,tls_initial; } Record;
static unsigned steps,busy_rejections;
static uint64_t *word(JNPreparedSession *s,uint64_t address) {
    uint8_t *p=jn_prepared_memory(&s->cpu,address,8,1);assert(p);return (uint64_t *)p;
}
static Record record(JNPreparedSession *s,unsigned index) {
    Record r;uint8_t *p=jn_prepared_memory(&s->cpu,WORKER_RECORDS+index*sizeof(r),sizeof(r),0);assert(p);memcpy(&r,p,sizeof(r));return r;
}
static JNPreparedSession *root(const JNPreparedBackend *backend) {
    int status=99;JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,backend,&status);
    assert(s && !status);return s;
}
static JNPreparedSession *worker(JNPreparedSession *parent,unsigned index,uint64_t magic) {
    JNPreparedCallback call={WORKER_ENTRY,{WORKER_RECORDS+index*sizeof(Record),magic,0x1122334455667788,0x8877665544332211}};
    int status=99;JNPreparedSession *s=jn_prepared_worker_create(parent,&call,&status);assert(s && !status);return s;
}
static JNPreparedResult step(JNPreparedSession *s,unsigned quota) {
    JNPreparedResult r={0};int status=jn_prepared_session_step(s,quota,&r);assert(status==0 || status==JN_PREPARED_BUDGET);
    assert(!r.interpreter_instructions);steps++;return r;
}
static void ready(JNPreparedSession *w,unsigned index) {
    for(unsigned i=0;i<1000 && !record(w,index).heartbeat;i++)step(w,32);
    Record r=record(w,index);assert(r.ready && r.heartbeat && !w->result.worker_returned && !w->result.exited);
}
static void returned(JNPreparedSession *w) {
    for(unsigned i=0;i<1000 && !w->result.worker_returned;i++)step(w,32);
    assert(w->result.worker_returned && !w->result.exited && !w->result.status);
    JNPreparedResult before=w->result,after=step(w,32);assert(!memcmp(&before,&after,sizeof(before)));
}
static void shared_workers(void) {
    JNPreparedSession *parent=root(NULL),*foreign=root(NULL),*workers[3];uint32_t pid=parent->context.process_id;
    uint64_t tids[3],tebs[3];assert(*word(parent,WORKER_SHARED)==0x1000);
    if(jn_prepared_tls_index) {
        assert(*word(parent,parent->cpu.gs_base+8192)==0x1020304050607080);
        *word(parent,parent->cpu.gs_base+8192)=0x7777;
        *word(parent,jn_prepared_base+jn_prepared_tls_template)=0x9988776655443322;
    }
    for(unsigned i=0;i<3;i++) {
        workers[i]=worker(parent,i,10+i);ready(workers[i],i);Record r=record(parent,i);
        tids[i]=r.tid;tebs[i]=r.teb;
        assert(r.pid==pid && r.pid==workers[i]->context.process_id && r.tid==workers[i]->context.thread_id);
        assert(r.tid!=parent->context.thread_id && r.teb==workers[i]->cpu.gs_base && r.teb!=parent->cpu.gs_base);
        assert(r.stack>=workers[i]->context.stack_base && r.stack<workers[i]->context.stack_base+STACK_SIZE);
        assert(r.local_value==27+i && r.magic==10+i && r.third==0x1122334455667788 && r.fourth==0x8877665544332211);
        if(jn_prepared_tls_index) {
            assert(r.tls_initial==0x9988776655443322);
            assert(*word(workers[i],tebs[i]+8192)==r.tls_initial && !*word(workers[i],tebs[i]+8192+8));
            assert(*word(parent,parent->cpu.gs_base+8192)==0x7777);
        }
        for(unsigned j=0;j<i;j++)assert(tids[i]!=tids[j] && tebs[i]!=tebs[j]);
        assert(*word(foreign,WORKER_SHARED)==0x1000 && !record(foreign,i).ready);
        /* All guest thread memory belongs to the process, not just its owner. */
        uint8_t *shared_stack=jn_prepared_memory(&parent->cpu,r.stack,8,0);assert(shared_stack);
        uint64_t local;memcpy(&local,shared_stack,8);assert(local==27+i);
        assert(!jn_prepared_memory(&foreign->cpu,r.stack,8,0));
    }
    assert(*word(parent,WORKER_SHARED)==0x1000+33);
    assert(jn_prepared_session_release(workers[0])==JN_PREPARED_BUSY);
    assert(record(parent,0).ready && !workers[0]->result.worker_returned);
    JNPreparedCallback call={WORKER_ENTRY,{WORKER_RECORDS+3*sizeof(Record),13,0,0}};int status=99;
    assert(!jn_prepared_worker_create(parent,&call,&status) && status==JN_PREPARED_MEMORY);
    /* Thread-local LastError and TLS backing cannot bleed across siblings. */
    *word(workers[0],tebs[0]+0x68)=0xdead;
    assert(!*word(workers[1],tebs[1]+0x68) && !*word(parent,parent->cpu.gs_base+0x68));
    *word(workers[0],tebs[0]+8192)=0x1234;
    assert(*word(workers[1],tebs[1]+8192)==(jn_prepared_tls_index ? UINT64_C(0x9988776655443322):0));
    /* Shared page permissions apply from every guest thread. */
    uint32_t old;assert(!jn_prepared_protect_memory(&workers[0]->cpu,WORKER_SHARED,8,2,&old));
    assert(!jn_prepared_memory(&parent->cpu,WORKER_SHARED,8,1) && !jn_prepared_memory(&workers[1]->cpu,WORKER_SHARED,8,1));
    assert(!jn_prepared_protect_memory(&parent->cpu,WORKER_SHARED,8,old,&old));
    /* The process image outlives the root session while a worker retains it. */
    assert(!jn_prepared_session_release(parent));parent=NULL;
    *word(workers[0],WORKER_SHARED)=0x5555;
    for(unsigned i=0;i<3;i++) {
        *word(workers[i],WORKER_RECORDS+i*sizeof(Record)+8)=1;returned(workers[i]);
        assert(record(workers[i],i).after==0x5555);
    }
    uint64_t stale_teb=tebs[0];assert(!jn_prepared_session_release(workers[0]));
    assert(!jn_prepared_memory(&workers[1]->cpu,stale_teb,1,0));
    JNPreparedSession *replacement=worker(workers[1],3,13);assert(replacement->context.thread_id!=tids[0]);
    ready(replacement,3);*word(replacement,WORKER_RECORDS+3*sizeof(Record)+8)=1;returned(replacement);
    assert(!jn_prepared_session_release(replacement));
    for(unsigned i=1;i<3;i++)assert(!jn_prepared_session_release(workers[i]));
    assert(!jn_prepared_session_release(foreign));
}
static void rejection_checks(void) {
    JNPreparedSession *parent=root(NULL);JNPreparedCallback call={1,{0}};int status=99;
    assert(!jn_prepared_worker_create(parent,&call,&status) && status==JN_PREPARED_CONTROL);
    assert(!jn_prepared_worker_create(NULL,&call,&status) && status==JN_PREPARED_INPUT);
    assert(!jn_prepared_worker_create(parent,NULL,&status) && status==JN_PREPARED_INPUT);
    JNPreparedSession *w=worker(parent,0,10);jn_prepared_session_cancel(w);
    JNPreparedResult r={0};assert(jn_prepared_session_step(w,100,&r)==JN_PREPARED_CANCELLED);
    assert(!record(parent,0).ready && !r.worker_returned && !r.exited);
    assert(!jn_prepared_session_release(w));
    w=worker(parent,0,10);uint32_t old;
    assert(!jn_prepared_protect_memory(&parent->cpu,WORKER_ENTRY,1,2,&old));
    assert(jn_prepared_session_step(w,100,&r)==JN_PREPARED_ACCESS && !r.worker_returned);
    assert(!jn_prepared_session_release(w));
    assert(!jn_prepared_protect_memory(&parent->cpu,WORKER_ENTRY,1,0x40,&old));
    *jn_prepared_memory(&parent->cpu,WORKER_ENTRY,1,1)^=1;
    w=worker(parent,0,10);assert(jn_prepared_session_step(w,100,&r)==JN_PREPARED_CODE_CHANGED && !r.worker_returned);
    assert(!record(parent,0).ready && !jn_prepared_session_release(w));
    assert(!jn_prepared_session_release(parent));
    JNPreparedBackend backend={0};parent=root(&backend);call.target=WORKER_ENTRY;
    assert(!jn_prepared_worker_create(parent,&call,&status) && status==JN_PREPARED_UNSUPPORTED);
    assert(!jn_prepared_session_release(parent));
}
typedef struct { JNPreparedSession *parent,*worker; } LeaseFixture;
static void *leased_worker(void *opaque) {
    LeaseFixture *f=opaque;JNPreparedResult r;JNPreparedGuestSnapshot before={0},after;
    assert(jn_prepared_session_step(f->worker,100,&r)==JN_PREPARED_BUSY);busy_rejections++;
    after=before;assert(!jn_prepared_session_inspect(f->worker,&after) && !memcmp(&before,&after,sizeof(before)));busy_rejections++;
    int status;JNPreparedCallback entry={WORKER_ENTRY,{0}};
    assert(!jn_prepared_worker_create(f->parent,&entry,&status) && status==JN_PREPARED_BUSY);busy_rejections++;
    assert(jn_prepared_session_release(f->worker)==JN_PREPARED_BUSY);busy_rejections++;
    return NULL;
}
static void lease_and_exit_checks(void) {
    JNPreparedSession *parent=root(NULL),*w=worker(parent,0,10);ready(w,0);
    /* Hold the actual process lease; another HOST thread must not run, inspect,
     * create or release any sibling. This is not concurrent guest execution. */
    assert(!atomic_exchange(&parent->context.process->executing,true));
    LeaseFixture f={parent,w};pthread_t host;assert(!pthread_create(&host,NULL,leased_worker,&f));assert(!pthread_join(host,NULL));
    atomic_store_explicit(&parent->context.process->executing,false,memory_order_release);
    /* ExitProcess is process-wide even when requested by a worker. */
    jn_prepared_exit(&w->cpu,73);JNPreparedResult r;
    assert(!jn_prepared_session_step(parent,100,&r) && r.exited && r.exit_code==73 && !r.worker_returned);
    assert(!jn_prepared_session_step(w,100,&r) && r.exited && r.exit_code==73 && !r.worker_returned);
    int status;JNPreparedCallback call={WORKER_ENTRY,{0}};
    assert(!jn_prepared_worker_create(parent,&call,&status) && status==JN_PREPARED_CONTROL);
    assert(!jn_prepared_session_release(parent) && !jn_prepared_session_release(w));
}
static void identity_ceiling_check(void) {
    JNPreparedSession *p=root(NULL);
    /* Owned final fault injection only. Saturate the real allocator and never
     * rewind it; the running app/game cannot request these private writes. */
    atomic_store(&next_identity,UINT32_MAX);
    JNPreparedSession *last=worker(p,0,10);assert(last->context.thread_id==UINT32_MAX);
    JNPreparedCallback call={WORKER_ENTRY,{WORKER_RECORDS+sizeof(Record),11,0,0}};int status=99;
    assert(!jn_prepared_worker_create(p,&call,&status) && status==JN_PREPARED_MEMORY);
    assert(atomic_load(&next_identity)==UINT64_C(0x100000000));
    assert(p->context.process->threads[1]==&last->context && !p->context.process->threads[2]);
    jn_prepared_session_cancel(last);assert(!jn_prepared_session_release(last));
    assert(!jn_prepared_session_release(p));
}
static void sized_stack_checks(void) {
    JNPreparedSession *p=root(NULL),*foreign=root(NULL);int status;
    JNPreparedCallback call={WORKER_ENTRY,{WORKER_RECORDS,10,0x96,0}};
    JNPreparedWorkerStack profile={0x100000,0x18000};
    JNPreparedSession *w=jn_prepared_worker_create_with_stack(p,&call,&profile,NULL,&status);assert(w && !status);
    assert(w->context.stack_bytes==0x100000 && w->context.stack_base==JN_PREPARED_WORKER_STACK_BASE+PAGE_BYTES);
    uint64_t base=w->context.stack_base,top=base+profile.reserve_bytes,limit=top-profile.commit_bytes;
    assert(!jn_prepared_memory(&p->cpu,base-1,1,0) && !jn_prepared_memory(&p->cpu,top,1,0));
    assert(*word(p,w->cpu.gs_base+8)==top && *word(p,w->cpu.gs_base+16)==limit);
    assert(w->cpu.reg[4]==top-40 && (w->cpu.reg[4]&15U)==8);
    JNPreparedMemoryRegion q={0};assert(jn_prepared_query_memory(&p->cpu,base,&q));
    assert(q.allocation==base && q.bytes==0xe8000 && q.state==0x2000 && !q.protection);
    assert(jn_prepared_query_memory(&p->cpu,limit,&q));
    assert(q.allocation==base && q.bytes==0x18000 && q.state==0x1000 && q.protection==4);
    assert(!jn_prepared_memory(&p->cpu,limit-1,1,0) && !jn_prepared_memory(&p->cpu,limit-1,2,1));
    assert(jn_prepared_memory(&p->cpu,limit,1,1) && jn_prepared_memory(&p->cpu,top-1,1,1));
    assert(!jn_prepared_memory(&p->cpu,top,1,0) && !jn_prepared_memory(&foreign->cpu,limit,1,0));
    uint32_t old=0xabad;assert(jn_prepared_protect_memory(&p->cpu,limit-1,2,2,&old)==487 && old==0xabad);
    assert(jn_prepared_memory(&p->cpu,limit,1,1));
    assert(!jn_prepared_protect_memory(&p->cpu,limit,1,2,&old) && old==4);
    assert(!jn_prepared_memory(&w->cpu,limit,1,1) && jn_prepared_memory(&w->cpu,limit,1,0));
    assert(!jn_prepared_protect_memory(&p->cpu,limit,1,4,&old));
    ready(w,0);Record r=record(p,0);
    assert(r.stack>=limit && top-r.stack>0x10000 && r.local_value==0x6e6f7773);
    assert(*word(p,r.stack)==0x6e6f7773);
    JNPreparedSession *legacy=worker(p,1,11);ready(legacy,1);
    assert(legacy->context.stack_bytes==STACK_SIZE && legacy->context.stack_base==STACK_BASE+2*STACK_SIZE);
    assert(!jn_prepared_session_release(p));p=NULL;
    *word(w,WORKER_RECORDS+8)=1;returned(w);
    assert(!jn_prepared_session_release(w));
    assert(!jn_prepared_memory(&legacy->cpu,limit,1,0));
    *word(legacy,WORKER_RECORDS+sizeof(Record)+8)=1;returned(legacy);
    assert(!jn_prepared_session_release(legacy) && !jn_prepared_session_release(foreign));

    /* The same real guest access must fail on an isolated64KiB stack. The
     * historical adjacent stack layout is not a Windows guard-page model. */
    p=root(NULL);JNPreparedWorkerStack short_stack={0x10000,0x10000};
    w=jn_prepared_worker_create_with_stack(p,&call,&short_stack,NULL,&status);assert(w && !status);
    JNPreparedResult result={0};
    for(unsigned i=0;i<1000 && !result.status;i++) {
        (void)jn_prepared_session_step(w,32,&result);
        if(result.status==JN_PREPARED_BUDGET)result.status=0;
    }
    assert(result.status==JN_PREPARED_ACCESS && !record(p,0).ready && !result.worker_returned);
    assert(!jn_prepared_session_release(w));
    const JNPreparedWorkerStack bad[]={{0,4096},{4096,0},{4095,4095},{8192,4097},
        {4096,8192},{0x101000,4096},{SIZE_MAX,4096},{4096,SIZE_MAX}};
    for(size_t i=0;i<sizeof(bad)/sizeof(bad[0]);i++) {
        assert(!jn_prepared_worker_create_with_stack(p,&call,bad+i,NULL,&status) && status==JN_PREPARED_INPUT);
        assert(!p->context.process->threads[1]);
    }
    assert(!jn_prepared_worker_create_with_stack(p,&call,NULL,NULL,&status) && status==JN_PREPARED_INPUT);
    /* Both bound profiles, and Bink's fully committed96KiB request, execute. */
    const JNPreparedWorkerStack edge[]={{4096,4096},{0x18000,0x18000},{0x100000,0x100000}};
    call.arguments[2]=0;
    for(size_t i=0;i<sizeof(edge)/sizeof(edge[0]);i++) {
        call.arguments[2]=i ? 0x96:0;
        w=jn_prepared_worker_create_with_stack(p,&call,edge+i,NULL,&status);assert(w && !status);
        ready(w,0);*word(w,WORKER_RECORDS+8)=1;returned(w);assert(!jn_prepared_session_release(w));
        memset(jn_prepared_memory(&p->cpu,WORKER_RECORDS,sizeof(Record),1),0,sizeof(Record));
    }
    assert(!jn_prepared_session_release(p));
}
int main(void) {
    if(jn_prepared_tls_callback_count) {
        JNPreparedSession *p=root(NULL);JNPreparedCallback call={WORKER_ENTRY,{0}};int status=99;
        assert(!jn_prepared_worker_create(p,&call,&status) && status==JN_PREPARED_UNSUPPORTED);
        assert(!p->context.process->threads[1] && !record(p,0).ready);
        assert(!jn_prepared_session_release(p));
        puts("{\"tlsNotificationsRejectedBeforeWorker\":true,\"noGuestWorkerExecuted\":true}");return 0;
    }
    shared_workers();rejection_checks();lease_and_exit_checks();sized_stack_checks();identity_ceiling_check();
    printf("{\"realPreparedWindowsWorkerCodeExecuted\":true,\"sharedImageAndPermissions\":true,\"separateCPUStackTEBTLS\":true,\"staticTLSInitializedAndReadByGuest\":%s,\"returnDistinctFromProcessExit\":true,\"rootCanReleaseBeforeWorkers\":true,\"cancelAccessAndChangedCodeRejected\":true,\"unsafeBackendRejected\":true,\"sizedStackReserveCommitAndLargeGuestAccess\":true,\"processWideExit\":true,\"unfinishedWorkerReleaseRejected\":true,\"identityExhaustionSaturates\":true,\"processLeaseBusyRejections\":%u,\"executionSlices\":%u,\"concurrentGuestExecution\":false,\"windowsThreadpoolImplemented\":false,\"gameExecuted\":false}\n",jn_prepared_tls_index ? "true":"false",busy_rejections,steps);
}
