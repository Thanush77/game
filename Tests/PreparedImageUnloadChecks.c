#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include "PreparedModuleLifetime.h"
#include <assert.h>
#include <stdio.h>
extern const JNPreparedImageProgram jn_loader_leaf_program,jn_loader_upper_program;
static uint64_t read_value(JNPreparedCPU *cpu,uint64_t address,unsigned index) {
    uint64_t value;uint8_t *p=jn_prepared_memory(cpu,address+index*8,8,0);assert(p);memcpy(&value,p,8);return value;
}
static void write_value(JNPreparedCPU *cpu,uint64_t address,unsigned index,uint64_t value) {
    uint8_t *p=jn_prepared_memory(cpu,address+index*8,8,1);assert(p);memcpy(p,&value,8);
}
static void step_until(JNPreparedSession *s,unsigned state) {
    for(unsigned n=0;n<20000;n++) {
        JNPreparedResult r;int status=jn_prepared_session_step(s,16,&r);
        if(status && status!=JN_PREPARED_BUDGET)fprintf(stderr,"unload status=%d ip=%llx stop=%llx phase=%u\n",status,(unsigned long long)s->cpu.ip,(unsigned long long)r.stop_target,s->context.loader.phase);
        assert(!status || status==JN_PREPARED_BUDGET);assert(!r.interpreter_instructions);
        if(state==0 ? read_value(&s->cpu,ROOT_RECORD,3):state==1 ? r.worker_returned:state==2 ? !s->context.loader.phase:r.exited)return;
    }
    assert(0);
}
static JNPreparedSession *setup_mode(JNPreparedWin32 **win,int fls) {
    *win=jn_prepared_win32_create();assert(*win);JNPreparedBackend backend=jn_prepared_win32_backend(*win);int status;
    if(fls)assert(jn_prepared_win32_configure_primary_fls(*win));
    JNPreparedSession *s=jn_prepared_session_create_for_images(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(s && !status);
    assert(!jn_prepared_image_map(s,&jn_loader_upper_program,jn_loader_upper_program.original,jn_loader_upper_program.original_bytes));
    assert(!jn_prepared_image_map(s,&jn_loader_leaf_program,jn_loader_leaf_program.original,jn_loader_leaf_program.original_bytes));
    write_value(&s->cpu,UPPER_RECORD,2,ROOT_LOG);write_value(&s->cpu,LEAF_RECORD,2,ROOT_LOG);
    assert(!jn_prepared_images_link(s,jn_prepared_win32_resolve_import,*win));assert(!jn_prepared_images_initialize(s));step_until(s,0);return s;
}
static JNPreparedSession *setup(JNPreparedWin32 **win) { return setup_mode(win,0); }
typedef struct {
    JNModuleLifetime *life;JNModuleUnload action;uint64_t record;
    unsigned begin,detached,unmapped,fault;
} UnloadOwner;
static int begin(void *opaque,JNPreparedCPU *cpu,uint64_t base) {
    UnloadOwner *o=opaque;JNModuleLifetimeSnapshot state;assert(!jn_module_lifetime_inspect(o->life,&state));
    if(state.process!=jn_prepared_process_id(cpu))return JN_PREPARED_CONTROL;
    for(unsigned i=0;i<JN_LIFETIME_MODULE_LIMIT;i++) {
        JNModuleLifetimeEntry *entry=state.modules+i;
        if(entry->key.base==base && entry->key.generation==o->action.generation && entry->ticket==o->action.ticket &&
           entry->phase==JN_MODULE_DETACH && !entry->references) { o->begin++;return 0; }
    }
    return JN_PREPARED_CONTROL;
}
static int detached(void *opaque,JNPreparedCPU *cpu,uint64_t base) {
    UnloadOwner *o=opaque;assert(base==o->action.base);o->detached++;
    assert(!read_value(cpu,o->record,0) && read_value(cpu,o->record,6)==1 && !read_value(cpu,o->record,7) && !read_value(cpu,o->record,8));
    assert(jn_prepared_memory(cpu,base+0x1000,1,0)); /* It is still mapped here. */
    if(o->fault==1)return JN_PREPARED_UNSUPPORTED;
    assert(!jn_module_detach_completed(o->life,o->action));return 0;
}
static int unmapped(void *opaque,JNPreparedCPU *cpu,uint64_t base) {
    UnloadOwner *o=opaque;assert(base==o->action.base);o->unmapped++;
    assert(!jn_prepared_memory(cpu,o->record,8,0));
    uint64_t output=0xfeed;
    assert(jn_prepared_loaded_symbol(cpu,base,"LoaderRecord",0,&output)==JN_PREPARED_LOOKUP_REJECTED && output==0xfeed);
    if(o->fault==2)return JN_PREPARED_UNSUPPORTED;
    assert(!jn_module_unmap_completed(o->life,o->action));return 0;
}
static JNPreparedImageUnloadHooks hooks(UnloadOwner *o) { return (JNPreparedImageUnloadHooks){o,begin,detached,unmapped}; }
static UnloadOwner owner(JNPreparedSession *s,JNModuleKey *leaf,JNModuleKey *upper) {
    UnloadOwner o={0};o.life=jn_module_lifetime_create(s->context.process_id);assert(o.life);
    /* Both source-owned requests have a reference; the upper DLL also retains
     * its actual leaf dependency until the upper mapping is gone. */
    assert(!jn_module_register_attached(o.life,jn_loader_leaf_program.base,library_bytes(&jn_loader_leaf_program),2,leaf));
    assert(!jn_module_register_attached(o.life,jn_loader_upper_program.base,library_bytes(&jn_loader_upper_program),1,upper));return o;
}
static void normal(unsigned stale_call) {
    JNPreparedWin32 *win;JNPreparedSession *s=setup(&win);JNModuleKey leaf,upper;UnloadOwner o=owner(s,&leaf,&upper);
    JNModuleKey borrowed;assert(!jn_module_borrow(o.life,upper.base,&borrowed) && borrowed.generation==upper.generation);
    assert(!jn_module_acquire(o.life,upper));assert(!jn_module_release(o.life,upper,&o.action) && !o.action.ticket);
    JNPreparedImageUnloadHooks h=hooks(&o);
    assert(jn_prepared_image_unload(s,leaf.base,&h)==JN_PREPARED_UNSUPPORTED && !o.begin);
    JNPreparedWorkerServices services;assert(jn_prepared_win32_worker_services(win,&services));
    JNPreparedCallback entry={UPPER_COMPUTE,{ROOT_RECORD,9,ROOT_CALLBACK,0}};int status;
    JNPreparedWorkerStack stack_profile={0x100000,0x18000};
    JNPreparedSession *w=jn_prepared_worker_create_with_stack(s,&entry,&stack_profile,&services,&status);assert(w && !status);
    assert(!jn_module_release(o.life,upper,&o.action) && o.action.ticket);o.record=UPPER_RECORD;
    assert(jn_prepared_image_unload(s,upper.base,&h)==JN_PREPARED_BUSY && !o.begin);
    /* Finish real loader notifications, retaining a live worker. Controlled
     * owned-state inspection then places a return reference in its large
     * active stack. Do not execute the temporarily arranged CPU state. */
    for(unsigned n=0;w->context.loader.phase && n<20000;n++) {
        JNPreparedResult slice;int rc=jn_prepared_session_step(w,1,&slice);
        assert(!rc || rc==JN_PREPARED_BUDGET);
    }
    assert(!w->context.loader.phase && !w->result.worker_returned);
    JNPreparedCPU saved_worker=w->cpu;
    uint64_t reference=w->context.stack_base+w->context.stack_bytes-0x14000;
    uint64_t saved_cell=read_value(&w->cpu,reference,0);
    write_value(&w->cpu,reference,0,UPPER_COMPUTE);
    w->cpu.ip=ROOT_CALLBACK;w->cpu.reg[4]=reference;
    assert(jn_prepared_image_unload(s,upper.base,&h)==JN_PREPARED_BUSY && !o.begin);
    w->cpu=saved_worker;write_value(&w->cpu,reference,0,saved_cell);
    step_until(w,1);assert(w->cpu.reg[0]==29);assert(!jn_prepared_session_release(w));
    /* Stale ticket and active stack references reject before any detach. */
    o.action.ticket^=1;assert(jn_prepared_image_unload(s,upper.base,&h)==JN_PREPARED_CONTROL && !o.begin);o.action.ticket^=1;
    uint64_t stack=s->cpu.reg[4],saved=read_value(&s->cpu,stack,0);write_value(&s->cpu,stack,0,UPPER_COMPUTE);
    assert(jn_prepared_image_unload(s,upper.base,&h)==JN_PREPARED_BUSY && !o.begin);write_value(&s->cpu,stack,0,saved);
    assert(!jn_prepared_image_unload(s,upper.base,&h) && o.begin==1);
    assert(jn_prepared_image_unload(s,upper.base,&h)==JN_PREPARED_BUSY);
    assert(jn_prepared_session_release(s)==JN_PREPARED_BUSY);step_until(s,2);
    assert(o.detached==1 && o.unmapped==1 && !s->context.process->libraries[0].program);
    assert(jn_module_borrow(o.life,upper.base,&borrowed)==JN_LIFETIME_NOT_FOUND);
    assert(!jn_prepared_memory(&s->cpu,UPPER_RECORD,8,0) && jn_prepared_memory(&s->cpu,LEAF_RECORD,8,0));
    uint64_t output=0xfeed;assert(jn_prepared_loaded_module(&s->cpu,"loader-upper.dll",&output)==JN_PREPARED_LOOKUP_MISSING && output==0xfeed);
#if JN_STATIC_TLS
    assert(!read_value(&s->cpu,s->context.thread_base+4096,1) && read_value(&s->cpu,s->context.thread_base+4096,2));
#endif
    assert(!jn_module_release(o.life,leaf,&o.action) && !o.action.ticket); /* actual dependency released */
    assert(!jn_module_release(o.life,leaf,&o.action) && o.action.ticket);o.record=LEAF_RECORD;
    assert(!jn_prepared_image_unload(s,leaf.base,&h));step_until(s,2);
    assert(o.begin==2 && o.detached==2 && o.unmapped==2 && !s->context.process->attached_mask);
    assert(jn_prepared_image_unload(s,leaf.base,&h)==JN_PREPARED_INPUT);
    assert(!jn_module_lifetime_destroy(o.life));
    unsigned events=(unsigned)read_value(&s->cpu,ROOT_LOG,0);
    write_value(&s->cpu,ROOT_RECORD,4,stale_call ? 2:1);
    if(stale_call) {
        JNPreparedResult r;do { status=jn_prepared_session_step(s,16,&r); }while(status==JN_PREPARED_BUDGET);
        assert(status==JN_PREPARED_UNSUPPORTED && r.stop_target==UPPER_COMPUTE && !r.exited);
        assert(read_value(&s->cpu,ROOT_RECORD,0)==16 && read_value(&s->cpu,ROOT_LOG,0)==events);
        jn_prepared_session_cancel(s);
    }else {
        step_until(s,3);assert(!s->result.exit_code);
        assert(read_value(&s->cpu,ROOT_LOG,0)==events+(JN_STATIC_TLS ? 1:0)); /* no second DLL detach */
    }
    assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);
}
static void failed_ack(unsigned fault) {
    JNPreparedWin32 *win;JNPreparedSession *s=setup(&win);JNModuleKey leaf,upper;UnloadOwner o=owner(s,&leaf,&upper);
    assert(!jn_module_release(o.life,upper,&o.action) && o.action.ticket);o.record=UPPER_RECORD;o.fault=fault;
    JNPreparedImageUnloadHooks h=hooks(&o);assert(!jn_prepared_image_unload(s,upper.base,&h));
    JNPreparedResult r;int status;do { status=jn_prepared_session_step(s,16,&r); }while(status==JN_PREPARED_BUDGET);
    assert(status==JN_PREPARED_UNSUPPORTED && !r.exited && o.detached==1 && o.unmapped==(fault==2));
    assert(!!s->context.process->libraries[0].program==(fault==1));
    JNModuleLifetimeSnapshot snapshot;assert(!jn_module_lifetime_inspect(o.life,&snapshot));
    unsigned found=0;for(unsigned i=0;i<JN_LIFETIME_MODULE_LIMIT;i++)if(snapshot.modules[i].key.base==upper.base) {
        assert(snapshot.modules[i].phase==(fault==1 ? JN_MODULE_DETACH:JN_MODULE_UNMAP));found++;
    }assert(found==1);
    assert(jn_prepared_session_step(s,16,&r)==JN_PREPARED_UNSUPPORTED && o.detached==1 && o.unmapped==(fault==2));
    assert(jn_prepared_session_release(s)==JN_PREPARED_BUSY);
    jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);
    assert(jn_module_lifetime_destroy(o.life)==JN_LIFETIME_PENDING);
    /* Discard only this owned fault fixture after actual process mappings are
     * gone. This is not production disposal or a fabricated detach/unmap ack. */
    free(o.life);
}
static void library_fls(void) {
    JNPreparedWin32 *win;JNPreparedSession *s=setup_mode(&win,1);
    JNPreparedCPU *cpu=&s->cpu;uint64_t token=JN_PREPARED_KERNEL32_BASE+0x11b0;
    /* Writable data in the DLL cannot be retained as a callback. */
    cpu->reg[1]=UPPER_RECORD;assert(!invoke(win,cpu,token));
    assert(!win->fls_active[1]&&!s->context.process->pending_exit);
    cpu->reg[1]=UINT64_MAX;assert(!invoke(win,cpu,token));
    uint32_t old=0,ignored=0;
    assert(!jn_prepared_protect_memory(cpu,UPPER_COMPUTE,1,2,&old));
    cpu->reg[1]=UPPER_COMPUTE;assert(!invoke(win,cpu,token));
    assert(!win->fls_active[1]&&!s->context.process->pending_exit);
    assert(!jn_prepared_protect_memory(cpu,UPPER_COMPUTE,1,old,&ignored));
    /* This address belongs to a genuinely prepared and attached DLL. */
    cpu->reg[1]=UPPER_COMPUTE;assert(invoke(win,cpu,token)&&cpu->reg[0]==1);
    assert(win->fls_active[1]&&win->fls_callbacks[1]==UPPER_COMPUTE);
    JNModuleKey leaf,upper;UnloadOwner o=owner(s,&leaf,&upper);
    assert(!jn_module_release(o.life,upper,&o.action)&&o.action.ticket);o.record=UPPER_RECORD;
    JNPreparedImageUnloadHooks h=hooks(&o);
    assert(jn_prepared_image_unload(s,upper.base,&h)==JN_PREPARED_BUSY&&!o.begin);
    /* Termination with a live value remains an explicit cleanup stop. */
    cpu->reg[1]=1;cpu->reg[2]=0x1234;assert(invoke(win,cpu,JN_PREPARED_KERNEL32_BASE+0x11e0));
    jn_prepared_exit(cpu,0);assert(s->result.status==JN_PREPARED_UNSUPPORTED&&!s->result.exited);
    jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);
    free(o.life);
}
int main(void) {
    normal(0);normal(1);failed_ack(1);failed_ack(2);
    library_fls();
    puts("{\"realCallerDetachThenUnmapAndLifetimeAcknowledgements\":true,\"dependencyRetainedUntilDependentUnmapped\":true,"
         "\"busyWorkerStackAndStaleTicketRejectedBeforeDetach\":true,\"staticTLSClearedWhenPresent\":true,"
         "\"danglingIATCallStopsBeforeExecution\":true,\"failedAcknowledgementNeverRepeatsGuestDetach\":true,"
         "\"guestFreeLibraryOrThreadpoolAPI\":false,\"gameplay\":false}");return 0;
}
