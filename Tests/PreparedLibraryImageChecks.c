/* Private observation of production core + source-built owned DLL only.
 * This dispatcher exercises components; it is NOT a Windows DLL loader. */
#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include "PreparedModuleLifetime.h"
#include <assert.h>
#include <stdio.h>
#ifndef LIBRARY_ADD
#error Prepared export metadata required
#endif
typedef struct { uint64_t attached,attaches,detaches,pid,attach_tid,detach_tid;
    uint64_t ready,release,heartbeat,done,argument,work_tid; } Record;
static unsigned instructions,apis;
static Record record(JNPreparedSession *s) {
    uint8_t *p=jn_prepared_memory(&s->cpu,LIBRARY_DATA,sizeof(Record),0);assert(p);
    Record r;memcpy(&r,p,sizeof(r));return r;
}
static JNPreparedSession *call(JNPreparedSession *owner,JNPreparedWin32 *win,uint64_t target,uint64_t a,uint64_t b,uint64_t c) {
    JNPreparedWorkerServices services;assert(jn_prepared_win32_worker_services(win,&services));
    JNPreparedCallback entry={target,{a,b,c,0}};int status;
    JNPreparedSession *worker=jn_prepared_worker_create_with_services(owner,&entry,&services,&status);
    assert(worker && !status);return worker;
}
static void step(JNPreparedSession *worker,int returned) {
    uint64_t before=worker->result.native_instructions,before_apis=worker->result.api_calls;
    for(unsigned n=0;n<1000;n++) {
        JNPreparedResult result;int status=jn_prepared_session_step(worker,32,&result);
        assert(status==JN_PREPARED_OK || status==JN_PREPARED_BUDGET);
        assert(!result.exited && !result.interpreter_instructions);
        if(returned ? result.worker_returned:record(worker).heartbeat) {
            instructions+=(unsigned)(result.native_instructions-before);apis+=(unsigned)(result.api_calls-before_apis);return;
        }
    }
    assert(0);
}
static uint64_t returned(JNPreparedSession *worker) {
    step(worker,1);JNPreparedGuestSnapshot snap;assert(jn_prepared_session_inspect(worker,&snap));
    assert(worker->result.worker_returned);uint64_t value=snap.reg[0];
    assert(!jn_prepared_session_release(worker));return value;
}
int main(void) {
    int status;JNPreparedWin32 *win=jn_prepared_win32_create();assert(win);
    JNPreparedBackend backend=jn_prepared_win32_backend(win);
    assert(!jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status) && status==JN_PREPARED_INPUT);
    JNPreparedSession *owner=jn_prepared_library_image_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);
    assert(owner && !status && !record(owner).attaches);
    JNPreparedResult root_result;
    assert(jn_prepared_session_step(owner,32,&root_result)==JN_PREPARED_UNSUPPORTED);
    assert(!root_result.native_instructions && !record(owner).attaches);
    JNModuleLifetime *life=jn_module_lifetime_create(owner->context.process_id);assert(life);
    JNModuleLifetimeSnapshot snapshot;assert(!jn_module_lifetime_inspect(life,&snapshot));
    assert(!snapshot.modules[0].phase);
    uint64_t accepted=returned(call(owner,win,jn_prepared_entry,jn_prepared_base,1,0));
    Record r=record(owner);assert(r.attaches==1 && r.pid==owner->context.process_id && r.attach_tid);
#if LIBRARY_FAIL
    assert(!accepted && !r.attached);
    /* Failed PROCESS_ATTACH is followed by real PROCESS_DETACH before free.
     * No attached registry entry is published for the failed image. */
    (void)returned(call(owner,win,jn_prepared_entry,jn_prepared_base,0,0));
    r=record(owner);assert(r.detaches==1 && !r.attached);
    assert(!jn_module_lifetime_inspect(life,&snapshot) && !snapshot.modules[0].phase);
#else
    JNModuleKey key={0};
    assert(accepted==1 && r.attached);
    assert(!jn_module_register_attached(life,jn_prepared_base,mapped_image_bytes(),1,&key));
    assert(returned(call(owner,win,LIBRARY_ADD,19,23,0))==42);
    assert(returned(call(owner,win,LIBRARY_ORDINAL,11,14,0))==25);
    assert(!jn_module_acquire(life,key));
    JNPreparedSession *work=call(owner,win,LIBRARY_WORK,99,0,0);step(work,0);
    r=record(owner);assert(r.ready && !r.done && r.argument==99 && r.work_tid==work->context.thread_id);
    uint32_t worker_id=work->context.thread_id;uint64_t token=0;
    assert(!jn_module_callback_begin(life,worker_id,&token));
    assert(!jn_module_callback_defer_release(life,token,worker_id,key));
    JNModuleUnload action={0};assert(!jn_module_release(life,key,&action) && !action.ticket);
    assert(jn_module_release(life,key,&action)==JN_LIFETIME_NO_REFERENCE);
    assert(jn_prepared_session_release(work)==JN_PREPARED_BUSY);
    assert(record(owner).attached && !record(owner).detaches);
    uint64_t release=1;uint8_t *p=jn_prepared_memory(&owner->cpu,LIBRARY_DATA+offsetof(Record,release),8,1);assert(p);memcpy(p,&release,8);
    assert(returned(work)==106 && record(owner).done);
    assert(!jn_module_callback_complete(life,token,worker_id,&action) && action.ticket);
    assert(jn_module_unmap_completed(life,action)==JN_LIFETIME_PENDING);
    assert(record(owner).attached); /* Actual image still mapped for detach. */
    (void)returned(call(owner,win,jn_prepared_entry,jn_prepared_base,0,0));
    r=record(owner);assert(r.detaches==1 && !r.attached && r.detach_tid);
    assert(!jn_module_detach_completed(life,action));
    /* Checked release below must free the only remaining image context. */
    for(unsigned i=1;i<PROCESS_THREADS;i++)assert(!owner->context.process->threads[i]);
#endif
    /* Export metadata is not a callable address, and every call retains normal
     * page and original-instruction-byte guards. Owned image only. */
    JNPreparedWorkerServices services;assert(jn_prepared_win32_worker_services(win,&services));
    JNPreparedCallback bad={LIBRARY_DATA,{0}};
    assert(!jn_prepared_worker_create_with_services(owner,&bad,&services,&status) && status==JN_PREPARED_CONTROL);
    bad.target=LIBRARY_FORWARDER;
    assert(!jn_prepared_worker_create_with_services(owner,&bad,&services,&status) && status==JN_PREPARED_CONTROL);
    uint32_t old=0;
    assert(!jn_prepared_protect_memory(&owner->cpu,LIBRARY_ADD,1,4,&old));
    JNPreparedSession *denied=call(owner,win,LIBRARY_ADD,0,0,0);JNPreparedResult rejected;
    assert(jn_prepared_session_step(denied,32,&rejected)==JN_PREPARED_ACCESS && !rejected.worker_returned);
    assert(!jn_prepared_session_release(denied));
    uint8_t *changed=jn_prepared_memory(&owner->cpu,LIBRARY_ADD,1,1);assert(changed);*changed^=1;
    uint32_t ignored;assert(!jn_prepared_protect_memory(&owner->cpu,LIBRARY_ADD,1,old,&ignored));
    denied=call(owner,win,LIBRARY_ADD,0,0,0);
    assert(jn_prepared_session_step(denied,32,&rejected)==JN_PREPARED_CODE_CHANGED && !rejected.worker_returned);
    assert(!jn_prepared_session_release(denied));
    assert(!jn_prepared_session_release(owner)); /* actual backing allocation freed */
#if !LIBRARY_FAIL
    assert(!jn_module_unmap_completed(life,action));
    assert(jn_module_borrow(life,key.base,&key)==JN_LIFETIME_NOT_FOUND);
#endif
    assert(!jn_module_lifetime_destroy(life));jn_prepared_win32_destroy(win);
    printf("{\"isolatedDLLImage\":true,\"failedAttach\":%s,\"actualAttachDetachReturned\":true,"
           "\"nativeInstructions\":%u,\"apiCalls\":%u,\"processDLLLoader\":false,\"gameplay\":false}\n",
           LIBRARY_FAIL?"true":"false",instructions,apis);return 0;
}
