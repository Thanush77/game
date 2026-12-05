// SPDX-License-Identifier: GPL-2.0-or-later
// Included by JitFreeModuleBridge.c after its checked guest-memory helpers.
// NT object semantics and a bounded cooperative/preemptive TCI scheduler.
// No guest instructions ever become executable host memory.
#define NT_SUCCESS 0U
#define NT_INVALID_HANDLE 0xc0000008U
#define NT_INVALID_PARAMETER 0xc000000dU
#define NT_ACCESS_VIOLATION 0xc0000005U
#define NT_NOT_IMPLEMENTED 0xc0000002U
#define NT_NO_MEMORY 0xc0000017U
#define NT_TIMEOUT 0x102U
#define NT_PENDING 0x103U
#define THREAD_GATE (GATES+0x300)
#define THREAD_STACK(i) (0x80000000ULL+(i)*0x200000ULL)
#define THREAD_TEB(i) (0x78000000ULL+(i)*0x10000ULL)
#define THREAD_STACK_BYTES (1024*1024ULL)
#define KERNEL_HANDLE_BASE 0x4a460000ULL
#define KERNEL_HANDLE_STRIDE (JF_OBJECT_LIMIT*4ULL)
#define KERNEL_GENERATION_LIMIT ((0x7ffffffcULL-KERNEL_HANDLE_BASE)/KERNEL_HANDLE_STRIDE)

static int thread_stack_access(const Process *p,uint64_t address,size_t bytes) {
    if (!p->thread_count) return range(address,bytes,STACK,STACK_BYTES);
    const JFThread *t=&p->threads[p->current_thread];
    return range(address,bytes,t->stack,t->stack_bytes);
}
static uint32_t kernel_put(uc_engine *uc,Process *p,uint64_t address,uint64_t value,size_t bytes) {
    if (!guest_access(p,address,bytes,UC_PROT_WRITE)) return NT_ACCESS_VIOLATION;
    if (!check(uc,p,uc_mem_write(uc,address,&value,bytes))) return NT_ACCESS_VIOLATION;
    return 0;
}
static int kernel_read(uc_engine *uc,Process *p,uint64_t address,void *value,size_t bytes) {
    return guest_access(p,address,bytes,UC_PROT_READ) && check(uc,p,uc_mem_read(uc,address,value,bytes));
}
static uint64_t kernel_system_time(const Process *p) {
    int64_t time=0;
    return p->provider && p->provider->system_time && !p->provider->system_time(&time) ? (uint64_t)time : 0;
}
static uint32_t kernel_time_of_day(uc_engine *uc,Process *p,const uint64_t a[11]) {
    // Pinned Wine's AMD64 SYSTEM_TIMEOFDAY_INFORMATION permits a prefix of
    // its 48-byte structure. Use the same clock provider as NtQuerySystemTime
    // and KUSER_SHARED_DATA, not a synthetic or slowed guest clock.
    uint32_t bytes=(uint32_t)a[2];
    if(a[3] && !guest_access(p,a[3],4,UC_PROT_WRITE))return NT_ACCESS_VIOLATION;
    if(bytes>48)return a[3] && kernel_put(uc,p,a[3],0,4) ? NT_ACCESS_VIOLATION : 0xc0000004U;
    if(!a[1] || (bytes && !guest_access(p,a[1],bytes,UC_PROT_WRITE)))return NT_ACCESS_VIOLATION;
    if(bytes && a[3] && a[3]<a[1]+bytes && a[1]<a[3]+4)return NT_INVALID_PARAMETER;
    if(!p->provider || !p->provider->system_time)return NT_NOT_IMPLEMENTED;
    int64_t wall=0;uint32_t status=(uint32_t)p->provider->system_time(&wall);
    if(status)return status;
    if(wall<0)return NT_INVALID_PARAMETER;
    time_t seconds=(time_t)(wall/10000000-INT64_C(11644473600));
    struct tm local={0};
    if(!localtime_r(&seconds,&local))return NT_NOT_IMPLEMENTED;
    // Windows bias is UTC minus local time, in 100 ns, opposite tm_gmtoff.
    if(local.tm_gmtoff>INT64_MAX/10000000 || local.tm_gmtoff<INT64_MIN/10000000)return NT_NOT_IMPLEMENTED;
    int64_t bias=-(int64_t)local.tm_gmtoff*10000000;
    uint64_t boot=p->creation_time;
    if(p->session && p->session->count && p->session->processes[0])
        boot=p->session->processes[0]->process.creation_time;
    // Wine uses server startup for BootTime. All children in this owned
    // session use its first process's creation time, including after exit.
    uint64_t info[6]={boot,(uint64_t)wall,(uint64_t)bias,0,0,0};
    if(bytes && !check(uc,p,uc_mem_write(uc,a[1],info,bytes)))return NT_ACCESS_VIOLATION;
    return a[3] ? kernel_put(uc,p,a[3],bytes,4) : NT_SUCCESS;
}
static uint32_t kernel_process_information(uc_engine *uc,Process *p,const uint64_t a[11]) {
    const Process *owners[PC_JF_SESSION_PROCESS_LIMIT]={p};size_t count=1;
    if(p->session) {
        count=0;
        for(uint32_t i=0;i<p->session->count;i++) {
            const PCJitFreeProcess *owner=p->session->processes[i];
            if(owner && owner->state<PC_JF_PROCESS_EXITED)owners[count++]=&owner->process;
        }
    }
    uint32_t sizes[PC_JF_SESSION_PROCESS_LIMIT]={0},required=0;
    unsigned lives[PC_JF_SESSION_PROCESS_LIMIT]={0};
    for(size_t i=0;i<count;i++) {
        const Process *target=owners[i];
        if(target->thread_count>JF_THREAD_LIMIT || target->process_name_chars>=1024)return NT_INVALID_PARAMETER;
        for(unsigned j=0;j<target->thread_count;j++)lives[i]+=target->threads[j].state!=JF_EXITED;
        sizes[i]=(uint32_t)((0x150+lives[i]*0x50+(target->process_name_chars+1)*2+7)&~(size_t)7);
        required+=sizes[i];
    }
    if(a[3] && !guest_access(p,a[3],4,UC_PROT_WRITE))return NT_ACCESS_VIOLATION;
    if((uint32_t)a[2]<required)
        return a[3] && kernel_put(uc,p,a[3],required,4) ? NT_ACCESS_VIOLATION : 0xc0000004U;
    if(!guest_access(p,a[1],required,UC_PROT_WRITE))return NT_ACCESS_VIOLATION;
    if(a[3] && a[3]<a[1]+required && a[1]<a[3]+4)return NT_INVALID_PARAMETER;
    uint8_t *data=calloc(1,required ? required : 1);if(!data)return NT_NO_MEMORY;
    uint32_t offset=0;
    for(size_t i=0;i<count;i++) {
        const Process *target=owners[i];uint8_t *info=data+offset;
        size_t name_offset=0x100+lives[i]*0x50;
        uint16_t length=(uint16_t)(target->process_name_chars*2),maximum=(uint16_t)(length+2);
        uint32_t priority=8,handles=target->result->outstanding_kernel_handles+
            target->result->file_opens-target->result->file_closes+target->result->section_creates-target->result->section_closes;
        uint64_t pid=kernel_pid(target),parent=target->parent_process_id,name=a[1]+offset+name_offset;
        uint32_t next=i+1<count ? sizes[i] : 0;
        memcpy(info,&next,4);memcpy(info+4,&lives[i],4);memcpy(info+0x14,&target->thread_high_watermark,4);
        memcpy(info+0x20,&target->creation_time,8);
        memcpy(info+0x38,&length,2);memcpy(info+0x3a,&maximum,2);memcpy(info+0x40,&name,8);
        memcpy(info+0x48,&priority,4);memcpy(info+0x50,&pid,8);memcpy(info+0x58,&parent,8);memcpy(info+0x60,&handles,4);
        memcpy(info+name_offset,target->process_name,length);
        unsigned at=0;
        for(unsigned j=0;j<target->thread_count;j++) {
            const JFThread *t=&target->threads[j];if(t->state==JF_EXITED)continue;
            uint8_t *thread=info+0x100+at++*0x50;uint64_t tid=t->id;
            uint32_t state=t->state==JF_WAITING || t->suspended ? 5 : j==target->current_thread ? 2 : 1;
            memcpy(thread+0x10,&t->creation_time,8);memcpy(thread+0x20,&t->entry,8);
            memcpy(thread+0x28,&pid,8);memcpy(thread+0x30,&tid,8);
            memcpy(thread+0x38,&priority,4);memcpy(thread+0x3c,&priority,4);memcpy(thread+0x44,&state,4);
        }
        offset+=sizes[i];
    }
    // Only owned, live guest identities appear. No host processes or invented
    // service processes; CPU/I/O/working-set counters remain unmeasured zero.
    int copied=check(uc,p,uc_mem_write(uc,a[1],data,required));free(data);
    if(!copied)return NT_ACCESS_VIOLATION;
    return a[3] ? kernel_put(uc,p,a[3],required,4) : NT_SUCCESS;
}
static JFObject *kernel_object(Process *p,uint64_t handle) {
    if (handle<KERNEL_HANDLE_BASE || (handle-KERNEL_HANDLE_BASE)%4) return NULL;
    uint64_t token=handle-KERNEL_HANDLE_BASE;
    size_t index=(size_t)((token%KERNEL_HANDLE_STRIDE)/4);
    if (index>=p->object_count || !p->objects[index].open ||
        token/KERNEL_HANDLE_STRIDE!=p->objects[index].generation) return NULL;
    return &p->objects[index];
}
static uint32_t kernel_process_access(Process *p,uint64_t handle,uint32_t access) {
    if(handle==UINT64_MAX)return NT_SUCCESS;
    JFObject *object=kernel_object(p,handle);
    if(!object)return NT_INVALID_HANDLE;
    if(object->type!=JF_OBJECT_PROCESS)return 0xc0000024U;
    return (object->maximum&access)==access ? NT_SUCCESS : 0xc0000022U;
}
static PCJitFreeProcess *kernel_remote_owner(Process *p,const JFObject *object) {
    return object && object->target_pid && p->session ? pc_jf_session_process(p->session,object->target_pid) : NULL;
}
static Process *kernel_process_target(Process *p,uint64_t handle) {
    if(handle==UINT64_MAX)return p;
    JFObject *object=kernel_object(p,handle);
    if(!object || object->type!=JF_OBJECT_PROCESS)return NULL;
    if(!object->target_pid || object->target_pid==kernel_pid(p))return p;
    PCJitFreeProcess *owner=kernel_remote_owner(p,object);return owner ? &owner->process : NULL;
}
static unsigned kernel_available_object(const Process *p) {
    for(unsigned i=0;i<p->object_count;i++) {
        if(p->objects[i].open || p->objects[i].async_references || p->objects[i].generation>=KERNEL_GENERATION_LIMIT)continue;
        // The owning thread retains a mutex even after its last public handle
        // is closed and any waiting thread has acquired it.
        if(p->objects[i].type==JF_OBJECT_MUTANT && p->objects[i].recursion)continue;
        // Waiting threads own an object reference independently of its handle.
        // A closed handle must not let a new object replace their wait target.
        int referenced=0;
        for(unsigned j=0;j<p->thread_count && !referenced;j++) {
            const JFThread *t=&p->threads[j];
            if(t->state!=JF_WAITING)continue;
            for(unsigned k=0;k<t->wait_count;k++) if(t->wait_objects[k]==i) { referenced=1;break; }
        }
        if(!referenced)return i;
    }
    return p->object_count;
}
static uint64_t kernel_new_object(Process *p,unsigned type,unsigned value,unsigned maximum) {
    unsigned index=kernel_available_object(p);
    if (index>=JF_OBJECT_LIMIT) return 0;
    JFObject *o=&p->objects[index];
    unsigned generation=o->generation+1;
    *o=(JFObject){.type=type,.value=value,.maximum=maximum,.open=1,.generation=generation};
    if(index==p->object_count)p->object_count++;
    p->result->kernel_handles_created++;p->result->outstanding_kernel_handles++;
    return KERNEL_HANDLE_BASE+generation*KERNEL_HANDLE_STRIDE+index*4;
}
static JFThread *kernel_thread(Process *p,uint64_t handle) {
    if (handle==UINT64_MAX-1) return &p->threads[p->current_thread];
    JFObject *o=kernel_object(p,handle);
    return o && o->type==JF_OBJECT_THREAD && (!o->target_pid || o->target_pid==kernel_pid(p)) && o->value<p->thread_count ? &p->threads[o->value] : NULL;
}
static JFThread *kernel_target_thread(Process *p,uint64_t handle,Process **target) {
    *target=p;JFThread *thread=kernel_thread(p,handle);if(thread)return thread;
    JFObject *object=kernel_object(p,handle);
    PCJitFreeProcess *owner=kernel_remote_owner(p,object);
    if(!owner || object->type!=JF_OBJECT_THREAD || object->value>=owner->process.thread_count)return NULL;
    *target=&owner->process;return &owner->process.threads[object->value];
}
static uint32_t kernel_attributes(uc_engine *uc,Process *p,uint64_t address) {
    if (!address) return 0;
    uint64_t a[6]={0};
    if (!kernel_read(uc,p,address,a,sizeof(a))) return NT_ACCESS_VIOLATION;
    if ((uint32_t)a[0]!=48) return NT_INVALID_PARAMETER;
    // Named objects, custom security and inherited handles require a process
    // namespace/security implementation. Do not silently discard those flags.
#ifdef PC_JF_NT_TRACE
    fprintf(stderr,"[nt-object-attributes] root=%llx name=%llx flags=%x security=%llx qos=%llx\n",
        (unsigned long long)a[1],(unsigned long long)a[2],(unsigned)a[3],(unsigned long long)a[4],(unsigned long long)a[5]);
#endif
    // OPENIF/CASE_INSENSITIVE have no effect on an unnamed object.
    return a[1] || a[2] || ((uint32_t)a[3]&~0xc0U) || a[4] || a[5] ? NT_NOT_IMPLEMENTED : 0;
}
static int thread_prepare_call(uc_engine *uc,Process *p,uint64_t address,uint64_t first,
                               uint64_t second,uint64_t third) {
    JFThread *t=&p->threads[p->current_thread];
    uint64_t sp=t->stack+t->stack_bytes-40,sentinel=THREAD_GATE;
    return write_reg(uc,p,UC_X86_REG_RSP,sp) && write_reg(uc,p,UC_X86_REG_RIP,address) &&
        write_reg(uc,p,UC_X86_REG_RCX,first) && write_reg(uc,p,UC_X86_REG_RDX,second) &&
        write_reg(uc,p,UC_X86_REG_R8,third) && write_reg(uc,p,UC_X86_REG_R9,0) &&
        check(uc,p,uc_mem_write(uc,sp,&sentinel,8));
}
static int wine_prepare_thread(uc_engine *,Process *,JFThread *,uint64_t,uint64_t);
static void thread_start_next(uc_engine *uc,Process *p) {
    JFThread *t=&p->threads[p->current_thread];
    t->started=1;
    if(p->wine_loader_entry) { wine_prepare_thread(uc,p,t,t->entry,t->parameter);return; }
    thread_prepare_call(uc,p,p->thread_start_thunk,0,t->entry,t->parameter);
}
static void thread_return_gate(uc_engine *uc,Process *p,uint64_t sp) {
    (void)sp;
    // Startup must end through the real RtlExitUserThread/NtTerminateThread.
    stop(uc,p,PC_JF_ABI);
}
static uint32_t kernel_create_thread(uc_engine *uc,Process *p,const uint64_t a[11]) {
#ifdef PC_JF_NT_TRACE
    fprintf(stderr,"[nt-thread-create] commit=%llx reserve=%llx flags=%llx zeroBits=%llx threads=%u objects=%u entry=%llx attributes=%llx\n",
        (unsigned long long)a[8],(unsigned long long)a[9],(unsigned long long)a[6],(unsigned long long)a[7],
        p->thread_count,kernel_available_object(p),(unsigned long long)a[4],(unsigned long long)a[10]);
#endif
    if (a[3]!=UINT64_MAX) return NT_INVALID_HANDLE;
    if (!p->scheduler_active || (!p->thread_start_thunk && !p->wine_loader_entry)) return NT_NOT_IMPLEMENTED;
    if (!guest_access(p,a[0],8,UC_PROT_WRITE)) return NT_ACCESS_VIOLATION;
    uint32_t status=kernel_attributes(uc,p,a[2]);if(status)return status;
    if ((uint32_t)a[6]&~1U || a[7]) return NT_NOT_IMPLEMENTED;
    if (!guest_access(p,a[4],1,UC_PROT_EXEC)) return NT_ACCESS_VIOLATION;
    if (a[8]>THREAD_STACK_BYTES || a[9]>THREAD_STACK_BYTES) {
#ifdef PC_JF_NT_TRACE
        fprintf(stderr,"[nt-thread-create-rejected] reason=stack-budget limit=%llx\n",(unsigned long long)THREAD_STACK_BYTES);
#endif
        return NT_NO_MEMORY;
    }
    if (p->thread_count>=JF_THREAD_LIMIT || kernel_available_object(p)>=JF_OBJECT_LIMIT) return NT_NO_MEMORY;
    uint64_t attrs[8][4]={{0}}, length=0;size_t count=0;unsigned seen=0;
    if (a[10]) {
        if (!kernel_read(uc,p,a[10],&length,8)) return NT_ACCESS_VIOLATION;
        if (length<8 || (length-8)%32 || length>sizeof(attrs)+8) return NT_INVALID_PARAMETER;
        count=(size_t)((length-8)/32);
        if (count && !kernel_read(uc,p,a[10]+8,attrs,count*32)) return NT_ACCESS_VIOLATION;
        for (size_t i=0;i<count;i++) {
            size_t bytes;unsigned bit;
            if (attrs[i][0]==0x10003) { bytes=16;bit=1; }
            else if (attrs[i][0]==0x10004) { bytes=8;bit=2; }
            else return NT_NOT_IMPLEMENTED;
            if ((seen&bit) || attrs[i][1]!=bytes) return NT_INVALID_PARAMETER;
            seen|=bit;
            if (!guest_access(p,attrs[i][2],bytes,UC_PROT_WRITE) ||
                (attrs[i][3] && !guest_access(p,attrs[i][3],8,UC_PROT_WRITE))) return NT_ACCESS_VIOLATION;
        }
    }
    unsigned index=p->thread_count;
    JFThread *t=&p->threads[index];
    *t=(JFThread){.stack=THREAD_STACK(index),.stack_bytes=THREAD_STACK_BYTES,.teb=THREAD_TEB(index),
        .entry=a[4],.parameter=a[5],.state=JF_RUNNABLE,.suspended=(unsigned)(a[6]&1),.id=index+kernel_first_tid(p),
        .creation_time=kernel_system_time(p)};
    if (!check(uc,p,uc_mem_map(uc,t->stack,t->stack_bytes,UC_PROT_READ|UC_PROT_WRITE)) ||
        !check(uc,p,uc_mem_map(uc,t->teb,TEB_BYTES,UC_PROT_READ|UC_PROT_WRITE)) ||
        !check(uc,p,uc_context_alloc(uc,&t->context))) return NT_NO_MEMORY;
    p->thread_count++;
    unsigned live=0;
    for(unsigned i=0;i<p->thread_count;i++)live+=p->threads[i].state!=JF_EXITED;
    if(live>p->thread_high_watermark)p->thread_high_watermark=live;
    uint64_t self=t->teb,top=t->stack+t->stack_bytes,pid=kernel_pid(p),id=t->id;
    if (!check(uc,p,uc_mem_write(uc,self+8,&top,8)) ||
        !check(uc,p,uc_mem_write(uc,self+16,&t->stack,8)) ||
        !check(uc,p,uc_mem_write(uc,self+0x30,&self,8)) ||
        !check(uc,p,uc_mem_write(uc,self+0x40,&pid,8)) ||
        !check(uc,p,uc_mem_write(uc,self+0x48,&id,8)) ||
        !check(uc,p,pc_jf_environment_initialize_thread(p->environment,self))) return NT_NO_MEMORY;
    // Capture the parent's complete architectural state, construct a distinct
    // child context, then restore the still-running syscall exactly.
    uc_context *parent=NULL;
    if (!check(uc,p,uc_context_alloc(uc,&parent))) return NT_NO_MEMORY;
    unsigned previous=p->current_thread;
    if (check(uc,p,uc_context_save(uc,parent))) {
        p->current_thread=index;
        write_reg(uc,p,UC_X86_REG_GS_BASE,t->teb);
        thread_start_next(uc,p);
        check(uc,p,uc_context_save(uc,t->context));
        check(uc,p,uc_context_restore(uc,parent));
        p->current_thread=previous;
    }
    uc_context_free(parent);
    if(p->result->status)return NT_NO_MEMORY;
    uint64_t handle=kernel_new_object(p,JF_OBJECT_THREAD,index,0);
    p->result->threads_created++;p->result->outstanding_threads++;
    status=kernel_put(uc,p,a[0],handle,8);if(status)return status;
    for(size_t i=0;i<count;i++) {
        if (attrs[i][0]==0x10003) {
            if ((status=kernel_put(uc,p,attrs[i][2],pid,8)) ||
                (status=kernel_put(uc,p,attrs[i][2]+8,id,8))) return status;
        } else if ((status=kernel_put(uc,p,attrs[i][2],self,8))) return status;
        if(attrs[i][3] && (status=kernel_put(uc,p,attrs[i][3],attrs[i][1],8)))return status;
    }
    return 0;
}
static int object_ready(const Process *p,const JFObject *o,const JFThread *thread) {
    if(o->type==JF_OBJECT_MUTANT)return !o->recursion || o->owner_tid==thread->id;
    const Process *target=p;
    if(o->target_pid && o->target_pid!=kernel_pid(p)) {
        PCJitFreeProcess *owner=kernel_remote_owner((Process *)p,o);if(!owner)return 0;
        target=&owner->process;
    }
    if(o->type==JF_OBJECT_PROCESS)return target->returned;
    return o->type==JF_OBJECT_THREAD ? o->value<target->thread_count && target->threads[o->value].state==JF_EXITED : o->value!=0;
}
static void object_consume(JFObject *o,const JFThread *thread) {
    if (o->type==JF_OBJECT_AUTO_EVENT) o->value=0;
    else if (o->type==JF_OBJECT_SEMAPHORE) o->value--;
    else if (o->type==JF_OBJECT_MUTANT) {
        o->owner_tid=thread->id;o->recursion++;o->value=0;o->abandoned=0;
    }
}
static int wait_ready(Process *p,JFThread *t,uint32_t *result) {
    if (!t->wait_count) return 0;
    if (t->wait_all) {
        for(unsigned i=0;i<t->wait_count;i++) if(!object_ready(p,&p->objects[t->wait_objects[i]],t))return 0;
        *result=0;
        for(unsigned i=0;i<t->wait_count;i++) {
            JFObject *o=&p->objects[t->wait_objects[i]];
            if(o->type!=JF_OBJECT_MUTANT)continue;
            if(o->recursion==INT32_MAX) { *result=0xc0000191U;return 1; }
            if(o->abandoned)*result=0x80; // Wait-all returns the common abandonment status, not an object index.
        }
        for(unsigned i=0;i<t->wait_count;i++)object_consume(&p->objects[t->wait_objects[i]],t);
        return 1;
    }
    for(unsigned i=0;i<t->wait_count;i++) {
        JFObject *o=&p->objects[t->wait_objects[i]];
        if(object_ready(p,o,t)) {
            if(o->type==JF_OBJECT_MUTANT && o->recursion==INT32_MAX) { *result=0xc0000191U;return 1; }
            *result=(o->type==JF_OBJECT_MUTANT && o->abandoned ? 0x80 : 0)+i;
            object_consume(o,t);return 1;
        }
    }
    return 0;
}
static int kernel_wake_waiters(uc_engine *uc,Process *p) {
    for(unsigned i=0;i<p->thread_count;i++) {
        JFThread *t=&p->threads[i];uint32_t status=0;
        if(t->state!=JF_WAITING || !wait_ready(p,t,&status))continue;
        uint64_t value=status;
        if(!check(uc,p,uc_context_reg_write(t->context,UC_X86_REG_RAX,&value)))return 0;
        t->state=JF_RUNNABLE;t->wait_count=0;
    }
    return 1;
}
static uint32_t wait_deadline(uc_engine *uc,Process *p,uint64_t pointer,uint64_t *deadline) {
    *deadline=UINT64_MAX;
    if (!pointer) return 0;
    int64_t interval;
    if (!kernel_read(uc,p,pointer,&interval,8)) return NT_ACCESS_VIOLATION;
    uint64_t delay=0,now=now_us();
    if(interval<0) delay=((uint64_t)(-(interval+1))+1)/10;
    else {
        int64_t wall=0;
        uint32_t status=(uint32_t)p->provider->system_time(&wall);if(status)return status;
        if(interval>wall)delay=(uint64_t)(interval-wall)/10;
    }
    *deadline=delay>UINT64_MAX-now ? UINT64_MAX : now+delay;
    return 0;
}
static uint32_t kernel_wait(uc_engine *uc,Process *p,const uint64_t *handles,unsigned count,
                            int all,uint64_t timeout,int delay_only) {
    if (!p->scheduler_active) return NT_NOT_IMPLEMENTED;
    if (count>JF_WAIT_LIMIT || (!count && !delay_only)) return NT_INVALID_PARAMETER;
    JFThread pending={.id=p->threads[p->current_thread].id};
    pending.wait_count=count;pending.wait_all=all;pending.delay_only=delay_only;
    for(unsigned i=0;i<count;i++) {
        JFObject *o=kernel_object(p,handles[i]);if(!o)return NT_INVALID_HANDLE;
        if((o->type==JF_OBJECT_PROCESS || o->type==JF_OBJECT_MUTANT) && !(o->maximum&0x100000U))return 0xc0000022U;
        pending.wait_objects[i]=(unsigned)(o-p->objects);
        for(unsigned j=0;j<i;j++) if(pending.wait_objects[j]==pending.wait_objects[i])return NT_INVALID_PARAMETER;
    }
    uint32_t status=wait_deadline(uc,p,timeout,&pending.wait_deadline);if(status)return status;
    if(wait_ready(p,&pending,&status))return status;
    if(pending.wait_deadline<=now_us()) { if(delay_only)p->yield_requested=1;return delay_only ? 0 : NT_TIMEOUT; }
    JFThread *t=&p->threads[p->current_thread];
    t->wait_count=count;t->wait_all=all;t->wait_deadline=pending.wait_deadline;t->delay_only=delay_only;
    memcpy(t->wait_objects,pending.wait_objects,sizeof(t->wait_objects));
    t->state=JF_WAITING;p->yield_requested=1;p->result->thread_waits++;
    return 0; // Scheduler supplies the actual completion status on wakeup.
}
static JFThread *kernel_alert_target(Process *p,uint64_t id) {
    for(unsigned i=0;i<p->thread_count;i++)
        if(p->threads[i].id==id && p->threads[i].state!=JF_EXITED)return &p->threads[i];
    return NULL;
}
static void kernel_abandon_mutants(Process *p,const JFThread *thread) {
    // Closed handles may still have a live wait reference. Abandon the object,
    // not just open handles; the waiting thread receives WAIT_ABANDONED.
    for(unsigned i=0;i<p->object_count;i++) {
        JFObject *o=&p->objects[i];
        if(o->type==JF_OBJECT_MUTANT && o->recursion && o->owner_tid==thread->id) {
            o->recursion=0;o->owner_tid=0;o->value=1;o->abandoned=1;
        }
    }
}
static uint32_t kernel_deliver_alert(uc_engine *uc,Process *p,JFThread *thread) {
    if(thread->state==JF_WAITING && thread->alert_waiting) {
        uint64_t value=0x101; // STATUS_ALERTED, consumed by original RtlWaitOnAddress.
        if(!check(uc,p,uc_context_reg_write(thread->context,UC_X86_REG_RAX,&value)))return NT_NO_MEMORY;
        thread->state=JF_RUNNABLE;thread->alert_pending=0;thread->alert_waiting=0;
    } else thread->alert_pending=1; // A single retained wake, including before parking.
    return 0;
}
static int kernel_nt_call(uc_engine *uc,Process *p,uint32_t number,const uint64_t a[11],uint32_t *status) {
    if (!p->thread_start_thunk && !p->wine_loader_entry) return 0;
    JFThread *t=&p->threads[p->current_thread];JFObject *o;uint32_t result;
    *status=NT_NOT_IMPLEMENTED;
    switch(number) {
    case 0x7e: // NtCreateMutant: owned recursive, unnamed synchronization object.
        if(!guest_access(p,a[0],8,UC_PROT_WRITE)) { *status=NT_ACCESS_VIOLATION;return 1; }
        if((*status=kernel_attributes(uc,p,a[2])))return 1;
        {
            uint32_t access=(uint32_t)a[1];
            if(access&0x02000000U)access=(access&~0x02000000U)|0x001f0001U;
            if(access&0x10000000U)access=(access&~0x10000000U)|0x001f0001U;
            if(access&0x80000000U)access=(access&~0x80000000U)|0x00020001U;
            if(access&0x40000000U)access=(access&~0x40000000U)|0x00020000U;
            if(access&0x20000000U)access=(access&~0x20000000U)|0x00120000U;
            if(access&~0x001f0001U) { *status=0xc0000022U;return 1; }
            unsigned owned=!!(uint8_t)a[3];
            uint64_t handle=kernel_new_object(p,JF_OBJECT_MUTANT,!owned,access);
            if(!handle) { *status=NT_NO_MEMORY;return 1; }
            o=kernel_object(p,handle);o->recursion=owned;o->owner_tid=owned ? t->id : 0;
            *status=kernel_put(uc,p,a[0],handle,8);return 1;
        }
    case 0x20: // NtReleaseMutant; owning thread only, one recursion at a time.
        o=kernel_object(p,a[0]);
        if(!o) { *status=NT_INVALID_HANDLE;return 1; }
        if(o->type!=JF_OBJECT_MUTANT) { *status=0xc0000024U;return 1; }
        if(a[1] && !guest_access(p,a[1],4,UC_PROT_WRITE)) { *status=NT_ACCESS_VIOLATION;return 1; }
        if(!o->recursion || o->owner_tid!=t->id) { *status=0xc0000046U;return 1; }
        if(a[1] && (*status=kernel_put(uc,p,a[1],(uint32_t)(1-(int32_t)o->recursion),4)))return 1;
        if(!--o->recursion) { o->owner_tid=0;o->value=1; }
        kernel_wake_waiters(uc,p);*status=0;return 1;
    case 0xc5: // NtQueryMutant: exact 8-byte MUTANT_BASIC_INFORMATION.
        if((uint32_t)a[1]) { *status=0xc0000003U;return 1; }
        if((uint32_t)a[3]!=8) { *status=0xc0000004U;return 1; }
        o=kernel_object(p,a[0]);
        if(!o) { *status=NT_INVALID_HANDLE;return 1; }
        if(o->type!=JF_OBJECT_MUTANT) { *status=0xc0000024U;return 1; }
        if(!(o->maximum&1)) { *status=0xc0000022U;return 1; }
        if(!guest_access(p,a[2],8,UC_PROT_WRITE) || (a[4] && !guest_access(p,a[4],4,UC_PROT_WRITE))) {
            *status=NT_ACCESS_VIOLATION;return 1;
        }
        if(a[4] && a[4]<a[2]+8 && a[2]<a[4]+4) { *status=NT_INVALID_PARAMETER;return 1; }
        {
            uint8_t info[8]={0};int32_t count=1-(int32_t)o->recursion;
            memcpy(info,&count,4);info[4]=o->recursion && o->owner_tid==t->id;info[5]=!!o->abandoned;
            *status=check(uc,p,uc_mem_write(uc,a[2],info,8)) ? 0 : NT_ACCESS_VIOLATION;
            if(!*status && a[4])*status=kernel_put(uc,p,a[4],8,4);return 1;
        }
    case 0x89: *status=kernel_create_user_process(uc,p,a);return 1;
    case 0x26: // Only genuinely owned guest identities; never host PIDs.
        {
            uint64_t cid[2]={0};
            if(!guest_access(p,a[0],8,UC_PROT_WRITE) || !kernel_read(uc,p,a[3],cid,sizeof(cid))) {
                *status=NT_ACCESS_VIOLATION;return 1;
            }
            if(a[0]<a[3]+16 && a[3]<a[0]+8) { *status=NT_INVALID_PARAMETER;return 1; }
            if((*status=kernel_attributes(uc,p,a[2])))return 1;
            if((uint32_t)a[1]&~0x001fffffU) { *status=NT_NOT_IMPLEMENTED;return 1; }
            if(cid[0]>UINT32_MAX || cid[1] || (cid[0]!=kernel_pid(p) &&
               (!p->session || !pc_jf_session_process(p->session,(uint32_t)cid[0])))) { *status=0xc000000bU;return 1; }
            uint64_t handle=kernel_new_object(p,JF_OBJECT_PROCESS,0,(uint32_t)a[1]);
            if(handle)kernel_object(p,handle)->target_pid=(unsigned)cid[0];
            *status=handle ? kernel_put(uc,p,a[0],handle,8) : NT_NO_MEMORY;return 1;
        }
    case 0x19: // QueryInformationProcess through a real owned process handle.
        if((uint32_t)a[1]==3) { *status=wine_process_vm_counters(uc,p,a);return 1; }
        if((uint32_t)a[1]==36) { // ProcessCookie; pinned Wine supports the current-process pseudo handle only.
            if(a[0]!=UINT64_MAX) { *status=NT_INVALID_PARAMETER;return 1; }
            if(a[4] && !guest_access(p,a[4],4,UC_PROT_WRITE)) { *status=NT_ACCESS_VIOLATION;return 1; }
            if((uint32_t)a[3]!=4) {
                *status=a[4] ? kernel_put(uc,p,a[4],4,4) : 0;
                if(!*status)*status=0xc0000004U;return 1;
            }
            if(!guest_access(p,a[2],4,UC_PROT_WRITE)) { *status=NT_ACCESS_VIOLATION;return 1; }
            if(a[4] && a[4]<a[2]+4 && a[2]<a[4]+4) { *status=NT_INVALID_PARAMETER;return 1; }
            *status=kernel_put(uc,p,a[2],p->pointer_cookie,4);
            if(!*status && a[4])*status=kernel_put(uc,p,a[4],4,4);
            return 1;
        }
        if(a[0]==UINT64_MAX)return 0;
        o=kernel_object(p,a[0]);
        if(!o) { *status=NT_INVALID_HANDLE;return 1; }
        if(o->type!=JF_OBJECT_PROCESS) { *status=0xc0000024U;return 1; }
        if(!(o->maximum&0x1400U)) { *status=0xc0000022U;return 1; }
        {
            Process *target=kernel_process_target(p,a[0]);
            if(!target) { *status=NT_INVALID_HANDLE;return 1; }
            // Foreign addresses describe the target VM, but output is always
            // validated and written in the caller's VM.
            if((uint32_t)a[1]==0) {
                if(a[4] && !guest_access(p,a[4],4,UC_PROT_WRITE)) { *status=NT_ACCESS_VIOLATION;return 1; }
                if((uint32_t)a[3]!=48) { *status=a[4] ? kernel_put(uc,p,a[4],48,4) : 0; if(!*status)*status=0xc0000004U;return 1; }
                if(!guest_access(p,a[2],48,UC_PROT_WRITE)) { *status=NT_ACCESS_VIOLATION;return 1; }
                if(a[4] && a[4]<a[2]+48 && a[2]<a[4]+4) { *status=NT_INVALID_PARAMETER;return 1; }
                uint64_t info[6]={target->returned ? (uint32_t)target->return_value : NT_PENDING,
                    0x73000000ULL,1,8,kernel_pid(target),target->parent_process_id};
                *status=check(uc,p,uc_mem_write(uc,a[2],info,sizeof(info))) ?
                    (a[4] ? kernel_put(uc,p,a[4],48,4) : 0) : NT_ACCESS_VIOLATION;return 1;
            }
            uint64_t current[6];memcpy(current,a,sizeof(current));current[0]=UINT64_MAX;
            uc_err error=UC_ERR_OK;
            if(!pc_jf_environment_query_process(target->environment,uc,current,environment_access,p,status,&error))*status=NT_NOT_IMPLEMENTED;
            if(!check(uc,p,error))*status=NT_ACCESS_VIOLATION;
            return 1;
        }
    case 0x36:
        if((uint32_t)a[0]==3) { *status=kernel_time_of_day(uc,p,a);return 1; }
        if((uint32_t)a[0]!=5)return 0; // Other system classes keep their provider.
        *status=kernel_process_information(uc,p,a);return 1;
    case 0x85: *status=kernel_create_thread(uc,p,a);return 1;
    case 0x48: // NtCreateEvent(out, access, attributes, type, state)
    case 0x83: // NtCreateSemaphore(out, access, attributes, initial, maximum)
        if(!guest_access(p,a[0],8,UC_PROT_WRITE)) { *status=NT_ACCESS_VIOLATION;return 1; }
        if((*status=kernel_attributes(uc,p,a[2])))return 1;
        if((number==0x48 && (uint32_t)a[3]>1) ||
           (number==0x83 && ((int32_t)a[3]<0 || (int32_t)a[4]<=0 || (uint32_t)a[3]>(uint32_t)a[4]))) {
            *status=NT_INVALID_PARAMETER;return 1;
        }
        {
            uint64_t handle=kernel_new_object(p,number==0x48 ? ((uint32_t)a[3] ? JF_OBJECT_AUTO_EVENT : JF_OBJECT_MANUAL_EVENT) : JF_OBJECT_SEMAPHORE,
                number==0x48 ? !!(uint8_t)a[4] : (unsigned)a[3],number==0x48 ? 1 : (unsigned)a[4]);
            *status=handle ? kernel_put(uc,p,a[0],handle,8) : NT_NO_MEMORY;
        }
        return 1;
    case 0x0e:case 0xd7:case 0x0a: // set/reset event, release semaphore
        o=kernel_object(p,a[0]);
        if(!o) { *status=NT_INVALID_HANDLE;return 1; }
        if((number==0x0a && o->type!=JF_OBJECT_SEMAPHORE) ||
           (number!=0x0a && o->type!=JF_OBJECT_MANUAL_EVENT && o->type!=JF_OBJECT_AUTO_EVENT)) {
            *status=0xc0000024U;return 1;
        }
        {
            uint64_t previous_pointer=number==0x0a ? a[2] : a[1];
            if(previous_pointer && !guest_access(p,previous_pointer,4,UC_PROT_WRITE)) { *status=NT_ACCESS_VIOLATION;return 1; }
            if(number==0x0a && ((int32_t)a[1]<=0 || (uint32_t)a[1]>o->maximum-o->value)) {
                *status=(int32_t)a[1]<=0 ? NT_INVALID_PARAMETER : 0xc0000047U;return 1;
            }
            if(previous_pointer && (*status=kernel_put(uc,p,previous_pointer,o->value,4)))return 1;
            o->value=number==0x0a ? o->value+(unsigned)a[1] : number==0x0e;
            kernel_wake_waiters(uc,p);*status=0;return 1;
        }
    case 0x0f: // Handles from other providers retain their original dispatch.
        o=kernel_object(p,a[0]);if(!o)return 0;
        o->open=0;p->result->outstanding_kernel_handles--;*status=0;return 1;
    case 0x52:case 0xf5: // resume/suspend
        {
        Process *target=NULL;t=kernel_target_thread(p,a[0],&target);
        if(!t) { *status=NT_INVALID_HANDLE;return 1; }
        o=kernel_object(p,a[0]);
        if(target!=p && !(o->maximum&2U)) { *status=0xc0000022U;return 1; }
        if(t->state==JF_EXITED) { *status=0xc000004bU;return 1; }
        if(a[1] && (*status=kernel_put(uc,p,a[1],t->suspended,4)))return 1;
        if(number==0x52) { if(t->suspended)t->suspended--; }
        else { if(t->suspended==127) { *status=0xc000004aU;return 1; }t->suspended++; }
        if(t==&p->threads[p->current_thread] && t->suspended)p->yield_requested=1;
        if(target!=p && !t->suspended) {
            PCJitFreeProcess *owner=kernel_remote_owner(p,o);
            if(owner && owner->state==PC_JF_PROCESS_READY)owner->state=PC_JF_PROCESS_RUNNABLE;
        }
        *status=0;return 1;
        }
    case 0x53:
        t=kernel_thread(p,a[0]); // Foreign thread termination is explicitly unsupported.
        if(!t) { *status=NT_INVALID_HANDLE;return 1; }
        if(t->state!=JF_EXITED) {
            kernel_abandon_mutants(p,t);
            if(p->metal && pc_jf_metal_drain_thread(p->metal,t->teb)) {
                *status=NT_NOT_IMPLEMENTED;return 1;
            }
            t->state=JF_EXITED;t->exit_code=(uint32_t)a[1];
            p->last_thread_exit_code=t->exit_code;
            p->result->threads_exited++;
            if(t!=&p->threads[0])p->result->outstanding_threads--;
        }
        if(t==&p->threads[p->current_thread])p->yield_requested=1;
        *status=0;return 1;
    case 0x9a: // NtGetNextThread returns a new real handle for each live TEB.
        if(a[0]!=UINT64_MAX) { *status=NT_INVALID_HANDLE;return 1; }
        if((uint32_t)a[3] || (uint32_t)a[4])return 1;
        if(!guest_access(p,a[5],8,UC_PROT_WRITE)) { *status=NT_ACCESS_VIOLATION;return 1; }
        {
            unsigned start=0;
            if(a[1]) {
                JFThread *previous=kernel_thread(p,a[1]);
                if(!previous) { *status=NT_INVALID_HANDLE;return 1; }
                start=(unsigned)(previous-p->threads)+1;
            }
            for(unsigned i=start;i<p->thread_count;i++) {
                if(p->threads[i].state==JF_EXITED)continue;
                uint64_t handle=kernel_new_object(p,JF_OBJECT_THREAD,i,0);
                *status=handle ? kernel_put(uc,p,a[5],handle,8) : NT_NO_MEMORY;return 1;
            }
            *status=0x8000001aU;return 1; // STATUS_NO_MORE_ENTRIES
        }
    case 0x3f: // Checked caller output and genuinely owned target VM.
        if((*status=kernel_process_access(p,a[0],0x10)))return 1;
        if(a[3]>16*1024*1024ULL) { *status=NT_INVALID_PARAMETER;return 1; }
        {
        Process *target=kernel_process_target(p,a[0]);
        if(!target) { *status=NT_INVALID_HANDLE;return 1; }
        PCJitFreeProcess *target_owner=target==p ? NULL : pc_jf_session_process(p->session,kernel_pid(target));
        uc_engine *source=target_owner ? target_owner->uc : uc;
        if((a[4] && !guest_access(p,a[4],8,UC_PROT_WRITE)) ||
           (a[3] && (!guest_access(target,a[1],(size_t)a[3],UC_PROT_READ) || !guest_access(p,a[2],(size_t)a[3],UC_PROT_WRITE)))) {
            *status=NT_ACCESS_VIOLATION;return 1;
        }
        {
            uint8_t buffer[4096];uint64_t offset=0;
            // Overlap follows a snapshot-style copy, preserving unread bytes.
            int backward=target==p && a[2]>a[1] && a[2]-a[1]<a[3];
            while(offset<a[3]) {
                size_t bytes=a[3]-offset>sizeof(buffer) ? sizeof(buffer) : (size_t)(a[3]-offset);
                uint64_t at=backward ? a[3]-offset-bytes : offset;
                if(!check(uc,p,uc_mem_read(source,a[1]+at,buffer,bytes)) ||
                   !check(uc,p,uc_mem_write(uc,a[2]+at,buffer,bytes))) { *status=NT_ACCESS_VIOLATION;return 1; }
                offset+=bytes;
            }
            *status=a[4] ? kernel_put(uc,p,a[4],a[3],8) : 0;return 1;
        }
        }
    case 0x25: // ThreadBasicInformation and ThreadAmILastThread
        {
        Process *target=NULL;t=kernel_target_thread(p,a[0],&target);
        if(!t) { *status=NT_INVALID_HANDLE;return 1; }
        o=kernel_object(p,a[0]);
        if(target!=p && !(o->maximum&0x840U)) { *status=0xc0000022U;return 1; }
        if(a[1]!=0 && a[1]!=12)return 1;
        {
            size_t bytes=a[1] ? 4 : 48;
            if(a[4] && !guest_access(p,a[4],4,UC_PROT_WRITE)) { *status=NT_ACCESS_VIOLATION;return 1; }
            if(a[3]!=bytes) { *status=0xc0000004U;return 1; }
            if(!guest_access(p,a[2],bytes,UC_PROT_WRITE)) { *status=NT_ACCESS_VIOLATION;return 1; }
            uint64_t info[6]={t->state==JF_EXITED ? t->exit_code : NT_PENDING,t->teb,kernel_pid(target),t->id,1,0};
            if(a[1]) {
                unsigned live=0;for(unsigned i=0;i<target->thread_count;i++)live+=target->threads[i].state!=JF_EXITED;
                info[0]=live==1;
            }
            if(!check(uc,p,uc_mem_write(uc,a[2],info,bytes))) { *status=NT_ACCESS_VIOLATION;return 1; }
            *status=a[4] ? kernel_put(uc,p,a[4],bytes,4) : 0;
        }
        return 1;
        }
    case 0x0d: // ThreadZeroTlsCell clears the selected dynamic slot in all TEBs.
        if(a[0]!=UINT64_MAX-1) { *status=NT_INVALID_HANDLE;return 1; }
        if(a[1]!=10)return 1;
        if(a[3]!=4) { *status=0xc0000004U;return 1; }
        if(!kernel_read(uc,p,a[2],&result,4)) { *status=NT_ACCESS_VIOLATION;return 1; }
        if(result>=1088) { *status=NT_INVALID_PARAMETER;return 1; }
        for(unsigned i=0;i<p->thread_count;i++) {
            uint64_t addr=p->threads[i].teb+0x1480+8*result;
            if(result>=64) {
                uint64_t slots=0;
                if(!kernel_read(uc,p,p->threads[i].teb+0x1780,&slots,8)) { *status=NT_ACCESS_VIOLATION;return 1; }
                if(!slots)continue;
                addr=slots+8*(result-64);
            }
            if((*status=kernel_put(uc,p,addr,0,8)))return 1;
        }
        *status=0;return 1;
    case 0x04:
        if(a[1])return 1; // APC delivery is not implemented.
        *status=kernel_wait(uc,p,a,1,0,a[2],0);return 1;
    case 0x5b:
        if(a[3])return 1;
        if(!a[0] || a[0]>JF_WAIT_LIMIT || a[2]>1) { *status=NT_INVALID_PARAMETER;return 1; }
        {
            uint64_t handles[JF_WAIT_LIMIT];
            if(!kernel_read(uc,p,a[1],handles,(size_t)a[0]*8)) { *status=NT_ACCESS_VIOLATION;return 1; }
            *status=kernel_wait(uc,p,handles,(unsigned)a[0],!a[2],a[4],0);
        }
        return 1;
    case 0x64: // NtAlertMultipleThreadByThreadId, original Wine wake-all batches.
        {
            const unsigned maximum=256; // RtlWakeAddressAll's genuine batch size.
            unsigned count=(uint32_t)a[1];
            uint64_t ids[256];JFThread *targets[256];
            // The reserved arguments have no reviewed implementation. Larger
            // lists are a bounded unsupported case, not a truncated partial wake.
            if(a[2] || a[3] || count>maximum)return 1;
            if(!count) { *status=0;return 1; }
            size_t bytes=(size_t)count*sizeof(ids[0]);
            if(a[0]>UINT64_MAX-bytes || !kernel_read(uc,p,a[0],ids,bytes)) {
                *status=NT_ACCESS_VIOLATION;return 1;
            }
            // Snapshot and validate EVERY ID before changing any pending alert
            // or context. An invalid final ID must not wake earlier threads.
            for(unsigned i=0;i<count;i++) {
                targets[i]=kernel_alert_target(p,ids[i]);
                if(!targets[i]) { *status=0xc000000bU;return 1; }
            }
            for(unsigned i=0;i<count;i++)
                if((*status=kernel_deliver_alert(uc,p,targets[i])))return 1;
            *status=0;return 1;
        }
    case 0x67: // NtAlertThreadByThreadId: same retained alert as bulk delivery.
        t=kernel_alert_target(p,a[0]);
        *status=t ? kernel_deliver_alert(uc,p,t) : 0xc000000bU;return 1;
    case 0xff: // Original Wine RtlWaitOnAddress uses this NT park operation.
        if(!p->scheduler_active)return 1;
        if(t->alert_pending) { t->alert_pending=0;*status=0x101;return 1; }
        *status=wait_deadline(uc,p,a[1],&t->wait_deadline);if(*status)return 1;
        if(t->wait_deadline<=now_us()) { *status=NT_TIMEOUT;return 1; }
        t->state=JF_WAITING;t->wait_count=0;t->delay_only=0;t->alert_waiting=1;
        t->alert_address=a[0]; // Diagnostic address only, never dereferenced by the kernel.
        p->yield_requested=1;p->result->thread_waits++;*status=0;return 1;
    case 0x34:
        if(a[0])return 1;
        *status=kernel_wait(uc,p,NULL,0,0,a[1],1);return 1;
    case 0x46:
        p->yield_requested=1;*status=0;return 1;
    default: return 0;
    }
}
static uint32_t thread_step(uc_engine *uc,Process *p,uint32_t instructions,uint64_t *wake) {
    uint64_t now=now_us();
    if(wake)*wake=p->deadline;
    if(p->returned)return PC_JF_PROCESS_EXITED;
    if(p->result->status)return PC_JF_PROCESS_FAILED;
    if(!instructions || !p->scheduler_active || !p->thread_count || p->thread_count>JF_THREAD_LIMIT ||
       p->current_thread>=p->thread_count) {
        stop(uc,p,PC_JF_INPUT);return PC_JF_PROCESS_FAILED;
    }
    if(!now || now>=p->deadline) { stop(uc,p,PC_JF_BUDGET);return PC_JF_PROCESS_FAILED; }
    uint32_t notification_status=metal_notifications_poll(uc,p,now,wake);
    if(notification_status) {
#ifdef PC_JF_NT_TRACE
        fprintf(stderr,"[metal-listener-poll-error] pid=%u status=%x\n",kernel_pid(p),notification_status);
#endif
        stop(uc,p,PC_JF_INPUT);return PC_JF_PROCESS_FAILED;
    }
    for(unsigned i=0;i<p->thread_count;i++) {
        JFThread *t=&p->threads[i];if(t->state!=JF_WAITING)continue;
        if(t->metal_listener)continue; // A listener returns only after explicit destruction.
        uint32_t status=0;int ready=wait_ready(p,t,&status);
        if(!ready && now>=t->wait_deadline) { ready=1;status=t->delay_only ? 0 : NT_TIMEOUT; }
        if(ready) {
            uint64_t value=status;
            if(!check(uc,p,uc_context_reg_write(t->context,UC_X86_REG_RAX,&value)))return PC_JF_PROCESS_FAILED;
            t->state=JF_RUNNABLE;t->wait_count=0;t->alert_waiting=0;
        } else if(wake && t->wait_deadline<*wake)*wake=t->wait_deadline;
    }
    unsigned next=p->thread_count;
    for(unsigned j=1;j<=p->thread_count;j++) {
        unsigned index=(p->current_thread+j)%p->thread_count;
        if(p->threads[index].state==JF_RUNNABLE && !p->threads[index].suspended) { next=index;break; }
    }
    if(next==p->thread_count) {
        JFThread *main=&p->threads[0];
        if(main->state==JF_EXITED && (!p->wine_loader_entry || !p->result->outstanding_threads)) {
            p->returned=1;p->return_value=p->wine_loader_entry ? p->last_thread_exit_code : main->exit_code;
            return PC_JF_PROCESS_EXITED;
        }
        return PC_JF_PROCESS_BLOCKED;
    }
    p->current_thread=next;p->yield_requested=0;p->slice_nt_start=p->result->nt_syscall_calls;
    JFThread *t=&p->threads[next];
    if(!check(uc,p,uc_context_restore(uc,t->context)) ||
       !check(uc,p,pc_jf_memory_select_thread(p->memory,t->teb)))return PC_JF_PROCESS_FAILED;
    if(p->wine_loader_entry && !wine_refresh_shared_time(uc,p))return PC_JF_PROCESS_FAILED;
    p->result->thread_context_switches++;
    uint64_t ip=0;
    if(!read_reg(uc,p,UC_X86_REG_RIP,&ip))return PC_JF_PROCESS_FAILED;
    // A slice owns only this engine. Other guest processes may run before its
    // next restore; saved contexts and providers stay valid until destruction.
    p->memory_fault_pending=0;
#ifdef PC_BLINK_OPCODE_HISTOGRAM
    PCBlinkExecutionStats before_slice;
    int counted=!uc_blink_execution_stats(uc,&before_slice);
#endif
    uc_err error=uc_emu_start(uc,ip,UINT64_MAX,p->deadline-now,instructions);
#ifdef PC_BLINK_OPCODE_HISTOGRAM
    PCBlinkExecutionStats after_slice;
    if(counted && !uc_blink_execution_stats(uc,&after_slice))
        t->retired+=after_slice.retired_instructions-before_slice.retired_instructions;
#endif
    if(error && wine_dispatch_hardware_exception(uc,p,error))error=UC_ERR_OK;
    if(!check(uc,p,error) ||
       !check(uc,p,uc_context_save(uc,t->context)))return PC_JF_PROCESS_FAILED;
    return p->returned ? PC_JF_PROCESS_EXITED : PC_JF_PROCESS_RUNNABLE;
}
static int thread_run(uc_engine *uc,Process *p,uint64_t address) {
    JFThread *main=&p->threads[0];
    main->state=JF_RUNNABLE;
    if(!write_reg(uc,p,UC_X86_REG_RIP,address) || !check(uc,p,uc_context_save(uc,main->context)))return 0;
    uint64_t slices=0;
    while(!p->returned && !p->result->status) {
        if(slices>=20000) { stop(uc,p,PC_JF_BUDGET);break; }
        uint64_t wake=p->deadline;
        uint32_t state=thread_step(uc,p,20000,&wake);
        if(state==PC_JF_PROCESS_FAILED)break;
        if(state==PC_JF_PROCESS_BLOCKED) {
            uint64_t now=now_us(),delay=wake>now ? wake-now : 1;
            if(delay>1000)delay=1000;
            struct timespec duration={0,(long)(delay*1000)};nanosleep(&duration,NULL);continue;
        }
        slices++;
#ifdef PC_JF_NT_TRACE
        if(!(slices&31U)) {
            uint64_t ip=0;uc_reg_read(uc,UC_X86_REG_RIP,&ip);
            fprintf(stderr,"[nt-progress] slices=%llu thread=%u ip=%llx calls=%u remainingMs=%llu\n",
                (unsigned long long)slices,p->current_thread,(unsigned long long)ip,p->result->nt_syscall_calls,
                (unsigned long long)((p->deadline>now_us() ? p->deadline-now_us() : 0)/1000));
        }
#endif
    }
    p->current_thread=0;
    if(!check(uc,p,uc_context_restore(uc,main->context)) ||
       !check(uc,p,pc_jf_memory_select_thread(p->memory,TEB)))return 0;
    return !p->result->status;
}
