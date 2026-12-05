#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
extern const JNPreparedImageProgram jn_loader_leaf_program,jn_loader_upper_program;
static uint64_t read_value(JNPreparedSession *s,uint64_t address,unsigned index) {
    uint64_t value;uint8_t *p=jn_prepared_memory(&s->cpu,address+index*8,8,0);assert(p);memcpy(&value,p,8);return value;
}
static void write_value(JNPreparedSession *s,uint64_t address,unsigned index,uint64_t value) {
    uint8_t *p=jn_prepared_memory(&s->cpu,address+index*8,8,1);assert(p);memcpy(p,&value,8);
}
static JNPreparedSession *setup(JNPreparedWin32 **win) {
    *win=jn_prepared_win32_create();assert(*win);JNPreparedBackend backend=jn_prepared_win32_backend(*win);int status;
    JNPreparedSession *s=jn_prepared_session_create_for_images(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(s && !status);
    JNPreparedResult before;assert(jn_prepared_session_step(s,1,&before)==JN_PREPARED_UNSUPPORTED && !before.native_instructions);
#if JN_STATIC_TLS
    for(unsigned n=0;n<4;n++) {
        JNPreparedImageProgram bad=jn_loader_upper_program;
        if(n==0)bad.tls.alignment=0;
        if(n==1)bad.tls.index_rva++;
        if(n==2)bad.tls.callback_count++;
        if(n==3)bad.version=1;
        assert(jn_prepared_image_map(s,&bad,bad.original,bad.original_bytes)==JN_PREPARED_INPUT);
        assert(!s->context.process->libraries[0].program && !read_value(s,s->context.thread_base+4096,1));
    }
#endif
    assert(!jn_prepared_image_map(s,&jn_loader_upper_program,jn_loader_upper_program.original,jn_loader_upper_program.original_bytes));
    assert(!jn_prepared_image_map(s,&jn_loader_leaf_program,jn_loader_leaf_program.original,jn_loader_leaf_program.original_bytes));
    write_value(s,LEAF_RECORD,2,ROOT_LOG);write_value(s,UPPER_RECORD,2,ROOT_LOG);
    assert(!jn_prepared_images_link(s,jn_prepared_win32_resolve_import,*win));
#if JN_STATIC_TLS
    uint64_t address=jn_loader_upper_program.base+jn_loader_upper_program.tls.index_rva;
    uint8_t *cell=jn_prepared_memory(&s->cpu,address,4,1);uint32_t index=1,bad=9;assert(cell);memcpy(cell,&bad,4);
    assert(jn_prepared_images_initialize(s)==JN_PREPARED_UNSUPPORTED && !s->context.process->loader_enabled);memcpy(cell,&index,4);
    address=jn_loader_upper_program.base+jn_loader_upper_program.tls.callback_rva;
    uint64_t saved=read_value(s,address,0);write_value(s,address,0,0);
    assert(jn_prepared_images_initialize(s)==JN_PREPARED_UNSUPPORTED && !s->context.process->loader_enabled);write_value(s,address,0,saved);
#endif
    assert(!jn_prepared_images_initialize(s));return s;
}
static void until(JNPreparedSession *s,unsigned state) {
    for(unsigned n=0;n<10000;n++) {
        JNPreparedResult r;int status=jn_prepared_session_step(s,32,&r);
        if(status && status!=JN_PREPARED_BUDGET && status!=JN_PREPARED_INITIALIZATION_FAILED)
            fprintf(stderr,"loader status=%d ip=%llx stop=%llx phase=%u active=%u\n",status,(unsigned long long)s->cpu.ip,
                (unsigned long long)r.stop_target,s->context.loader.phase,s->context.loader.active);
        assert(!r.interpreter_instructions);
        if(state==2 && status==JN_PREPARED_INITIALIZATION_FAILED)return;
        assert(!status || status==JN_PREPARED_BUDGET);
        if(state==0 ? read_value(s,ROOT_RECORD,3):(state==1 ? r.exited:r.worker_returned))return;
    }
    assert(0);
}
static void log_matches(JNPreparedSession *s,unsigned event,unsigned tag,unsigned reason,uint32_t tid,int reserved) {
    assert(read_value(s,ROOT_LOG,1+event*4)==tag && read_value(s,ROOT_LOG,2+event*4)==reason);
    assert(read_value(s,ROOT_LOG,3+event*4)==tid && read_value(s,ROOT_LOG,4+event*4)==(uint64_t)reserved);
}
static unsigned module_matches(JNPreparedSession *s,unsigned event,unsigned tag,unsigned reason,uint32_t tid,int reserved) {
#if JN_STATIC_TLS
    log_matches(s,event++,tag+10,reason,tid,0);log_matches(s,event++,tag+20,reason,tid,0);
#endif
    log_matches(s,event++,tag,reason,tid,reserved);return event;
}
#if !LOADER_FAIL
static unsigned primary_matches(JNPreparedSession *s,unsigned event,unsigned reason,uint32_t tid) {
#if JN_STATIC_TLS
    log_matches(s,event++,30,reason,tid,0);
#else
    (void)s;(void)reason;(void)tid;
#endif
    return event;
}
#if JN_STATIC_TLS
static void static_values(JNPreparedSession *s,uint64_t added,uint64_t count,unsigned library_count) {
    uint64_t root=read_value(s,s->context.thread_base+4096,0);
    assert(!(root&63) && read_value(s,root,0)==30000+added && read_value(s,root,1)==count);
    assert(!read_value(s,root,2) && !read_value(s,root,3));
    for(unsigned i=0;i<2;i++) {
        const JNPreparedImageProgram *p=i ? &jn_loader_leaf_program:&jn_loader_upper_program;
        uint64_t address=read_value(s,s->context.thread_base+4096,i+1);
        uint32_t index;uint8_t *cell=jn_prepared_memory(&s->cpu,p->base+p->tls.index_rva,4,0);assert(cell);memcpy(&index,cell,4);
        assert(index==i+1 && !(address&63) && address!=root);
        assert(read_value(s,address,0)==(i ? 10000:20000)+added && read_value(s,address,1)==library_count);
        assert(!read_value(s,address,2) && !read_value(s,address,3));
    }
    assert(!read_value(s,ROOT_RECORD,8));
}
#endif
 #endif /* !LOADER_FAIL */
int main(void) {
    JNPreparedWin32 *win;JNPreparedSession *s=setup(&win);uint32_t root_tid=s->context.thread_id;
    JNPreparedLoaderState state;assert(!jn_prepared_images_loader_state(s,&state));assert(state.enabled && !state.initialized && !state.attached_mask);
    assert(jn_prepared_images_initialize(s)==JN_PREPARED_UNSUPPORTED);
    JNPreparedResult r;assert(jn_prepared_session_step(s,1,&r)==JN_PREPARED_BUDGET && s->context.loader.active);
    assert(jn_prepared_session_release(s)==JN_PREPARED_BUSY);
#if LOADER_FAIL
    until(s,2);assert(!read_value(s,ROOT_RECORD,3) && !read_value(s,ROOT_RECORD,5));
    unsigned event=0;event=module_matches(s,event,1,1,root_tid,0);event=module_matches(s,event,2,1,root_tid,0);
    event=module_matches(s,event,2,0,root_tid,0);event=module_matches(s,event,1,0,root_tid,0);
    assert(read_value(s,ROOT_LOG,0)==event && !read_value(s,ROOT_RECORD,8));
#if JN_STATIC_TLS
    assert(!read_value(s,s->context.thread_base+4096,1) && !read_value(s,s->context.thread_base+4096,2));
    assert(s->result.tls_callbacks_completed==8); /* EXE callback was never run. */
#endif
    assert(!jn_prepared_memory(&s->cpu,LEAF_RECORD,8,0) && !jn_prepared_memory(&s->cpu,UPPER_RECORD,8,0));
    assert(!jn_prepared_images_loader_state(s,&state) && state.failed && !state.initialized && !state.attached_mask);
    assert(jn_prepared_session_step(s,32,&r)==JN_PREPARED_INITIALIZATION_FAILED && !r.exited);
    for(unsigned i=0;i<128;i++)assert(!win->tls_active[i]);
    assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);
    puts("{\"failedAttachRollbackReturnedAndUnmapped\":true,\"exeNeverRan\":true,\"fakeSuccess\":false}");
#else
    until(s,0);assert(read_value(s,ROOT_RECORD,0)==7 && read_value(s,ROOT_RECORD,2)==25);
    assert(!jn_prepared_images_loader_state(s,&state) && state.initialized && state.attached_mask==3 && !state.notifying_thread);
    unsigned event=0;event=module_matches(s,event,1,1,root_tid,0);event=module_matches(s,event,2,1,root_tid,0);
    event=primary_matches(s,event,1,root_tid);
#if JN_STATIC_TLS
    static_values(s,7,1,2);assert(s->result.tls_callbacks_completed==5);
#endif
    JNPreparedWorkerServices services;assert(jn_prepared_win32_worker_services(win,&services));
    JNPreparedCallback entry={UPPER_COMPUTE,{ROOT_RECORD,9,ROOT_CALLBACK,0}};int status;
#if JN_STATIC_TLS
    uint64_t callbacks=jn_loader_upper_program.base+jn_loader_upper_program.tls.callback_rva;
    uint64_t saved=read_value(s,callbacks,0);write_value(s,callbacks,0,0);
    assert(!jn_prepared_worker_create_with_services(s,&entry,&services,&status) && status==JN_PREPARED_UNSUPPORTED);
    write_value(s,callbacks,0,saved);
    uint64_t template=jn_loader_upper_program.base+jn_loader_upper_program.tls.template_rva;uint32_t old;
    assert(!jn_prepared_protect_memory(&s->cpu,template,1,1,&old));
    assert(!jn_prepared_worker_create_with_services(s,&entry,&services,&status) && status==JN_PREPARED_UNSUPPORTED);
    assert(!jn_prepared_protect_memory(&s->cpu,template,1,old,&old));
#endif
    JNPreparedSession *w=jn_prepared_worker_create_with_services(s,&entry,&services,&status);assert(w && !status);
    uint32_t worker_tid=w->context.thread_id;
    assert(jn_prepared_session_step(w,1,&r)==JN_PREPARED_BUDGET && w->context.loader.active);
    assert(jn_prepared_session_step(s,32,&r)==JN_PREPARED_BUSY);
    assert(jn_prepared_session_release(w)==JN_PREPARED_BUSY);
    until(w,3);assert(w->cpu.reg[0]==29 && w->result.worker_returned);
    assert(read_value(s,ROOT_RECORD,0)==16 && read_value(s,ROOT_RECORD,1)==2);
    event=module_matches(s,event,1,2,worker_tid,0);event=module_matches(s,event,2,2,worker_tid,0);
    event=primary_matches(s,event,2,worker_tid);
    event=module_matches(s,event,2,3,worker_tid,0);event=module_matches(s,event,1,3,worker_tid,0);
    event=primary_matches(s,event,3,worker_tid);
#if JN_STATIC_TLS
    static_values(s,7,1,2);static_values(w,9,2,4);
    assert(w->result.tls_callbacks_completed==10);
#endif
    assert(!read_value(s,LEAF_RECORD,7) && !read_value(s,UPPER_RECORD,7));
    assert(!jn_prepared_session_release(w));
    /* ExitProcess kills pending workers; a raw primary return is different. */
#if !JN_ROOT_RETURN || JN_ROOT_BLOCKED
    w=jn_prepared_worker_create_with_services(s,&entry,&services,&status);assert(w && !status);
#endif
#if JN_ROOT_BLOCKED
    write_value(s,ROOT_RECORD,4,1);
    do { status=jn_prepared_session_step(s,32,&r); }while(status==JN_PREPARED_BUDGET);
    assert(status==JN_PREPARED_UNSUPPORTED && !r.exited && !s->context.process->exited);
    assert(read_value(s,ROOT_LOG,0)==event && s->context.process->attached_mask==3);
    jn_prepared_session_cancel(w);assert(!jn_prepared_session_release(w));
    jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);
    puts("{\"automaticCallerThreadAttachDetach\":true,\"dependencyOrder\":true,\"realWorkerThreadNotificationsAndTLS\":true,"
         "\"loaderSerializationAcrossSlices\":true,\"rawRootReturnWithLiveWorkerRejected\":true,\"gameplay\":false}");return 0;
#endif
    write_value(s,ROOT_RECORD,4,1);until(s,1);
    assert(!s->result.exit_code);
    event=module_matches(s,event,2,0,root_tid,1);event=module_matches(s,event,1,0,root_tid,1);
    event=primary_matches(s,event,0,root_tid);assert(read_value(s,ROOT_LOG,0)==event);
#if JN_STATIC_TLS
    static_values(s,7,2,4);assert(s->result.tls_callbacks_completed==10);
#endif
    assert(!read_value(s,LEAF_RECORD,7) && !read_value(s,UPPER_RECORD,7));
#if !JN_ROOT_RETURN
    assert(!jn_prepared_session_step(w,32,&r) && r.exited);assert(!jn_prepared_session_release(w));
#endif
    assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);
    puts("{\"automaticCallerThreadAttachDetach\":true,\"dependencyOrder\":true,\"realWorkerThreadNotificationsAndTLS\":true,"
         "\"loaderSerializationAcrossSlices\":true,\"pendingWorkerKilledWithoutFakeNotifications\":true,\"gameplay\":false}");
#endif
    return 0;
}
