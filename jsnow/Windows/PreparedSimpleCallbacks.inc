/* Internal native TP_SIMPLE_CALLBACK admission. No guest queue/environment or
 * finalizer is invented. The owner drives actual completion between slices. */
static int enter_simple_callback(JNPreparedCPU *cpu,uint64_t address) {
    JNPreparedContext *c=cpu->context;
    if(!c->simple_instance || c->simple_entered || c->loader.active || c->callback_depth || address!=c->simple_entry || cpu->ip!=address)return 1;
    int status=c->simple_hooks.entered(c->simple_hooks.context,cpu,c->simple_instance);
    if(status)return jn_prepared_stop(cpu,status>0 && status<=JN_PREPARED_INITIALIZATION_FAILED ? status:JN_PREPARED_UNSUPPORTED,address);
    c->simple_entered=1;return 1;
}
JNPreparedSession *jn_prepared_simple_callback_create(JNPreparedSession *parent,uint64_t target,uint64_t context,
        const JNPreparedWorkerServices *services,const JNPreparedSimpleCallbackHooks *hooks,int *status) {
    if(status)*status=JN_PREPARED_INPUT;
    if(!hooks || !hooks->context || !hooks->entered || !hooks->defer_release || !hooks->finishing)return NULL;
    JNPreparedCallback entry={target,{0,context,0,0}};
    return create_worker(parent,&entry,services,hooks,NULL,status);
}
int jn_prepared_simple_callback_defer(JNPreparedCPU *cpu,uint64_t instance,uint64_t module) {
    if(!cpu)return 0;JNPreparedContext *c=cpu->context;
    if(!c->worker || !c->simple_entered || c->result->callback_returned || c->simple_finished ||
       c->loader.active || !instance || instance!=c->simple_instance)
        return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,instance);
    int status=c->simple_hooks.defer_release(c->simple_hooks.context,cpu,instance,module);
    return status ? jn_prepared_stop(cpu,status>0 && status<=JN_PREPARED_INITIALIZATION_FAILED ? status:JN_PREPARED_UNSUPPORTED,instance):1;
}
int jn_prepared_simple_callback_finish(JNPreparedSession *s) {
    if(!s)return JN_PREPARED_INPUT;JNPreparedContext *c=&s->context;JNPreparedProcess *p=c->process;
    if(atomic_exchange_explicit(&p->executing,true,memory_order_acq_rel))return JN_PREPARED_BUSY;
    int status=JN_PREPARED_UNSUPPORTED;
    if(!c->worker || !c->simple_instance || !c->simple_entered || !s->result.callback_returned || c->simple_finished ||
       p->loader_failed || p->exited || p->terminating_thread ||
       (s->result.status!=JN_PREPARED_OK && s->result.status!=JN_PREPARED_BUDGET))goto done;
    if(p->loader_owner || c->loader.phase) { status=JN_PREPARED_BUSY;goto done; }
    status=c->simple_hooks.finishing(c->simple_hooks.context,&s->cpu,c->simple_instance);
    if(status) { if(status<1 || status>JN_PREPARED_INITIALIZATION_FAILED)status=JN_PREPARED_UNSUPPORTED;goto done; }
    c->simple_finished=1;
    if(p->loader_initialized && c->thread_notified && !c->thread_detached) {
        loader_notifications(c,LOADER_THREAD_DETACH);p->loader_owner=c->thread_id;
    }else s->result.worker_returned=1;
done:
    atomic_store_explicit(&p->executing,false,memory_order_release);return status;
}
