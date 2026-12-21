/* Included by PreparedPE.c: serialized guest DLL notifications, not Win32
 * LoadLibrary, a loader lock exposed to guests, or dynamic image admission. */
static void loader_event(JNPreparedLoaderCall *l,unsigned image,unsigned reason,uint64_t reserved) {
    l->events[l->count++]=(JNPreparedLoaderEvent){image,reason,0,reserved,0};
}
static void loader_tls_events(JNPreparedLoaderCall *l,JNPreparedProcess *p,unsigned image,unsigned reason) {
    const uint64_t *callbacks=jn_prepared_tls_callbacks;size_t count=jn_prepared_tls_callback_count;
    if(image<3) {
        const JNPreparedImageProgram *program=p->libraries[image].program;
        if(!program || program->version<2 || !program->has_static_tls)return;
        callbacks=program->tls.callbacks;count=program->tls.callback_count;
    }
    for(size_t n=0;n<count;n++)l->events[l->count++]=(JNPreparedLoaderEvent){image,reason,1,0,callbacks[n]};
}
static void loader_module_events(JNPreparedLoaderCall *l,JNPreparedProcess *p,unsigned image,unsigned reason,uint64_t reserved) {
    loader_tls_events(l,p,image,reason);loader_event(l,image,reason,reserved);
}
static int initialize_library_tls(JNPreparedContext *c,JNPreparedMappedImage *m,unsigned slot) {
    if(!m->program || !m->program->has_static_tls)return 1;
    const JNPreparedStaticTLS *t=&m->program->tls;
    if(m->tls_offset>THREAD_SIZE-8192 || t->bytes+t->zeros>THREAD_SIZE-8192-m->tls_offset)return 0;
    uint8_t *target=c->thread+8192+m->tls_offset;
    if(t->bytes)memcpy(target,m->image+t->template_rva,t->bytes);
    if(t->zeros)memset(target+t->bytes,0,t->zeros);
    uint64_t address=c->thread_base+8192+m->tls_offset;memcpy(c->thread+4096+(slot+1)*8,&address,8);return 1;
}
static int loader_tls_valid(JNPreparedCPU *cpu,unsigned image) {
    const uint8_t *original=jn_prepared_image;uint64_t base=jn_prepared_base;
    size_t bytes=jn_prepared_image_size;uint32_t index_rva=jn_prepared_tls_index;
    const uint64_t *callbacks=jn_prepared_tls_callbacks;size_t count=jn_prepared_tls_callback_count;
    uint32_t expected_index=0;
    if(image<3) {
        const JNPreparedImageProgram *p=cpu->context->process->libraries[image].program;
        if(!p || !p->has_static_tls)return 1;
        original=p->image;base=p->base;bytes=p->image_bytes;index_rva=p->tls.index_rva;
        callbacks=p->tls.callbacks;count=p->tls.callback_count;expected_index=image+1;
    }else if(!index_rva && !count)return 1;
    if(bytes<64)return 0;
    uint32_t offset;memcpy(&offset,original+0x3c,4);
    if(offset>bytes || bytes-offset<264)return 0;
    uint32_t directory;memcpy(&directory,original+offset+24+112+9*8,4);
    if(directory>bytes || bytes-directory<40)return 0;
    uint8_t *live=jn_prepared_memory(cpu,base+directory,40,0);
    if(!live || memcmp(live,original+directory,40))return 0;
    uint8_t *index=jn_prepared_memory(cpu,base+index_rva,4,0);uint32_t actual;
    if(!index)return 0;memcpy(&actual,index,4);if(actual!=expected_index)return 0;
    uint64_t table;memcpy(&table,original+directory+24,8);
    if(!table)return !count;
    for(size_t n=0;n<=count;n++) {
        uint8_t *cell=jn_prepared_memory(cpu,table+n*8,8,0);uint64_t value;
        if(!cell)return 0;memcpy(&value,cell,8);
        if(value!=(n<count ? callbacks[n]:0))return 0;
    }
    return 1;
}
static void loader_notifications(JNPreparedContext *c,unsigned phase) {
    JNPreparedProcess *p=c->process;JNPreparedLoaderCall *l=&c->loader;
    memset(l,0,sizeof(*l));l->phase=phase;
    if(phase==LOADER_THREAD_ATTACH) {
        for(unsigned n=0;n<p->loader_count;n++) {
            unsigned i=p->loader_order[n];if(p->attached_mask&(1U<<i))loader_module_events(l,p,i,2,0);
        }
    }else {
        for(unsigned n=p->loader_count;n;n--) {
            unsigned i=p->loader_order[n-1];
            if(p->attached_mask&(1U<<i))loader_module_events(l,p,i,phase==LOADER_THREAD_DETACH ? 3:0,
                phase==LOADER_PROCESS_DETACH ? c->thread_base:0);
        }
    }
    if(phase==LOADER_THREAD_ATTACH)loader_tls_events(l,p,3,2);
    if(phase==LOADER_THREAD_DETACH)loader_tls_events(l,p,3,3);
    if(phase==LOADER_PROCESS_DETACH)loader_tls_events(l,p,3,0);
}
int jn_prepared_images_initialize(JNPreparedSession *s) {
    if(!s)return JN_PREPARED_INPUT;
    JNPreparedProcess *p=s->context.process;
    if(atomic_exchange_explicit(&p->executing,true,memory_order_acq_rel))return JN_PREPARED_BUSY;
    int status=JN_PREPARED_UNSUPPORTED;unsigned dependencies[3]={0},remaining=0,order[3],count=0;
    if(!only_root(s) || !p->bindings || p->loader_enabled || s->result.native_instructions || s->context.callback_depth || !loader_tls_valid(&s->cpu,3))goto done;
    for(unsigned i=0;i<3;i++)if(p->libraries[i].program) {
        const JNPreparedImageProgram *image=p->libraries[i].program;
        if(!code_target(&s->cpu,image->entry) || !loader_tls_valid(&s->cpu,i))goto done;
        remaining|=1U<<i;
        for(size_t n=0;n<image->import_count;n++)for(unsigned j=0;j<3;j++) {
            const JNPreparedImageProgram *other=p->libraries[j].program;
            if(other && module_name_equal(image->imports[n].library,other->module))dependencies[i]|=1U<<j;
        }
    }
    while(remaining) {
        unsigned selected=3;
        for(unsigned i=0;i<3;i++)if((remaining&(1U<<i)) && !(dependencies[i]&remaining)) { selected=i;break; }
        if(selected==3)goto done; /* Cycles require a separate loader protocol. */
        order[count++]=selected;remaining&=~(1U<<selected);
    }
    p->loader_enabled=1;p->loader_count=count;
    memcpy(p->loader_order,order,count*sizeof(*order));
    JNPreparedLoaderCall *l=&s->context.loader;memset(l,0,sizeof(*l));l->phase=LOADER_ATTACH;
    for(unsigned n=0;n<count;n++)loader_module_events(l,p,order[n],1,0);
    loader_tls_events(l,p,3,1);
    status=JN_PREPARED_OK;
done:
    atomic_store_explicit(&p->executing,false,memory_order_release);return status;
}
int jn_prepared_images_loader_state(JNPreparedSession *s,JNPreparedLoaderState *out) {
    if(!s || !out)return JN_PREPARED_INPUT;
    JNPreparedProcess *p=s->context.process;
    if(atomic_exchange_explicit(&p->executing,true,memory_order_acq_rel))return JN_PREPARED_BUSY;
    *out=(JNPreparedLoaderState){p->loader_enabled,p->loader_initialized,p->loader_failed,p->attached_mask,
        p->loader_owner,s->context.loader.count-s->context.loader.index,!!p->terminating_thread};
    atomic_store_explicit(&p->executing,false,memory_order_release);return JN_PREPARED_OK;
}
static int loader_unload_references(JNPreparedProcess *p,uint64_t base,size_t bytes) {
    for(unsigned n=0;n<PROCESS_THREADS;n++) {
        JNPreparedContext *c=p->threads[n];if(!c)continue;
        if(c->loader.phase || c->callback_depth)return JN_PREPARED_BUSY;
        if(c->result->exited || c->result->worker_returned)continue;
        if(c->result->status!=JN_PREPARED_OK && c->result->status!=JN_PREPARED_BUDGET)return JN_PREPARED_UNSUPPORTED;
        /* Context is the first member of its runtime-owned session. These are
         * never guest pointers or external contexts. Check actual suspended
         * instruction and active stack words, not freed/unused stack history. */
        JNPreparedCPU *cpu=&((JNPreparedSession *)c)->cpu;
        if(region(cpu->ip,1,base,bytes))return JN_PREPARED_BUSY;
        /* A checked simple-callback return leaves no active guest frame on the
         * idle worker. Its unused Win64 home area may still contain arguments. */
        if(c->simple_instance && c->result->callback_returned && cpu->ip==SIMPLE_GATE)continue;
        uint64_t stack=cpu->reg[4];
        if((stack&7) || !region(stack,0,c->stack_base,c->stack_bytes))return JN_PREPARED_UNSUPPORTED;
        while(stack<c->stack_base+c->stack_bytes) {
            uint8_t *cell=jn_prepared_memory(cpu,stack,8,0);uint64_t value;
            if(!cell)return JN_PREPARED_ACCESS;memcpy(&value,cell,8);
            if(region(value,1,base,bytes))return JN_PREPARED_BUSY;
            stack+=8;
        }
    }
    return JN_PREPARED_OK;
}
int jn_prepared_image_unload(JNPreparedSession *s,uint64_t base,const JNPreparedImageUnloadHooks *hooks) {
    if(!s || !hooks || !hooks->context || !hooks->begin || !hooks->detached || !hooks->unmapped)return JN_PREPARED_INPUT;
    JNPreparedProcess *p=s->context.process;
    if(atomic_exchange_explicit(&p->executing,true,memory_order_acq_rel))return JN_PREPARED_BUSY;
    int status=JN_PREPARED_UNSUPPORTED;unsigned slot=3;
    if(!p->loader_initialized || p->loader_failed || p->exited || p->terminating_thread || s->result.worker_returned)goto done;
    if(p->loader_owner) { status=JN_PREPARED_BUSY;goto done; }
    for(unsigned i=0;i<3;i++)if(p->libraries[i].program && p->libraries[i].program->base==base)slot=i;
    if(slot==3 || !(p->attached_mask&(1U<<slot))) { status=JN_PREPARED_INPUT;goto done; }
    /* A retained primary-thread cleanup callback may belong to any mapped
     * image. Until the backend can prove its callback ownership and run the
     * cleanup, do not detach an image under that guard, even with zero values. */
    if(p->pending_exit) { status=JN_PREPARED_BUSY;goto done; }
    const JNPreparedImageProgram *image=p->libraries[slot].program;
    /* Supplied DLL dependency edges retain their target. The reference owner
     * releases dependencies only after its dependent has actually unmapped. */
    for(unsigned i=0;i<3;i++)if(i!=slot && p->libraries[i].program) {
        const JNPreparedImageProgram *other=p->libraries[i].program;
        for(size_t n=0;n<other->import_count;n++)if(module_name_equal(other->imports[n].library,image->module))goto done;
    }
    if(!loader_tls_valid(&s->cpu,slot))goto done;
    status=loader_unload_references(p,base,library_bytes(image));if(status)goto done;
    status=hooks->begin(hooks->context,&s->cpu,base);
    if(status) { if(status<1 || status>JN_PREPARED_INITIALIZATION_FAILED)status=JN_PREPARED_UNSUPPORTED;goto done; }
    JNPreparedLoaderCall *l=&s->context.loader;memset(l,0,sizeof(*l));
    l->phase=LOADER_UNLOAD;l->unload_image=slot;l->unload_hooks=*hooks;
    loader_module_events(l,p,slot,0,0);p->loader_owner=s->context.thread_id;
done:
    atomic_store_explicit(&p->executing,false,memory_order_release);return status;
}
static int loader_finish_unload(JNPreparedSession *s) {
    JNPreparedProcess *p=s->context.process;JNPreparedLoaderCall *l=&s->context.loader;
    JNPreparedMappedImage *m=p->libraries+l->unload_image;
    uint64_t base=m->program->base;
    int status=l->unload_hooks.detached(l->unload_hooks.context,&s->cpu,base);
    if(status)return jn_prepared_stop(&s->cpu,status>0 && status<=JN_PREPARED_INITIALIZATION_FAILED ? status:JN_PREPARED_UNSUPPORTED,base);
    if(m->program->has_static_tls)for(unsigned n=0;n<PROCESS_THREADS;n++) {
        JNPreparedContext *c=p->threads[n];if(!c)continue;
        const JNPreparedStaticTLS *t=&m->program->tls;
        memset(c->thread+4096+(l->unload_image+1)*8,0,8);
        memset(c->thread+8192+m->tls_offset,0,t->bytes+t->zeros);
    }
    free(m->image);free(m->pages);free(m->dirty);free(m->bindings);memset(m,0,sizeof(*m));
    status=l->unload_hooks.unmapped(l->unload_hooks.context,&s->cpu,base);
    if(status)return jn_prepared_stop(&s->cpu,status>0 && status<=JN_PREPARED_INITIALIZATION_FAILED ? status:JN_PREPARED_UNSUPPORTED,base);
    memset(l,0,sizeof(*l));p->loader_owner=0;return 1;
}
static void loader_drop_failed_images(JNPreparedSession *s) {
    JNPreparedProcess *p=s->context.process;
    /* All entered callbacks returned before these mappings are freed. The EXE
     * never ran; restore its original initial IAT gates, marking changed pages. */
    for(size_t n=0;n<jn_prepared_import_count;n++) {
        uint64_t target=IMPORT_BASE+jn_prepared_imports[n].function;size_t rva=jn_prepared_imports[n].rva;
        memcpy(p->image+rva,&target,8);p->image_dirty[rva/PAGE_BYTES]=p->image_dirty[(rva+7)/PAGE_BYTES]=1;
    }
    free(p->bindings);p->bindings=NULL;
    for(unsigned i=0;i<3;i++) {
        JNPreparedMappedImage *m=p->libraries+i;
        if(m->program && m->program->has_static_tls) {
            const JNPreparedStaticTLS *t=&m->program->tls;
            memset(s->context.thread+4096+(i+1)*8,0,8);
            memset(s->context.thread+8192+m->tls_offset,0,t->bytes+t->zeros);
        }
        free(m->image);free(m->pages);free(m->dirty);free(m->bindings);memset(m,0,sizeof(*m));
    }
}
static int loader_pump(JNPreparedSession *s) {
    JNPreparedContext *c=&s->context;JNPreparedProcess *p=c->process;JNPreparedLoaderCall *l=&c->loader;
    if(!l->phase && p->terminating_thread==c->thread_id)loader_notifications(c,LOADER_PROCESS_DETACH);
    if(!l->phase)return 1;
    p->loader_owner=c->thread_id;
    if(l->returned) {
        JNPreparedLoaderEvent event=l->events[l->index];l->returned=0;
        if(event.is_tls)c->result->tls_callbacks_completed++;
        if(l->phase==LOADER_ATTACH && !event.is_tls && !(uint32_t)l->value) {
            /* Failed dynamic attach receives actual detach first, then already
             * attached dependencies in reverse order; no success is published. */
            l->phase=LOADER_ROLLBACK;l->count=l->index=0;loader_module_events(l,p,event.image,0,0);
            for(unsigned n=p->loader_count;n;n--) {
                unsigned i=p->loader_order[n-1];if(p->attached_mask&(1U<<i))loader_module_events(l,p,i,0,0);
            }
        }else {
            if(!event.is_tls && l->phase==LOADER_ATTACH)p->attached_mask|=1U<<event.image;
            if(!event.is_tls && (l->phase==LOADER_ROLLBACK || l->phase==LOADER_PROCESS_DETACH || l->phase==LOADER_UNLOAD))p->attached_mask&=~(1U<<event.image);
            l->index++;
        }
    }
    if(l->index==l->count) {
        if(l->phase==LOADER_UNLOAD)return loader_finish_unload(s);
        unsigned phase=l->phase;memset(l,0,sizeof(*l));p->loader_owner=0;
        if(phase==LOADER_ATTACH)p->loader_initialized=1;
        if(phase==LOADER_THREAD_ATTACH)c->thread_notified=1;
        if(phase==LOADER_THREAD_DETACH) { c->thread_detached=1;c->result->worker_returned=1; }
        if(phase==LOADER_PROCESS_DETACH)process_exit_now(&s->cpu,p->exit_code);
        if(phase==LOADER_ROLLBACK) {
            loader_drop_failed_images(s);p->loader_failed=1;c->result->status=JN_PREPARED_INITIALIZATION_FAILED;return 0;
        }
        return 1;
    }
    JNPreparedLoaderEvent event=l->events[l->index];
    const JNPreparedImageProgram *image=event.image<3 ? p->libraries[event.image].program:NULL;
    uint64_t base=image ? image->base:jn_prepared_base,target=event.is_tls ? event.target:image ? image->entry:0;
    if(event.is_tls && !loader_tls_valid(&s->cpu,event.image))return jn_prepared_stop(&s->cpu,JN_PREPARED_UNSUPPORTED,target);
    if(!target || !code_target(&s->cpu,target))return jn_prepared_stop(&s->cpu,JN_PREPARED_CONTROL,target);
    uint64_t aligned=s->cpu.reg[4]&~UINT64_C(15);
    if(aligned<40)return jn_prepared_stop(&s->cpu,JN_PREPARED_ABI,aligned);
    uint8_t *stack=jn_prepared_memory(&s->cpu,aligned-40,40,1);
    if(!stack)return jn_prepared_stop(&s->cpu,JN_PREPARED_ACCESS,aligned-40);
    l->saved=s->cpu;l->stack=aligned-40;l->active=1;uint64_t gate=LOADER_GATE;memcpy(stack,&gate,8);
    s->cpu.reg[4]=l->stack;s->cpu.ip=target;
    s->cpu.reg[1]=base;s->cpu.reg[2]=event.reason;s->cpu.reg[8]=event.reserved;s->cpu.reg[9]=0;
    return 1;
}
