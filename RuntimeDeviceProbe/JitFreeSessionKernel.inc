// SPDX-License-Identifier: GPL-2.0-or-later
// Included after the durable process API. One serialized owner per session.
int32_t pc_jf_session_create(uint64_t deadline,uint32_t capacity,PCJitFreeSession **out) {
    if(!out)return PC_JF_INPUT;
    *out=NULL;
    if(!deadline || !capacity || capacity>PC_JF_SESSION_PROCESS_LIMIT)return PC_JF_INPUT;
    PCJitFreeSession *session=calloc(1,sizeof(*session));
    if(!session)return PC_JF_ENGINE;
    session->deadline=deadline;session->capacity=capacity;session->next_pid=1;
    session->state=PC_JF_PROCESS_READY;*out=session;return PC_JF_OK;
}
PCJitFreeProcess *pc_jf_session_process(PCJitFreeSession *session,uint32_t pid) {
    if(!session || !pid)return NULL;
    for(uint32_t i=0;i<session->count;i++) {
        PCJitFreeProcess *owner=session->processes[i];
        if(owner && owner->process.process_id==pid)return owner;
    }
    return NULL;
}
const PCJitFreeResult *pc_jf_session_result(PCJitFreeSession *session,uint32_t pid) {
    PCJitFreeProcess *owner=pc_jf_session_process(session,pid);return owner ? owner->process.result : NULL;
}
uint32_t pc_jf_session_process_count(const PCJitFreeSession *session) { return session ? session->count : 0; }
uint32_t pc_jf_session_state(const PCJitFreeSession *session) { return session ? session->state : PC_JF_PROCESS_FAILED; }
uint64_t pc_jf_session_deadline_us(const PCJitFreeSession *session) { return session ? session->deadline : 0; }
int32_t pc_jf_session_set_child_provider(PCJitFreeSession *session,PCJitFreeChildProvider provider,void *context) {
    if(!session || !provider || session->state!=PC_JF_PROCESS_READY || session->child_provider)return PC_JF_INPUT;
    session->child_provider=provider;session->child_context=context;return PC_JF_OK;
}
int32_t pc_jf_session_adopt(PCJitFreeSession *session,PCJitFreeProcess **address,uint32_t parent,PCJitFreeProcessIdentity *identity) {
    if(!session || !address || !*address || !identity || session->state>=PC_JF_PROCESS_EXITED ||
       session->count>=session->capacity || !session->next_pid ||
       session->next_pid>(UINT32_MAX-2)/JF_THREAD_LIMIT)return PC_JF_INPUT;
    PCJitFreeProcess *owner=*address;Process *p=&owner->process;
    if(owner->state!=PC_JF_PROCESS_READY || p->session ||
       (parent && !pc_jf_session_process(session,parent)))return PC_JF_INPUT;
    uint64_t now=now_us();
    if(!now || now>=session->deadline)return PC_JF_BUDGET;
    uint32_t pid=session->next_pid,tid=(pid-1)*JF_THREAD_LIMIT+2;
    // All kernel/TEB identity fields agree before running LdrInitializeThunk.
    for(unsigned i=0;i<p->thread_count;i++) {
        uint64_t thread_id=tid+i,process_id=pid;
        if(!check(owner->uc,p,uc_mem_write(owner->uc,p->threads[i].teb+0x40,&process_id,8)) ||
           !check(owner->uc,p,uc_mem_write(owner->uc,p->threads[i].teb+0x48,&thread_id,8)) ||
           !check(owner->uc,p,pc_jf_environment_initialize_thread(p->environment,p->threads[i].teb))) {
            owner->state=PC_JF_PROCESS_FAILED;return PC_JF_ENGINE;
        }
        p->threads[i].id=(unsigned)thread_id;
    }
    if(!pc_jf_environment_set_identity(p->environment,pid,parent))return PC_JF_INPUT;
    p->process_id=pid;p->parent_process_id=parent;p->first_thread_id=tid;p->session=session;
    if(session->deadline<p->deadline)p->deadline=session->deadline;
    session->processes[session->count++]=owner;session->next_pid++;
    *identity=(PCJitFreeProcessIdentity){pid,parent,tid};*address=NULL;return PC_JF_OK;
}
uint32_t pc_jf_session_step(PCJitFreeSession *session,uint32_t instructions,uint64_t *wake) {
    if(wake)*wake=0;
    if(!session)return PC_JF_PROCESS_FAILED;
    if(session->state>=PC_JF_PROCESS_EXITED)return session->state;
    uint64_t now=now_us();
    if(!now || now>=session->deadline || !instructions || instructions>PC_JF_PROCESS_MAX_SLICE_INSTRUCTIONS) {
        for(uint32_t i=0;i<session->count;i++) {
            PCJitFreeProcess *owner=session->processes[i];
            if(owner->state>=PC_JF_PROCESS_EXITED)continue;
            stop(owner->uc,&owner->process,!instructions || instructions>PC_JF_PROCESS_MAX_SLICE_INSTRUCTIONS ? PC_JF_INPUT : PC_JF_BUDGET);
            owner->state=PC_JF_PROCESS_FAILED;
        }
        session->state=PC_JF_PROCESS_FAILED;return session->state;
    }
    uint64_t earliest=session->deadline;
    uint32_t live=0,ready=0;int failed=0,cancelled=0;
    for(uint32_t i=0;i<session->count;i++) {
        uint32_t state=session->processes[i]->state;
        live+=state<PC_JF_PROCESS_EXITED;ready+=state==PC_JF_PROCESS_READY;
        failed|=state==PC_JF_PROCESS_FAILED;cancelled|=state==PC_JF_PROCESS_CANCELLED;
    }
    if(failed) { session->state=PC_JF_PROCESS_FAILED;return session->state; }
    if(!live) { session->state=cancelled ? PC_JF_PROCESS_CANCELLED : PC_JF_PROCESS_EXITED;return session->state; }
    if(ready==live) { if(wake)*wake=earliest;session->state=PC_JF_PROCESS_READY;return session->state; }
    // At most one runnable slice per call. Blocked owners are cheap checked
    // polls, and may be woken by another owner's previous slice.
    uint32_t start=session->next_slice;
    for(uint32_t j=0;j<session->count;j++) {
        uint32_t index=(start+j)%session->count;PCJitFreeProcess *owner=session->processes[index];
        if(owner->state==PC_JF_PROCESS_READY || owner->state>=PC_JF_PROCESS_EXITED)continue;
        uint64_t next=0;
        uint32_t state=pc_jf_process_step(owner,instructions,session->deadline,&next);
        session->next_slice=(index+1)%session->count;
        if(next && next<earliest)earliest=next;
        if(state==PC_JF_PROCESS_FAILED) { session->state=state;return state; }
        if(state!=PC_JF_PROCESS_BLOCKED) {
            // An exit may leave another process runnable; recompute that on
            // the next call instead of declaring the whole session finished.
            session->state=PC_JF_PROCESS_RUNNABLE;if(wake)*wake=earliest;return session->state;
        }
    }
    session->state=PC_JF_PROCESS_BLOCKED;if(wake)*wake=earliest;return session->state;
}
int32_t pc_jf_session_cancel(PCJitFreeSession *session) {
    if(!session)return PC_JF_INPUT;
    for(uint32_t i=0;i<session->count;i++)if(session->processes[i])pc_jf_process_cancel(session->processes[i]);
    if(session->state<PC_JF_PROCESS_EXITED)session->state=PC_JF_PROCESS_CANCELLED;
    return PC_JF_OK;
}
int32_t pc_jf_session_destroy(PCJitFreeSession **address) {
    if(!address)return PC_JF_INPUT;
    PCJitFreeSession *session=*address;if(!session)return PC_JF_OK;
    pc_jf_session_cancel(session);int32_t status=PC_JF_OK;
    for(uint32_t i=0;i<session->count;i++) {
        PCJitFreeProcess *owner=session->processes[i];if(!owner)continue;
        owner->process.session=NULL;
        int32_t outcome=pc_jf_process_destroy(&session->processes[i]);
        if(outcome) { session->processes[i]->process.session=session;status=outcome; }
    }
    if(status)return status;
    if(session->destroy_child_context)session->destroy_child_context(session->child_context);
    free(session);*address=NULL;return PC_JF_OK;
}
