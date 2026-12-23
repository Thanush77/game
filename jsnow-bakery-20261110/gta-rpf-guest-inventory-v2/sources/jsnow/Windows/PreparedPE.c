#include "PreparedPE.h"
#include "PreparedAddressSpace.h"
#include "PreparedCallbacks.h"
#include <stdlib.h>
#include <string.h>
#include <stdatomic.h>
#include <stdbool.h>

#define STACK_BASE JN_PREPARED_STACK_BASE
#define STACK_SIZE JN_PREPARED_STACK_BYTES
#define STDOUT_CAPABILITY JN_PREPARED_STDOUT_CAPABILITY
#define IMPORT_BASE UINT64_C(0x7fff00000000)
#define THREAD_BASE JN_PREPARED_THREAD_BASE
#define THREAD_SIZE JN_PREPARED_THREAD_BYTES
#define CALLBACK_GATE UINT64_C(0x7ffd00000000)
#define PROCESS_GATE UINT64_C(0x7ffd00000008)
#define LOADER_GATE UINT64_C(0x7ffd00000010)
#define SIMPLE_GATE UINT64_C(0x7ffd00000018)
#define CALLBACK_LIMIT 64U
#define CALLBACK_DEPTH 8U
#define PAGE_BYTES 4096U
#define ENTRY_HOME_BYTES 32U
#define PROCESS_THREADS 4U
typedef struct JNPreparedProcess JNPreparedProcess;
typedef struct {
    const JNPreparedImageProgram *program;
    uint8_t *image,*pages,*dirty;
    uint64_t *bindings;
    uint32_t tls_offset;
} JNPreparedMappedImage;
enum { LOADER_ATTACH=1,LOADER_ROLLBACK=2,LOADER_THREAD_ATTACH=3,
       LOADER_THREAD_DETACH=4,LOADER_PROCESS_DETACH=5,LOADER_UNLOAD=6 };
typedef struct { unsigned image,reason,is_tls;uint64_t reserved,target; } JNPreparedLoaderEvent;
typedef struct {
    unsigned phase,count,index,active,returned;
    JNPreparedLoaderEvent events[264];
    JNPreparedCPU saved;
    uint64_t stack,value;
    unsigned unload_image;
    JNPreparedImageUnloadHooks unload_hooks;
} JNPreparedLoaderCall;
typedef struct {
    JNPreparedCallback calls[CALLBACK_LIMIT];
    size_t count,index;
    uint64_t registers[16],return_ip,return_stack;
    uint32_t flags;
    int stop_nonzero,tls;
    JNPreparedBoolEnumerator enumerator;
    size_t enumeration_limit,enumeration_calls;
    int enumeration_owned;
} JNPreparedCallbackFrame;
struct JNPreparedContext {
    JNPreparedProcess *process;
    uint64_t stack_base,thread_base;
    unsigned slot,worker,library_owner,executing_image;
    int has_worker_services;
    JNPreparedWorkerServices worker_services;
    uint8_t *image,*stack,*thread;
    uint8_t *image_pages,*image_dirty;
    uint8_t stack_pages[STACK_SIZE/PAGE_BYTES],thread_pages[THREAD_SIZE/PAGE_BYTES];
    JNPreparedResult *result;
    const JNPreparedBackend *backend;
    uint64_t remaining;
    uint32_t process_id,thread_id;
    atomic_bool cancelled;
    JNPreparedCallbackFrame callbacks[CALLBACK_DEPTH];
    unsigned callback_depth;
    int callbacks_queued;
    JNPreparedLoaderCall loader;
    unsigned thread_notified,thread_detached;
    uint64_t simple_instance,simple_entry;
    unsigned simple_entered,simple_finished;
    JNPreparedSimpleCallbackHooks simple_hooks;
};
struct JNPreparedSession {
    JNPreparedContext context;
    JNPreparedCPU cpu;
    JNPreparedResult result;
    JNPreparedBackend backend;
};
struct JNPreparedProcess {
    uint8_t *image,*image_pages,*image_dirty;
    JNPreparedContext *threads[PROCESS_THREADS];
    atomic_bool executing;
    uint32_t exited,exit_code;
    JNPreparedMappedImage libraries[3];
    uint64_t *bindings;
    unsigned loader_enabled,loader_initialized,loader_failed,attached_mask;
    unsigned loader_order[3],loader_count;
    uint32_t loader_owner,terminating_thread;
    uint32_t static_tls_end,primary_tls_deferred;
    JNPreparedPendingExit pending_exit;
    void *pending_exit_context;
};
static int loader_pump(JNPreparedSession *);
static void loader_notifications(JNPreparedContext *,unsigned);
static int initialize_library_tls(JNPreparedContext *,JNPreparedMappedImage *,unsigned);
static int loader_tls_valid(JNPreparedCPU *,unsigned);
static int enter_simple_callback(JNPreparedCPU *,uint64_t);
/* Root sessions model distinct processes. Opt-in workers share that process
 * and its execution lease; no two guest threads execute concurrently.
 * IDs belong to that guest environment, not to whichever host thread steps it.
 * Saturating allocation prevents aliases even when the DWORD space is exhausted. */
static atomic_uint_fast64_t next_identity=1;
static int allocate_identity(uint32_t *process,uint32_t *thread) {
    uint_fast64_t first=atomic_load_explicit(&next_identity,memory_order_relaxed);
    for(;;) {
        if(first>UINT32_MAX-1)return 0;
        if(atomic_compare_exchange_weak_explicit(&next_identity,&first,first+2,memory_order_relaxed,memory_order_relaxed))break;
    }
    *process=(uint32_t)first;*thread=(uint32_t)(first+1);return 1;
}
static uint32_t allocate_thread_identity(void) {
    uint_fast64_t value=atomic_load_explicit(&next_identity,memory_order_relaxed);
    for(;;) {
        if(value>UINT32_MAX)return 0;
        if(atomic_compare_exchange_weak_explicit(&next_identity,&value,value+1,
                memory_order_relaxed,memory_order_relaxed))return (uint32_t)value;
    }
}
uint32_t jn_prepared_process_id(const JNPreparedCPU *cpu) { return cpu->context->process_id; }
uint32_t jn_prepared_thread_id(const JNPreparedCPU *cpu) { return cpu->context->thread_id; }
static int region(uint64_t address,size_t bytes,uint64_t start,size_t length) {
    return bytes<=length && address>=start && address-start<=length-bytes;
}
typedef struct { uint64_t base;size_t bytes;uint8_t *data,*pages,*dirty;
    const JNPreparedSection *sections;size_t section_count; } MemoryArena;
static size_t mapped_image_bytes(void) {
    return (jn_prepared_image_size+PAGE_BYTES-1)&~(size_t)(PAGE_BYTES-1);
}
static size_t library_bytes(const JNPreparedImageProgram *program) {
    return (program->image_bytes+PAGE_BYTES-1)&~(size_t)(PAGE_BYTES-1);
}
static JNPreparedMappedImage *library_at(JNPreparedCPU *cpu,uint64_t address) {
    for(unsigned i=0;i<3;i++) {
        JNPreparedMappedImage *m=cpu->context->process->libraries+i;
        if(m->program && address>=m->program->base && address-m->program->base<library_bytes(m->program))return m;
    }
    return NULL;
}
static int arena_for(JNPreparedCPU *cpu,uint64_t address,MemoryArena *arena) {
    JNPreparedContext *context=cpu->context;
    if(address>=jn_prepared_base && address-jn_prepared_base<mapped_image_bytes())
        *arena=(MemoryArena){jn_prepared_base,mapped_image_bytes(),context->image,context->image_pages,context->image_dirty,
            jn_prepared_sections,jn_prepared_section_count};
    else {
        JNPreparedMappedImage *m=library_at(cpu,address);
        if(m) { *arena=(MemoryArena){m->program->base,library_bytes(m->program),m->image,m->pages,m->dirty,
                    m->program->sections,m->program->section_count};return 1; }
        for(unsigned i=0;i<PROCESS_THREADS;i++) {
            JNPreparedContext *thread=context->process->threads[i];if(!thread)continue;
            if(address>=thread->stack_base && address-thread->stack_base<STACK_SIZE) {
                *arena=(MemoryArena){thread->stack_base,STACK_SIZE,thread->stack,thread->stack_pages,NULL,NULL,0};return 1;
            }
            if(address>=thread->thread_base && address-thread->thread_base<THREAD_SIZE) {
                *arena=(MemoryArena){thread->thread_base,THREAD_SIZE,thread->thread,thread->thread_pages,NULL,NULL,0};return 1;
            }
        }
        return 0;
    }
    return 1;
}
static uint8_t protection_from_permissions(unsigned permissions) {
    if(permissions&4)return permissions&2 ? 0x40:permissions&1 ? 0x20:0x10;
    return permissions&2 ? 4:permissions&1 ? 2:1;
}
static int accessible(const MemoryArena *arena,uint64_t address,size_t bytes,int write) {
    if(!region(address,bytes,arena->base,arena->bytes))return 0;
    size_t first=(size_t)(address-arena->base)/PAGE_BYTES;
    size_t last=bytes ? (size_t)(address-arena->base+bytes-1)/PAGE_BYTES:first;
    if(first>=(arena->bytes+PAGE_BYTES-1)/PAGE_BYTES)return !bytes;
    for(size_t page=first;page<=last;page++) {
        unsigned protection=arena->pages[page];
        if(write ? protection!=4 && protection!=0x40 : protection!=2 && protection!=4 && protection!=0x20 && protection!=0x40)return 0;
    }
    if(write && arena->dirty)for(size_t page=first;page<=last;page++)arena->dirty[page]=1;
    return 1;
}
int jn_prepared_query_memory(JNPreparedCPU *cpu,uint64_t address,JNPreparedMemoryRegion *output) {
    MemoryArena arena;if(!output || !arena_for(cpu,address,&arena))return 0;
    size_t first=(size_t)(address-arena.base)/PAGE_BYTES,last=first+1,count=(arena.bytes+PAGE_BYTES-1)/PAGE_BYTES;
    unsigned protection=arena.pages[first];
    while(last<count && arena.pages[last]==protection)last++;
    uint64_t base=arena.base+first*PAGE_BYTES,end=last*PAGE_BYTES;
    if(end>arena.bytes)end=arena.bytes;
    *output=(JNPreparedMemoryRegion){base,arena.base,arena.base+end-base,arena.dirty ? 2:4,
        protection ? 0x1000:0x2000,protection,arena.dirty ? 0x1000000:0x20000};
    return 1;
}
uint32_t jn_prepared_protect_memory(JNPreparedCPU *cpu,uint64_t address,uint64_t bytes,uint32_t protection,uint32_t *old) {
    if(!old || !bytes || address>UINT64_C(0x7ffffffeffff) || bytes-1>UINT64_C(0x7ffffffeffff)-address)return 87;
    if(protection!=1 && protection!=2 && protection!=4 && protection!=0x10 && protection!=0x20 && protection!=0x40)
        return (protection==8 || protection==0x80 || (protection&~255U)) ? 50:87;
    MemoryArena arena;if(!arena_for(cpu,address,&arena))return 50;
    if(bytes>arena.bytes || address-arena.base>arena.bytes-bytes)return 487;
    size_t first=(size_t)(address-arena.base)/PAGE_BYTES,last=(size_t)(address-arena.base+bytes-1)/PAGE_BYTES;
    /* Validate every page first: a reserved gap must leave the whole span intact. */
    for(size_t page=first;page<=last;page++)if(!arena.pages[page])return 487;
    *old=arena.pages[first];
    for(size_t page=first;page<=last;page++)arena.pages[page]=(uint8_t)protection;
    return 0;
}
int jn_prepared_instruction_guard(JNPreparedCPU *cpu,uint64_t address,unsigned bytes) {
    JNPreparedContext *context=cpu->context;
    JNPreparedMappedImage *m=library_at(cpu,address);
    uint64_t base=m ? m->program->base:jn_prepared_base;
    size_t length=m ? m->program->image_bytes:jn_prepared_image_size;
    uint8_t *pages=m ? m->pages:context->image_pages,*dirty=m ? m->dirty:context->image_dirty;
    const uint8_t *original=m ? m->program->image:jn_prepared_image;
    uint8_t *image=m ? m->image:context->image;
    if(!bytes || bytes>15 || !region(address,bytes,base,length))
        return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,address);
    size_t offset=(size_t)(address-base),first=offset/PAGE_BYTES,last=(offset+bytes-1)/PAGE_BYTES;
    for(size_t page=first;page<=last;page++) {
        unsigned protection=pages[page];
        if(protection!=0x10 && protection!=0x20 && protection!=0x40)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,address);
    }
    if((dirty[first] || dirty[last]) && memcmp(image+offset,original+offset,bytes))
        return jn_prepared_stop(cpu,JN_PREPARED_CODE_CHANGED,address);
    return enter_simple_callback(cpu,address);
}
int jn_prepared_instruction_guard_expected(JNPreparedCPU *cpu,uint64_t address,unsigned bytes,const uint8_t *expected) {
    JNPreparedContext *context=cpu->context;
    JNPreparedMappedImage *m=library_at(cpu,address);
    uint64_t base=m ? m->program->base:jn_prepared_base;
    size_t length=m ? m->program->image_bytes:jn_prepared_image_size;
    uint8_t *pages=m ? m->pages:context->image_pages,*image=m ? m->image:context->image;
    if(!expected)return jn_prepared_stop(cpu,JN_PREPARED_ABI,address);
    if(!bytes || bytes>15 || !region(address,bytes,base,length))
        return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,address);
    size_t offset=(size_t)(address-base),first=offset/PAGE_BYTES,last=(offset+bytes-1)/PAGE_BYTES;
    for(size_t page=first;page<=last;page++) {
        unsigned protection=pages[page];
        if(protection!=0x10 && protection!=0x20 && protection!=0x40)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,address);
    }
    /* A new translation must also reject the old image on a clean page. Never
     * derive expected from mutable guest memory or suppress this comparison. */
    if(memcmp(image+offset,expected,bytes))return jn_prepared_stop(cpu,JN_PREPARED_CODE_CHANGED,address);
    return enter_simple_callback(cpu,address);
}
uint8_t *jn_prepared_memory(JNPreparedCPU *cpu,uint64_t address,size_t bytes,int write) {
    JNPreparedContext *context=cpu->context;
    MemoryArena arena;
    if(arena_for(cpu,address,&arena)) {
        if(!accessible(&arena,address,bytes,write))return NULL;
        if(arena.dirty) {
            /* Retain the existing exact section bounds in addition to pages. */
            for(size_t index=0;index<arena.section_count;index++) {
                const JNPreparedSection *section=arena.sections+index;
                if(region(address,bytes,arena.base+section->rva,section->size))return arena.data+(address-arena.base);
            }
            return NULL;
        }
        return arena.data+(address-arena.base);
    }
    if(context->has_worker_services) {
        int allowed=0;
        for(size_t i=0;i<context->worker_services.range_count;i++)
            if(region(address,bytes,context->worker_services.ranges[i].base,context->worker_services.ranges[i].bytes))allowed=1;
        if(!allowed)return NULL;
    }
    return context->backend && context->backend->memory ?
        context->backend->memory(context->backend->context,address,bytes,write) : NULL;
}
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned status,uint64_t target) {
    cpu->context->result->status=status;
    cpu->context->result->stop_target=target;
    return 0;
}
int jn_prepared_primary_exit_guard(JNPreparedCPU *cpu,JNPreparedPendingExit pending,void *owner) {
    if(!cpu || !cpu->context || !pending || !owner)return 0;
    JNPreparedContext *c=cpu->context;JNPreparedProcess *p=c->process;
    if(c->worker || c->library_owner || c->slot || p->exited)return 0;
    for(unsigned i=1;i<PROCESS_THREADS;i++)if(p->threads[i])return 0;
    if(p->pending_exit)return p->pending_exit==pending && p->pending_exit_context==owner;
    if(p->terminating_thread)return 0;
    p->pending_exit=pending;p->pending_exit_context=owner;return 1;
}
static int exit_guard_allows(JNPreparedCPU *cpu) {
    JNPreparedProcess *p=cpu->context->process;
    uint64_t pending=p->pending_exit ? p->pending_exit(p->pending_exit_context,cpu):0;
    return pending ? jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,pending):1;
}
static void process_exit_now(JNPreparedCPU *cpu,uint32_t code) {
    if(!exit_guard_allows(cpu))return;
    JNPreparedProcess *process=cpu->context->process;
    process->exited=1;process->exit_code=code;
    for(unsigned i=0;i<PROCESS_THREADS;i++)if(process->threads[i]) {
        process->threads[i]->result->exit_code=code;process->threads[i]->result->exited=1;
        if(process->threads[i]->result->status==JN_PREPARED_BUDGET)process->threads[i]->result->status=JN_PREPARED_OK;
    }
}
void jn_prepared_exit(JNPreparedCPU *cpu,uint32_t code) {
    JNPreparedContext *context=cpu->context;JNPreparedProcess *process=context->process;
    if(process->loader_enabled) {
        if(!exit_guard_allows(cpu))return;
        if(!process->loader_initialized || context->loader.phase || process->terminating_thread) {
            (void)jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,PROCESS_GATE);return;
        }
        process->terminating_thread=context->thread_id;process->exit_code=code;return;
    }
    process_exit_now(cpu,code);
}
int jn_prepared_has_exited(JNPreparedCPU *cpu) {
    JNPreparedContext *c=cpu->context;
    return c->result->exited || c->result->worker_returned || c->loader.returned ||
        (c->result->callback_returned && !c->loader.phase) ||
        (c->loader.phase && !c->loader.active) ||
        (c->process->terminating_thread==c->thread_id && !c->loader.active);
}
static int code_target(JNPreparedCPU *cpu,uint64_t target) {
    for(size_t index=0;index<jn_prepared_code_target_count;index++)
        if(jn_prepared_code_targets[index]==target)return 1;
    JNPreparedMappedImage *m=library_at(cpu,target);
    if(m)for(size_t i=0;i<m->program->code_count;i++)if(m->program->code_targets[i]==target)return 1;
    return 0;
}
int jn_prepared_dispatch_transfer(JNPreparedCPU *cpu) {
    JNPreparedMappedImage *m=library_at(cpu,cpu->ip);
    unsigned image=m ? (unsigned)(m-cpu->context->process->libraries)+1:0;
    return image!=cpu->context->executing_image && code_target(cpu,cpu->ip);
}
static int return_site(JNPreparedCPU *cpu,uint64_t target) {
    for(size_t i=0;i<jn_prepared_return_site_count;i++)if(jn_prepared_return_sites[i]==target)return 1;
    JNPreparedMappedImage *m=library_at(cpu,target);
    if(m)for(size_t i=0;i<m->program->return_count;i++)if(m->program->return_sites[i]==target)return 1;
    return 0;
}
int jn_prepared_retarget_window_callbacks(JNPreparedCPU *cpu,uint64_t window,uint64_t previous,uint64_t replacement) {
    if(!code_target(cpu,replacement))return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,replacement);
    JNPreparedContext *context=cpu->context;
    if(!context->callback_depth)return 1;
    JNPreparedCallbackFrame *frame=context->callbacks+context->callback_depth-1;
    if(frame->stop_nonzero!=2)return 1;
    for(size_t index=frame->index+1;index<frame->count;index++) {
        JNPreparedCallback *callback=frame->calls+index;
        if(callback->arguments[0]==window && callback->arguments[1]==1 && callback->target==previous)
            callback->target=replacement;
    }
    return 1;
}
int jn_prepared_queue_callbacks(JNPreparedCPU *cpu,const JNPreparedCallback *calls,size_t count,int stop_nonzero) {
    JNPreparedContext *context=cpu->context;
    if(!calls || !count || count>CALLBACK_LIMIT || context->callback_depth>=CALLBACK_DEPTH || context->callbacks_queued || stop_nonzero<0 || stop_nonzero>3)
        return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,0);
    for(size_t index=0;index<count;index++)if(!code_target(cpu,calls[index].target))
        return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,calls[index].target);
    JNPreparedCallbackFrame *frame=context->callbacks+context->callback_depth;
    memset(frame,0,sizeof(*frame));memcpy(frame->calls,calls,count*sizeof(*calls));
    frame->count=count;frame->stop_nonzero=stop_nonzero;context->callbacks_queued=1;
    return 1;
}
#include "PreparedBoolEnumeration.inc"
static int enter_callback(JNPreparedCPU *cpu,JNPreparedCallbackFrame *frame) {
    if(cpu->reg[4]<40 || (cpu->reg[4]&15))return jn_prepared_stop(cpu,JN_PREPARED_ABI,cpu->reg[4]);
    uint8_t *slot=jn_prepared_memory(cpu,cpu->reg[4]-40,40,1);
    if(!slot)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,cpu->reg[4]-40);
    uint64_t gate=CALLBACK_GATE;memcpy(slot,&gate,8);
    cpu->reg[4]-=40;frame->return_stack=cpu->reg[4];
    cpu->ip=frame->calls[frame->index].target;
    cpu->reg[1]=frame->calls[frame->index].arguments[0];
    cpu->reg[2]=frame->calls[frame->index].arguments[1];
    cpu->reg[8]=frame->calls[frame->index].arguments[2];
    cpu->reg[9]=frame->calls[frame->index].arguments[3];return 1;
}
static int start_queued_callbacks(JNPreparedCPU *cpu) {
    JNPreparedContext *context=cpu->context;
    if(!context->callbacks_queued)return 1;
    JNPreparedCallbackFrame *frame=context->callbacks+context->callback_depth;
    context->callbacks_queued=0;context->callback_depth++;
    memcpy(frame->registers,cpu->reg,sizeof(cpu->reg));frame->return_ip=cpu->ip;frame->flags=cpu->flags;
    return enter_callback(cpu,frame);
}
int jn_prepared_account(JNPreparedCPU *cpu,unsigned count) {
    JNPreparedContext *context=cpu->context;
    JNPreparedResult *result=context->result;
    if(count>context->remaining) { result->status=JN_PREPARED_BUDGET;return 0; }
    if(count>UINT64_MAX-result->native_instructions) { result->status=JN_PREPARED_CONTROL;return 0; }
    context->remaining-=count;
    result->native_instructions+=count;return 1;
}
int jn_prepared_budget(JNPreparedCPU *cpu,unsigned count) {
    JNPreparedContext *context=cpu->context;
    JNPreparedResult *result=context->result;
    if(result->exited || result->worker_returned)return 0;
    if(atomic_load_explicit(&context->cancelled,memory_order_acquire)) {
        result->status=JN_PREPARED_CANCELLED;return 0;
    }
    if(count>context->remaining) { result->status=JN_PREPARED_BUDGET;return 0; }
    return 1;
}
int jn_prepared_stack_push(JNPreparedCPU *cpu,uint64_t value) {
    uint8_t *slot=cpu->reg[4]>=8 ? jn_prepared_memory(cpu,cpu->reg[4]-8,8,1) : NULL;
    if(!slot) { cpu->context->result->status=JN_PREPARED_ACCESS;return 0; }
    memcpy(slot,&value,8);cpu->reg[4]-=8;return 1;
}
int jn_prepared_stack_pop(JNPreparedCPU *cpu,unsigned target) {
    if(target>=16 || target==4) { cpu->context->result->status=JN_PREPARED_ABI;return 0; }
    uint8_t *slot=cpu->reg[4]<=UINT64_MAX-8 ? jn_prepared_memory(cpu,cpu->reg[4],8,0) : NULL;
    if(!slot) { cpu->context->result->status=JN_PREPARED_ACCESS;return 0; }
    uint64_t value=0;memcpy(&value,slot,8);cpu->reg[4]+=8;cpu->reg[target]=value;return 1;
}
int jn_prepared_stack_call(JNPreparedCPU *cpu,uint64_t target,uint64_t next) {
    if(!jn_prepared_stack_push(cpu,next))return 0;
    cpu->ip=target;return 1;
}
int jn_prepared_stack_return(JNPreparedCPU *cpu) {
    uint8_t *slot=cpu->reg[4]<=UINT64_MAX-8 ? jn_prepared_memory(cpu,cpu->reg[4],8,0) : NULL;
    if(!slot) { cpu->context->result->status=JN_PREPARED_ACCESS;return 0; }
    uint64_t target=0;memcpy(&target,slot,8);int valid=0;
    if(target==SIMPLE_GATE && cpu->context->worker && cpu->context->simple_instance && !cpu->context->callback_depth) {
        JNPreparedContext *c=cpu->context;
        if(!c->simple_entered || c->result->callback_returned || cpu->reg[4]!=c->stack_base+STACK_SIZE-ENTRY_HOME_BYTES-8)
            return jn_prepared_stop(cpu,JN_PREPARED_ABI,target);
        c->result->callback_returned=1;cpu->ip=SIMPLE_GATE;cpu->reg[4]+=8;return 1;
    }
    if(target==LOADER_GATE && cpu->context->loader.active) {
        JNPreparedLoaderCall *l=&cpu->context->loader;
        if(cpu->reg[4]!=l->stack)return jn_prepared_stop(cpu,JN_PREPARED_ABI,target);
        l->value=cpu->reg[0];*cpu=l->saved;l->active=0;l->returned=1;return 1;
    }
    if(target==CALLBACK_GATE && cpu->context->callback_depth) {
        JNPreparedContext *context=cpu->context;
        JNPreparedCallbackFrame *frame=context->callbacks+context->callback_depth-1;
        if(cpu->reg[4]!=frame->return_stack)return jn_prepared_stop(cpu,JN_PREPARED_ABI,target);
        uint64_t returned=cpu->reg[0];
        if(frame->tls)context->result->tls_callbacks_completed++;
        frame->index++;
        memcpy(cpu->reg,frame->registers,sizeof(cpu->reg));cpu->flags=frame->flags;cpu->ip=frame->return_ip;
        if(frame->enumeration_owned) {
            if(atomic_load_explicit(&context->cancelled,memory_order_acquire))return jn_prepared_stop(cpu,JN_PREPARED_CANCELLED,0);
            if((uint32_t)returned) {
                uint64_t arguments[4]={0};
                int next=frame->enumerator.next(frame->enumerator.context,cpu,arguments);
                if(next<0 || next>1)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,frame->calls[0].target);
                if(next) {
                    if(frame->enumeration_calls==frame->enumeration_limit)
                        return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,frame->calls[0].target);
                    frame->enumeration_calls++;frame->index=0;
                    memcpy(frame->calls[0].arguments,arguments,sizeof(arguments));
                    if(!code_target(cpu,frame->calls[0].target))return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,frame->calls[0].target);
                    return enter_callback(cpu,frame);
                }
            }
            dispose_enumeration(frame,1);context->callback_depth--;return 1;
        }
        int stop=frame->stop_nonzero==1 && (uint32_t)returned;
        if(frame->stop_nonzero==2 && ((frame->index==1 && !returned) || (frame->index==2 && (int64_t)returned==-1)))stop=1;
        if(frame->index<frame->count && !stop)return enter_callback(cpu,frame);
        if(frame->stop_nonzero==1)cpu->reg[0]=(uint32_t)returned;
        if(frame->stop_nonzero==2 && stop)cpu->reg[0]=0;
        if(frame->stop_nonzero==3)cpu->reg[0]=returned;
        if(frame->tls)cpu->reg[4]=context->stack_base+STACK_SIZE-ENTRY_HOME_BYTES-8;
        context->callback_depth--;return 1;
    }
    if(target==PROCESS_GATE && !cpu->context->callback_depth && cpu->context->worker &&
       cpu->reg[4]==cpu->context->stack_base+STACK_SIZE-ENTRY_HOME_BYTES-8) {
        if(cpu->context->process->loader_initialized && cpu->context->thread_notified && !cpu->context->thread_detached) {
            cpu->ip=PROCESS_GATE;cpu->reg[4]+=8;
            loader_notifications(cpu->context,LOADER_THREAD_DETACH);
            return 1;
        }
        cpu->context->result->worker_returned=1;cpu->ip=PROCESS_GATE;cpu->reg[4]+=8;return 1;
    }
    if(target==PROCESS_GATE && !cpu->context->callback_depth && !cpu->context->worker &&
       cpu->reg[4]==cpu->context->stack_base+STACK_SIZE-ENTRY_HOME_BYTES-8) {
        /* A raw PE entry return is not a CRT exit() call. Ending the primary
         * thread while another thread is live needs the separate thread-exit
         * model; do not manufacture ExitProcess and terminate its workers. */
        for(unsigned i=1;i<PROCESS_THREADS;i++) {
            JNPreparedContext *thread=cpu->context->process->threads[i];
            if(thread && !thread->result->worker_returned && !thread->result->exited)
                return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,target);
        }
        jn_prepared_exit(cpu,(uint32_t)cpu->reg[0]);
        if(cpu->context->result->status)return 0;
        cpu->ip=PROCESS_GATE;cpu->reg[4]+=8;return 1;
    }
    valid=return_site(cpu,target);
    if(!valid)return jn_prepared_stop(cpu,JN_PREPARED_ABI,target);
    cpu->reg[4]+=8;cpu->ip=target;return 1;
}
static int finish_service_call(JNPreparedCPU *cpu,uint64_t entry_rsp,uint64_t next,uint64_t target,int handled) {
    JNPreparedResult *result=cpu->context->result;
    /* A synchronous backend cannot replace the caller's return frame, even
     * with an equal token copied to another readable stack address. Validate
     * the frame before interpreting a rejection, error or process exit. */
    if(cpu->reg[4]!=entry_rsp)return jn_prepared_stop(cpu,JN_PREPARED_ABI,cpu->reg[4]);
    const uint8_t *slot=jn_prepared_memory(cpu,entry_rsp,8,0);
    if(!slot)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,entry_rsp);
    uint64_t returned=0;memcpy(&returned,slot,8);
    if(returned!=next)return jn_prepared_stop(cpu,JN_PREPARED_ABI,returned);
    /* invoke has no suspension/resume protocol. Retrying a backend-created
     * budget stop would push a second frame and might duplicate its effects. */
    if(result->status==JN_PREPARED_BUDGET)return jn_prepared_stop(cpu,JN_PREPARED_ABI,target);
    if(result->status)return 0; /* Preserve precise terminal reason AND target, including zero. */
    if(!handled)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,target);
    cpu->reg[4]+=8;cpu->ip=next;
    if(jn_prepared_has_exited(cpu))return 1;
    return start_queued_callbacks(cpu);
}
int jn_prepared_indirect_call(JNPreparedCPU *cpu,uint64_t target,uint64_t next) {
    for(size_t index=0;index<jn_prepared_import_count;index++) {
        const JNPreparedImport *entry=jn_prepared_imports+index;
        if(target==IMPORT_BASE+entry->function) {
            if(!jn_prepared_import_call(cpu,jn_prepared_base+entry->rva,next))return 0;
            return cpu->context->result->exited ? 3 : cpu->ip!=next ? 1 : 2;
        }
    }
    if(code_target(cpu,target))return jn_prepared_stack_call(cpu,target,next) ? 1 : 0;
    const JNPreparedBackend *backend=cpu->context->backend;
    if(backend && backend->accepts && backend->invoke && backend->accepts(backend->context,target)) {
        if((cpu->reg[4]&15) || cpu->reg[4]<8) {
            return jn_prepared_stop(cpu,JN_PREPARED_ABI,cpu->reg[4]);
        }
        uint8_t *frame=jn_prepared_memory(cpu,cpu->reg[4]-8,40,1);
        if(!frame)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,cpu->reg[4]-8);
        memcpy(frame,&next,8);cpu->reg[4]-=8;cpu->context->result->api_calls++;
        uint64_t entry_rsp=cpu->reg[4];
        int handled=backend->invoke(backend->context,cpu,target);
        return finish_service_call(cpu,entry_rsp,next,target,handled);
    }
    return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,target);
}
static int tail_return(JNPreparedCPU *cpu,uint64_t *target) {
    uint8_t *slot=jn_prepared_memory(cpu,cpu->reg[4],8,0);
    if(!slot)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,cpu->reg[4]);
    memcpy(target,slot,8);int valid=0;
    if(*target==CALLBACK_GATE && cpu->context->callback_depth)
        valid=cpu->reg[4]==cpu->context->callbacks[cpu->context->callback_depth-1].return_stack;
    if(*target==LOADER_GATE && cpu->context->loader.active)valid=cpu->reg[4]==cpu->context->loader.stack;
    if(*target==SIMPLE_GATE && cpu->context->simple_instance && !cpu->context->callback_depth)
        valid=cpu->reg[4]==cpu->context->stack_base+STACK_SIZE-ENTRY_HOME_BYTES-8;
    if(*target==PROCESS_GATE && !cpu->context->callback_depth)
        valid=cpu->reg[4]==cpu->context->stack_base+STACK_SIZE-ENTRY_HOME_BYTES-8;
    if(return_site(cpu,*target))valid=1;
    return valid ? 1 : jn_prepared_stop(cpu,JN_PREPARED_ABI,*target);
}
int jn_prepared_indirect_jump(JNPreparedCPU *cpu,uint64_t target) {
    if(code_target(cpu,target)) { cpu->ip=target;return 1; }
    for(size_t index=0;index<jn_prepared_import_count;index++)
        if(target==IMPORT_BASE+jn_prepared_imports[index].function)
            return jn_prepared_import_tail_call(cpu,jn_prepared_base+jn_prepared_imports[index].rva)!=0;
    const JNPreparedBackend *backend=cpu->context->backend;
    if(backend && backend->accepts && backend->invoke && backend->accepts(backend->context,target)) {
        uint64_t next=0;if(!tail_return(cpu,&next))return 0;
        cpu->reg[4]+=8;
        return jn_prepared_indirect_call(cpu,target,next)!=0;
    }
    return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,target);
}
int jn_prepared_import_call(JNPreparedCPU *cpu,uint64_t iat,uint64_t next) {
    JNPreparedResult *result=cpu->context->result;
    JNPreparedMappedImage *m=library_at(cpu,iat);
    const JNPreparedImport *imports=m ? m->program->imports:jn_prepared_imports;
    size_t count=m ? m->program->import_count:jn_prepared_import_count;
    uint64_t base=m ? m->program->base:jn_prepared_base;
    uint64_t *bindings=m ? m->bindings:cpu->context->process->bindings;
    unsigned function=0;uint64_t expected=0;
    if(m && !bindings)return jn_prepared_stop(cpu,JN_PREPARED_UNSUPPORTED,iat);
    for(size_t index=0;index<count;index++)if(iat==base+imports[index].rva) {
        function=imports[index].function;expected=bindings ? bindings[index]:IMPORT_BASE+function;
    }
    uint8_t *cell=jn_prepared_memory(cpu,iat,8,0);uint64_t target=0;
    if(cell)memcpy(&target,cell,8);
    if(!function || target!=expected || (cpu->reg[4]&15) || cpu->reg[4]<8) {
        return jn_prepared_stop(cpu,JN_PREPARED_ABI,(cpu->reg[4]&15) || cpu->reg[4]<8 ? cpu->reg[4]:target);
    }
    if(bindings && code_target(cpu,target))return jn_prepared_stack_call(cpu,target,next);
    uint8_t *frame=jn_prepared_memory(cpu,cpu->reg[4]-8,48,1);
    if(!frame)return jn_prepared_stop(cpu,JN_PREPARED_ACCESS,cpu->reg[4]-8);
    memcpy(frame,&next,8);cpu->reg[4]-=8;result->api_calls++;
    uint64_t entry_rsp=cpu->reg[4];int handled=1;
    if(function==1 && target==IMPORT_BASE+function) {
        cpu->reg[0]=(uint32_t)cpu->reg[1]==(uint32_t)-11 ? STDOUT_CAPABILITY : UINT64_MAX;
        if(cpu->reg[0]==UINT64_MAX)result->last_error=6;
    } else if(function==2 && target==IMPORT_BASE+function) {
        uint64_t overlap=0;memcpy(&overlap,frame+40,8);
        uint32_t count=(uint32_t)cpu->reg[8];
        uint8_t *source=jn_prepared_memory(cpu,cpu->reg[2],count,0);
        uint8_t *written=cpu->reg[9] ? jn_prepared_memory(cpu,cpu->reg[9],4,1) : NULL;
        uint32_t error=cpu->reg[1]!=STDOUT_CAPABILITY ? 6 : overlap ? 87 :
            !source || !written ? 998 : count>sizeof(result->output)-result->output_bytes ? 8 : 0;
        if(error) { result->last_error=error;cpu->reg[0]=0; }
        else {
            memcpy(result->output+result->output_bytes,source,count);result->output_bytes+=count;
            memcpy(written,&count,4);cpu->reg[0]=1;
        }
    } else if(function==3 && target==IMPORT_BASE+function) {
        jn_prepared_exit(cpu,(uint32_t)cpu->reg[1]);
    } else {
        const JNPreparedBackend *backend=cpu->context->backend;
        handled=backend && backend->accepts && backend->invoke && backend->accepts(backend->context,target) &&
            backend->invoke(backend->context,cpu,target);
    }
    return finish_service_call(cpu,entry_rsp,next,target,handled);
}
int jn_prepared_import_tail_call(JNPreparedCPU *cpu,uint64_t iat) {
    uint64_t target=0;if(!tail_return(cpu,&target))return 0;
    cpu->reg[4]+=8;
    if(!jn_prepared_import_call(cpu,iat,target))return 0;
    return cpu->context->result->exited ? 3 : 2;
}
int jn_prepared_finish_gate(JNPreparedCPU *cpu) {
    if(cpu->ip!=CALLBACK_GATE && cpu->ip!=PROCESS_GATE && cpu->ip!=LOADER_GATE && cpu->ip!=SIMPLE_GATE)return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,cpu->ip);
    return jn_prepared_stack_push(cpu,cpu->ip) && jn_prepared_stack_return(cpu);
}
static int original_is_library(const uint8_t *raw,size_t bytes) {
    /* Inspect immutable exact input, not a guest-writable image header. The
     * compiler validates the PE. Tiny synthetic unit fixtures remain EXEs. */
    if(bytes<64 || raw[0]!='M' || raw[1]!='Z')return 0;
    uint32_t offset=0;memcpy(&offset,raw+0x3c,4);
    if(offset>bytes || bytes-offset<24 || memcmp(raw+offset,"PE\0\0",4))return 0;
    uint16_t flags=0;memcpy(&flags,raw+offset+22,2);return !!(flags&0x2000);
}
static int module_name_equal(const char *a,const char *b) {
    for(unsigned i=0;i<128;i++) {
        unsigned x=(unsigned char)a[i],y=(unsigned char)b[i];
        if(x>='A' && x<='Z')x+=32;if(y>='A' && y<='Z')y+=32;
        if(x!=y)return 0;if(!x)return 1;
    }
    return 0;
}
static int library_headers_match(const JNPreparedImageProgram *p) {
    if(p->original_bytes<64)return 0;
    uint32_t offset;memcpy(&offset,p->original+0x3c,4);
    if(offset>p->original_bytes || p->original_bytes-offset<264)return 0;
    const uint8_t *optional=p->original+offset+24;
    uint64_t base;uint32_t entry,size,tls_rva,tls_size;
    memcpy(&base,optional+24,8);memcpy(&entry,optional+16,4);memcpy(&size,optional+56,4);
    memcpy(&tls_rva,optional+112+9*8,4);memcpy(&tls_size,optional+116+9*8,4);
    if(base!=p->base || size!=p->image_bytes || p->entry!=base+entry)return 0;
    if(!tls_rva && !tls_size)return !p->has_static_tls && (p->version==1 ||
        (!p->tls.index_rva && !p->tls.bytes && !p->tls.zeros && !p->tls.callback_count && !p->tls.callback_rva));
    if(p->version!=2 || !p->has_static_tls || tls_size!=40 || tls_rva>size || size-tls_rva<40)return 0;
    const JNPreparedStaticTLS *t=&p->tls;const uint8_t *dir=p->image+tls_rva;
    uint64_t first,end,index,callbacks;uint32_t zeros,flags;
    memcpy(&first,dir,8);memcpy(&end,dir+8,8);memcpy(&index,dir+16,8);memcpy(&callbacks,dir+24,8);
    memcpy(&zeros,dir+32,4);memcpy(&flags,dir+36,4);
    unsigned power=flags>>20;if((flags&~0xf00000U) || power>13)return 0;
    unsigned alignment=power ? 1U<<(power-1):16;
    if(end<first || end-first>65536 || zeros>65536-(end-first) ||
       t->bytes!=end-first || t->zeros!=zeros || t->alignment!=alignment || !t->index_rva ||
       t->index_rva>size || size-t->index_rva<4 || index!=base+t->index_rva ||
       (t->bytes && (!region(first,t->bytes,base,size) || t->template_rva!=first-base)) ||
       (!t->bytes && t->template_rva) || t->callback_count>64 || (t->callback_count && !t->callbacks))return 0;
    int writable=0,readable=!t->bytes;for(size_t i=0;i<p->section_count;i++) {
        const JNPreparedSection *s=p->sections+i;
        if((s->permissions&3)==3 && region(t->index_rva,4,s->rva,s->size))writable=1;
        if((s->permissions&1) && region(t->template_rva,t->bytes,s->rva,s->size))readable=1;
    }
    if(!writable || !readable || (t->index_rva<tls_rva+40 && tls_rva<t->index_rva+4))return 0;
    for(size_t i=0;i<p->import_count;i++)if(t->index_rva<p->imports[i].rva+8 && p->imports[i].rva<t->index_rva+4)return 0;
    if(!callbacks)return !t->callback_count && !t->callback_rva;
    if(callbacks!=base+t->callback_rva || !region(callbacks,(t->callback_count+1)*8,base,size))return 0;
    if(t->index_rva<t->callback_rva+(t->callback_count+1)*8 && t->callback_rva<t->index_rva+4)return 0;
    /* Validate the actual guest table length before indexing the compiler's
     * host callback array. A mismatched count must not read beyond that array. */
    for(size_t n=0;n<=t->callback_count;n++) {
        uint64_t value;memcpy(&value,p->image+t->callback_rva+n*8,8);
        if(n==t->callback_count ? value:!value)return 0;
    }
    for(size_t n=0;n<t->callback_count;n++) {
        uint64_t value;memcpy(&value,p->image+t->callback_rva+n*8,8);
        if(value!=t->callbacks[n])return 0;
        int found=0;for(size_t k=0;k<p->code_count;k++)if(p->code_targets[k]==value)found=1;
        if(!found)return 0;
    }
    return 1;
}
static int module_name_valid(const char *name) {
    if(!name)return 0;
    size_t n=0;while(n<128 && name[n]) {
        unsigned c=(unsigned char)name[n];
        if(!((c>='A' && c<='Z') || (c>='a' && c<='z') || (c>='0' && c<='9') || c=='_' || c=='-' || c=='.'))return 0;
        n++;
    }
    return n>4 && n<128 && module_name_equal(name+n-4,".dll");
}
static int only_root(JNPreparedSession *s) {
    if(s->context.slot || s->context.process->exited)return 0;
    for(unsigned i=1;i<PROCESS_THREADS;i++)if(s->context.process->threads[i])return 0;
    return 1;
}
int jn_prepared_image_map(JNPreparedSession *s,const JNPreparedImageProgram *p,const uint8_t *original,size_t bytes) {
    if(!s || !p || !original)return JN_PREPARED_INPUT;
    JNPreparedProcess *process=s->context.process;
    if(atomic_exchange_explicit(&process->executing,true,memory_order_acq_rel))return JN_PREPARED_BUSY;
    int status=JN_PREPARED_UNSUPPORTED;JNPreparedMappedImage mapped={0};unsigned slot=3;
    if(!only_root(s) || (jn_prepared_tls_callback_count && !process->primary_tls_deferred) || process->bindings)goto done;
    status=JN_PREPARED_INPUT;
    if((p->version!=1 && p->version!=2) || (p->guard_version!=1 && p->guard_version!=2) ||
       !module_name_valid(p->module) || module_name_equal(p->module,"kernel32.dll") || !p->execute ||
       !p->original || !p->image || bytes!=p->original_bytes || memcmp(original,p->original,bytes) ||
       !original_is_library(original,bytes) || !p->image_bytes || p->image_bytes>128U*1024*1024 ||
       p->base<UINT64_C(0x100000000) || p->base>=UINT64_C(0x1000000000) || (p->base&(PAGE_BYTES-1)) ||
       library_bytes(p)>UINT64_C(0x1000000000)-p->base || !p->section_count || p->section_count>97 || !p->sections ||
       !p->imports || !p->import_count || p->import_count>4096 || !p->code_targets || !p->code_count || p->code_count>65536 ||
       !p->return_sites || p->return_count>65536 || !p->exports || p->export_count>8192)goto done;
    if(!library_headers_match(p) || (p->has_static_tls && s->result.native_instructions))goto done;
    if(p->base<jn_prepared_base+mapped_image_bytes() && jn_prepared_base<p->base+library_bytes(p))goto done;
    for(unsigned i=0;i<3;i++) {
        const JNPreparedImageProgram *q=process->libraries[i].program;
        if(!q) { if(slot==3)slot=i;continue; }
        if(module_name_equal(p->module,q->module) || (p->base<q->base+library_bytes(q) && q->base<p->base+library_bytes(p)))goto done;
    }
    if(slot==3) { status=JN_PREPARED_MEMORY;goto done; }
    for(size_t i=0;i<p->section_count;i++) {
        const JNPreparedSection *a=p->sections+i;
        if(!a->size || a->rva>p->image_bytes || a->size>p->image_bytes-a->rva || a->permissions>7 || (a->permissions&6)==6)goto done;
        for(size_t j=0;j<i;j++)if(a->rva<p->sections[j].rva+p->sections[j].size && p->sections[j].rva<a->rva+a->size)goto done;
    }
    for(size_t i=0;i<p->import_count;i++)if(p->imports[i].rva>p->image_bytes || p->image_bytes-p->imports[i].rva<8 ||
            !p->imports[i].function || !p->imports[i].name || !p->imports[i].library)goto done;
    for(size_t i=0;i<p->code_count;i++)if(!region(p->code_targets[i],1,p->base,p->image_bytes) ||
            (i && p->code_targets[i]<=p->code_targets[i-1]))goto done;
    for(size_t i=0;i<p->return_count;i++)if(!region(p->return_sites[i],1,p->base,p->image_bytes))goto done;
    for(size_t i=0;i<p->export_count;i++)if(p->exports[i].kind>3 || (p->exports[i].rva &&
            !region(p->base+p->exports[i].rva,1,p->base,p->image_bytes)))goto done;
    mapped.program=p;mapped.image=malloc(library_bytes(p));
    mapped.pages=calloc(library_bytes(p)/PAGE_BYTES,1);mapped.dirty=calloc(library_bytes(p)/PAGE_BYTES,1);
    if(!mapped.image || !mapped.pages || !mapped.dirty) { status=JN_PREPARED_MEMORY;goto done; }
    memset(mapped.image,0,library_bytes(p));memcpy(mapped.image,p->image,p->image_bytes);
    for(size_t i=0;i<p->section_count;i++) {
        const JNPreparedSection *a=p->sections+i;
        for(size_t page=a->rva/PAGE_BYTES;page<=(a->rva+(size_t)a->size-1)/PAGE_BYTES;page++)mapped.pages[page]|=(uint8_t)a->permissions;
    }
    for(size_t page=0;page<library_bytes(p)/PAGE_BYTES;page++)if(mapped.pages[page])mapped.pages[page]=protection_from_permissions(mapped.pages[page]);
    uint32_t next_tls_end=process->static_tls_end;
    if(p->has_static_tls) {
        const JNPreparedStaticTLS *t=&p->tls;
        uint32_t offset=(next_tls_end+t->alignment-1)&~(t->alignment-1),extent=t->bytes+t->zeros;
        if(!extent)extent=1;
        if(offset>THREAD_SIZE-8192 || extent>THREAD_SIZE-8192-offset) { status=JN_PREPARED_MEMORY;goto done; }
        mapped.tls_offset=offset;next_tls_end=offset+extent;
        uint32_t index=slot+1;memcpy(mapped.image+t->index_rva,&index,4);
        mapped.dirty[t->index_rva/PAGE_BYTES]=mapped.dirty[(t->index_rva+3)/PAGE_BYTES]=1;
        if(!initialize_library_tls(&s->context,&mapped,slot)) { status=JN_PREPARED_MEMORY;goto done; }
    }
    process->libraries[slot]=mapped;memset(&mapped,0,sizeof(mapped));status=JN_PREPARED_OK;
    process->static_tls_end=next_tls_end;
done:
    free(mapped.image);free(mapped.pages);free(mapped.dirty);
    atomic_store_explicit(&process->executing,false,memory_order_release);return status;
}
static int resolve_image_import(JNPreparedSession *s,const JNPreparedImport *entry,JNPreparedImportResolver resolver,void *owner,uint64_t *target) {
    for(unsigned i=0;i<3;i++) {
        const JNPreparedImageProgram *p=s->context.process->libraries[i].program;
        if(!p || !module_name_equal(entry->library,p->module))continue;
        uint64_t ordinal=0;int by_ordinal=entry->name[0]=='#';
        if(by_ordinal) {
            const char *c=entry->name+1;if(!*c)return 0;
            for(;*c;c++) { if(*c<'0' || *c>'9' || ordinal>6553)return 0;ordinal=ordinal*10+(unsigned)(*c-'0'); }
            if(!ordinal || ordinal>65535)return 0;
        }
        for(size_t n=0;n<p->export_count;n++) {
            const JNPreparedExport *e=p->exports+n;
            if(!(by_ordinal ? ordinal==e->ordinal:e->name && !strcmp(e->name,entry->name)))continue;
            if(e->kind!=JN_PREPARED_EXPORT_CODE || !code_target(&s->cpu,p->base+e->rva))return 0;
            *target=p->base+e->rva;return 1;
        }
        return 0; /* Known module with missing/unsupported export never falls back. */
    }
    if(module_name_equal(entry->library,"kernel32.dll") && entry->function>=1 && entry->function<=3 &&
       !strcmp(entry->name,entry->function==1 ? "GetStdHandle":entry->function==2 ? "WriteFile":"ExitProcess")) {
        *target=IMPORT_BASE+entry->function;return 1;
    }
    const JNPreparedBackend *backend=s->context.backend;
    return resolver && resolver(owner,entry->library,entry->name,target)==JN_PREPARED_OK && *target &&
        backend && backend->accepts && backend->invoke && backend->accepts(backend->context,*target);
}
int jn_prepared_images_link(JNPreparedSession *s,JNPreparedImportResolver resolver,void *owner) {
    if(!s)return JN_PREPARED_INPUT;
    JNPreparedProcess *process=s->context.process;
    if(atomic_exchange_explicit(&process->executing,true,memory_order_acq_rel))return JN_PREPARED_BUSY;
    int status=JN_PREPARED_UNSUPPORTED;uint64_t *tables[4]={0};
    if(!only_root(s) || process->bindings || jn_prepared_import_count>4096)goto done;
    for(unsigned slot=0;slot<4;slot++) {
        JNPreparedMappedImage *m=slot ? process->libraries+slot-1:NULL;
        if(m && !m->program)continue;
        size_t count=m ? m->program->import_count:jn_prepared_import_count;
        const JNPreparedImport *imports=m ? m->program->imports:jn_prepared_imports;
        tables[slot]=calloc(count ? count:1,sizeof(uint64_t));
        if(!tables[slot]) { status=JN_PREPARED_MEMORY;goto done; }
        for(size_t n=0;n<count;n++)if(!resolve_image_import(s,imports+n,resolver,owner,tables[slot]+n))goto done;
    }
    /* Commit only after the complete graph resolves. Loader writes mark dirty
     * pages, just like root import/TLS initialization; no guest permission bypass. */
    for(unsigned slot=0;slot<4;slot++)if(tables[slot]) {
        JNPreparedMappedImage *m=slot ? process->libraries+slot-1:NULL;
        size_t count=m ? m->program->import_count:jn_prepared_import_count;
        const JNPreparedImport *imports=m ? m->program->imports:jn_prepared_imports;
        uint8_t *image=m ? m->image:process->image,*dirty=m ? m->dirty:process->image_dirty;
        for(size_t n=0;n<count;n++) {
            size_t rva=imports[n].rva;memcpy(image+rva,tables[slot]+n,8);
            dirty[rva/PAGE_BYTES]=dirty[(rva+7)/PAGE_BYTES]=1;
        }
        if(m)m->bindings=tables[slot];else process->bindings=tables[slot];tables[slot]=NULL;
    }
    status=JN_PREPARED_OK;
done:
    for(unsigned i=0;i<4;i++)free(tables[i]);
    atomic_store_explicit(&process->executing,false,memory_order_release);return status;
}
#include "PreparedImageLifecycle.inc"
#include "PreparedImageNamespace.inc"
static JNPreparedSession *create_image(const uint8_t *original,size_t bytes,const JNPreparedBackend *backend,int library,int defer_tls,int *status) {
    if(status)*status=JN_PREPARED_INPUT;
    if(!original || (jn_prepared_guard_version!=1 && jn_prepared_guard_version!=2) || !jn_prepared_image_size ||
       jn_prepared_image_size>SIZE_MAX-PAGE_BYTES || (jn_prepared_base&(PAGE_BYTES-1)) ||
       bytes!=jn_prepared_original_size || memcmp(original,jn_prepared_original,bytes))return NULL;
    if(original_is_library(original,bytes)!=library)return NULL;
    if(library && (jn_prepared_tls_template || jn_prepared_tls_index || jn_prepared_tls_bytes ||
                   jn_prepared_tls_zeros || jn_prepared_tls_callback_count)) {
        if(status)*status=JN_PREPARED_UNSUPPORTED;return NULL;
    }
    JNPreparedSession *session=calloc(1,sizeof(*session));
    if(!session) { if(status)*status=JN_PREPARED_MEMORY;return NULL; }
    session->context.process=calloc(1,sizeof(*session->context.process));
    if(!session->context.process) { free(session);if(status)*status=JN_PREPARED_MEMORY;return NULL; }
    atomic_init(&session->context.process->executing,false);
    session->context.process->primary_tls_deferred=(unsigned)defer_tls;
    session->context.process->static_tls_end=jn_prepared_tls_index ? jn_prepared_tls_bytes+jn_prepared_tls_zeros:0;
    if(jn_prepared_tls_index && !session->context.process->static_tls_end)session->context.process->static_tls_end=1;
    session->context.process->threads[0]=&session->context;
    session->context.stack_base=STACK_BASE;session->context.thread_base=THREAD_BASE;
    session->context.library_owner=(unsigned)library;
    atomic_init(&session->context.cancelled,false);
    session->context.result=&session->result;
    if(backend) { session->backend=*backend;session->context.backend=&session->backend; }
    /* VM reservations/queries describe whole guest pages. Logical image bytes,
     * exact section access bounds and the original file remain unchanged. */
    session->context.image=session->context.process->image=calloc(1,mapped_image_bytes());
    size_t pages=(jn_prepared_image_size+PAGE_BYTES-1)/PAGE_BYTES;
    session->context.image_pages=session->context.process->image_pages=calloc(pages,1);
    session->context.image_dirty=session->context.process->image_dirty=calloc(pages,1);
    session->context.stack=calloc(1,STACK_SIZE);
    session->context.thread=calloc(1,THREAD_SIZE);
    if(!session->context.image || !session->context.image_pages || !session->context.image_dirty || !session->context.stack || !session->context.thread) {
        if(status)*status=JN_PREPARED_MEMORY;
        jn_prepared_session_destroy(session);return NULL;
    }
    if(!allocate_identity(&session->context.process_id,&session->context.thread_id)) {
        if(status)*status=JN_PREPARED_MEMORY;
        jn_prepared_session_destroy(session);return NULL;
    }
    memset(session->context.stack_pages,4,sizeof(session->context.stack_pages));
    memset(session->context.thread_pages,4,sizeof(session->context.thread_pages));
    for(size_t index=0;index<jn_prepared_section_count;index++) {
        const JNPreparedSection *section=jn_prepared_sections+index;
        if(section->rva>jn_prepared_image_size || section->size>jn_prepared_image_size-section->rva) {
            if(status)*status=JN_PREPARED_INPUT;jn_prepared_session_destroy(session);return NULL;
        }
        if(!section->size)continue;
        size_t first=section->rva/PAGE_BYTES,last=(section->rva+(size_t)section->size-1)/PAGE_BYTES;
        for(size_t page=first;page<=last;page++)session->context.image_pages[page]|=(uint8_t)section->permissions;
    }
    for(size_t page=0;page<pages;page++)if(session->context.image_pages[page])
        session->context.image_pages[page]=protection_from_permissions(session->context.image_pages[page]);
    memcpy(session->context.image,jn_prepared_image,jn_prepared_image_size);
    /* Model a real Win64 caller: return address, then four eight-byte homes.
     * Callee prologues may spill into them before allocating their own frame. */
    uint64_t process_return=PROCESS_GATE;memcpy(session->context.stack+STACK_SIZE-ENTRY_HOME_BYTES-8,&process_return,8);
    for(size_t index=0;index<jn_prepared_import_count;index++) {
        uint64_t target=IMPORT_BASE+jn_prepared_imports[index].function;
        memcpy(session->context.image+jn_prepared_imports[index].rva,&target,8);
        size_t first=jn_prepared_imports[index].rva/PAGE_BYTES,last=(jn_prepared_imports[index].rva+(size_t)7)/PAGE_BYTES;
        session->context.image_dirty[first]=1;session->context.image_dirty[last]=1;
    }
    session->cpu.context=&session->context;session->cpu.ip=jn_prepared_entry;
    session->cpu.reg[4]=STACK_BASE+STACK_SIZE-ENTRY_HOME_BYTES-8;session->cpu.flags=0x202;
    session->cpu.gs_base=THREAD_BASE;session->cpu.mxcsr=0x1f80;session->cpu.x87_control=0x37f;
    uint64_t value=STACK_BASE+STACK_SIZE;memcpy(session->context.thread+8,&value,8);
    value=STACK_BASE;memcpy(session->context.thread+16,&value,8);
    value=THREAD_BASE;memcpy(session->context.thread+0x30,&value,8);
    value=session->context.process_id;memcpy(session->context.thread+0x40,&value,8);
    value=session->context.thread_id;memcpy(session->context.thread+0x48,&value,8);
    value=THREAD_BASE+4096;memcpy(session->context.thread+0x58,&value,8);
    value=THREAD_BASE+8192;memcpy(session->context.thread+4096,&value,8);
    if(jn_prepared_tls_index) {
        memset(session->context.image+jn_prepared_tls_index,0,4);
        session->context.image_dirty[jn_prepared_tls_index/PAGE_BYTES]=1;
        session->context.image_dirty[(jn_prepared_tls_index+(size_t)3)/PAGE_BYTES]=1;
        memcpy(session->context.thread+8192,session->context.image+jn_prepared_tls_template,jn_prepared_tls_bytes);
    }
    if(jn_prepared_tls_callback_count && !defer_tls) {
        JNPreparedCallback calls[CALLBACK_LIMIT]={0};
        for(size_t index=0;index<jn_prepared_tls_callback_count;index++) {
            calls[index].target=jn_prepared_tls_callbacks[index];calls[index].arguments[0]=jn_prepared_base;
            calls[index].arguments[1]=1;
        }
        session->cpu.reg[4]-=40;
        if(!jn_prepared_queue_callbacks(&session->cpu,calls,jn_prepared_tls_callback_count,0)) {
            if(status)*status=JN_PREPARED_CONTROL;jn_prepared_session_destroy(session);return NULL;
        }
        session->context.callbacks[0].tls=1;
        if(!start_queued_callbacks(&session->cpu)) {
            if(status)*status=JN_PREPARED_ABI;jn_prepared_session_destroy(session);return NULL;
        }
    }
    if(status)*status=JN_PREPARED_OK;
    return session;
}
JNPreparedSession *jn_prepared_session_create(const uint8_t *original,size_t bytes,const JNPreparedBackend *backend,int *status) {
    return create_image(original,bytes,backend,0,0,status);
}
JNPreparedSession *jn_prepared_session_create_for_images(const uint8_t *original,size_t bytes,const JNPreparedBackend *backend,int *status) {
    return create_image(original,bytes,backend,0,1,status);
}
JNPreparedSession *jn_prepared_library_image_create(const uint8_t *original,size_t bytes,const JNPreparedBackend *backend,int *status) {
    return create_image(original,bytes,backend,1,0,status);
}
static JNPreparedSession *create_worker(JNPreparedSession *parent,const JNPreparedCallback *entry,const JNPreparedWorkerServices *services,const JNPreparedSimpleCallbackHooks *simple,int *status) {
    if(status)*status=JN_PREPARED_INPUT;
    if(!parent || !entry)return NULL;
    JNPreparedProcess *process=parent->context.process;
    if(atomic_exchange_explicit(&process->executing,true,memory_order_acq_rel)) {
        if(status)*status=JN_PREPARED_BUSY;return NULL;
    }
    JNPreparedSession *worker=NULL;int failure=JN_PREPARED_UNSUPPORTED;unsigned slot;
    if(process->pending_exit || process->loader_owner || process->terminating_thread || process->loader_failed ||
       (process->loader_enabled && !process->loader_initialized))goto done;
    /* Full Win32/GDI sharing remains forbidden. Only an explicitly supplied
     * service contract may admit a restricted, process-owned worker backend. */
    if((jn_prepared_tls_callback_count && !process->loader_initialized) || (parent->context.backend && !services))goto done;
    if(process->loader_initialized && (!loader_tls_valid(&parent->cpu,3) ||
       (jn_prepared_tls_bytes && !jn_prepared_memory(&parent->cpu,jn_prepared_base+jn_prepared_tls_template,jn_prepared_tls_bytes,0))))goto done;
    for(unsigned i=0;i<3;i++) {
        JNPreparedMappedImage *m=process->libraries+i;
        if(m->program && m->program->has_static_tls) {
            if(!process->loader_initialized || !loader_tls_valid(&parent->cpu,i))goto done;
            const JNPreparedStaticTLS *t=&m->program->tls;
            if(t->bytes && !jn_prepared_memory(&parent->cpu,m->program->base+t->template_rva,t->bytes,0))goto done;
        }
    }
    if(services) {
        if(!parent->context.backend || services->backend.context!=parent->context.backend->context ||
           !services->backend.accepts || !services->backend.invoke || !services->reserve || !services->release ||
           services->range_count>4 || (services->range_count && !services->backend.memory))goto done;
        for(size_t i=0;i<services->range_count;i++) {
            uint64_t base=services->ranges[i].base,bytes=services->ranges[i].bytes;
            if(!bytes || base>=UINT64_C(0x800000000000) || bytes>UINT64_C(0x800000000000)-base ||
               (base<STACK_BASE+PROCESS_THREADS*STACK_SIZE && STACK_BASE<base+bytes) ||
               (base<THREAD_BASE+PROCESS_THREADS*THREAD_SIZE && THREAD_BASE<base+bytes) ||
               (base<jn_prepared_base+mapped_image_bytes() && jn_prepared_base<base+bytes))goto done;
            for(size_t j=0;j<i;j++)if(base<services->ranges[j].base+services->ranges[j].bytes && services->ranges[j].base<base+bytes)goto done;
            for(unsigned j=0;j<3;j++) {
                const JNPreparedImageProgram *p=process->libraries[j].program;
                if(p && base<p->base+library_bytes(p) && p->base<base+bytes)goto done;
            }
        }
    }
    failure=JN_PREPARED_CONTROL;
    if(process->exited || !code_target(&parent->cpu,entry->target))goto done;
    /* Whole worker namespace must be disjoint from the image. These ranges
     * are internal reservations, not arbitrary guest-selectable addresses. */
    if(jn_prepared_base>UINT64_MAX-mapped_image_bytes() ||
       (jn_prepared_base<STACK_BASE+PROCESS_THREADS*STACK_SIZE && STACK_BASE<jn_prepared_base+mapped_image_bytes()) ||
       (jn_prepared_base<THREAD_BASE+PROCESS_THREADS*THREAD_SIZE && THREAD_BASE<jn_prepared_base+mapped_image_bytes()))goto done;
    for(slot=1;slot<PROCESS_THREADS;slot++)if(!process->threads[slot])break;
    failure=JN_PREPARED_MEMORY;if(slot==PROCESS_THREADS)goto done;
    worker=calloc(1,sizeof(*worker));if(!worker)goto done;
    worker->context.stack=calloc(1,STACK_SIZE);worker->context.thread=calloc(1,THREAD_SIZE);
    if(!worker->context.stack || !worker->context.thread)goto failed;
    worker->context.thread_id=allocate_thread_identity();if(!worker->context.thread_id)goto failed;
    worker->context.process=process;worker->context.slot=slot;worker->context.worker=1;
    worker->context.process_id=parent->context.process_id;
    worker->context.result=&worker->result;atomic_init(&worker->context.cancelled,false);
    worker->context.image=process->image;worker->context.image_pages=process->image_pages;worker->context.image_dirty=process->image_dirty;
    worker->context.stack_base=STACK_BASE+slot*STACK_SIZE;worker->context.thread_base=THREAD_BASE+slot*THREAD_SIZE;
    memset(worker->context.stack_pages,4,sizeof(worker->context.stack_pages));
    memset(worker->context.thread_pages,4,sizeof(worker->context.thread_pages));
    worker->cpu.context=&worker->context;worker->cpu.ip=entry->target;
    worker->cpu.reg[4]=worker->context.stack_base+STACK_SIZE-ENTRY_HOME_BYTES-8;
    worker->cpu.reg[1]=entry->arguments[0];worker->cpu.reg[2]=entry->arguments[1];
    worker->cpu.reg[8]=entry->arguments[2];worker->cpu.reg[9]=entry->arguments[3];
    worker->cpu.flags=0x202;worker->cpu.gs_base=worker->context.thread_base;
    worker->cpu.mxcsr=0x1f80;worker->cpu.x87_control=0x37f;
    uint64_t value=PROCESS_GATE;memcpy(worker->context.stack+STACK_SIZE-ENTRY_HOME_BYTES-8,&value,8);
    if(simple) {
        static atomic_uint_fast64_t next_simple=1;
        uint_fast64_t id=atomic_load_explicit(&next_simple,memory_order_relaxed);
        for(;;) {
            if(id>UINT32_MAX)goto failed;
            if(atomic_compare_exchange_weak_explicit(&next_simple,&id,id+1,memory_order_relaxed,memory_order_relaxed))break;
        }
        worker->context.simple_instance=JN_PREPARED_CALLBACK_BASE+(uint64_t)id*16;
        worker->context.simple_entry=entry->target;worker->context.simple_hooks=*simple;
        worker->cpu.reg[1]=worker->context.simple_instance;
        value=SIMPLE_GATE;memcpy(worker->context.stack+STACK_SIZE-ENTRY_HOME_BYTES-8,&value,8);
    }
    value=worker->context.stack_base+STACK_SIZE;memcpy(worker->context.thread+8,&value,8);
    value=worker->context.stack_base;memcpy(worker->context.thread+16,&value,8);
    value=worker->context.thread_base;memcpy(worker->context.thread+0x30,&value,8);
    value=worker->context.process_id;memcpy(worker->context.thread+0x40,&value,8);
    value=worker->context.thread_id;memcpy(worker->context.thread+0x48,&value,8);
    value=worker->context.thread_base+4096;memcpy(worker->context.thread+0x58,&value,8);
    value=worker->context.thread_base+8192;memcpy(worker->context.thread+4096,&value,8);
    if(jn_prepared_tls_index)memcpy(worker->context.thread+8192,process->image+jn_prepared_tls_template,jn_prepared_tls_bytes);
    for(unsigned i=0;i<3;i++)if(!initialize_library_tls(&worker->context,process->libraries+i,i))goto failed;
    if(services) {
        failure=services->reserve(services->backend.context,worker->context.process_id,worker->context.thread_id);
        if(failure!=JN_PREPARED_OK)goto failed;
        worker->context.worker_services=*services;worker->context.has_worker_services=1;
        worker->backend=services->backend;worker->context.backend=&worker->backend;
    }
    process->threads[slot]=&worker->context;
    if(process->loader_initialized)loader_notifications(&worker->context,LOADER_THREAD_ATTACH);
    failure=JN_PREPARED_OK;goto done;
failed:
    free(worker->context.stack);free(worker->context.thread);free(worker);worker=NULL;
done:
    atomic_store_explicit(&process->executing,false,memory_order_release);
    if(status)*status=failure;return worker;
}
JNPreparedSession *jn_prepared_worker_create(JNPreparedSession *parent,const JNPreparedCallback *entry,int *status) {
    return create_worker(parent,entry,NULL,NULL,status);
}
JNPreparedSession *jn_prepared_worker_create_with_services(JNPreparedSession *parent,const JNPreparedCallback *entry,const JNPreparedWorkerServices *services,int *status) {
    if(!services) { if(status)*status=JN_PREPARED_INPUT;return NULL; }
    return create_worker(parent,entry,services,NULL,status);
}
#include "PreparedSimpleCallbacks.inc"
int jn_prepared_session_step(JNPreparedSession *session,unsigned quota,JNPreparedResult *result) {
    if(!result)return JN_PREPARED_INPUT;
    memset(result,0,sizeof(*result));result->status=JN_PREPARED_INPUT;
    if(!session || !quota || quota>JN_PREPARED_MAX_SLICE)return result->status;
    if(session->context.library_owner) {
        result->status=JN_PREPARED_UNSUPPORTED;return result->status;
    }
    if(atomic_exchange_explicit(&session->context.process->executing,true,memory_order_acq_rel)) {
        result->status=JN_PREPARED_BUSY;return result->status;
    }
    JNPreparedResult *current=&session->result;
    JNPreparedProcess *process=session->context.process;
    if(process->primary_tls_deferred && !process->loader_enabled) {
        result->status=JN_PREPARED_UNSUPPORTED;atomic_store_explicit(&process->executing,false,memory_order_release);return result->status;
    }
    for(unsigned i=0;i<3;i++)if(process->libraries[i].program && process->libraries[i].program->has_static_tls && !process->loader_enabled) {
        result->status=JN_PREPARED_UNSUPPORTED;atomic_store_explicit(&process->executing,false,memory_order_release);return result->status;
    }
    if(process->loader_failed || (!process->exited && ((process->loader_owner && process->loader_owner!=session->context.thread_id) ||
       (process->terminating_thread && process->terminating_thread!=session->context.thread_id)))) {
        result->status=process->loader_failed ? JN_PREPARED_INITIALIZATION_FAILED:JN_PREPARED_BUSY;
        atomic_store_explicit(&process->executing,false,memory_order_release);return result->status;
    }
    for(unsigned i=0;i<3;i++)if(session->context.process->libraries[i].program && !session->context.process->bindings) {
        atomic_store_explicit(&session->context.process->executing,false,memory_order_release);
        result->status=JN_PREPARED_UNSUPPORTED;return result->status;
    }
    if(!current->exited && !current->worker_returned && (current->status==JN_PREPARED_OK || current->status==JN_PREPARED_BUDGET)) {
        current->status=JN_PREPARED_OK;session->context.remaining=quota;
        int finished;
        for(;;) {
            if(session->context.loader.returned || (session->context.loader.phase && !session->context.loader.active) ||
               (process->terminating_thread==session->context.thread_id && !session->context.loader.active)) {
                if(!loader_pump(session)) { finished=0;break; }
                if(current->exited || current->worker_returned) { finished=1;break; }
            }
            if(current->callback_returned && !session->context.loader.phase) { finished=1;break; }
            JNPreparedMappedImage *m=library_at(&session->cpu,session->cpu.ip);
            session->context.executing_image=m ? (unsigned)(m-session->context.process->libraries)+1:0;
            finished=m ? m->program->execute(&session->cpu):jn_prepared_execute(&session->cpu);
            if(current->status!=JN_PREPARED_OK && current->status!=JN_PREPARED_BUDGET)break;
            if(!current->status && (session->context.loader.returned ||
               (session->context.loader.phase && !session->context.loader.active) ||
               (process->terminating_thread==session->context.thread_id && !session->context.loader.active)))continue;
            if(finished!=2)break;
            if(current->status || !jn_prepared_dispatch_transfer(&session->cpu)) {
                finished=jn_prepared_stop(&session->cpu,JN_PREPARED_CONTROL,session->cpu.ip);break;
            }
        }
        if(!finished && !current->status)current->status=JN_PREPARED_ACCESS;
        if(!current->status && !current->exited && !current->worker_returned && !current->callback_returned)current->status=JN_PREPARED_CONTROL;
        if(current->status!=JN_PREPARED_BUDGET)current->stop_address=session->cpu.ip;
    }
    *result=*current;
    atomic_store_explicit(&session->context.process->executing,false,memory_order_release);
    return result->status;
}
int jn_prepared_session_inspect(JNPreparedSession *session,JNPreparedGuestSnapshot *snapshot) {
    if(!session || !snapshot || atomic_exchange_explicit(&session->context.process->executing,true,memory_order_acq_rel))return 0;
    snapshot->ip=session->cpu.ip;memcpy(snapshot->reg,session->cpu.reg,sizeof(snapshot->reg));snapshot->flags=session->cpu.flags;
    atomic_store_explicit(&session->context.process->executing,false,memory_order_release);return 1;
}
void jn_prepared_session_cancel(JNPreparedSession *session) {
    if(session)atomic_store_explicit(&session->context.cancelled,true,memory_order_release);
}
void jn_prepared_session_destroy(JNPreparedSession *session) {
    if(session)(void)jn_prepared_session_release(session);
}
int jn_prepared_session_release(JNPreparedSession *session) {
    if(!session)return JN_PREPARED_INPUT;
    JNPreparedProcess *process=session->context.process;
    if(atomic_exchange_explicit(&process->executing,true,memory_order_acq_rel))return JN_PREPARED_BUSY;
    int cancelled=atomic_load_explicit(&session->context.cancelled,memory_order_acquire);
    if(session->context.loader.phase && !cancelled && !process->loader_failed && !process->exited) {
        atomic_store_explicit(&process->executing,false,memory_order_release);return JN_PREPARED_BUSY;
    }
    if(!session->context.worker && process->loader_enabled && process->attached_mask && !process->exited &&
       !process->loader_failed && !cancelled && (session->result.status==JN_PREPARED_OK || session->result.status==JN_PREPARED_BUDGET)) {
        atomic_store_explicit(&process->executing,false,memory_order_release);return JN_PREPARED_BUSY;
    }
    if(session->context.worker && !session->result.worker_returned && !session->result.exited &&
       (session->result.status==JN_PREPARED_OK || session->result.status==JN_PREPARED_BUDGET) &&
       !cancelled && !process->loader_failed) {
        atomic_store_explicit(&process->executing,false,memory_order_release);return JN_PREPARED_BUSY;
    }
    if(session->context.has_worker_services) {
        JNPreparedWorkerServices *services=&session->context.worker_services;
        int status=services->release(services->backend.context,session->context.process_id,session->context.thread_id);
        if(status!=JN_PREPARED_OK) {
            atomic_store_explicit(&process->executing,false,memory_order_release);return status;
        }
    }
    if(cancelled && process->loader_enabled && !process->exited) {
        process->loader_failed=1;process->loader_owner=0;
    }
    /* Hooks are owned by accepted enumerations, including one queued before
     * its first guest instruction. Dispose under the lease before CPU/stack
     * teardown. Never call guest code during an abort or fabricate a return. */
    for(unsigned i=0;i<CALLBACK_DEPTH;i++)dispose_enumeration(session->context.callbacks+i,0);
    process->threads[session->context.slot]=NULL;
    free(session->context.stack);free(session->context.thread);free(session);
    unsigned live=0;for(unsigned i=0;i<PROCESS_THREADS;i++)live+=process->threads[i]!=NULL;
    if(!live) {
        for(unsigned i=0;i<3;i++) {
            free(process->libraries[i].image);free(process->libraries[i].pages);
            free(process->libraries[i].dirty);free(process->libraries[i].bindings);
        }
        free(process->bindings);free(process->image);free(process->image_pages);free(process->image_dirty);free(process);
    }
    else atomic_store_explicit(&process->executing,false,memory_order_release);
    return JN_PREPARED_OK;
}
int jn_prepared_run_with_backend(const uint8_t *original,size_t bytes,JNPreparedResult *result,const JNPreparedBackend *backend) {
    if(!result)return JN_PREPARED_INPUT;
    memset(result,0,sizeof(*result));
    int status=JN_PREPARED_INPUT;
    JNPreparedSession *session=jn_prepared_session_create(original,bytes,backend,&status);
    if(session) { status=jn_prepared_session_step(session,100000,result);jn_prepared_session_destroy(session); }
    else result->status=(uint32_t)status;
    return status;
}
int jn_prepared_run(const uint8_t *original,size_t bytes,JNPreparedResult *result) {
    return jn_prepared_run_with_backend(original,bytes,result,NULL);
}
