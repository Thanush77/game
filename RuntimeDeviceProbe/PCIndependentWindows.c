// SPDX-License-Identifier: GPL-2.0-or-later
#include "PCIndependentWindows.h"
#include "IndependentWindowsAPI.h"
#include <config-host.h>
#include <unicorn/unicorn.h>
#include <errno.h>
#include <string.h>
#include <time.h>
#ifdef __APPLE__
#include <sys/sysctl.h>
#include <unistd.h>
#endif

#if !defined(CONFIG_TCG_INTERPRETER) || CONFIG_TCG_INTERPRETER != 1
#error The independent Windows backend requires the reviewed TCI interpreter.
#endif

#define PAGE 4096ULL
#define STACK 0x70000000ULL
#define STACK_SIZE (1024*1024ULL)
#define GATES 0x71000000ULL
#define GATE_SIZE 0x4000ULL
#define RETURN_GATE (GATES+0x1fe0)
#define CALLBACK_GATE (GATES+0x1ff0)
#define THREAD_RETURN_GATE (GATES+0x1fd0)
#define TLS_RETURN_GATE (GATES+0x1fc0)
#define SCRATCH 0x72000000ULL
#define SCRATCH_SIZE 0x4000ULL
#define MAX_DEPTH 8
#define MAX_THREADS 16
#define MAX_EVENTS 32
#define TLS_SLOTS 64
#define TEB_FIRST 0x72400000ULL
#define TEB_SIZE 0x4000ULL
#define WORKER_STACK_FIRST 0x78000000ULL
#define THREAD_HANDLE_FIRST 0xe200ULL
#define EVENT_HANDLE_FIRST 0xe300ULL
#define QUANTUM_BYTES 32768ULL
#define STATIC_TLS_FIRST 0x74000000ULL
#define STATIC_TLS_LIMIT (1024*1024ULL)

typedef struct {
    uc_context *context;
    uint64_t stack, teb, wake_at, wait_handle;
    uint64_t tls[TLS_SLOTS];
    uint32_t id, suspend_count, exit_code;
    int used, closed, exited, sleeping, waiting, memory_released;
    unsigned depth;
    uc_context *callbacks[MAX_DEPTH];
    uint64_t callback_return_sp[MAX_DEPTH];
    uint64_t static_tls, static_tls_size, tls_return_sp;
    uc_context *tls_resume;
    unsigned tls_phase, tls_next;
    int tls_active, pending_exit;
    uint32_t pending_exit_code;
} GuestThread;
typedef struct { int used, closed, manual, signaled; } GuestEvent;

int pc_independent_debugger_attached(void) {
#ifdef __APPLE__
    struct kinfo_proc info; memset(&info,0,sizeof(info));
    int mib[4]={CTL_KERN,KERN_PROC,KERN_PROC_PID,getpid()}; size_t bytes=sizeof(info);
    if (sysctl(mib,4,&info,&bytes,NULL,0) || bytes!=sizeof(info)) return -1;
    return (info.kp_proc.p_flag&P_TRACED) ? 1 : 0;
#else
    return -1;
#endif
}

typedef struct {
    uc_engine *uc;
    const PCIWImage *image;
    const PCIWProvider *provider;
    PCIWResult *result;
    uint64_t started, deadline, charged, budget;
    uint64_t sp, target, args[12];
    uint32_t event, function;
    GuestThread threads[MAX_THREADS];
    GuestEvent events[MAX_EVENTS];
    uint8_t tls_used[TLS_SLOTS];
    unsigned current, thread_count, event_count;
    uint64_t slice_bytes;
    uc_context *blank_context;
    unsigned tls_owner;
    PCIWAPI *api;
} Machine;

static GuestThread *current_thread(Machine *m) { return &m->threads[m->current]; }
static int stack_access(Machine *m,uint64_t address,size_t length) {
    GuestThread *t=current_thread(m);
    return address>=t->stack && length<=STACK_SIZE && address-t->stack<=STACK_SIZE-length;
}

static uint64_t monotonic_us(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) return 0;
    return (uint64_t)t.tv_sec*1000000ULL+(uint64_t)t.tv_nsec/1000;
}
static int in_range(uint64_t address, size_t length, uint64_t start, uint64_t bytes) {
    return address >= start && length <= bytes && address-start <= bytes-length;
}
static int memory_access(void *context, uint64_t address, size_t length, uint32_t permissions) {
    Machine *m=context;
    if (!length) return 0;
    if (!(permissions&PCIW_ACCESS_EXECUTE)) {
        if (in_range(address,length,SCRATCH,SCRATCH_SIZE)) return 1;
        for (unsigned i=0;i<m->thread_count;i++) {
            GuestThread *t=&m->threads[i];
            if (t->used && !t->exited && (in_range(address,length,t->stack,STACK_SIZE) ||
                           in_range(address,length,t->teb,TEB_SIZE) ||
                           (t->static_tls_size && in_range(address,length,t->static_tls,t->static_tls_size)))) return 1;
        }
        if (permissions==PCIW_ACCESS_READ && in_range(address,length,m->image->base,PAGE)) return 1;
    }
    for (size_t i=0;i<m->image->section_count;i++) {
        PCIWSection s=m->image->sections[i];
        if ((s.protection&permissions)==permissions &&
            in_range(address,length,m->image->base+s.offset,s.size)) return 1;
    }
    return 0;
}
static int guest_read(void *context,uint64_t address,void *data,size_t bytes) {
    Machine *m=context;
    return memory_access(m,address,bytes,PCIW_ACCESS_READ) && uc_mem_read(m->uc,address,data,bytes)==UC_ERR_OK;
}
static int guest_write(void *context,uint64_t address,const void *data,size_t bytes) {
    Machine *m=context;
    return memory_access(m,address,bytes,PCIW_ACCESS_WRITE) && uc_mem_write(m->uc,address,data,bytes)==UC_ERR_OK;
}
static void fail(Machine *m,int status,uc_err error) {
    if (!m->result->status) { m->result->status=status; m->result->engine_error=(int32_t)error; }
    if (m->uc) { uc_reg_read(m->uc,UC_X86_REG_RIP,&m->result->fault_pc); uc_emu_stop(m->uc); }
}
static int checked(Machine *m,uc_err error) {
    if (error==UC_ERR_OK) return 1;
    fail(m,PCIW_ENGINE,error); return 0;
}
static int read_reg(Machine *m,int reg,uint64_t *value) { return checked(m,uc_reg_read(m->uc,reg,value)); }
static int write_reg(Machine *m,int reg,uint64_t value) { return checked(m,uc_reg_write(m->uc,reg,&value)); }
static bool fault(uc_engine *uc,uc_mem_type type,uint64_t address,int size,int64_t value,void *context) {
    (void)uc;(void)type;(void)size;(void)value;
    Machine *m=context; m->result->fault_address=address; fail(m,PCIW_GUEST_FAULT,UC_ERR_OK); return false;
}
static void block(uc_engine *uc,uint64_t address,uint32_t size,void *context) {
    (void)uc;(void)address;
    Machine *m=context;
    // Charging translated block bytes is a conservative instruction bound:
    // every x64 instruction has at least one byte. It avoids a per-instruction
    // native callback and may stop a program earlier than the requested limit.
    if (size>m->budget-m->charged || monotonic_us()>=m->deadline) {
        fail(m,PCIW_BUDGET,UC_ERR_OK); return;
    }
    m->charged+=size;
    m->slice_bytes+=size;
    if (m->thread_count>1 && m->slice_bytes>=QUANTUM_BYTES) {
        m->event=4; uc_emu_stop(m->uc);
    }
}
static void gate(uc_engine *uc,uint64_t address,uint32_t size,void *context) {
    (void)size;
    Machine *m=context;
    GuestThread *thread=current_thread(m);
    if (address==RETURN_GATE) { m->event=3; uc_emu_stop(uc); return; }
    if (address==THREAD_RETURN_GATE) { m->event=5; uc_emu_stop(uc); return; }
    if (address==TLS_RETURN_GATE) {
        uint64_t sp=0;
        if (!thread->tls_active || m->tls_owner!=m->current || !read_reg(m,UC_X86_REG_RSP,&sp) ||
            sp!=thread->tls_return_sp) { fail(m,PCIW_ABI,UC_ERR_OK); return; }
        m->event=6; uc_emu_stop(uc); return;
    }
    if (address==CALLBACK_GATE) {
        uint64_t sp=0;
        if (!thread->depth || !read_reg(m,UC_X86_REG_RSP,&sp) ||
            sp!=thread->callback_return_sp[thread->depth-1]) { fail(m,PCIW_ABI,UC_ERR_OK); return; }
        m->event=2; uc_emu_stop(uc); return;
    }
    if (address<GATES+16 || (address-GATES)%16 || address>GATES+PCIW_FUNCTION_LAST*16) {
        fail(m,PCIW_ABI,UC_ERR_OK); return;
    }
    m->function=(uint32_t)((address-GATES)/16);
    int arity=pc_independent_api_arity(m->function);
    if (arity<0 || arity>12 || !read_reg(m,UC_X86_REG_RSP,&m->sp) || (m->sp&15)!=8 ||
        !stack_access(m,m->sp,40+(arity>4 ? (size_t)(arity-4)*8 : 0))) {
        fail(m,PCIW_ABI,UC_ERR_OK); return;
    }
    if (!guest_read(m,m->sp,&m->target,8) ||
        !(m->target==CALLBACK_GATE || m->target==RETURN_GATE || m->target==THREAD_RETURN_GATE ||
          (thread->tls_active && m->target==TLS_RETURN_GATE) || memory_access(m,m->target,1,PCIW_ACCESS_EXECUTE))) {
        fail(m,PCIW_ABI,UC_ERR_OK); return;
    }
    memset(m->args,0,sizeof(m->args));
    const int registers[]={UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_R8,UC_X86_REG_R9};
    for (int i=0;i<arity && i<4;i++) if (!read_reg(m,registers[i],&m->args[i])) return;
    for (int i=4;i<arity;i++) if (!guest_read(m,m->sp+40+(i-4)*8,&m->args[i],8)) {
        fail(m,PCIW_GUEST_FAULT,UC_ERR_OK); return;
    }
    m->event=1; uc_emu_stop(uc);
}
static int host_present(void *context,uint32_t width,uint32_t height,uint32_t stride,
                        const uint8_t *bytes,size_t length) {
    Machine *m=context;
    if (!m->provider->present || !m->provider->present(m->provider->context,width,height,stride,bytes,length)) return 0;
    if (!m->result->first_frame_us) m->result->first_frame_us=monotonic_us()-m->started;
    return 1;
}
static int host_input(void *context,PCIWMessage *message) {
    Machine *m=context;
    return m->provider->poll_input ? m->provider->poll_input(m->provider->context,message) : 0;
}
static int host_console(void *context,const uint8_t *bytes,size_t length) {
    Machine *m=context;
    return m->provider->console_write && m->provider->console_write(m->provider->context,bytes,length);
}
static int finish_call(Machine *m,uint64_t value) {
    uint64_t sp=0,target=0;
    if (!read_reg(m,UC_X86_REG_RSP,&sp) || !guest_read(m,sp,&target,8) ||
        !(target==CALLBACK_GATE || target==RETURN_GATE || target==THREAD_RETURN_GATE ||
          (current_thread(m)->tls_active && target==TLS_RETURN_GATE) || memory_access(m,target,1,PCIW_ACCESS_EXECUTE))) {
        fail(m,PCIW_ABI,UC_ERR_OK); return 0;
    }
    return write_reg(m,UC_X86_REG_RAX,value) && write_reg(m,UC_X86_REG_RSP,sp+8) && write_reg(m,UC_X86_REG_RIP,target);
}
static int callback(Machine *m,const PCIWAPIReply *reply) {
    GuestThread *t=current_thread(m);
    uint64_t sp=0;
    if (t->depth==MAX_DEPTH || !memory_access(m,reply->callback,1,PCIW_ACCESS_EXECUTE) ||
        !read_reg(m,UC_X86_REG_RSP,&sp) || sp<t->stack+512) { fail(m,PCIW_ABI,UC_ERR_OK); return 0; }
    uc_context *saved=NULL;
    if (!checked(m,uc_context_alloc(m->uc,&saved))) return 0;
    if (!checked(m,uc_context_save(m->uc,saved))) { uc_context_free(saved); return 0; }
    t->callbacks[t->depth++]=saved;
    const uint64_t callback_sp=((sp-256)&~15ULL)-8;
    t->callback_return_sp[t->depth-1]=callback_sp+8;
    const uint64_t return_address=CALLBACK_GATE;
    if (!guest_write(m,callback_sp,&return_address,8)) { fail(m,PCIW_GUEST_FAULT,UC_ERR_OK); return 0; }
    const int registers[]={UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_R8,UC_X86_REG_R9};
    for (unsigned i=0;i<4;i++) if (!write_reg(m,registers[i],reply->callback_args[i])) return 0;
    return write_reg(m,UC_X86_REG_RSP,callback_sp) && write_reg(m,UC_X86_REG_RIP,reply->callback);
}

// The serialized interpreter has independent full CPU contexts. Preemption
// makes a spinning guest worker yield even if it never calls a Windows API.
// No native guest instructions, host thread impersonation or success stubs.
static GuestThread *thread_handle(Machine *m,uint64_t h,int allow_closed) {
    if (h<THREAD_HANDLE_FIRST || (h-THREAD_HANDLE_FIRST)%4) return NULL;
    uint64_t index=(h-THREAD_HANDLE_FIRST)/4;
    if (!index || index>=m->thread_count) return NULL;
    GuestThread *t=&m->threads[index];
    return t->used && (allow_closed || !t->closed) ? t : NULL;
}
static GuestEvent *event_handle(Machine *m,uint64_t h,int allow_closed) {
    if (h<EVENT_HANDLE_FIRST || (h-EVENT_HANDLE_FIRST)%4) return NULL;
    uint64_t index=(h-EVENT_HANDLE_FIRST)/4;
    if (index>=m->event_count) return NULL;
    GuestEvent *e=&m->events[index];
    return e->used && (allow_closed || !e->closed) ? e : NULL;
}
static int object_signaled(Machine *m,uint64_t handle,int consume) {
    GuestThread *t=thread_handle(m,handle,1);
    if (t) return t->exited;
    GuestEvent *e=event_handle(m,handle,1);
    if (!e || !e->signaled) return 0;
    if (consume && !e->manual) e->signaled=0;
    return 1;
}
static void wake_waiters(Machine *m) {
    uint64_t now=monotonic_us();
    for (unsigned step=1;step<=m->thread_count;step++) {
        unsigned i=(m->current+step)%m->thread_count;
        GuestThread *t=&m->threads[i];
        if (t->exited) continue;
        if (t->sleeping && now>=t->wake_at) t->sleeping=0;
        if (!t->waiting) continue;
        uint64_t value=0;
        if (object_signaled(m,t->wait_handle,1)) m->result->wait_completions++;
        else if (now>=t->wake_at) { value=258; m->result->wait_timeouts++; }
        else continue;
        t->waiting=0;
        if (!checked(m,uc_context_reg_write(t->context,UC_X86_REG_RAX,&value))) return;
    }
}
static int kernel_error(Machine *m,PCIWAPIReply *reply,uint32_t error,uint64_t value) {
    memset(reply,0,sizeof(*reply)); reply->value=value;
    if (!guest_write(m,current_thread(m)->teb+0x68,&error,4)) {
        reply->action=PCIW_API_ERROR; reply->status=PCIW_GUEST_FAULT; return 0;
    }
    return 1;
}
static int initialize_thread(Machine *m,GuestThread *t,unsigned index,uint64_t entry,uint64_t argument) {
    t->stack=index ? WORKER_STACK_FIRST+(uint64_t)(index-1)*2*STACK_SIZE : STACK;
    t->teb=TEB_FIRST+(uint64_t)index*65536; t->id=index+2;
    if (!checked(m,uc_mem_map(m->uc,t->stack,STACK_SIZE,UC_PROT_READ|UC_PROT_WRITE)) ||
        !checked(m,uc_mem_map(m->uc,t->teb,TEB_SIZE,UC_PROT_READ|UC_PROT_WRITE))) return 0;
    uint64_t stack_base=t->stack+STACK_SIZE, stack_limit=t->stack, self=t->teb, id=t->id, process=1;
    if (!checked(m,uc_mem_write(m->uc,t->teb+0x08,&stack_base,8)) ||
        !checked(m,uc_mem_write(m->uc,t->teb+0x10,&stack_limit,8)) ||
        !checked(m,uc_mem_write(m->uc,t->teb+0x30,&self,8)) ||
        !checked(m,uc_mem_write(m->uc,t->teb+0x40,&process,8)) ||
        !checked(m,uc_mem_write(m->uc,t->teb+0x48,&id,8))) return 0;
    if (m->image->static_tls) {
        const PCIWStaticTLS *tls=m->image->static_tls;
        uint64_t bytes=(uint64_t)tls->template_bytes+tls->zero_fill_bytes;
        t->static_tls=STATIC_TLS_FIRST+(uint64_t)index*2*STATIC_TLS_LIMIT;
        t->static_tls_size=(bytes+PAGE-1)&~(PAGE-1); if (!t->static_tls_size) t->static_tls_size=PAGE;
        const uint64_t vector=t->teb+0x1800;
        if (!checked(m,uc_mem_map(m->uc,t->static_tls,t->static_tls_size,UC_PROT_READ|UC_PROT_WRITE)) ||
            !checked(m,uc_mem_write(m->uc,t->teb+0x58,&vector,8)) ||
            !checked(m,uc_mem_write(m->uc,vector,&t->static_tls,8)) ||
            (tls->template_bytes && !checked(m,uc_mem_write(m->uc,t->static_tls,
                m->image->bytes+tls->template_rva,tls->template_bytes)))) return 0;
        m->result->tls_initializations++;
        if (tls->callback_count) t->tls_phase=(index ? 2U : 1U)+1; // encoded reason+1
    }
    const uint64_t sp=stack_base-40, sentinel=index ? THREAD_RETURN_GATE : RETURN_GATE;
    uc_context *caller=NULL;
    if (!checked(m,uc_context_alloc(m->uc,&caller))) return 0;
    int ok=checked(m,uc_context_save(m->uc,caller)) &&
        checked(m,uc_context_restore(m->uc,m->blank_context)) &&
        write_reg(m,UC_X86_REG_RSP,sp) && write_reg(m,UC_X86_REG_RIP,entry) &&
        write_reg(m,UC_X86_REG_RCX,argument) && write_reg(m,UC_X86_REG_GS_BASE,t->teb) &&
        checked(m,uc_mem_write(m->uc,sp,&sentinel,8)) &&
        checked(m,uc_context_alloc(m->uc,&t->context)) &&
        checked(m,uc_context_save(m->uc,t->context));
    if (!checked(m,uc_context_restore(m->uc,caller))) ok=0;
    uc_context_free(caller); t->used=ok; return ok;
}
static int kernel_call(void *context,uint32_t function,const uint64_t a[12],PCIWAPIReply *reply) {
    Machine *m=context; GuestThread *self=current_thread(m);
    memset(reply,0,sizeof(*reply));
    GuestThread *t=thread_handle(m,a[0],0);
    GuestEvent *e=event_handle(m,a[0],0);
    switch (function) {
    case PCIW_CREATE_THREAD: {
        // Default non-inherited security, at most sixteen total threads.
        // Guard-page growth, remote threads and alternate security are absent.
        uint32_t flags=(uint32_t)a[4];
        if (a[0] || (flags&~0x10004U)) return kernel_error(m,reply,50,0);
        if (a[1]>STACK_SIZE || m->thread_count==MAX_THREADS) return kernel_error(m,reply,8,0);
        if (a[5] && !memory_access(m,a[5],4,PCIW_ACCESS_WRITE)) return kernel_error(m,reply,998,0);
        unsigned index=m->thread_count;
        t=&m->threads[index];
        if (!initialize_thread(m,t,index,a[2],a[3])) return 0;
        t->suspend_count=(flags&4) ? 1 : 0;
        m->thread_count++; m->result->threads_created++;
        if (a[5] && !guest_write(m,a[5],&t->id,4)) { fail(m,PCIW_GUEST_FAULT,UC_ERR_OK); return 0; }
        reply->value=THREAD_HANDLE_FIRST+index*4; return 1;
    }
    case PCIW_GET_CURRENT_THREAD_ID: reply->value=self->id; return 1;
    case PCIW_EXIT_THREAD:
        if (self->depth) { reply->action=PCIW_API_ERROR; reply->status=PCIW_UNSUPPORTED; return 0; }
        reply->action=PCIW_API_THREAD_EXIT; reply->exit_code=(uint32_t)a[0]; return 1;
    case PCIW_RESUME_THREAD:
    case PCIW_SUSPEND_THREAD:
        if (!t || t->exited) return kernel_error(m,reply,6,UINT32_MAX);
        reply->value=t->suspend_count;
        if (function==PCIW_RESUME_THREAD) { if (t->suspend_count) t->suspend_count--; }
        else if (t->suspend_count>=127) return kernel_error(m,reply,87,UINT32_MAX);
        else t->suspend_count++;
        return 1;
    case PCIW_WAIT_FOR_SINGLE_OBJECT:
        if (!t && !e) return kernel_error(m,reply,6,UINT32_MAX);
        if (object_signaled(m,a[0],1)) { m->result->wait_completions++; return 1; }
        if (!(uint32_t)a[1]) { reply->value=258; m->result->wait_timeouts++; return 1; }
        reply->action=PCIW_API_WAIT; reply->value=a[0]; reply->sleep_ms=(uint32_t)a[1]; return 1;
    case PCIW_GET_EXIT_CODE_THREAD: {
        if (!t) return kernel_error(m,reply,6,0);
        uint32_t code=t->exited ? t->exit_code : 259;
        if (!guest_write(m,a[1],&code,4)) return kernel_error(m,reply,998,0);
        reply->value=1; return 1;
    }
    case PCIW_CLOSE_HANDLE:
        if (!t && !e) return kernel_error(m,reply,6,0);
        if (t) t->closed=1; else e->closed=1;
        reply->value=1; return 1;
    case PCIW_CREATE_EVENT_W:
        if (a[0] || a[3]) return kernel_error(m,reply,50,0); // Unnamed, non-inherited events only.
        if (m->event_count==MAX_EVENTS) return kernel_error(m,reply,8,0);
        e=&m->events[m->event_count]; e->used=1; e->manual=(uint32_t)a[1]!=0; e->signaled=(uint32_t)a[2]!=0;
        reply->value=EVENT_HANDLE_FIRST+m->event_count++*4; return 1;
    case PCIW_SET_EVENT:
    case PCIW_RESET_EVENT:
        if (!e) return kernel_error(m,reply,6,0);
        e->signaled=function==PCIW_SET_EVENT;
        // Assign a signaled event to an already-waiting thread now. A caller's
        // immediate ResetEvent must not revoke a wait that already completed.
        if (e->signaled) wake_waiters(m);
        reply->value=1; return !m->result->status;
    case PCIW_TLS_ALLOC:
        for (unsigned i=0;i<TLS_SLOTS;i++) if (!m->tls_used[i]) {
            m->tls_used[i]=1;
            const uint64_t zero=0;
            for (unsigned j=0;j<m->thread_count;j++) {
                m->threads[j].tls[i]=0;
                if (!m->threads[j].exited && !checked(m,uc_mem_write(m->uc,m->threads[j].teb+0x1480+i*8,&zero,8))) return 0;
            }
            reply->value=i; return 1;
        }
        return kernel_error(m,reply,8,UINT32_MAX);
    case PCIW_TLS_FREE:
    case PCIW_TLS_GET_VALUE:
    case PCIW_TLS_SET_VALUE: {
        uint32_t index=(uint32_t)a[0];
        if (index>=TLS_SLOTS || !m->tls_used[index]) return kernel_error(m,reply,87,0);
        if (function==PCIW_TLS_FREE) { m->tls_used[index]=0; reply->value=1; }
        else if (function==PCIW_TLS_SET_VALUE) {
            self->tls[index]=a[1];
            if (!guest_write(m,self->teb+0x1480+index*8,&a[1],8)) { fail(m,PCIW_GUEST_FAULT,UC_ERR_OK); return 0; }
            reply->value=1;
        } else {
            if (!guest_read(m,self->teb+0x1480+index*8,&self->tls[index],8)) { fail(m,PCIW_GUEST_FAULT,UC_ERR_OK); return 0; }
            return kernel_error(m,reply,0,self->tls[index]); // TlsGetValue clears LastError on success.
        }
        return 1;
    }
    default: reply->action=PCIW_API_ERROR; reply->status=PCIW_UNSUPPORTED; return 0;
    }
}
static int finish_thread_exit(Machine *m,int *exited) {
    GuestThread *t=current_thread(m);
    if (t->pending_exit==2) { m->result->exit_code=t->pending_exit_code; *exited=1; }
    else if (t->pending_exit==1) {
        t->exited=1; t->exit_code=t->pending_exit_code; m->result->threads_exited++;
    }
    t->pending_exit=0; return 1;
}
static int call_tls_callback(Machine *m) {
    GuestThread *t=current_thread(m);
    uint64_t sp=0;
    if (!read_reg(m,UC_X86_REG_RSP,&sp) || sp<t->stack+512) { fail(m,PCIW_ABI,UC_ERR_OK); return 0; }
    uint64_t callback_sp=((sp-256)&~15ULL)-8, sentinel=TLS_RETURN_GATE;
    t->tls_return_sp=callback_sp+8;
    if (!guest_write(m,callback_sp,&sentinel,8)) { fail(m,PCIW_GUEST_FAULT,UC_ERR_OK); return 0; }
    m->result->tls_callbacks++;
    return write_reg(m,UC_X86_REG_RSP,callback_sp) &&
        write_reg(m,UC_X86_REG_RCX,m->image->base) &&
        write_reg(m,UC_X86_REG_RDX,t->tls_phase-1) && write_reg(m,UC_X86_REG_R8,0) &&
        write_reg(m,UC_X86_REG_RIP,m->image->base+m->image->static_tls->callback_rvas[t->tls_next]);
}
static int start_tls(Machine *m) {
    GuestThread *t=current_thread(m);
    if (!t->tls_phase || t->tls_active) return 1;
    if (m->tls_owner!=MAX_THREADS) { fail(m,PCIW_ABI,UC_ERR_OK); return 0; }
    if (!checked(m,uc_context_alloc(m->uc,&t->tls_resume)) ||
        !checked(m,uc_context_save(m->uc,t->tls_resume))) return 0;
    t->tls_active=1; t->tls_next=0; m->tls_owner=m->current;
    return call_tls_callback(m);
}
static int complete_tls(Machine *m,int *exited) {
    GuestThread *t=current_thread(m);
    if (++t->tls_next<m->image->static_tls->callback_count) {
        if (!checked(m,uc_context_restore(m->uc,t->tls_resume))) return 0;
        return call_tls_callback(m);
    }
    if (!checked(m,uc_context_restore(m->uc,t->tls_resume))) return 0;
    uc_context_free(t->tls_resume); t->tls_resume=NULL;
    t->tls_active=0; t->tls_phase=0; m->tls_owner=MAX_THREADS;
    return finish_thread_exit(m,exited);
}
static int request_exit(Machine *m,int process,uint32_t code,int *exited) {
    GuestThread *t=current_thread(m);
    // Recursive termination from a loader callback is outside this bounded
    // loader. Preserve a visible unsupported result instead of hiding it.
    if (t->tls_active || t->depth) { fail(m,PCIW_UNSUPPORTED,UC_ERR_OK); return 0; }
    if (process) {
        if (m->tls_owner!=MAX_THREADS) { fail(m,PCIW_UNSUPPORTED,UC_ERR_OK); return 0; }
        // ExitProcess terminates other threads without THREAD_DETACH before
        // the calling thread delivers PROCESS_DETACH.
        for (unsigned i=0;i<m->thread_count;i++) if (i!=m->current && !m->threads[i].exited) {
            m->threads[i].exited=1; m->threads[i].exit_code=code; m->result->threads_exited++;
        }
    }
    t->pending_exit=process ? 2 : 1; t->pending_exit_code=code;
    if (m->image->static_tls && m->image->static_tls->callback_count) t->tls_phase=(process ? 0U : 3U)+1;
    else return finish_thread_exit(m,exited);
    if (m->tls_owner==MAX_THREADS) return start_tls(m);
    return 1; // loader callbacks serialize; this thread waits for the owner.
}
static int select_next(Machine *m,int *exited) {
    GuestThread *old=current_thread(m);
    if (!checked(m,uc_context_save(m->uc,old->context))) return 0;
    if (old->exited && !old->memory_released) {
        if (!checked(m,uc_mem_unmap(m->uc,old->stack,STACK_SIZE)) ||
            !checked(m,uc_mem_unmap(m->uc,old->teb,TEB_SIZE)) ||
            (old->static_tls_size && !checked(m,uc_mem_unmap(m->uc,old->static_tls,old->static_tls_size)))) return 0;
        old->memory_released=1; // The signaled kernel object survives its stack.
    }
    for (;;) {
        wake_waiters(m);
        if (m->result->status) return 0;
        unsigned alive=0; uint64_t wake=m->deadline;
        for (unsigned step=1;step<=m->thread_count;step++) {
            unsigned i=(m->current+step)%m->thread_count;
            GuestThread *t=&m->threads[i];
            if (t->exited) continue;
            alive++;
            if (t->sleeping || t->waiting) { if (t->wake_at<wake) wake=t->wake_at; continue; }
            if (t->suspend_count) continue;
            if (t->tls_phase && !t->tls_active && m->tls_owner!=MAX_THREADS) continue;
            if (i!=m->current) m->result->thread_switches++;
            m->current=i; m->slice_bytes=0;
            if (!checked(m,uc_context_restore(m->uc,t->context)) ||
                !pc_independent_api_select_thread(m->api,t->teb+0x68)) {
                fail(m,PCIW_GUEST_FAULT,UC_ERR_OK); return 0;
            }
            return start_tls(m);
        }
        if (!alive) { *exited=1; m->result->exit_code=old->exit_code; return 1; }
        uint64_t now=monotonic_us();
        if (now>=m->deadline) { fail(m,PCIW_BUDGET,UC_ERR_OK); return 0; }
        uint64_t delay=wake>now ? wake-now : 1;
        if (delay>20000) delay=20000;
        struct timespec interval={0,(long)delay*1000};
        if (nanosleep(&interval,NULL) && errno!=EINTR) { fail(m,PCIW_HOST,UC_ERR_OK); return 0; }
    }
}
static int handle_reply(Machine *m,const PCIWAPIReply *reply,int *exited) {
    switch (reply->action) {
    case PCIW_API_RETURN: return finish_call(m,reply->value);
    case PCIW_API_CALLBACK: return callback(m,reply);
    case PCIW_API_YIELD: {
        uint64_t now=monotonic_us(), duration=(uint64_t)reply->sleep_ms*1000;
        if (now>=m->deadline || duration>=m->deadline-now) { fail(m,PCIW_BUDGET,UC_ERR_OK); return 0; }
        GuestThread *t=current_thread(m); t->sleeping=duration!=0; t->wake_at=now+duration;
        return finish_call(m,reply->value);
    }
    case PCIW_API_EXIT: return request_exit(m,1,reply->exit_code,exited);
    case PCIW_API_THREAD_EXIT: return request_exit(m,0,reply->exit_code,exited);
    case PCIW_API_WAIT: {
        GuestThread *t=current_thread(m); t->waiting=1; t->wait_handle=reply->value;
        t->wake_at=reply->sleep_ms==UINT32_MAX ? UINT64_MAX : monotonic_us()+(uint64_t)reply->sleep_ms*1000;
        return finish_call(m,0);
    }
    default: m->result->fault_address=reply->fault_address;
        fail(m,reply->status ? reply->status : PCIW_HOST,UC_ERR_OK); return 0;
    }
}
int pc_independent_windows_run(const PCIWImage *image,const PCIWProvider *provider,
                              const PCIWOptions *options,PCIWResult *result) {
    if (!result) return PCIW_INPUT;
    memset(result,0,sizeof(*result)); result->schema_version=1;
    if (!image || !provider || !options || !image->bytes || !image->sections ||
        !image->section_count || image->section_count>96 || (!image->imports && image->import_count) || image->import_count>1024 ||
        image->size<PAGE || image->size>256*1024*1024 || image->size%PAGE || image->base%65536 ||
        image->base<0x100000000ULL || image->base>0x800000000000ULL-image->size || image->entry_rva>=image->size ||
        !options->instruction_limit || options->instruction_limit>1000000000ULL ||
        !options->wall_limit_ms || options->wall_limit_ms>60000) return result->status=PCIW_INPUT;
    Machine m={0}; m.image=image; m.provider=provider; m.result=result; m.tls_owner=MAX_THREADS;
    m.thread_count=1; m.threads[0].stack=STACK; m.threads[0].teb=TEB_FIRST; m.threads[0].id=2;
    m.threads[0].used=1;
    m.started=monotonic_us(); m.deadline=m.started+(uint64_t)options->wall_limit_ms*1000; m.budget=options->instruction_limit;
    if (!m.started) return result->status=PCIW_HOST;
    PCIWAPI *api=NULL; int exited=0;
    for (size_t i=0;i<image->section_count;i++) {
        PCIWSection s=image->sections[i];
        if (!s.size || s.offset%PAGE || s.size%PAGE || s.offset<PAGE || s.offset>image->size ||
            s.size>image->size-s.offset || !s.protection || s.protection&~7U) return result->status=PCIW_INPUT;
        for (size_t j=0;j<i;j++) if (s.offset<image->sections[j].offset+image->sections[j].size &&
                image->sections[j].offset<s.offset+s.size) return result->status=PCIW_INPUT;
    }
    if (!memory_access(&m,image->base+image->entry_rva,1,PCIW_ACCESS_EXECUTE)) return result->status=PCIW_INPUT;
    if (image->static_tls) {
        const PCIWStaticTLS *tls=image->static_tls;
        uint64_t bytes=(uint64_t)tls->template_bytes+tls->zero_fill_bytes;
        if (bytes>STATIC_TLS_LIMIT || !tls->alignment || tls->alignment>8192 ||
            (tls->alignment&(tls->alignment-1)) || tls->callback_count>128 ||
            (tls->callback_count && !tls->callback_rvas) ||
            (tls->template_bytes && (!in_range(tls->template_rva,tls->template_bytes,0,image->size) ||
                !memory_access(&m,image->base+tls->template_rva,tls->template_bytes,PCIW_ACCESS_READ))) ||
            (bytes && !tls->index_rva) ||
            (tls->index_rva && (!in_range(tls->index_rva,4,0,image->size) ||
                !memory_access(&m,image->base+tls->index_rva,4,PCIW_ACCESS_WRITE)))) return result->status=PCIW_INPUT;
        for (size_t i=0;i<tls->callback_count;i++) if (tls->callback_rvas[i]>=image->size ||
            !memory_access(&m,image->base+tls->callback_rvas[i],1,PCIW_ACCESS_EXECUTE)) return result->status=PCIW_INPUT;
    }
    for (size_t i=0;i<image->import_count;i++) {
        PCIWImport import=image->imports[i];
        if (import.iat_rva>image->size-8 || pc_independent_api_arity(import.function)<0 ||
            !memory_access(&m,image->base+import.iat_rva,8,PCIW_ACCESS_READ)) return result->status=PCIW_INPUT;
        // x64 permits unaligned pointer cells (the existing GTA image's IAT
        // is only four-byte aligned). Reject overlapping cells instead.
        for (size_t j=0;j<i;j++) if (import.iat_rva<image->imports[j].iat_rva+8 &&
            image->imports[j].iat_rva<import.iat_rva+8) return result->status=PCIW_INPUT;
    }
#define TRY(call) do { if (!checked(&m,(call))) goto done; } while (0)
    TRY(uc_open(UC_ARCH_X86,UC_MODE_64,&m.uc));
    // UC_PROT_EXEC is emulated guest permission in the pinned TCI engine. No
    // host mmap(PROT_EXEC), dynamic library or generated native code is used.
    TRY(uc_mem_map(m.uc,image->base,image->size,UC_PROT_READ|UC_PROT_WRITE));
    TRY(uc_mem_write(m.uc,image->base,image->bytes,image->size));
    TRY(uc_context_alloc(m.uc,&m.blank_context)); TRY(uc_context_save(m.uc,m.blank_context));
    TRY(uc_mem_map(m.uc,SCRATCH,SCRATCH_SIZE,UC_PROT_READ|UC_PROT_WRITE));
    TRY(uc_mem_map(m.uc,GATES,GATE_SIZE,UC_PROT_READ|UC_PROT_EXEC));
    const uint8_t ret=0xc3;
    for (unsigned id=1;id<=PCIW_FUNCTION_LAST;id++) TRY(uc_mem_write(m.uc,GATES+id*16,&ret,1));
    TRY(uc_mem_write(m.uc,RETURN_GATE,&ret,1)); TRY(uc_mem_write(m.uc,CALLBACK_GATE,&ret,1));
    TRY(uc_mem_write(m.uc,THREAD_RETURN_GATE,&ret,1));
    TRY(uc_mem_write(m.uc,TLS_RETURN_GATE,&ret,1));
    for (size_t i=0;i<image->import_count;i++) {
        uint64_t address=GATES+image->imports[i].function*16;
        TRY(uc_mem_write(m.uc,image->base+image->imports[i].iat_rva,&address,8));
    }
    if (image->static_tls && image->static_tls->index_rva) {
        const uint32_t index=0;
        TRY(uc_mem_write(m.uc,image->base+image->static_tls->index_rva,&index,4));
    }
    TRY(uc_mem_protect(m.uc,image->base,image->size,UC_PROT_NONE));
    TRY(uc_mem_protect(m.uc,image->base,PAGE,UC_PROT_READ));
    for (size_t i=0;i<image->section_count;i++) {
        PCIWSection s=image->sections[i]; TRY(uc_mem_protect(m.uc,image->base+s.offset,s.size,s.protection));
    }
    const uint64_t initial_sp=STACK+STACK_SIZE-40;
    if (!initialize_thread(&m,&m.threads[0],0,image->base+image->entry_rva,0) ||
        !checked(&m,uc_context_restore(m.uc,m.threads[0].context))) goto done;
    PCIWAPIConfig config={0}; config.image_base=image->base; config.scratch_base=SCRATCH;
    config.scratch_size=SCRATCH_SIZE; config.memory=(PCIWGuestMemory){&m,guest_read,guest_write,memory_access};
    config.provider=(PCIWProvider){&m,host_present,host_input,host_console};
    config.last_error_address=TEB_FIRST+0x68; config.kernel_context=&m; config.kernel_call=kernel_call;
    api=pc_independent_api_create(&config);
    if (!api) { fail(&m,PCIW_INPUT,UC_ERR_OK); goto done; }
    m.api=api;
    uc_hook hooks[3]={0};
    TRY(uc_hook_add(m.uc,&hooks[0],UC_HOOK_CODE,(void *)gate,&m,GATES,GATES+GATE_SIZE-1));
    TRY(uc_hook_add(m.uc,&hooks[1],UC_HOOK_MEM_INVALID,(void *)fault,&m,1,0));
    TRY(uc_hook_add(m.uc,&hooks[2],UC_HOOK_BLOCK,(void *)block,&m,1,0));
    if (!start_tls(&m)) goto done;
    while (!result->status && !exited) {
        uint64_t pc=0;
        if (!read_reg(&m,UC_X86_REG_RIP,&pc)) break;
        uint64_t now=monotonic_us();
        if (now>=m.deadline) { fail(&m,PCIW_BUDGET,UC_ERR_OK); break; }
        m.event=0;
        TRY(uc_emu_start(m.uc,pc,UINT64_MAX,m.deadline-now,0));
        if (result->status) break;
        PCIWAPIReply reply={0};
        GuestThread *thread=current_thread(&m);
        if (m.event==1) {
            // This bounded window/message implementation belongs to the main
            // thread. Cross-thread window APIs need separate queue ownership.
            if (m.current && m.function>=PCIW_REGISTER_CLASS_EX_W && m.function<=PCIW_SET_DIBITS_TO_DEVICE) {
                fail(&m,PCIW_UNSUPPORTED,UC_ERR_OK); break;
            }
            if (!pc_independent_api_dispatch(api,m.function,m.args,&reply) && reply.action!=PCIW_API_ERROR) {
                if (!result->status) fail(&m,PCIW_HOST,UC_ERR_OK); break;
            }
        } else if (m.event==2) {
            uint64_t value=0;
            if (!read_reg(&m,UC_X86_REG_RAX,&value)) break;
            uc_context *saved=thread->callbacks[--thread->depth]; thread->callbacks[thread->depth]=NULL;
            int restored=checked(&m,uc_context_restore(m.uc,saved)); uc_context_free(saved);
            if (!restored) break;
            pc_independent_api_resume_callback(api,value,&reply);
        } else if (m.event==3) {
            uint64_t sp=0,value=0;
            if (m.current || thread->depth || !read_reg(&m,UC_X86_REG_RSP,&sp) || sp!=initial_sp+8 || !read_reg(&m,UC_X86_REG_RAX,&value)) {
                fail(&m,PCIW_ABI,UC_ERR_OK); break;
            }
            if (!request_exit(&m,1,(uint32_t)value,&exited)) break;
            if (!exited && !select_next(&m,&exited)) break;
            continue;
        } else if (m.event==4) {
            if (!select_next(&m,&exited)) break;
            continue;
        } else if (m.event==5) {
            uint64_t sp=0,value=0;
            if (!m.current || thread->depth || !read_reg(&m,UC_X86_REG_RSP,&sp) ||
                sp!=thread->stack+STACK_SIZE-32 || !read_reg(&m,UC_X86_REG_RAX,&value)) {
                fail(&m,PCIW_ABI,UC_ERR_OK); break;
            }
            reply.action=PCIW_API_THREAD_EXIT; reply.exit_code=(uint32_t)value;
        } else if (m.event==6) {
            if (!complete_tls(&m,&exited)) break;
            if (!exited && !select_next(&m,&exited)) break;
            continue;
        } else { fail(&m,PCIW_BUDGET,UC_ERR_OK); break; }
        if (!handle_reply(&m,&reply,&exited)) break;
        if (!exited && !select_next(&m,&exited)) break;
    }
done:
    if (api) {
        PCIWAPIStats stats={0}; pc_independent_api_stats(api,&stats);
        result->api_calls=stats.calls; result->frames=stats.frames; result->callbacks=stats.callbacks;
        result->last_api=stats.last_api; result->last_error=stats.last_error;
        pc_independent_api_destroy(api);
    }
    for (unsigned t=0;t<MAX_THREADS;t++) {
        for (unsigned i=0;i<m.threads[t].depth;i++) if (m.threads[t].callbacks[i]) uc_context_free(m.threads[t].callbacks[i]);
        if (m.threads[t].context) uc_context_free(m.threads[t].context);
        if (m.threads[t].tls_resume) uc_context_free(m.threads[t].tls_resume);
    }
    if (m.blank_context) uc_context_free(m.blank_context);
    if (m.uc) { uc_err error=uc_close(m.uc); m.uc=NULL; if (error && !result->status) { result->status=PCIW_ENGINE; result->engine_error=error; } }
    result->elapsed_us=monotonic_us()-m.started;
    return result->status;
#undef TRY
}
