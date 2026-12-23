/* Actual SDK TP_SIMPLE_CALLBACK and imported cleanup call. The private fixture
 * backend binds that name to the production core helper; default kernel32 does
 * not advertise the not-yet-integrated guest threadpool/release API. */
#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include "PreparedModuleLifetime.h"
#include <assert.h>
#include <stdio.h>
extern const JNPreparedImageProgram jn_loader_leaf_program,jn_loader_upper_program;
typedef struct {
    JNPreparedWin32 *win;JNPreparedBackend base;JNPreparedWorkerServices restricted;
    JNModuleLifetime *life;JNModuleKey leaf,upper;JNModuleUnload action;
    uint64_t instance,token;uint32_t worker;unsigned entered,deferred,detached,unmapped,cleanup,prior_threads;
} Adapter;
#if JN_PUBLIC_RELEASE
static const char *module_dump;
static int module_dumped;
#endif
static uint64_t value(JNPreparedCPU *cpu,uint64_t address,unsigned index) {
    uint64_t n;uint8_t *p=jn_prepared_memory(cpu,address+index*8,8,0);assert(p);memcpy(&n,p,8);return n;
}
static void put(JNPreparedCPU *cpu,uint64_t address,unsigned index,uint64_t n) {
    uint8_t *p=jn_prepared_memory(cpu,address+index*8,8,1);assert(p);memcpy(p,&n,8);
}
#if !JN_PUBLIC_RELEASE
static int cleanup_entry(uint64_t target) {
    const JNPreparedImport *entry=identify(target);
    return entry && !strcmp(entry->library,"kernel32.dll") && !strcmp(entry->name,"FreeLibraryWhenCallbackReturns");
}
static uint8_t *adapter_memory(void *p,uint64_t address,size_t bytes,int write) { Adapter *a=p;return a->base.memory(a->win,address,bytes,write); }
static int accepts_full(void *p,uint64_t target) { Adapter *a=p;return cleanup_entry(target) || a->base.accepts(a->win,target); }
static int invoke_full(void *p,JNPreparedCPU *cpu,uint64_t target) {
    Adapter *a=p;
    return cleanup_entry(target) ? jn_prepared_simple_callback_defer(cpu,cpu->reg[1],cpu->reg[2]):a->base.invoke(a->win,cpu,target);
}
static int accepts_worker(void *p,uint64_t target) { Adapter *a=p;return cleanup_entry(target) || a->restricted.backend.accepts(a->win,target); }
static int invoke_worker(void *p,JNPreparedCPU *cpu,uint64_t target) {
    Adapter *a=p;return cleanup_entry(target) ? jn_prepared_simple_callback_defer(cpu,cpu->reg[1],cpu->reg[2]):a->restricted.backend.invoke(a->win,cpu,target);
}
static int reserve(void *p,uint32_t process,uint32_t thread) { Adapter *a=p;return a->restricted.reserve(a->win,process,thread); }
static int release_values(void *p,uint32_t process,uint32_t thread) { Adapter *a=p;return a->restricted.release(a->win,process,thread); }
static int resolve(void *p,const char *module,const char *name,uint64_t *output) {
    Adapter *a=p;
    if(module_name_equal(module,"kernel32.dll") && !strcmp(name,"FreeLibraryWhenCallbackReturns")) {
        for(size_t n=0;n<jn_prepared_import_count;n++)if(!strcmp(jn_prepared_imports[n].name,name)) {
            *output=IMPORT_BASE+jn_prepared_imports[n].function;return 0;
        }
        return JN_PREPARED_UNSUPPORTED;
    }
    return jn_prepared_win32_resolve_import(a->win,module,name,output);
}
#endif
static void until(JNPreparedSession *s,unsigned mode,Adapter *a) {
    for(unsigned n=0;n<20000;n++) {
        JNPreparedResult r;int status=jn_prepared_session_step(s,16,&r);
        if(status && status!=JN_PREPARED_BUDGET)fprintf(stderr,"simple status=%d ip=%llx target=%llx phase=%u\n",status,(unsigned long long)s->cpu.ip,(unsigned long long)r.stop_target,s->context.loader.phase);
        assert(!status || status==JN_PREPARED_BUDGET);assert(!r.interpreter_instructions);
        if(mode==0 ? value(&s->cpu,ROOT_RECORD,3):mode==1 ? a->entered:mode==2 ? value(&s->cpu,SIMPLE_RECORD,0):
           mode==3 ? r.callback_returned:mode==4 ? a->unmapped:mode==5 ? r.worker_returned:r.exited)return;
    }
    assert(0);
}
static JNPreparedSession *setup(Adapter *a) {
    memset(a,0,sizeof(*a));a->win=jn_prepared_win32_create();assert(a->win);a->base=jn_prepared_win32_backend(a->win);
    assert(jn_prepared_win32_worker_services(a->win,&a->restricted));
#if JN_PUBLIC_RELEASE
    JNPreparedBackend backend=a->base;
    uint64_t release_gate;assert(!jn_prepared_win32_resolve_import(a->win,"kernel32.dll","FreeLibraryWhenCallbackReturns",&release_gate));
    assert(release_gate==UINT64_C(0x76001330) && a->base.accepts(a->win,release_gate));
    if(module_dump && !module_dumped) {
        const uint8_t *bytes=a->base.memory(a->win,JN_PREPARED_KERNEL32_BASE,JN_PREPARED_KERNEL32_BYTES,0);assert(bytes);
        FILE *file=fopen(module_dump,"wb");assert(file);assert(fwrite(bytes,1,JN_PREPARED_KERNEL32_BYTES,file)==JN_PREPARED_KERNEL32_BYTES);assert(!fclose(file));module_dumped=1;
    }
#else
    JNPreparedBackend backend={a,adapter_memory,accepts_full,invoke_full};
#endif
    int status;
    JNPreparedSession *s=jn_prepared_session_create_for_images(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(s && !status);
    assert(!jn_prepared_image_map(s,&jn_loader_upper_program,jn_loader_upper_program.original,jn_loader_upper_program.original_bytes));
    assert(!jn_prepared_image_map(s,&jn_loader_leaf_program,jn_loader_leaf_program.original,jn_loader_leaf_program.original_bytes));
    put(&s->cpu,UPPER_RECORD,2,ROOT_LOG);put(&s->cpu,LEAF_RECORD,2,ROOT_LOG);
#if JN_PUBLIC_RELEASE
    assert(!jn_prepared_images_link(s,jn_prepared_win32_resolve_import,a->win));
    unsigned linked_cleanup=0;
    for(size_t n=0;n<jn_prepared_import_count;n++)if(!strcmp(jn_prepared_imports[n].name,"FreeLibraryWhenCallbackReturns")) {
        assert(value(&s->cpu,jn_prepared_base+jn_prepared_imports[n].rva,0)==release_gate);linked_cleanup++;
    }
    assert(linked_cleanup==1);
#else
    assert(!jn_prepared_images_link(s,resolve,a));
#endif
    assert(!jn_prepared_images_initialize(s));until(s,0,a);
    a->life=jn_module_lifetime_create(s->context.process_id);assert(a->life);
    assert(!jn_module_register_attached(a->life,jn_loader_leaf_program.base,library_bytes(&jn_loader_leaf_program),2,&a->leaf));
    assert(!jn_module_register_attached(a->life,jn_loader_upper_program.base,library_bytes(&jn_loader_upper_program),1,&a->upper));
    put(&s->cpu,SIMPLE_RECORD,6,a->upper.base);return s;
}
static int entered(void *p,JNPreparedCPU *cpu,uint64_t instance) {
    Adapter *a=p;assert(!a->entered && !a->token);
    assert(instance && !jn_prepared_memory(cpu,instance,8,0));
    JNModuleLifetimeSnapshot state;assert(!jn_module_lifetime_inspect(a->life,&state));assert(state.process==jn_prepared_process_id(cpu));
    a->instance=instance;a->worker=jn_prepared_thread_id(cpu);assert(!jn_module_callback_begin(a->life,a->worker,&a->token));a->entered++;return 0;
}
static int defer(void *p,JNPreparedCPU *cpu,uint64_t instance,uint64_t base) {
    Adapter *a=p;
    if(instance!=a->instance || jn_prepared_thread_id(cpu)!=a->worker)return JN_PREPARED_CONTROL;
    JNModuleKey key;if(jn_module_borrow(a->life,base,&key))return JN_PREPARED_UNSUPPORTED;
    if(jn_module_callback_defer_release(a->life,a->token,a->worker,key))return JN_PREPARED_UNSUPPORTED;
    a->deferred++;return 0;
}
static int finishing(void *p,JNPreparedCPU *cpu,uint64_t instance) {
    Adapter *a=p;if(instance!=a->instance || jn_prepared_thread_id(cpu)!=a->worker)return JN_PREPARED_CONTROL;
    return a->token || !a->cleanup ? JN_PREPARED_BUSY:0;
}
static JNPreparedSession *worker(JNPreparedSession *s,Adapter *a,uint64_t target) {
    JNPreparedWorkerServices services=a->restricted;
#if !JN_PUBLIC_RELEASE
    services.backend=(JNPreparedBackend){a,adapter_memory,accepts_worker,invoke_worker};
    services.reserve=reserve;services.release=release_values;
#endif
    JNPreparedSimpleCallbackHooks hooks={a,entered,defer,finishing};int status;
    JNPreparedSession *w=jn_prepared_simple_callback_create(s,target,SIMPLE_RECORD,&services,&hooks,&status);
    assert(w && !status);return w;
}
static int unload_begin(void *p,JNPreparedCPU *cpu,uint64_t base) {
    Adapter *a=p;assert(base==a->action.base && jn_prepared_thread_id(cpu)==a->worker);
    assert(!a->token && a->action.ticket && !a->cleanup);return 0;
}
static int unload_detached(void *p,JNPreparedCPU *cpu,uint64_t base) {
    Adapter *a=p;assert(base==a->upper.base && !value(cpu,UPPER_RECORD,0) && value(cpu,UPPER_RECORD,6)==1);
    assert(value(cpu,UPPER_RECORD,5)==a->prior_threads); /* No detach of this worker yet. */
    assert(!value(cpu,UPPER_RECORD,7));assert(!jn_module_detach_completed(a->life,a->action));a->detached++;return 0;
}
static int unload_unmapped(void *p,JNPreparedCPU *cpu,uint64_t base) {
    Adapter *a=p;assert(base==a->upper.base && !jn_prepared_memory(cpu,UPPER_RECORD,8,0));
    assert(!jn_module_unmap_completed(a->life,a->action));JNModuleUnload dependency;
    assert(!jn_module_release(a->life,a->leaf,&dependency) && !dependency.ticket);a->unmapped++;a->cleanup=1;return 0;
}
static void rejected_defer(JNPreparedSession *s,Adapter *a,uint64_t instance) {
    /* Private direct API probe. Preserve this owned live fixture's prior result;
     * no failed guest instruction or original-game state is resumed/suppressed. */
    JNPreparedResult saved=s->result;JNModuleLifetimeSnapshot before,after;
    assert(!jn_module_lifetime_inspect(a->life,&before));
    assert(!jn_prepared_simple_callback_defer(&s->cpu,instance,a->upper.base) && s->result.status==JN_PREPARED_UNSUPPORTED);
    assert(!jn_module_lifetime_inspect(a->life,&after) && !memcmp(&before,&after,sizeof(before)));s->result=saved;
}
static void normal(unsigned lookup) {
    Adapter a;JNPreparedSession *s=setup(&a),*w=worker(s,&a,SIMPLE_NO_RELEASE);JNPreparedResult r;
    put(&s->cpu,SIMPLE_RECORD,7,lookup);
    until(w,3,&a);assert(a.entered==1 && !a.deferred && !w->result.worker_returned);
    JNModuleUnload no_cleanup;assert(!jn_module_callback_complete(a.life,a.token,a.worker,&no_cleanup) && !no_cleanup.ticket);a.token=0;a.cleanup=1;
    assert(!jn_prepared_simple_callback_finish(w));until(w,5,&a);assert(!jn_prepared_session_release(w));
    assert(value(&s->cpu,LEAF_RECORD,5)==1 && value(&s->cpu,UPPER_RECORD,5)==1);
    uint64_t first_instance=a.instance;a.entered=0;a.cleanup=0;a.prior_threads=1;
    for(unsigned i=0;i<6;i++)put(&s->cpu,SIMPLE_RECORD,i,0);
    w=worker(s,&a,SIMPLE_ENTRY);
    assert(!a.entered && !a.token && !w->result.callback_returned);
    assert(jn_prepared_session_release(w)==JN_PREPARED_BUSY);
    assert(jn_prepared_simple_callback_finish(w)==JN_PREPARED_UNSUPPORTED);
    assert(jn_prepared_session_step(w,1,&r)==JN_PREPARED_BUDGET && !a.entered);
    until(w,1,&a);assert(a.instance!=first_instance);rejected_defer(w,&a,a.instance^16);rejected_defer(s,&a,a.instance);
    until(w,2,&a);assert(a.deferred==1 && value(&w->cpu,SIMPLE_RECORD,3)==a.instance && value(&w->cpu,SIMPLE_RECORD,4)==a.worker);
    assert(!w->result.callback_returned && !w->result.worker_returned && value(&w->cpu,UPPER_RECORD,5)==1);
    JNModuleUnload none={0};assert(jn_module_release(a.life,a.upper,&none)==JN_LIFETIME_NO_REFERENCE);
    rejected_defer(w,&a,a.instance); /* second request cannot reserve twice */
    put(&w->cpu,SIMPLE_RECORD,1,1);until(w,3,&a);
    assert(value(&w->cpu,SIMPLE_RECORD,2)==1 && !w->result.worker_returned && !w->context.thread_detached);
    assert(value(&w->cpu,UPPER_RECORD,5)==1 && !value(&w->cpu,UPPER_RECORD,6));
    uint64_t count=w->result.native_instructions;assert(!jn_prepared_session_step(w,16,&r) && r.callback_returned && r.native_instructions==count);
    assert(jn_prepared_simple_callback_finish(w)==JN_PREPARED_BUSY && jn_prepared_session_release(w)==JN_PREPARED_BUSY);
    assert(!jn_module_callback_complete(a.life,a.token,a.worker,&a.action) && a.action.ticket);a.token=0;
    assert(jn_prepared_simple_callback_finish(w)==JN_PREPARED_BUSY);
    JNPreparedImageUnloadHooks hooks={&a,unload_begin,unload_detached,unload_unmapped};
    assert(!jn_prepared_image_unload(w,a.upper.base,&hooks));until(w,4,&a);
    assert(a.detached==1 && a.unmapped==1 && !w->result.worker_returned && !w->context.loader.phase);
    assert(value(&w->cpu,LEAF_RECORD,5)==1 && !value(&w->cpu,LEAF_RECORD,7));
    assert(!jn_prepared_simple_callback_finish(w));until(w,5,&a);
    assert(value(&w->cpu,LEAF_RECORD,5)==2 && !value(&w->cpu,LEAF_RECORD,7) && !value(&w->cpu,ROOT_RECORD,8));
    assert(jn_prepared_simple_callback_finish(w)==JN_PREPARED_UNSUPPORTED);
    assert(!jn_prepared_session_release(w));rejected_defer(s,&a,a.instance);
    put(&s->cpu,ROOT_RECORD,4,1);until(s,6,&a);
    assert(value(&s->cpu,LEAF_RECORD,6)==1 && !value(&s->cpu,LEAF_RECORD,7));
    JNModuleUnload last;assert(!jn_module_release(a.life,a.leaf,&last) && last.ticket);
    assert(!jn_module_detach_completed(a.life,last));assert(!jn_prepared_session_release(s));
    assert(!jn_module_unmap_completed(a.life,last));assert(!jn_module_lifetime_destroy(a.life));jn_prepared_win32_destroy(a.win);
}
static void rejected_entry(unsigned cancel) {
    Adapter a;JNPreparedSession *s=setup(&a),*w=worker(s,&a,SIMPLE_ENTRY);
    if(cancel==1)jn_prepared_session_cancel(w);
    else if(cancel==2)put(&s->cpu,SIMPLE_RECORD,7,2);
    else { uint32_t old;assert(!jn_prepared_protect_memory(&s->cpu,SIMPLE_ENTRY,1,4,&old)); }
    JNPreparedResult r;int status;do { status=jn_prepared_session_step(w,16,&r); }while(status==JN_PREPARED_BUDGET);
    assert(status==(cancel==1 ? JN_PREPARED_CANCELLED:cancel==2 ? JN_PREPARED_UNSUPPORTED:JN_PREPARED_ACCESS) && !a.deferred && !r.callback_returned);
    if(cancel==2)assert(a.entered==1 && a.token);else assert(!a.entered && !a.token);
    jn_prepared_session_cancel(w);assert(!jn_prepared_session_release(w));jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));
    jn_prepared_win32_destroy(a.win);assert(jn_module_lifetime_destroy(a.life)==JN_LIFETIME_PENDING);
    free(a.life); /* Owned aborted fixture, not a production completion/ack. */
}
int main(int argc,char **argv) {
#if JN_PUBLIC_RELEASE
    assert(argc==2);module_dump=argv[1];
#else
    (void)argc;(void)argv;
#endif
    normal(0);rejected_entry(0);rejected_entry(1);
#if JN_PUBLIC_RELEASE
    normal(1);rejected_entry(2);
#endif
    puts("{\"realGuardedSDKSimpleCallbackAndImportedDeferredRelease\":true,\"returnIsSeparateFromThreadExit\":true,"
         "\"noReleaseCallbackRetiresWithoutModuleAction\":true,\"callbackInstancesNotReused\":true,"
         "\"cleanupUnmapsOnCallerBeforeThreadDetach\":true,\"wrongRepeatedStaleAndForeignThreadInstancesRejected\":true,"
         "\"nxAndCancelledEntryNeverActivateCallback\":true,\"idleThreadCannotReleaseBeforeCleanup\":true,"
#if JN_PUBLIC_RELEASE
         "\"defaultKernelReleaseExportAdded\":true,"
#else
         "\"defaultKernelReleaseExportAdded\":false,"
#endif
         "\"guestQueueAPI\":false,\"gameplay\":false}");return 0;
}
