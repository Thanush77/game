// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeWineBridge.h"
#include "JitFreeFastClock.h"
#include "JitFreeProcessLifecycle.h"
#include "JitFreeSession.h"
#ifdef PC_JF_WINSOCK
#include "JitFreeWinsockBridge.h"
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
#include "JitFreeOpenGLLifecycle.h"
#endif
#ifdef PC_JF_CRYPT32
#include "JitFreeCrypt32Bridge.h"
#endif
#include "JitFreeGuestMemory.h"
#include "JitFreeProcessEnvironment.h"
#include "JitFreeFileSystem.h"
#include "JitFreePEImage.h"
#include "JitFreeMetalBridge.h"
#ifdef PC_JF_SHADERS
#include "JitFreeShaderBridge.h"
#endif
#include "JitFreeWin32Syscalls.h"
#include "JitFreeWin32KernelTypes.h"
#ifdef PC_JF_NATIVE_MEMORY
#include "JitFreeNativeMemoryProbe.h"
#endif
#if defined(PC_JF_API_BACKING) || defined(PC_JF_BLOCK_DISPATCH) || defined(PC_BLINK_AOT_BLOCKS)
#include "BlinkUnicornAdapter.h"
#endif
#include <unicorn/unicorn.h>
#include <string.h>
#include <stdlib.h>
#include <stdatomic.h>
#include <time.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <errno.h>
#if defined(PC_JF_NT_TRACE) || defined(PC_JSNOW_NATIVE_MAIN)
#include <stdio.h>
#endif

#define PAGE 4096ULL
#define STACK 0x70000000ULL
#define STACK_BYTES 0x10000ULL
#define INITIAL_SP (STACK+STACK_BYTES-40)
#define GATES 0x71000000ULL
#define RETURN_GATE (GATES+0xff0)
#define TEB 0x72000000ULL
#define TEB_BYTES 0x4000ULL
#define TLS_VECTOR 0x72010000ULL
#define TLS_DATA 0x76000000ULL
#define SHARED_USER_DATA 0x7ffe0000ULL
#define SYSCALL_GATE (GATES+0x100)
#define UNIX_GATE (GATES+0x200)
#define MODULE_LIMIT 256
#define TLS_LIMIT (1024*1024ULL)
#define PROCESS_TLS_LIMIT (16*1024*1024ULL)

#define JF_THREAD_LIMIT PC_JF_THREAD_LIMIT
#ifndef PC_JF_KERNEL_OBJECT_LIMIT
#define PC_JF_KERNEL_OBJECT_LIMIT 128
#endif
#if PC_JF_KERNEL_OBJECT_LIMIT<128 || PC_JF_KERNEL_OBJECT_LIMIT>4096
#error Experimental kernel object table must be bounded from128 to4096
#endif
#define JF_OBJECT_LIMIT PC_JF_KERNEL_OBJECT_LIMIT
#define JF_WAIT_LIMIT 64
#define JF_NT_SLICE_QUANTUM 256U
#define JF_METAL_LISTENER_LIMIT 32
#define JF_METAL_NOTIFICATION_LIMIT 128
#define JF_UNIX_FAILURE_LIMIT 64
_Static_assert(JF_WAIT_LIMIT==PC_JF_THREAD_WAIT_OBJECT_LIMIT,"snapshot matches bounded guest wait set");
enum { JF_RUNNABLE=1, JF_WAITING, JF_EXITED };
enum { JF_OBJECT_THREAD=1, JF_OBJECT_MANUAL_EVENT, JF_OBJECT_AUTO_EVENT, JF_OBJECT_SEMAPHORE, JF_OBJECT_PROCESS, JF_OBJECT_MUTANT };
typedef struct {
    uc_context *context;
    uint64_t stack,stack_bytes,teb,entry,parameter,wait_deadline,creation_time;
    uint64_t nt_syscall_calls,alert_address;
    uint32_t last_nt_syscall;
    uint64_t exception_frames[16];
    unsigned exception_depth;
    unsigned state,id,suspended,exit_code,attach_module,started,alert_pending,alert_waiting;
    unsigned wait_count,wait_all,delay_only,wait_objects[JF_WAIT_LIMIT];
    uint64_t metal_listener;
    uint64_t retired; // diagnostic: instructions retired in this thread's slices
} JFThread;
typedef struct {
    unsigned type,value,maximum,open,generation,target_pid;
    unsigned owner_tid,recursion,abandoned;
    unsigned async_references;
} JFObject;
typedef struct { uint64_t handle;unsigned thread_plus_one,cancelled; } JFMetalListener;
typedef struct {
    uint64_t listener,event,value;
    unsigned object_index;
} JFMetalNotification;

typedef struct {
    const PCJitFreeModule *modules;
    size_t count, tls_bytes;
    const PCJitFreeClockProvider *provider;
    PCJitFreeGuestMemory *memory;
    PCJitFreeProcessEnvironment *environment;
    PCJitFreeFileSystem *files;
    PCJitFreeMetalBridge *metal;
#ifdef PC_JF_SHADERS
    PCJitFreeShaderBridge *shaders;
#endif
#ifdef PC_JF_WINSOCK
    PCJitFreeWinsockBridge *winsock;
    int winsock_library_fd;
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
    PCJitFreeOpenGLLifecycle *opengl;
    int opengl_library_fd;
#endif
#ifdef PC_JF_CRYPT32
    PCJitFreeCrypt32Bridge *crypt32;
    int crypt32_library_fd;
#endif
#ifdef PC_JF_NATIVE_MEMORY
    PCJitFreeNativeMemory *native_memory;
#endif
    uint64_t metal_module_base;
    int metal_library_fd;
    PCJitFreeResult *result;
    uint64_t deadline, return_value;
    int returned;
    uint64_t thread_start_thunk;
    uint64_t wine_loader_entry,wine_user_thread_entry;
    uint64_t wine_callback_entry,callback_slices;
    uint64_t wine_exception_entry;
    unsigned memory_fault_pending;
    struct JFCallbackFrame *callback_frame;
    unsigned callback_depth;
    JFUserState user;
    PCJitFreeKeyboardProvider keyboard;
    JFGdiState gdi;
    uint32_t native_call_limit;
    uint32_t slice_nt_start;
    unsigned context_restored,last_thread_exit_code;
    uint32_t *module_pages[MODULE_LIMIT];
    unsigned scheduler_active,current_thread,thread_count,object_count,yield_requested;
    unsigned thread_high_watermark;
    JFThread threads[JF_THREAD_LIMIT];
    JFObject objects[JF_OBJECT_LIMIT];
    uint16_t process_name[1024];
    size_t process_name_chars;
    uint64_t creation_time;
    PCJitFreeSession *session;
    uint32_t process_id,parent_process_id,first_thread_id;
    uint32_t pointer_cookie;
    JFMetalListener metal_listeners[JF_METAL_LISTENER_LIMIT];
    JFMetalNotification metal_notifications[JF_METAL_NOTIFICATION_LIMIT];
    uint64_t metal_notification_poll;
    unsigned metal_notification_count;
    uint64_t vm_observed_peak_virtual,vm_observed_peak_commit,vm_observed_peak_private;
#ifdef PC_JSNOW_NATIVE_MAIN
    // First unique failures only: no buffers, account data or per-call logging.
    struct { uint64_t token,code;uint32_t status; } unix_failures[JF_UNIX_FAILURE_LIMIT];
    unsigned unix_failure_count;
    struct { uint64_t code;uint32_t status,missing; } nt_failures[JF_UNIX_FAILURE_LIMIT];
    unsigned nt_failure_count;
#endif
} Process;

struct PCJitFreeProcess {
    Process process;
    PCJitFreeClockProvider clock;
    uc_engine *uc;
    PCJitFreeModule *owned_modules;
    uint32_t state;
    int owns_metal;
#ifdef PC_JF_WINSOCK
    int owns_winsock;
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
    int owns_opengl;
#endif
#ifdef PC_JF_CRYPT32
    int owns_crypt32;
#endif
#ifdef PC_JF_NATIVE_MEMORY
    PCJitFreeNativeMemory *helper;
    int helper_attached,owns_helper;
#endif
};

struct PCJitFreeSession {
    PCJitFreeProcess *processes[PC_JF_SESSION_PROCESS_LIMIT];
    uint64_t deadline;
    uint32_t capacity,count,next_pid,next_slice,state;
    PCJitFreeChildProvider child_provider;
    void *child_context;
    void (*destroy_child_context)(void *);
    PCJitFreeResult child_results[PC_JF_SESSION_PROCESS_LIMIT];
};
static uint32_t kernel_pid(const Process *p) { return p->process_id ? p->process_id : 1; }
static uint32_t native_call_limit(const Process *p) { return p->native_call_limit ? p->native_call_limit : 4096; }
static uint32_t kernel_first_tid(const Process *p) { return p->first_thread_id ? p->first_thread_id : 2; }

static uint64_t now_us(void) { return pc_jf_monotonic_us(); }
static void observe_main_entry(uc_engine *uc,uint64_t address,uint32_t size,void *opaque) {
    (void)uc;(void)address;(void)size;
    ((PCJitFreeResult *)opaque)->main_entry_started=1;
}
static int range(uint64_t address, size_t bytes, uint64_t base, size_t length) {
    return address >= base && bytes <= length && address-base <= length-bytes;
}
static int module_access(const PCJitFreeModule *m, uint64_t address, size_t bytes, uint32_t permission) {
    for (size_t i=0;i<m->section_count;i++) {
        const PCJitFreeSection *s=&m->sections[i];
        if ((s->protection&permission)==permission && range(address,bytes,m->base+s->offset,s->size)) return 1;
    }
    return 0;
}
static int guest_access(const Process *p, uint64_t address, size_t bytes, uint32_t permission) {
    if (!(permission&UC_PROT_EXEC)) {
        if (permission==UC_PROT_READ && range(address,bytes,SHARED_USER_DATA,2*PAGE)) return 1;
        if (range(address,bytes,STACK,STACK_BYTES)) return 1;
        for(unsigned i=1;i<p->thread_count;i++) {
            const JFThread *t=&p->threads[i];
            if(range(address,bytes,t->stack,t->stack_bytes) || range(address,bytes,t->teb,TEB_BYTES))return 1;
        }
        if (range(address,bytes,TEB,TEB_BYTES) || range(address,bytes,TLS_VECTOR,2*PAGE) ||
            (p->tls_bytes && range(address,bytes,TLS_DATA,p->tls_bytes))) return 1;
    }
    for (size_t i=0;i<p->count;i++) {
        const PCJitFreeModule *m=&p->modules[i];
        if(p->module_pages[i] && bytes && range(address,bytes,m->base,m->length)) {
            size_t first=(size_t)(address-m->base)/PAGE,last=(size_t)(address-m->base+bytes-1)/PAGE;
            int allowed=1;
            for(size_t page=first;page<=last;page++) {
                uint32_t flags=p->module_pages[i][page],actual=flags==2 ? 1 : flags==4 || flags==8 ? 3 :
                    flags==0x10 ? 4 : flags==0x20 ? 5 : flags==0x40 || flags==0x80 ? 7 : 0;
                if((actual&permission)!=permission) { allowed=0;break; }
            }
            if(allowed)return 1;
        } else if(module_access(m,address,bytes,permission))return 1;
    }
    if (pc_jf_environment_access(p->environment,address,bytes,permission)) return 1;
    if (pc_jf_files_access(p->files,address,bytes,permission)) return 1;
    return pc_jf_memory_access(p->memory,address,bytes,permission);
}
static int environment_access(void *context,uint64_t address,size_t bytes,uint32_t permission) {
    return guest_access(context,address,bytes,permission);
}
typedef struct { uc_engine *uc; Process *process; } MetalMemory;
static int metal_access(void *context,uint64_t address,size_t bytes,uint32_t permission) {
    return guest_access(((MetalMemory *)context)->process,address,bytes,permission);
}
static int32_t metal_read(void *context,uint64_t address,void *destination,size_t bytes) {
    return (int32_t)uc_mem_read(((MetalMemory *)context)->uc,address,destination,bytes);
}
static int32_t metal_write(void *context,uint64_t address,const void *source,size_t bytes) {
    return (int32_t)uc_mem_write(((MetalMemory *)context)->uc,address,source,bytes);
}
#ifdef PC_BLINK_DIRECT_BACKING
static uint32_t metal_map_shared(void *context,void *storage,size_t length,uint64_t *address) {
    uc_err error=pc_jf_memory_map_shared(context,storage,length,address);
#ifdef PC_JF_NT_TRACE
    fprintf(stderr,"[interpreted-metal-shared-map] bytes=%zu error=%u guest=%llx\n",length,
        (unsigned)error,(unsigned long long)(error ? 0 : *address));
#endif
    return error==UC_ERR_OK ? 0 : error==UC_ERR_NOMEM ? 0xc000009aU : 0xc0000001U;
}
static uint32_t metal_unmap_shared(void *context,uint64_t address,size_t length) {
    return pc_jf_memory_unmap_shared(context,address,length)==UC_ERR_OK ? 0 : 0xc0000001U;
}
#endif
static void stop(uc_engine *uc, Process *p, int status) {
    if (!p->result->status) p->result->status=status;
    if (uc) uc_emu_stop(uc);
}
static int check(uc_engine *uc, Process *p, uc_err error) {
#ifdef PC_JF_NATIVE_MEMORY
    if(p->native_memory) {
        PCJitFreeNativeMemoryStats stats;
        pc_jf_native_memory_stats(p->native_memory,&stats);
        // A callback stop ends only one cooperative slice. Promote an
        // exceptional native write/return failure before that slice can be
        // resumed, including nested guest callbacks and process teardown.
        if(stats.failures)error=UC_ERR_EXCEPTION;
    }
#endif
    if (error==UC_ERR_OK) return 1;
    if (!p->result->status) {
        p->result->engine_error=(int32_t)error;
        if (uc) uc_reg_read(uc,UC_X86_REG_RIP,&p->result->fault_instruction_pointer);
        stop(uc,p,PC_JF_ENGINE);
    }
    return 0;
}
static bool memory_fault(uc_engine *uc, uc_mem_type type, uint64_t address,
                         int size, int64_t value, void *context) {
    (void)size; (void)value;
    Process *p=context;
    p->result->fault_address=address;
    p->result->fault_access_type=(uint32_t)type;
    p->memory_fault_pending=1;
    uc_reg_read(uc,UC_X86_REG_RIP,&p->result->fault_instruction_pointer);
    return false; // Report the actual guest fault; never pretend access succeeded.
}
static int read_reg(uc_engine *uc, Process *p, int reg, uint64_t *value) {
    return check(uc,p,uc_reg_read(uc,reg,value));
}
static int write_reg(uc_engine *uc, Process *p, int reg, uint64_t value) {
    return check(uc,p,uc_reg_write(uc,reg,&value));
}
static int wine_refresh_shared_time(uc_engine *,Process *);
static int wine_dispatch_hardware_exception(uc_engine *,Process *,uc_err);
static uint32_t metal_notifications_poll(uc_engine *,Process *,uint64_t,uint64_t *);
static uint32_t wine_process_vm_counters(uc_engine *,Process *,const uint64_t[11]);
static uint32_t wine_raise_exception(uc_engine *,Process *,const uint64_t[11]);
static uint32_t kernel_create_user_process(uc_engine *,Process *,const uint64_t[11]);
#include "JitFreeThreadKernel.inc"
#include "JitFreeMetalListenerKernel.inc"
#include "JitFreeWineLoaderKernel.inc"
#include "JitFreeProcessMemoryKernel.inc"
#include "JitFreeExceptionKernel.inc"
#include "JitFreeCallbackKernel.inc"
#include "JitFreeWin32Kernel.inc"

static int metal_owned_window(void *context,uint64_t hwnd,uint32_t *width,uint32_t *height) {
    Process *p=context;JFUserWindow *window=user_window(p,hwnd);
    if(!window || window->destroying || window->width<=0 || window->height<=0)return 0;
    *width=(uint32_t)window->width;*height=(uint32_t)window->height;return 1;
}

#ifdef PC_JSNOW_NATIVE_MAIN
static void record_nt_failure(uc_engine *uc,Process *p,uint64_t code,uint32_t status,unsigned missing,uint64_t caller,const uint64_t *a) {
    // Status codes can be expected probes; record evidence, not an attribution.
    if(!missing && (status&0xc0000000U)!=0xc0000000U)return;
    if(p->nt_failure_count>=JF_UNIX_FAILURE_LIMIT)return;
    for(unsigned i=0;i<p->nt_failure_count;i++)
        if(p->nt_failures[i].code==code && p->nt_failures[i].status==status &&
           p->nt_failures[i].missing==missing)return;
    unsigned index=p->nt_failure_count++;
    p->nt_failures[index].code=code;p->nt_failures[index].status=status;p->nt_failures[index].missing=missing;
    fprintf(stderr,"[native-nt-failure] processID=%u threadID=%u code=%llx status=%x missing=%u caller=%llx whenUs=%llu\n",
        kernel_pid(p),p->thread_count ? p->threads[p->current_thread].id : 0,
        (unsigned long long)code,status,missing,(unsigned long long)caller,(unsigned long long)now_us());
    if(code==0x35) {
        // Capture only shape/flags, never filenames. Search masks and optional
        // event/APC arguments distinguish different directory-query failures.
        unsigned chars=0,non_ascii=0,separators=0,mask_readable=0;
        uint8_t descriptor[16];
        if(a[9] && guest_access(p,a[9],sizeof(descriptor),UC_PROT_READ) &&
           !uc_mem_read(uc,a[9],descriptor,sizeof(descriptor))) {
            uint16_t bytes=loader_u16(descriptor);uint64_t data=loader_u64(descriptor+8);
            if(!(bytes&1) && bytes<=512 && (!bytes || guest_access(p,data,bytes,UC_PROT_READ))) {
                uint16_t mask[256];
                if(!bytes || !uc_mem_read(uc,data,mask,bytes)) {
                    mask_readable=1;chars=bytes/2;
                    for(unsigned i=0;i<chars;i++) {
                        non_ascii+=mask[i]>127;
                        separators+=!mask[i] || mask[i]=='/' || mask[i]=='\\' || mask[i]==':';
                    }
                }
            }
        }
        fprintf(stderr,"[native-directory-failure] status=%x class=%u length=%u event=%u apc=%u apcContext=%u single=%u restart=%u mask=%u maskReadable=%u maskChars=%u nonASCII=%u invalidSeparators=%u\n",
            status,(unsigned)a[7],(unsigned)a[6],a[1]!=0,a[2]!=0,a[3]!=0,(unsigned)(uint8_t)a[8],
            (unsigned)(uint8_t)a[10],a[9]!=0,mask_readable,chars,non_ascii,separators);
    }
}
#endif
static void syscall_gate(uc_engine *uc, Process *p, uint64_t sp) {
    PCJitFreeResult *r=p->result;
    uint64_t number=0, target=0, a[PC_JF_WIN32_SYSCALL_ARGUMENT_LIMIT]={0}; uint32_t status=0xc0000002U;
    // Wine x64 syscall stub adds a return address below its normal Win64 frame.
    if ((sp&15)!=0 || !thread_stack_access(p,sp,48)) { stop(uc,p,PC_JF_ABI); return; }
    if (r->nt_syscall_calls>=native_call_limit(p)) { r->native_call_budget_kind=1;stop(uc,p,PC_JF_BUDGET); return; }
    if (!check(uc,p,uc_mem_read(uc,sp,&target,8))) return;
    if (!guest_access(p,target,1,UC_PROT_EXEC)) { stop(uc,p,PC_JF_ABI); return; }
    if (
        !read_reg(uc,p,UC_X86_REG_RAX,&number) || !read_reg(uc,p,UC_X86_REG_R10,&a[0]) ||
        !read_reg(uc,p,UC_X86_REG_RDX,&a[1]) || !read_reg(uc,p,UC_X86_REG_R8,&a[2]) ||
        !read_reg(uc,p,UC_X86_REG_R9,&a[3])) return;
    // Section mapping has ten arguments; section creation has seven.
    // NtCreateFile has eleven arguments; NtReadFile has nine. Wine's x64
    // dispatcher return address adds eight bytes to the ordinary Win64 offsets.
    size_t argc=(number==0x3d || number==0xbe) ? 2 : number==0x05 ? 3 : (number==0x36 || number==0x26) ? 4 : (number==0x55 || number==0x35 || number==0x85 || number==0x89) ? 11 : number==0x28 ? 10 : number==0x06 ? 9 : (number==0x4a || number==0x1d) ? 7 : 6;
    const PCJFWin32SyscallABI *win32=pc_jf_win32_syscall_abi((uint32_t)number);
    if((number&0xf000)==0x1000)argc=win32 ? win32->argument_count : 0;
    size_t frame_bytes=48+(argc>4 ? (argc-4)*8 : 0);
    if (argc>PC_JF_WIN32_SYSCALL_ARGUMENT_LIMIT || !thread_stack_access(p,sp,frame_bytes)) { stop(uc,p,PC_JF_ABI); return; }
    for (size_t i=4;i<argc;i++) if (!check(uc,p,uc_mem_read(uc,sp+16+i*8,&a[i],8))) return;
    r->nt_syscall_calls++; r->last_nt_syscall=(uint32_t)number;
    if(p->thread_count && p->current_thread<p->thread_count) {
        JFThread *thread=&p->threads[p->current_thread];
        thread->nt_syscall_calls++;thread->last_nt_syscall=(uint32_t)number;
    }
#ifdef PC_JF_NT_TRACE
    if(number==0x14b8 || number==0x136b)user_trace_messageboxes(uc,p,sp,stderr);
#endif
    // IDs verified against the pinned x64 Wine NTDLL and its real export stubs.
    p->context_restored=0;
    uint64_t user_value=0;int user_handled=0,user_missing=0;
    if (wine_callback_nt_call(uc,p,(uint32_t)number,a,&status)) {
        if(status==0xc0000002U)r->nt_unimplemented_calls++;
        if(p->result->status)return;
    } else if ((user_handled=user_nt_call(uc,p,(uint32_t)number,a,&user_value))) {
        r->user_kernel_calls++;status=(uint32_t)user_value;
        if(p->result->status)return;
    } else if (wine_loader_nt_call(uc,p,(uint32_t)number,a,&status)) {
        if(status==0xc0000002U)r->nt_unimplemented_calls++;
        if(p->result->status)return;
    } else if (kernel_nt_call(uc,p,(uint32_t)number,a,&status)) {
        if (status==0xc0000002U) r->nt_unimplemented_calls++;
        if (p->result->status) return;
    } else if (number==0x18 || number==0x50 || number==0x1e) {
        uint32_t function=number==0x18 ? PC_JF_NT_ALLOCATE : number==0x50 ? PC_JF_NT_PROTECT : PC_JF_NT_FREE;
        uc_err error=UC_ERR_OK;
        if (number==0x50 && pc_jf_files_nt_call(p->files,(uint32_t)number,a,environment_access,p,&status,&error)) {
            if (!check(uc,p,error)) return;
        } else if (!check(uc,p,pc_jf_memory_nt_call(p->memory,function,a,&status))) return;
    } else if (number==0x31 || number==0x5a) {
        int64_t value=0, frequency=0;
        int valid=guest_access(p,a[0],8,UC_PROT_WRITE);
        if (number==0x31) valid=valid && (!a[1] || guest_access(p,a[1],8,UC_PROT_WRITE));
        status=0xc0000005U;
        if (!valid) r->rejected_pointers++;
        else {
            if (number==0x31) { r->counter_calls++; status=(uint32_t)p->provider->counter(&value,a[1] ? &frequency : NULL); }
            else { r->system_time_calls++; status=(uint32_t)p->provider->system_time(&value); }
            if (!status) {
                if (!check(uc,p,uc_mem_write(uc,a[0],&value,8))) return;
                if (number==0x31 && a[1] && !check(uc,p,uc_mem_write(uc,a[1],&frequency,8))) return;
            }
        }
    } else if (number==0x23 && (uint32_t)a[2]==1000) {
        // Match genuine MemoryWineLoadUnixLib: ReturnLength is unused.
        // Optional aliasing or an invalid ReturnLength must not affect output.
        status=a[4]!=8 ? 0xc0000004U : a[0]!=UINT64_MAX ? 0xc0000008U : 0xc000000dU;
        uint64_t token=0;
        if(p->metal && (p->metal_library_fd>=0 ? pc_jf_files_image_matches_fd(p->files,a[1],p->metal_library_fd) :
            a[1]==p->metal_module_base))token=PC_JF_METAL_MODULE_TOKEN;
#ifdef PC_JF_WINSOCK
        if(p->winsock && pc_jf_files_image_matches_fd(p->files,a[1],p->winsock_library_fd))token=PC_JF_WINSOCK_MODULE_TOKEN;
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
        if(p->opengl && pc_jf_files_image_matches_fd(p->files,a[1],p->opengl_library_fd))token=PC_JF_OPENGL_MODULE_TOKEN;
#endif
#ifdef PC_JF_CRYPT32
        if(p->crypt32 && pc_jf_files_image_matches_fd(p->files,a[1],p->crypt32_library_fd))token=PC_JF_CRYPT32_MODULE_TOKEN;
#endif
        if (a[0]==UINT64_MAX && token && a[4]==8) {
            if (!guest_access(p,a[3],8,UC_PROT_WRITE)) {
                status=0xc0000005U; r->rejected_pointers++;
            } else {
                if (!check(uc,p,uc_mem_write(uc,a[3],&token,8))) return;
                status=0; r->unix_library_bindings++;
            }
        }
    } else {
        uc_err error=UC_ERR_OK;
        if (pc_jf_files_nt_call(p->files,(uint32_t)number,a,environment_access,p,&status,&error) ||
            pc_jf_environment_nt_call(p->environment,(uint32_t)number,a,environment_access,p,&status,&error)) {
            if (!check(uc,p,error)) return;
        } else {
            r->nt_unimplemented_calls++;
            if(win32 && p->user.width) {
                // USER/GDI BOOL/HANDLE/LRESULT failure is zero + Win32 error,
                // not a positive NTSTATUS mistaken by guest code for success.
                user_handled=1;user_value=0;status=0;user_error(uc,p,120);
                user_missing=1;
            }
        }
    }
    r->last_nt_status=status;
#ifdef PC_JSNOW_NATIVE_MAIN
    record_nt_failure(uc,p,number,status,(unsigned)user_missing,target,a);
#endif
    (void)user_missing;
#ifdef PC_JF_NT_TRACE
    if(number==0x89 && a[8] && a[8]<=UINT64_MAX-0x70 && guest_access(p,a[8]+0x60,16,UC_PROT_READ)) {
        uint8_t descriptor[16];uint64_t buffer=0;uint16_t length=0;
        if(!uc_mem_read(uc,a[8]+0x60,descriptor,sizeof(descriptor))) {
            memcpy(&length,descriptor,2);memcpy(&buffer,descriptor+8,8);
            uint16_t text[1024]={0};
            if(!(length&1) && length && length<=2046 && guest_access(p,buffer,length,UC_PROT_READ) &&
               !uc_mem_read(uc,buffer,text,length)) {
                size_t first=0;
                for(size_t i=0;i<(size_t)length/2;i++)if(text[i]=='\\' || text[i]=='/')first=i+1;
                fputs("[nt-create-user-process] image=",stderr);
                for(size_t i=first;i<(size_t)length/2;i++)fputc(text[i]>=32 && text[i]<127 ? (int)text[i] : '?',stderr);
                fputc('\n',stderr);
            }
        }
    }
    if(win32)fprintf(stderr,"[interpreted-win32] %s: %u arguments; implementation %s\n",win32->name,
        win32->argument_count,user_missing || status==0xc0000002U ? "missing" : "handled");
    if(win32) { fprintf(stderr,"[win32-args]");for(size_t i=0;i<argc;i++)fprintf(stderr," %llx",(unsigned long long)a[i]);fprintf(stderr,"\n"); }
    fprintf(stderr,"[interpreted-nt] %x(%llx,%llx,%llx,%llx,%llx,%llx) -> %x pid=%u\n",
        (unsigned)number,(unsigned long long)a[0],(unsigned long long)a[1],
        (unsigned long long)a[2],(unsigned long long)a[3],(unsigned long long)a[4],(unsigned long long)a[5],status,kernel_pid(p));
    if(status==0xc0000002U)fprintf(stderr,"[nt-missing-return] syscall=%x target=%llx\n",
        (unsigned)number,(unsigned long long)target);
#endif
    if(p->context_restored || p->returned) {
        if(p->scheduler_active)uc_emu_stop(uc);
        return;
    }
    if (!write_reg(uc,p,UC_X86_REG_RAX,user_handled ? user_value : status) || !write_reg(uc,p,UC_X86_REG_RSP,sp+8)) return;
    write_reg(uc,p,UC_X86_REG_RIP,target);
    // Instruction slices alone are unfair to threads that spend their time
    // inside native call gates. Preempt only AFTER returning the exact result
    // and return PC. Nested USER callbacks must complete before switching.
    if(p->scheduler_active && !p->callback_depth &&
       r->nt_syscall_calls-p->slice_nt_start>=JF_NT_SLICE_QUANTUM)p->yield_requested=1;
    if(p->yield_requested && p->scheduler_active) uc_emu_stop(uc);
}
#ifdef PC_JSNOW_NATIVE_MAIN
static void record_unix_failure(Process *p,uint64_t token,uint64_t code,uint32_t status,uint64_t caller) {
    if(!(status&0x80000000U) || p->unix_failure_count>=JF_UNIX_FAILURE_LIMIT)return;
    for(unsigned i=0;i<p->unix_failure_count;i++)
        if(p->unix_failures[i].token==token && p->unix_failures[i].code==code &&
           p->unix_failures[i].status==status)return;
    unsigned index=p->unix_failure_count++;
    p->unix_failures[index].token=token;p->unix_failures[index].code=code;
    p->unix_failures[index].status=status;
    fprintf(stderr,"[native-unix-failure] processID=%u threadID=%u token=%llx code=%llu status=%x caller=%llx whenUs=%llu\n",
        kernel_pid(p),p->thread_count ? p->threads[p->current_thread].id : 0,
        (unsigned long long)token,(unsigned long long)code,status,(unsigned long long)caller,(unsigned long long)now_us());
}
#endif
static void gate(uc_engine *uc, uint64_t address, uint32_t size, void *context) {
    (void)size;
    Process *p=context; PCJitFreeResult *r=p->result;
    uint64_t sp=0, target=0, first=0, second=0;
    if (!read_reg(uc,p,UC_X86_REG_RSP,&sp)) return;
    if (address==THREAD_GATE) { thread_return_gate(uc,p,sp);return; }
    if (address==SYSCALL_GATE) { syscall_gate(uc,p,sp); return; }
    if (address==UNIX_GATE) {
        uint64_t token=0, code=0, arguments=0;
        uint32_t status=0xc0000002U;
        if ((sp&15)!=8 || !thread_stack_access(p,sp,40)) { stop(uc,p,PC_JF_ABI); return; }
        if (!check(uc,p,uc_mem_read(uc,sp,&target,8)) ||
            !read_reg(uc,p,UC_X86_REG_RCX,&token) || !read_reg(uc,p,UC_X86_REG_RDX,&code) ||
            !read_reg(uc,p,UC_X86_REG_R8,&arguments)) return;
        if (!guest_access(p,target,1,UC_PROT_EXEC)) { stop(uc,p,PC_JF_ABI); return; }
        if (r->unix_library_calls+r->unix_unimplemented_calls>=native_call_limit(p)) { r->native_call_budget_kind=2;stop(uc,p,PC_JF_BUDGET); return; }
        if(p->wine_loader_entry && !token && code==7 &&
           module_access(&p->modules[0],target,1,UC_PROT_EXEC)) {
            // Pinned NTDLL's unix_system_time_precise: one writable FILETIME
            // result, no object, callback or native pointer. Other libraries
            // and NTDLL Unix ordinals remain explicitly unsupported.
            r->unix_library_calls++;
            if(!guest_access(p,arguments,8,UC_PROT_WRITE)) {
                status=0xc0000005U;r->rejected_pointers++;
            } else {
                int64_t wall=0;status=(uint32_t)p->provider->system_time(&wall);
                if(!status && !check(uc,p,uc_mem_write(uc,arguments,&wall,8)))return;
            }
        } else if(p->wine_loader_entry && !token && code==1 &&
                  module_access(&p->modules[0],target,1,UC_PROT_EXEC)) {
            r->unix_library_calls++;status=wine_unwind_builtin_lookup(uc,p,arguments);
        } else if(p->wine_loader_entry && !token && code==2 &&
                  module_access(&p->modules[0],target,1,UC_PROT_EXEC)) {
            r->unix_library_calls++;status=wine_debug_write(uc,p,arguments);
        } else if (p->metal && token==PC_JF_METAL_MODULE_TOKEN) {
            r->unix_library_calls++;
#ifdef PC_JF_NT_TRACE
            if(code==18 || code==19 || code==21) {
                uint64_t frame[3];uint8_t info[48];size_t length=code==21 ? 48 : 32;
                if(user_trace_read(uc,p,arguments,frame,sizeof(frame)) && user_trace_read(uc,p,frame[1],info,length)) {
                    fprintf(stderr,"[interpreted-metal-resource-input] code=%u descriptor=",(uint32_t)code);
                    for(unsigned i=0;i<length;i++)fprintf(stderr,"%02x",info[i]);fputc('\n',stderr);
                }
            }
            if(code==102) {
                uint64_t frame[3];if(user_trace_read(uc,p,arguments,frame,sizeof(frame)))
                    fprintf(stderr,"[interpreted-event-wait] command=%llx event=%llx value=%llu\n",
                        (unsigned long long)frame[0],(unsigned long long)frame[1],(unsigned long long)frame[2]);
            }
            if(code==32) {
                uint64_t frame[3];PCJitFreeMetalRenderPassInfo pass;
                if(user_trace_read(uc,p,arguments,frame,sizeof(frame)) &&
                   user_trace_read(uc,p,frame[1],&pass,sizeof(pass))) {
                    fprintf(stderr,"[interpreted-render-pass] command=%llx size=%ux%u samples=%u depth=%llx stencil=%llx colors=",
                        (unsigned long long)frame[0],pass.render_target_width,pass.render_target_height,
                        pass.default_raster_sample_count,(unsigned long long)pass.depth.texture,(unsigned long long)pass.stencil.texture);
                    for(unsigned i=0;i<8;i++)if(pass.colors[i].texture)
                        fprintf(stderr,"%u:%llx/%u/%u/mip%u/slice%u,",i,(unsigned long long)pass.colors[i].texture,
                            pass.colors[i].load_action,pass.colors[i].store_action,pass.colors[i].level,pass.colors[i].slice);
                    fputc('\n',stderr);
                }
            }
            if(code==38 || code==36) {
                uint64_t frame[2];
                if(user_trace_read(uc,p,arguments,frame,sizeof(frame))) {
                    uint64_t seen[128],node=frame[1];unsigned count=0;
                    fprintf(stderr,"[interpreted-%s-commands] encoder=%llx types=",code==38 ? "render" : "blit",(unsigned long long)frame[0]);
                    while(node && count<128) {
                        unsigned i=0;for(;i<count;i++)if(seen[i]==node)break;
                        if(i<count) { fputs("cycle",stderr);break; }
                        uint8_t head[48]={0};if(!user_trace_read(uc,p,node,head,16)) { fputs("unreadable",stderr);break; }
                        uint16_t type=loader_u16(head);
                        seen[count++]=node;fprintf(stderr,"%u,",type);node=loader_u64(head+8);
                        // Values that decide whether a draw can produce visible pixels
                        // (winemetal.h wmtcmd_render_* layouts). Diagnostic only.
                        if(code==38 && (type==1 || type==13 || type==15 || type==17 || type==19) &&
                           user_trace_read(uc,p,seen[count-1],head,48)) {
                            float color[4];memcpy(color,head+16,16);
                            if(type==1)fprintf(stderr,"[res=%llx usage=%u stages=%u]",(unsigned long long)loader_u64(head+16),loader_u32(head+24),head[28]);
                            else if(type==15)fprintf(stderr,"[pso=%llx]",(unsigned long long)loader_u64(head+16));
                            else if(type==17)fprintf(stderr,"[blend=%.3f,%.3f,%.3f,%.3f]",color[0],color[1],color[2],color[3]);
                            else if(type==19)fprintf(stderr,"[draw prim=%u start=%llu count=%llu inst=%u]",head[16],
                                (unsigned long long)loader_u64(head+24),(unsigned long long)loader_u64(head+32),loader_u32(head+40));
                            else {
                                double viewport[6];
                                if(head[24] && user_trace_read(uc,p,loader_u64(head+16),viewport,sizeof(viewport)))
                                    fprintf(stderr,"[viewport %.0f,%.0f %.0fx%.0f z%.1f-%.1f n=%u]",viewport[0],viewport[1],viewport[2],viewport[3],viewport[4],viewport[5],head[24]);
                            }
                        }
                    }
                    fputc('\n',stderr);
                }
            }
#endif
            MetalMemory memory_context={uc,p};
            PCJitFreeMetalGuestMemory memory={&memory_context,metal_access,metal_read,metal_write};
            pc_jf_metal_set_thread(p->metal,p->thread_count ? p->threads[p->current_thread].teb : TEB);
            if(!pc_jf_metal_bind_windows(p->metal,p,metal_owned_window)) {
                stop(uc,p,PC_JF_INPUT);return;
            }
            int32_t error;
#ifdef PC_JF_SHADERS
            if(p->shaders && pc_jf_shader_argument_bytes((uint32_t)code)) {
                error=pc_jf_shader_call(p->shaders,(uint32_t)code,arguments,&memory,&status);
                PCJitFreeShaderStats stats;pc_jf_shader_stats(p->shaders,&stats);
                r->shader_object_capacity=stats.capacity;r->shader_live_objects=stats.live_objects;
                r->shader_peak_objects=stats.peak_objects;r->shader_capacity_failures=stats.object_capacity_failures;
                r->shader_live_bytes=stats.live_bytes;r->shader_peak_bytes=stats.peak_bytes;
            }
            else
#endif
            if(code==104 || (code>=108 && code<=110)) {
                status=metal_listener_call(uc,p,(uint32_t)code,arguments);error=0;
            } else error=pc_jf_metal_call(p->metal,token,(uint32_t)code,arguments,
                    pc_jf_metal_argument_bytes((uint32_t)code),&memory,&status);
            if (error<0) { stop(uc,p,PC_JF_INPUT); return; }
            if (!check(uc,p,(uc_err)error)) return;
#ifdef PC_JF_NT_TRACE
            fprintf(stderr,"[interpreted-metal-result] code=%u status=%x pid=%u\n",(uint32_t)code,status,kernel_pid(p));
#endif
        }
#ifdef PC_JF_WINSOCK
        else if(p->winsock && token==PC_JF_WINSOCK_MODULE_TOKEN) {
            r->unix_library_calls++;
            MetalMemory memory_context={uc,p};
            PCJitFreeMetalGuestMemory memory={&memory_context,metal_access,metal_read,metal_write};
            int32_t error=pc_jf_winsock_call(p->winsock,token,(uint32_t)code,arguments,&memory,&status);
            if(error<0) { stop(uc,p,PC_JF_INPUT);return; }
            if(!check(uc,p,(uc_err)error))return;
        }
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
        else if(p->opengl && token==PC_JF_OPENGL_MODULE_TOKEN) {
            r->unix_library_calls++;
            MetalMemory memory_context={uc,p};
            PCJitFreeMetalGuestMemory memory={&memory_context,metal_access,metal_read,metal_write};
            int32_t error=pc_jf_opengl_call(p->opengl,token,(uint32_t)code,arguments,p->thread_count ? p->threads[p->current_thread].teb : TEB,&memory,&status);
            if(error<0) { stop(uc,p,PC_JF_INPUT);return; }
            if(!check(uc,p,(uc_err)error))return;
        }
#endif
#ifdef PC_JF_CRYPT32
        else if(p->crypt32 && token==PC_JF_CRYPT32_MODULE_TOKEN) {
            r->unix_library_calls++;
            MetalMemory memory_context={uc,p};
            PCJitFreeMetalGuestMemory memory={&memory_context,metal_access,metal_read,metal_write};
            int32_t error=pc_jf_crypt32_call(p->crypt32,token,(uint32_t)code,arguments,&memory,&status);
            if(error<0) { stop(uc,p,PC_JF_INPUT);return; }
            if(!check(uc,p,(uc_err)error))return;
        }
#endif
        else r->unix_unimplemented_calls++; // Preserve real NOT_IMPLEMENTED for other libraries.
#ifdef PC_JSNOW_NATIVE_MAIN
        record_unix_failure(p,token,code,status,target);
#endif
        if (!write_reg(uc,p,UC_X86_REG_RAX,status) || !write_reg(uc,p,UC_X86_REG_RSP,sp+8)) return;
        write_reg(uc,p,UC_X86_REG_RIP,target);
        if(p->yield_requested && p->scheduler_active && !p->callback_depth)uc_emu_stop(uc);
        return;
    }
    if (address==RETURN_GATE) {
        if (p->current_thread || sp!=INITIAL_SP+8) { stop(uc,p,PC_JF_ABI); return; }
        if (!read_reg(uc,p,UC_X86_REG_RAX,&p->return_value)) return;
        p->returned=1; uc_emu_stop(uc); return;
    }
    if (address<GATES || address>GATES+(PC_JF_CURRENT_PROCESS-1)*16 || (address-GATES)%16 ||
        (sp&15)!=8 || !thread_stack_access(p,sp,40)) {
        stop(uc,p,PC_JF_ABI); return;
    }
    if (r->counter_calls+r->system_time_calls+r->memory_api_calls>=native_call_limit(p)) { r->native_call_budget_kind=3;stop(uc,p,PC_JF_BUDGET); return; }
    if (!check(uc,p,uc_mem_read(uc,sp,&target,8)) || !read_reg(uc,p,UC_X86_REG_RCX,&first)) return;
    if (!guest_access(p,target,1,UC_PROT_EXEC)) { stop(uc,p,PC_JF_ABI); return; }
    if (address>=GATES+(PC_JF_VIRTUAL_ALLOC-1)*16) {
        uint64_t arguments[4]={first,0,0,0}, returned=0;
        if (!read_reg(uc,p,UC_X86_REG_RDX,&arguments[1]) || !read_reg(uc,p,UC_X86_REG_R8,&arguments[2]) ||
            !read_reg(uc,p,UC_X86_REG_R9,&arguments[3]) ||
            !check(uc,p,pc_jf_memory_call(p->memory,(uint32_t)((address-GATES)/16+1),arguments,&returned))) return;
        if (!write_reg(uc,p,UC_X86_REG_RAX,returned) || !write_reg(uc,p,UC_X86_REG_RSP,sp+8)) return;
        write_reg(uc,p,UC_X86_REG_RIP,target); return;
    }
    int valid=guest_access(p,first,8,UC_PROT_WRITE);
    int64_t value=0, frequency=0;
    uint32_t status=0xc0000005U;
    if (address==GATES) {
        r->counter_calls++;
        if (!read_reg(uc,p,UC_X86_REG_RDX,&second)) return;
        valid=valid && (!second || guest_access(p,second,8,UC_PROT_WRITE));
        if (valid) {
            status=(uint32_t)p->provider->counter(&value,second ? &frequency : NULL);
            if (!status) {
                if (!check(uc,p,uc_mem_write(uc,first,&value,8))) return;
                if (second && !check(uc,p,uc_mem_write(uc,second,&frequency,8))) return;
            }
        }
    } else {
        r->system_time_calls++;
        if (valid) {
            status=(uint32_t)p->provider->system_time(&value);
            if (!status && !check(uc,p,uc_mem_write(uc,first,&value,8))) return;
        }
    }
    if (!valid) r->rejected_pointers++;
    if (!write_reg(uc,p,UC_X86_REG_RAX,status) || !write_reg(uc,p,UC_X86_REG_RSP,sp+8)) return;
    write_reg(uc,p,UC_X86_REG_RIP,target);
}
static int call(uc_engine *uc, Process *p, uint64_t address, uint64_t first, uint64_t second) {
    uint64_t now=now_us(), sentinel=RETURN_GATE;
    if (!now || now>=p->deadline) { stop(uc,p,PC_JF_BUDGET); return 0; }
    p->returned=0;
    // Include the caller's 32-byte Win64 home area above the return address.
    if (!write_reg(uc,p,UC_X86_REG_RSP,INITIAL_SP) ||
        !write_reg(uc,p,UC_X86_REG_RCX,first) || !write_reg(uc,p,UC_X86_REG_RDX,second) ||
        !write_reg(uc,p,UC_X86_REG_R8,0) || !write_reg(uc,p,UC_X86_REG_R9,0) ||
        !check(uc,p,uc_mem_write(uc,INITIAL_SP,&sentinel,8))) return 0;
    if (p->scheduler_active) return thread_run(uc,p,address);
    // A DLL call may cross any mapped image; the return gate ends this call.
    // Real CRT locale initialization visits its character tables. Allow the
    // documented two-million-instruction phase budget while retaining the
    // shared two-second wall-clock deadline and explicit timeout failure.
    if (!check(uc,p,uc_emu_start(uc,address,0,p->deadline-now,2000000))) return 0;
    if (p->result->status) return 0;
    if (!p->returned) { stop(uc,p,PC_JF_BUDGET); return 0; }
    return 1;
}
static int zero(uc_engine *uc, Process *p, uint64_t base, size_t length) {
    const uint8_t bytes[4096]={0};
    for (size_t offset=0;offset<length;offset+=sizeof(bytes))
        if (!check(uc,p,uc_mem_write(uc,base+offset,bytes,sizeof(bytes)))) return 0;
    return 1;
}

static void process_free_modules(PCJitFreeProcess *owner) {
    if(!owner->owned_modules)return;
    for(size_t i=0;i<owner->process.count;i++) {
        PCJitFreeModule *m=&owner->owned_modules[i];
        free(m->image);free((void *)m->sections);free((void *)m->api_imports);
        if(m->tls) { free((void *)m->tls->callback_rvas);free((void *)m->tls); }
    }
    free(owner->owned_modules);owner->owned_modules=NULL;
}
static int process_copy_modules(PCJitFreeProcess *owner,const PCJitFreeModule *source,size_t count) {
    owner->owned_modules=calloc(count,sizeof(*owner->owned_modules));
    if(!owner->owned_modules)return 0;
    for(size_t i=0;i<count;i++) {
        const PCJitFreeModule *input=&source[i];PCJitFreeModule *copy=&owner->owned_modules[i];
        *copy=*input;copy->image=NULL;copy->sections=NULL;copy->api_imports=NULL;copy->tls=NULL;
        copy->image=malloc(input->length);
        PCJitFreeSection *sections=malloc(input->section_count*sizeof(*sections));copy->sections=sections;
        if(!copy->image || !sections)return 0;
        memcpy(copy->image,input->image,input->length);memcpy(sections,input->sections,input->section_count*sizeof(*sections));
        if(input->api_import_count) {
            PCJitFreeImport *imports=malloc(input->api_import_count*sizeof(*imports));copy->api_imports=imports;
            if(!imports)return 0;
            memcpy(imports,input->api_imports,input->api_import_count*sizeof(*imports));
        }
        if(input->tls) {
            PCJitFreeTLS *tls=malloc(sizeof(*tls));copy->tls=tls;
            if(!tls)return 0;
            *tls=*input->tls;tls->callback_rvas=NULL;
            if(tls->callback_count) {
                uint32_t *callbacks=malloc(tls->callback_count*sizeof(*callbacks));tls->callback_rvas=callbacks;
                if(!callbacks)return 0;
                memcpy(callbacks,input->tls->callback_rvas,tls->callback_count*sizeof(*callbacks));
            }
        }
    }
    return 1;
}

static void process_run(const PCJitFreeModule *modules, size_t count, size_t main_index,
                             const PCJitFreeClockProvider *provider,
                             const PCJitFreeProcessConfig *config, PCJitFreeResult *r,PCJitFreeProcess **prepared) {
    if (!r) return;
    memset(r,0,sizeof(*r)); r->status=PC_JF_INPUT; r->failed_module=UINT32_MAX;
    if (!modules || !count || count>MODULE_LIMIT || main_index>=count || !provider ||
        !provider->counter || !provider->system_time || modules[main_index].is_dll) return;
    size_t tls_sizes[MODULE_LIMIT]={0}, tls_offsets[MODULE_LIMIT]={0};
    unsigned char attached[MODULE_LIMIT]={0};
    size_t total_bytes=0, tls_bytes=0, total_imports=0;
    for (size_t n=0;n<count;n++) {
        const PCJitFreeModule *m=&modules[n]; r->failed_module=(uint32_t)n;
        if (!m->image || !m->sections || !m->section_count || m->section_count>96 ||
            m->length<PAGE || m->length>256*1024*1024ULL || (m->length&(PAGE-1)) ||
            m->base<0x100000000ULL || (m->base&(PAGE-1)) || m->base>UINT64_MAX-m->length ||
            m->is_dll>1 || (!m->is_dll && n!=main_index) || m->entry_rva>=m->length ||
            (!m->entry_rva && !m->is_dll) || m->api_import_count>65536 ||
            (m->api_import_count && !m->api_imports)) return;
        if (m->length>512*1024*1024ULL-total_bytes) return;
        total_bytes+=m->length;
        if (m->api_import_count>65536-total_imports) return;
        total_imports+=m->api_import_count;
        for (size_t j=0;j<n;j++) {
            const PCJitFreeModule *prior=&modules[j];
            if (m->base<prior->base+prior->length && prior->base<m->base+m->length) return;
        }
        for (size_t i=0;i<m->section_count;i++) {
            const PCJitFreeSection *s=&m->sections[i];
            if (s->offset<PAGE || (s->offset&(PAGE-1)) || !s->size || (s->size&(PAGE-1)) ||
                s->offset>m->length || s->size>m->length-s->offset || (s->protection&~7U)) return;
            for (size_t j=0;j<i;j++) {
                const PCJitFreeSection *t=&m->sections[j];
                if (s->offset<(uint64_t)t->offset+t->size && t->offset<(uint64_t)s->offset+s->size) return;
            }
        }
        if (m->entry_rva && !module_access(m,m->base+m->entry_rva,1,UC_PROT_EXEC)) return;
        for (size_t i=0;i<m->api_import_count;i++) {
            const PCJitFreeImport *im=&m->api_imports[i];
            if ((im->iat_rva&7) || im->iat_rva>m->length-8 ||
                im->function<PC_JF_COUNTER || im->function>PC_JF_CURRENT_PROCESS ||
                !module_access(m,m->base+im->iat_rva,8,UC_PROT_READ)) return;
            for (size_t j=0;j<i;j++) if (m->api_imports[j].iat_rva==im->iat_rva) return;
        }
        const PCJitFreeTLS *tls=m->tls;
        if (!tls) continue;
        uint64_t bytes=(uint64_t)tls->template_bytes+tls->zero_fill_bytes;
        if (bytes>TLS_LIMIT || tls->slot_index>=1024 || tls->callback_reason!=1 || tls->callback_count>128 ||
            (tls->callback_count && !tls->callback_rvas) || tls->template_rva>m->length ||
            tls->template_bytes>m->length-tls->template_rva ||
            (tls->template_bytes && !module_access(m,m->base+tls->template_rva,tls->template_bytes,UC_PROT_READ)) ||
            (tls->index_rva && !module_access(m,m->base+tls->index_rva,4,UC_PROT_WRITE)) ||
            (bytes && !tls->index_rva)) return;
        for (size_t j=0;j<n;j++) if (modules[j].tls && modules[j].tls->slot_index==tls->slot_index) return;
        for (size_t j=0;j<tls->callback_count;j++)
            if (tls->callback_rvas[j]>=m->length || !module_access(m,m->base+tls->callback_rvas[j],1,UC_PROT_EXEC)) return;
        size_t size=bytes ? (size_t)((bytes+PAGE-1)&~(PAGE-1)) : PAGE;
        if (size>PROCESS_TLS_LIMIT-tls_bytes) return;
        tls_offsets[n]=tls_bytes; tls_sizes[n]=size; tls_bytes+=size;
    }
    r->status=PC_JF_OK; r->failed_module=UINT32_MAX;
    Process p={.modules=modules,.count=count,.tls_bytes=tls_bytes,.provider=provider,.result=r,.metal_library_fd=-1,
        .process_id=1,.first_thread_id=2};
    if(config)p.keyboard=config->keyboard;
    // Original RtlEncodePointer/RtlDecodePointer require one stable nonzero
    // cookie per private Windows address space, shared by all its threads.
    do { p.pointer_cookie=arc4random(); } while(!p.pointer_cookie);
#ifdef PC_JF_WINSOCK
    p.winsock_library_fd=-1;
#else
    if(config && config->winsock_bridge) { r->status=PC_JF_INPUT;return; }
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
    p.opengl_library_fd=-1;
#else
    if(config && config->opengl_bridge) { r->status=PC_JF_INPUT;return; }
#endif
#ifdef PC_JF_CRYPT32
    p.crypt32_library_fd=-1;
#else
    if(config && config->crypt32_bridge) { r->status=PC_JF_INPUT;return; }
#endif
#ifndef PC_JF_NATIVE_MEMORY
    if(config && config->native_memory) { r->status=PC_JF_INPUT;return; }
#endif
#ifndef PC_JF_API_BACKING
    if(config && config->api_backing_updates) { r->status=PC_JF_INPUT;return; }
#endif
    if(config && config->api_backing_updates>1) { r->status=PC_JF_INPUT;return; }
    if(config && config->private_memory_limit_bytes &&
       (config->private_memory_limit_bytes>PC_JF_PRIVATE_MEMORY_MAX_BYTES ||
        (config->private_memory_limit_bytes&(PAGE-1)))) { r->status=PC_JF_INPUT;return; }
    if(config && (config->wine_loader_entry || config->wine_user_thread_entry)) {
        // Wine's real loader receives raw preferred-base main/NTDLL mappings;
        // every other image comes through its own import loader and SEC_IMAGE.
        if(!config->wine_loader_entry || !config->wine_user_thread_entry || !config->wine_main_file_size ||
           !config->module_names || config->module_name_count!=count || count!=2 || main_index!=1 ||
           !config->module_names[0] || strcmp(config->module_names[0],"ntdll.dll") || !modules[0].is_dll ||
           config->bootstrap_entry || config->thread_start_thunk || config->thread_tls_slots ||
           !config->file_access_enabled ||
           !module_access(&modules[0],config->wine_loader_entry,1,UC_PROT_EXEC) ||
           !module_access(&modules[0],config->wine_user_thread_entry,1,UC_PROT_EXEC)) {
            r->status=PC_JF_INPUT;return;
        }
        p.wine_loader_entry=config->wine_loader_entry;p.wine_user_thread_entry=config->wine_user_thread_entry;
    }
    if(config && config->wine_callback_entry) {
        if(!p.wine_loader_entry || !module_access(&modules[0],config->wine_callback_entry,1,UC_PROT_EXEC)) {
            r->status=PC_JF_INPUT;return;
        }
        p.wine_callback_entry=config->wine_callback_entry;
    }
    if(config && config->wine_exception_entry) {
        if(!p.wine_loader_entry || !module_access(&modules[0],config->wine_exception_entry,1,UC_PROT_EXEC)) {
            r->status=PC_JF_INPUT;return;
        }
        p.wine_exception_entry=config->wine_exception_entry;
    }
    if(config && (config->observe_main_entry>1 ||
       ((config->observe_main_entry || config->native_memory) && !p.wine_loader_entry))) {
        r->status=PC_JF_INPUT;return;
    }
    if(config && (config->user_screen_width || config->user_screen_height || config->user_screen_dpi)) {
        if(!p.wine_callback_entry || !config->user_screen_width || !config->user_screen_height ||
           config->user_screen_width>16384 || config->user_screen_height>16384 ||
           config->user_screen_dpi<48 || config->user_screen_dpi>768) { r->status=PC_JF_INPUT;return; }
        p.user.width=config->user_screen_width;p.user.height=config->user_screen_height;
        p.user.dpi=config->user_screen_dpi;p.user.next_atom=0xc000;
    }
    if(config && (config->execution_timeout_ms>PC_JF_MAX_SESSION_MS || config->thread_tls_slots>32 ||
       (config->thread_tls_slots && !config->thread_start_thunk) ||
       (config->thread_start_thunk && ((tls_bytes && !config->thread_tls_slots) || !guest_access(&p,config->thread_start_thunk,1,UC_PROT_EXEC))))) {
        r->status=PC_JF_INPUT;return;
    }
    p.native_call_limit=config && config->native_call_limit ? config->native_call_limit : 4096;
    r->native_call_limit=p.native_call_limit;
    r->thread_slot_limit=JF_THREAD_LIMIT;
    if(config) {
        p.thread_start_thunk=config->thread_start_thunk;
        if(config->thread_start_thunk) for(size_t i=0;i<count;i++)
            if(modules[i].tls && modules[i].tls->slot_index>=config->thread_tls_slots) { r->status=PC_JF_INPUT;return; }
    }
    if (config && (config->metal_bridge || config->metal_module_base || config->metal_dynamic_binding)) {
        const PCJitFreeModule *ntdll=&modules[0];
        int module_found=0;
        if (!config->metal_bridge || !config->unix_dispatcher_rva || config->metal_dynamic_binding>1 ||
            (config->unix_dispatcher_rva&7) || !ntdll->is_dll ||
            !module_access(ntdll,ntdll->base+config->unix_dispatcher_rva,8,UC_PROT_WRITE)) {
            r->status=PC_JF_INPUT; return;
        }
        if (config->metal_dynamic_binding) {
            struct stat st;
            if (!p.wine_loader_entry || config->metal_module_base || config->metal_library_fd<0 ||
                fstat(config->metal_library_fd,&st) || !S_ISREG(st.st_mode) || st.st_size<=0) {
                r->status=PC_JF_INPUT;return;
            }
            module_found=1;
        } else for (size_t i=1;i<count;i++)
            if (modules[i].is_dll && modules[i].base==config->metal_module_base) module_found=1;
        if (!module_found) { r->status=PC_JF_INPUT; return; }
        p.metal=config->metal_bridge; p.metal_module_base=config->metal_module_base;
    }
#ifdef PC_JF_WINSOCK
    if(config && config->winsock_bridge) {
        struct stat st;
        if(!p.wine_loader_entry || !config->unix_dispatcher_rva || (config->unix_dispatcher_rva&7) ||
           !module_access(&modules[0],modules[0].base+config->unix_dispatcher_rva,8,UC_PROT_WRITE) ||
           config->winsock_library_fd<0 || fstat(config->winsock_library_fd,&st) || !S_ISREG(st.st_mode) || st.st_size<=0) {
            r->status=PC_JF_INPUT;return;
        }
        p.winsock=config->winsock_bridge;
    }
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
    if(config && config->opengl_bridge) {
        struct stat st;
        if(!p.wine_loader_entry || !config->unix_dispatcher_rva || (config->unix_dispatcher_rva&7) ||
           !module_access(&modules[0],modules[0].base+config->unix_dispatcher_rva,8,UC_PROT_WRITE) ||
           config->opengl_library_fd<0 || fstat(config->opengl_library_fd,&st) || !S_ISREG(st.st_mode) || st.st_size<=0) {
            r->status=PC_JF_INPUT;return;
        }
        p.opengl=config->opengl_bridge;
    }
#endif
#ifdef PC_JF_CRYPT32
    if(config && config->crypt32_bridge) {
        struct stat st;
        if(!p.wine_loader_entry || !config->unix_dispatcher_rva || (config->unix_dispatcher_rva&7) ||
           !module_access(&modules[0],modules[0].base+config->unix_dispatcher_rva,8,UC_PROT_WRITE) ||
           config->crypt32_library_fd<0 || fstat(config->crypt32_library_fd,&st) || !S_ISREG(st.st_mode) || st.st_size<=0) {
            r->status=PC_JF_INPUT;return;
        }
        p.crypt32=config->crypt32_bridge;
    }
#endif
    PCJitFreeProcess *owner=calloc(1,sizeof(*owner));
    if(!owner) { r->status=PC_JF_BUDGET;return; }
    owner->process=p;owner->clock=*provider;owner->process.provider=&owner->clock;
    Process *active=&owner->process;
    if(prepared) {
        if(!process_copy_modules(owner,modules,count)) {
            r->status=PC_JF_BUDGET;pc_jf_process_destroy(&owner);return;
        }
        modules=owner->owned_modules;active->modules=modules;
    }
    uc_engine *uc=NULL; uc_hook hook=0, fault_hook=0, entry_hook=0;
    uc_err open_error=uc_open(UC_ARCH_X86,UC_MODE_64,&uc);owner->uc=uc;
    if(!check(uc,active,open_error)) { pc_jf_process_destroy(&owner);return; }
#define TRY(expression) do { if (!check(uc,active,(expression))) goto done; } while(0)
#ifdef PC_JF_API_BACKING
    if(config && config->api_backing_updates)TRY(uc_blink_require_api_backing_updates(uc));
#endif
#ifdef PC_JF_BLOCK_DISPATCH
    TRY(uc_blink_enable_block_dispatch(uc));
#endif
#ifdef PC_BLINK_IDLE_PUBLICATION_SKIP
    TRY(uc_blink_enable_idle_publication_skip(uc));
#endif
#ifdef PC_BLINK_DIRECT_BACKING
    TRY(uc_blink_enable_direct_backing(uc));
#endif
#ifdef PC_BLINK_FRAME_COPY
    TRY(uc_blink_enable_frame_copy(uc));
#endif
#ifdef PC_BLINK_MEMORY_SEARCH
    TRY(uc_blink_enable_memory_search(uc));
#endif
#ifdef PC_BLINK_PAUSE_YIELD
    // A spinning thread cannot see progress while it holds the only core.
    TRY(uc_blink_enable_pause_yield(uc,PC_BLINK_PAUSE_YIELD));
#endif
#ifdef PC_BLINK_AOT_BLOCKS
    TRY(uc_blink_enable_aot_dispatch(uc));
#ifdef PC_BLINK_AOT_CHUNKED_BATCH
    TRY(uc_blink_enable_chunked_aot_dispatch(uc));
#endif
#endif
    if (config && config->metal_dynamic_binding) {
        active->metal_library_fd=fcntl(config->metal_library_fd,F_DUPFD_CLOEXEC,0);
        if (active->metal_library_fd<0) { r->status=PC_JF_INPUT;goto done; }
    }
#ifdef PC_JF_WINSOCK
    if(config && config->winsock_bridge) {
        active->winsock_library_fd=fcntl(config->winsock_library_fd,F_DUPFD_CLOEXEC,0);
        if(active->winsock_library_fd<0) { r->status=PC_JF_INPUT;goto done; }
    }
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
    if(config && config->opengl_bridge) {
        active->opengl_library_fd=fcntl(config->opengl_library_fd,F_DUPFD_CLOEXEC,0);
        if(active->opengl_library_fd<0) { r->status=PC_JF_INPUT;goto done; }
    }
#endif
#ifdef PC_JF_CRYPT32
    if(config && config->crypt32_bridge) {
        active->crypt32_library_fd=fcntl(config->crypt32_library_fd,F_DUPFD_CLOEXEC,0);
        if(active->crypt32_library_fd<0) { r->status=PC_JF_INPUT;goto done; }
    }
#endif
    TRY(uc_mem_map(uc,STACK,STACK_BYTES,UC_PROT_READ|UC_PROT_WRITE));
    TRY(uc_mem_map(uc,GATES,PAGE,UC_PROT_READ|UC_PROT_EXEC));
    TRY(uc_mem_map(uc,TEB,TEB_BYTES,UC_PROT_READ|UC_PROT_WRITE));
    TRY(uc_mem_map(uc,TLS_VECTOR,2*PAGE,UC_PROT_READ|UC_PROT_WRITE));
    TRY(uc_mem_map(uc,SHARED_USER_DATA,2*PAGE,UC_PROT_READ|UC_PROT_WRITE));
    if (!zero(uc,active,TEB,TEB_BYTES) || !zero(uc,active,TLS_VECTOR,2*PAGE)) goto done;
    if (tls_bytes) {
        TRY(uc_mem_map(uc,TLS_DATA,tls_bytes,UC_PROT_READ|UC_PROT_WRITE));
        if (!zero(uc,active,TLS_DATA,tls_bytes)) goto done;
    }
    const uint64_t self=TEB, vector=active->wine_loader_entry ? 0 : TLS_VECTOR, stack_base=STACK+STACK_BYTES, stack_limit=STACK;
    TRY(uc_mem_write(uc,TEB+0x08,&stack_base,8)); TRY(uc_mem_write(uc,TEB+0x10,&stack_limit,8));
    TRY(uc_mem_write(uc,TEB+0x30,&self,8)); TRY(uc_mem_write(uc,TEB+0x58,&vector,8));
    if (!write_reg(uc,active,UC_X86_REG_GS_BASE,TEB)) goto done;
    const uint64_t process_id=kernel_pid(active),thread_id=kernel_first_tid(active),dispatcher=SYSCALL_GATE;
    const uint8_t dispatcher_enabled=1;
    TRY(uc_mem_write(uc,TEB+0x40,&process_id,8)); TRY(uc_mem_write(uc,TEB+0x48,&thread_id,8));
    TRY(uc_mem_write(uc,SHARED_USER_DATA+0x308,&dispatcher_enabled,1));
    TRY(uc_mem_write(uc,SHARED_USER_DATA+0x1000,&dispatcher,8));
    TRY(uc_mem_protect(uc,SHARED_USER_DATA,2*PAGE,UC_PROT_READ));
    if (config) {
        if (config->file_access_enabled>1 || config->game_file_access_enabled>1 ||
            (config->game_file_access_enabled && (!config->file_access_enabled || config->game_file_root_fd<0))) {
            r->status=PC_JF_INPUT;goto done;
        }
        if (config->file_access_enabled) {
            int game_root=config->game_file_access_enabled ? config->game_file_root_fd : -1;
            uc_err file_error=pc_jf_files_create_with_game_root(uc,config->file_root_fd,game_root,r,&active->files);
            if (file_error==UC_ERR_ARG) { r->status=PC_JF_INPUT;goto done; }
            if (!check(uc,active,file_error)) goto done;
        }
        if (config->bootstrap_entry && (config->bootstrap_after_module>=count ||
            !modules[config->bootstrap_after_module].is_dll ||
            !guest_access(active,config->bootstrap_entry,1,UC_PROT_EXEC))) {
            r->status=PC_JF_INPUT; goto done;
        }
        uc_err error=pc_jf_environment_create(uc,config,modules,count,main_index,TEB,&active->environment);
        if (error==UC_ERR_ARG) { r->status=PC_JF_INPUT; goto done; }
        if (!check(uc,active,error)) goto done;
        if(active->user.width && !gdi_initialize(uc,active))goto done;
        // Keep the actual current guest image name, never host processes or
        // invented launcher entries. The environment validated these strings.
        size_t first=0;
        for(size_t i=0;i<config->image_path_chars;i++)
            if(config->image_path[i]=='\\' || config->image_path[i]=='/')first=i+1;
        active->process_name_chars=config->image_path_chars-first;
        memcpy(active->process_name,config->image_path+first,active->process_name_chars*2);
        active->creation_time=kernel_system_time(active);
    }
    const uint8_t ret=0xc3;
    for (size_t i=0;i<PC_JF_CURRENT_PROCESS;i++) TRY(uc_mem_write(uc,GATES+i*16,&ret,1));
    TRY(uc_mem_write(uc,RETURN_GATE,&ret,1));
    TRY(uc_mem_write(uc,SYSCALL_GATE,&ret,1));
    TRY(uc_mem_write(uc,UNIX_GATE,&ret,1));
    TRY(uc_mem_write(uc,THREAD_GATE,&ret,1));
    for (size_t n=0;n<count;n++) {
        const PCJitFreeModule *m=&modules[n]; r->failed_module=(uint32_t)n;
        TRY(uc_mem_map_ptr(uc,m->base,m->length,UC_PROT_READ|UC_PROT_WRITE,m->image));
        active->module_pages[n]=calloc(m->length/PAGE,sizeof(uint32_t));
        if(!active->module_pages[n]) { r->status=PC_JF_BUDGET;goto done; }
        for(size_t page=0;page<m->length/PAGE;page++)active->module_pages[n][page]=1;
        active->module_pages[n][0]=2;
        r->mapped_modules++;
        for (size_t j=0;j<m->api_import_count;j++) {
            uint64_t address=GATES+(m->api_imports[j].function-1)*16;
            TRY(uc_mem_write(uc,m->base+m->api_imports[j].iat_rva,&address,8));
        }
        if (m->tls && !active->wine_loader_entry) {
            const PCJitFreeTLS *tls=m->tls;
            uint64_t block=TLS_DATA+tls_offsets[n];
            TRY(uc_mem_write(uc,TLS_VECTOR+tls->slot_index*8,&block,8));
            if (tls->template_bytes) TRY(uc_mem_write(uc,block,m->image+tls->template_rva,tls->template_bytes));
            if (tls->index_rva) TRY(uc_mem_write(uc,m->base+tls->index_rva,&tls->slot_index,4));
            r->tls_initialized++; r->tls_bytes+=tls->template_bytes+tls->zero_fill_bytes; r->tls_slot=tls->slot_index;
        }
        TRY(uc_mem_protect(uc,m->base,m->length,UC_PROT_NONE));
        TRY(uc_mem_protect(uc,m->base,PAGE,UC_PROT_READ));
        for (size_t j=0;j<m->section_count;j++) {
            const PCJitFreeSection *s=&m->sections[j];
            TRY(uc_mem_protect(uc,m->base+s->offset,s->size,s->protection));
            for(size_t page=s->offset/PAGE;page<(s->offset+s->size)/PAGE;page++)
                active->module_pages[n][page]=wine_page_protection(s->protection);
        }
    }
    if (config && config->unix_dispatcher_rva) {
        const PCJitFreeModule *ntdll=&modules[0];
        if (!config->module_names || config->module_name_count!=count ||
            strcmp(config->module_names[0],"ntdll.dll") || !ntdll->is_dll ||
            (config->unix_dispatcher_rva&7) ||
            !module_access(ntdll,ntdll->base+config->unix_dispatcher_rva,8,UC_PROT_WRITE)) {
            r->status=PC_JF_INPUT;goto done;
        }
        if(active->metal && active->metal_library_fd<0) {
            size_t library=1;
            while(library<count && modules[library].base!=active->metal_module_base)library++;
            if(library==count || strcmp(config->module_names[library],"winemetal.dll")) {
                r->status=PC_JF_INPUT;goto done;
            }
        }
        const uint64_t dispatcher=UNIX_GATE;
        TRY(uc_mem_write(uc,ntdll->base+config->unix_dispatcher_rva,&dispatcher,8));
    }
    active->memory=pc_jf_memory_create(uc,TEB,config && config->private_memory_limit_bytes ?
        (size_t)config->private_memory_limit_bytes : PC_JF_PRIVATE_MEMORY_DEFAULT_BYTES,r);
    if (!active->memory) { r->status=PC_JF_BUDGET; goto done; }
#ifdef PC_JF_SHADERS
    if(active->metal) {
        PCJitFreeMetalSharedMemory mapping={active->memory,metal_map_shared,metal_unmap_shared};
        PCJitFreeMetalProvider shader_provider=pc_jf_shader_ios_provider();
        active->shaders=pc_jf_shader_create(&shader_provider,&mapping);
        if(!active->shaders) { r->status=PC_JF_BUDGET;goto done; }
    }
#endif
#ifdef PC_BLINK_DIRECT_BACKING
    if(active->metal) {
        PCJitFreeMetalSharedMemory mapping={active->memory,metal_map_shared,metal_unmap_shared};
        if(!pc_jf_metal_bind_shared_memory(active->metal,&mapping) ||
           !pc_jf_metal_set_buffer_budget(active->metal,64ULL*1024*1024,256ULL*1024*1024)) {
            r->status=PC_JF_INPUT;goto done;
        }
    }
#endif
    uint64_t initial_parameters=0;size_t initial_parameters_bytes=0;
    if(pc_jf_environment_initial_parameters(active->environment,&initial_parameters,&initial_parameters_bytes))
        TRY(pc_jf_memory_adopt(active->memory,initial_parameters,initial_parameters_bytes,4));
    TRY(uc_hook_add(uc,&hook,UC_HOOK_CODE,(void *)gate,active,GATES,GATES+PAGE-1));
    TRY(uc_hook_add(uc,&fault_hook,UC_HOOK_MEM_INVALID,(void *)memory_fault,active,1,0));
    if(config && config->observe_main_entry) {
        uint64_t entry=modules[main_index].base+modules[main_index].entry_rva;
        TRY(uc_hook_add(uc,&entry_hook,UC_HOOK_CODE,(void *)observe_main_entry,r,entry,entry));
    }
#ifdef PC_JF_NATIVE_MEMORY
    if(config && config->native_memory) {
        owner->helper=config->native_memory;
        uc_err native_error=pc_jf_native_memory_attach(owner->helper,uc,modules[0].base);
        owner->helper_attached=pc_jf_native_memory_attached_to(owner->helper,uc);
        if(!check(uc,active,native_error))goto done;
        active->native_memory=config->native_memory;
    }
#endif
    if(active->thread_start_thunk || active->wine_loader_entry) {
        active->thread_count=1;
        active->thread_high_watermark=1;
        active->threads[0]=(JFThread){.stack=STACK,.stack_bytes=STACK_BYTES,.teb=TEB,.id=kernel_first_tid(active),.state=JF_RUNNABLE,
            .entry=modules[main_index].base+modules[main_index].entry_rva,.creation_time=active->creation_time};
        TRY(uc_context_alloc(uc,&active->threads[0].context));
    }
    uint64_t now=now_us(),budget=config && config->execution_timeout_ms ? config->execution_timeout_ms*1000ULL : 2000000ULL;
    if (!now || now>UINT64_MAX-budget) { r->status=PC_JF_BUDGET; goto done; }
    active->deadline=now+budget;
    if(active->wine_loader_entry) {
        active->scheduler_active=1;
        if(!wine_prepare_thread(uc,active,&active->threads[0],modules[main_index].base+modules[main_index].entry_rva,0x73000000ULL))goto done;
        if(prepared) {
            TRY(uc_context_save(uc,active->threads[0].context));
            owner->state=PC_JF_PROCESS_READY;*prepared=owner;return;
        }
        if(!thread_run(uc,active,active->wine_loader_entry))goto done;
        r->returned=active->returned;r->return_value=active->return_value;
        if(r->outstanding_threads)r->status=PC_JF_CLEANUP;
        else r->failed_module=UINT32_MAX;
        goto done; // Original RtlExitUserProcess owns DLL and TLS teardown.
    }
    for (size_t n=0;n<count;n++) {
        const PCJitFreeModule *m=&modules[n]; r->failed_module=(uint32_t)n;
        if (m->tls) for (size_t j=0;j<m->tls->callback_count;j++) {
            if (!call(uc,active,m->base+m->tls->callback_rvas[j],m->base,1)) goto done;
            r->tls_callbacks_executed++;
        }
        if (m->is_dll && m->entry_rva) {
            if (!call(uc,active,m->base+m->entry_rva,m->base,1)) goto done;
            r->dll_attach_calls++;
            if (!(uint32_t)active->return_value) { r->status=PC_JF_INITIALIZATION; goto done; }
        }
        attached[n]=1;
        if (config && config->bootstrap_entry && config->bootstrap_after_module==n) {
            if (!call(uc,active,config->bootstrap_entry,0,0)) goto done;
            r->process_bootstrap_calls++; r->process_bootstrap_value=active->return_value;
            if (active->return_value) { r->status=PC_JF_INITIALIZATION; goto done; }
        }
    }
    r->failed_module=(uint32_t)main_index;
    active->scheduler_active=!!active->thread_start_thunk;
    if (!call(uc,active,modules[main_index].base+modules[main_index].entry_rva,0,0)) goto done;
    active->scheduler_active=0;
    r->returned=1; r->return_value=active->return_value;
    if(r->outstanding_threads) { r->status=PC_JF_CLEANUP;goto done; }
    for (size_t n=count;n-->0;) {
        const PCJitFreeModule *m=&modules[n]; r->failed_module=(uint32_t)n;
        if (!attached[n]) continue;
        if (m->is_dll && m->entry_rva) {
            if (!call(uc,active,m->base+m->entry_rva,m->base,0)) goto done;
            r->dll_detach_calls++;
        }
        if (m->tls) for (size_t j=0;j<m->tls->callback_count;j++) {
            if (!call(uc,active,m->base+m->tls->callback_rvas[j],m->base,0)) goto done;
            r->tls_detach_callbacks_executed++;
        }
    }
    r->failed_module=UINT32_MAX;
done:
    pc_jf_process_destroy(&owner);
#undef TRY
}

void pc_jit_free_run_process(const PCJitFreeModule *modules,size_t count,size_t main_index,
    const PCJitFreeClockProvider *provider,const PCJitFreeProcessConfig *config,PCJitFreeResult *result) {
    process_run(modules,count,main_index,provider,config,result,NULL);
}
int32_t pc_jf_process_create(const PCJitFreeModule *modules,size_t count,size_t main_index,
    const PCJitFreeClockProvider *provider,const PCJitFreeProcessConfig *config,
    PCJitFreeResult *result,PCJitFreeProcess **out) {
    if(!out || !result)return PC_JF_INPUT;
    *out=NULL;
    if(!config || !config->wine_loader_entry || !config->wine_user_thread_entry) {
        memset(result,0,sizeof(*result));result->status=PC_JF_INPUT;return PC_JF_INPUT;
    }
    process_run(modules,count,main_index,provider,config,result,out);
    return *out ? PC_JF_OK : result->status ? result->status : PC_JF_INITIALIZATION;
}
uint64_t pc_jf_process_monotonic_us(void) { return now_us(); }
uint32_t pc_jf_process_state(const PCJitFreeProcess *owner) {
    return owner ? owner->state : PC_JF_PROCESS_FAILED;
}
int32_t pc_jf_process_resume(PCJitFreeProcess *owner) {
    if(!owner || owner->state!=PC_JF_PROCESS_READY)return PC_JF_INPUT;
    owner->state=PC_JF_PROCESS_RUNNABLE;return PC_JF_OK;
}
uint32_t pc_jf_process_step(PCJitFreeProcess *owner,uint32_t instructions,uint64_t deadline,uint64_t *wake) {
    if(wake)*wake=0;
    if(!owner)return PC_JF_PROCESS_FAILED;
    Process *p=&owner->process;
    if(owner->state>=PC_JF_PROCESS_EXITED)return owner->state;
    if(deadline && deadline<p->deadline)p->deadline=deadline;
    if(owner->state==PC_JF_PROCESS_READY)return owner->state;
    if(!instructions || instructions>PC_JF_PROCESS_MAX_SLICE_INSTRUCTIONS) {
        stop(owner->uc,p,PC_JF_INPUT);owner->state=PC_JF_PROCESS_FAILED;return owner->state;
    }
    owner->state=thread_step(owner->uc,p,instructions,wake);
    if(owner->state==PC_JF_PROCESS_EXITED) {
        p->result->returned=p->returned;p->result->return_value=p->return_value;
        if(p->result->outstanding_threads) { p->result->status=PC_JF_CLEANUP;owner->state=PC_JF_PROCESS_FAILED; }
        else p->result->failed_module=UINT32_MAX;
    }
    return owner->state;
}
int32_t pc_jf_process_read(PCJitFreeProcess *owner,uint64_t address,void *bytes,size_t length) {
    if(!owner || (!bytes && length) || length>16*1024*1024 ||
       (length && !guest_access(&owner->process,address,length,UC_PROT_READ)))return PC_JF_INPUT;
    if(!length)return PC_JF_OK;
    uc_err error=uc_mem_read(owner->uc,address,bytes,length);
    return error ? PC_JF_ENGINE : PC_JF_OK;
}
int32_t pc_jf_process_metal_stats(const PCJitFreeProcess *owner,PCJitFreeMetalStats *stats) {
    if(!stats)return PC_JF_INPUT;
    memset(stats,0,sizeof(*stats));
    if(!owner || !owner->process.metal)return PC_JF_INPUT;
    pc_jf_metal_stats(owner->process.metal,stats);return PC_JF_OK;
}
#ifdef PC_JF_WINSOCK
int32_t pc_jf_process_winsock_stats(const PCJitFreeProcess *owner,PCJitFreeWinsockStats *stats) {
    if(!stats)return PC_JF_INPUT;
    memset(stats,0,sizeof(*stats));
    if(!owner || !owner->process.winsock)return PC_JF_INPUT;
    pc_jf_winsock_stats(owner->process.winsock,stats);return PC_JF_OK;
}
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
int32_t pc_jf_process_opengl_stats(const PCJitFreeProcess *owner,PCJitFreeOpenGLStats *stats) {
    if(!stats)return PC_JF_INPUT;
    memset(stats,0,sizeof(*stats));
    if(!owner || !owner->process.opengl)return PC_JF_INPUT;
    pc_jf_opengl_stats(owner->process.opengl,stats);return PC_JF_OK;
}
#endif
#ifdef PC_JF_CRYPT32
int32_t pc_jf_process_crypt32_stats(const PCJitFreeProcess *owner,PCJitFreeCrypt32Stats *stats) {
    if(!stats)return PC_JF_INPUT;
    memset(stats,0,sizeof(*stats));
    if(!owner || !owner->process.crypt32)return PC_JF_INPUT;
    pc_jf_crypt32_stats(owner->process.crypt32,stats);return PC_JF_OK;
}
#endif
int32_t pc_jf_process_image_name(const PCJitFreeProcess *owner,uint16_t *name,size_t capacity,size_t *chars) {
    if(!chars)return PC_JF_INPUT;
    *chars=0;
    if(!owner || !name || capacity<=owner->process.process_name_chars)return PC_JF_INPUT;
    *chars=owner->process.process_name_chars;
    memcpy(name,owner->process.process_name,*chars*sizeof(*name));name[*chars]=0;return PC_JF_OK;
}
#ifdef PC_BLINK_OPCODE_HISTOGRAM
int32_t pc_jf_process_opcode_histogram(const PCJitFreeProcess *owner,uint64_t *output) {
    if(!owner || !output)return PC_JF_INPUT;
    return uc_blink_opcode_histogram(owner->uc,output,PC_BLINK_OPCODE_HISTOGRAM_ENTRIES) ? PC_JF_ENGINE : PC_JF_OK;
}
int32_t pc_jf_process_ip_histogram(const PCJitFreeProcess *owner,uint32_t *buckets,uint64_t *counts) {
    if(!owner || !buckets || !counts)return PC_JF_INPUT;
    return uc_blink_ip_histogram(owner->uc,buckets,counts,PC_BLINK_IP_HISTOGRAM_ENTRIES) ? PC_JF_ENGINE : PC_JF_OK;
}
#endif
int32_t pc_jf_process_execution_snapshot(const PCJitFreeProcess *owner,PCJitFreeExecutionSnapshot *output) {
    if(!owner || !output)return PC_JF_INPUT;
    PCJitFreeExecutionSnapshot snapshot={0};
#ifdef PC_JF_API_BACKING
    PCBlinkExecutionStats stats;
    if(uc_blink_execution_stats(owner->uc,&stats))return PC_JF_ENGINE;
    snapshot.available=1;snapshot.retired_instructions=stats.retired_instructions;
    snapshot.run_calls=stats.run_calls;snapshot.backing_boundary_calls=stats.backing_boundary_calls;
    snapshot.backing_bytes_published=stats.backing_bytes_published;
    snapshot.backing_microseconds=stats.backing_microseconds;
    snapshot.backing_idle_publications_skipped=stats.backing_idle_publications_skipped;
    snapshot.direct_backing_pages_mapped=stats.direct_backing_pages_mapped;
    snapshot.direct_backing_pages_detached=stats.direct_backing_pages_detached;
    snapshot.block_dispatch_attempts=stats.block_dispatch_attempts;
    snapshot.integer_dispatch_instructions=stats.integer_dispatch_instructions;
    snapshot.aot_dispatch_instructions=stats.aot_dispatch_instructions;
    snapshot.aot_dispatch_blocks=stats.aot_dispatch_blocks;
    snapshot.frame_copy_instructions=stats.frame_copy_instructions;
    snapshot.frame_copy_blocks=stats.frame_copy_blocks;
    snapshot.cpuid_leaf1_calls=stats.cpuid_leaf1_calls;
    snapshot.cpuid_cache_line_bytes=stats.cpuid_cache_line_bytes;
    snapshot.frame_copy_candidates=stats.frame_copy_candidates;
    snapshot.frame_copy_frame_alias_rejections=stats.frame_copy_frame_alias_rejections;
    snapshot.frame_copy_control_alias_instructions=stats.frame_copy_control_alias_instructions;
    snapshot.memory_search_instructions=stats.memory_search_instructions;
    snapshot.memory_search_blocks=stats.memory_search_blocks;
    snapshot.memory_search_candidates=stats.memory_search_candidates;
    snapshot.pause_instructions=stats.pause_instructions;
    snapshot.pause_yields=stats.pause_yields;
    snapshot.budget_exhausted_runs=stats.budget_exhausted_runs;
    snapshot.rep_chunk_calls=stats.rep_chunk_calls;snapshot.rep_chunk_bytes=stats.rep_chunk_bytes;
    snapshot.operand_page_misses=stats.operand_page_misses;
    snapshot.page_cache_invalidations=stats.page_cache_invalidations;
    snapshot.chained_blocks=stats.chained_blocks;
#endif
    *output=snapshot;return PC_JF_OK;
}
#ifdef PC_BLINK_BLOCK_PROFILE
int32_t pc_jf_process_write_block_profile(const PCJitFreeProcess *owner,FILE *output) {
    if(!owner || !output)return PC_JF_INPUT;
    return uc_blink_write_block_profile(owner->uc,output) ? PC_JF_ENGINE : PC_JF_OK;
}
#endif
int32_t pc_jf_process_thread_snapshot(const PCJitFreeProcess *owner,uint32_t index,
    PCJitFreeThreadSnapshot *output) {
    if(!owner || !output || owner->process.thread_count>JF_THREAD_LIMIT || index>=owner->process.thread_count)
        return PC_JF_INPUT;
    const JFThread *thread=&owner->process.threads[index];
    if(!thread->context)return PC_JF_INPUT;
    PCJitFreeThreadSnapshot snapshot={.process_state=owner->state,.thread_index=index,
        .thread_count=owner->process.thread_count,.thread_id=thread->id,.waiting=thread->state==JF_WAITING,
        .exited=thread->state==JF_EXITED,.suspend_count=thread->suspended,
        .entry_point=thread->entry,.nt_syscall_calls=thread->nt_syscall_calls,
        .last_nt_syscall=thread->last_nt_syscall,.retired_instructions=thread->retired};
    if(snapshot.waiting) {
        if(thread->wait_count>JF_WAIT_LIMIT)return PC_JF_INPUT;
        snapshot.wait_count=thread->wait_count;snapshot.wait_all=thread->wait_all;
        snapshot.delay_only=thread->delay_only;snapshot.wait_deadline_us=thread->wait_deadline;
        snapshot.alert_waiting=thread->alert_waiting;snapshot.alert_pending=thread->alert_pending;
        snapshot.alert_address=thread->alert_waiting ? thread->alert_address : 0;
        for(unsigned i=0;i<thread->wait_count;i++) {
            unsigned index=thread->wait_objects[i];
            if(index>=owner->process.object_count)return PC_JF_INPUT;
            const JFObject *object=&owner->process.objects[index];
            PCJitFreeWaitObjectSnapshot *wait=&snapshot.wait_objects[i];
            wait->type=object->type;wait->value=object->value;wait->maximum=object->maximum;
            wait->handle_open=object->open;
            wait->target_process_id=object->target_pid ? object->target_pid : kernel_pid(&owner->process);
            if(object->type==JF_OBJECT_MUTANT) {
                wait->owner_thread_id=object->owner_tid;wait->recursion=object->recursion;
                wait->abandoned=object->abandoned;
            }
            if(object->type==JF_OBJECT_THREAD) {
                const Process *target=&owner->process;
                if(object->target_pid && object->target_pid!=kernel_pid(target)) {
                    PCJitFreeProcess *remote=kernel_remote_owner((Process *)target,object);
                    target=remote ? &remote->process : NULL;
                }
                if(target && object->value<target->thread_count)wait->target_thread_id=target->threads[object->value].id;
            }
        }
    }
    if(uc_context_reg_read(thread->context,UC_X86_REG_RIP,&snapshot.instruction_pointer) ||
       uc_context_reg_read(thread->context,UC_X86_REG_RSP,&snapshot.stack_pointer) ||
       uc_context_reg_read(thread->context,UC_X86_REG_RCX,&snapshot.repeat_count) ||
       uc_context_reg_read(thread->context,UC_X86_REG_RBP,&snapshot.base_pointer) ||
       uc_context_reg_read(thread->context,UC_X86_REG_RAX,&snapshot.accumulator) ||
       uc_context_reg_read(thread->context,UC_X86_REG_RDX,&snapshot.data_register))return PC_JF_ENGINE;
    *output=snapshot;return PC_JF_OK;
}
#ifdef PC_JF_NATIVE_MEMORY
int32_t pc_jf_process_native_memory_stats(const PCJitFreeProcess *owner,PCJitFreeNativeMemoryStats *stats) {
    if(!stats)return PC_JF_INPUT;
    memset(stats,0,sizeof(*stats));
    if(!owner || !owner->helper)return PC_JF_INPUT;
    pc_jf_native_memory_stats(owner->helper,stats);return PC_JF_OK;
}
#endif
int32_t pc_jf_process_cancel(PCJitFreeProcess *owner) {
    if(!owner)return PC_JF_INPUT;
    if(owner->state<PC_JF_PROCESS_EXITED)owner->state=PC_JF_PROCESS_CANCELLED;
    return PC_JF_OK;
}
int32_t pc_jf_process_destroy(PCJitFreeProcess **address) {
    if(!address)return PC_JF_INPUT;
    PCJitFreeProcess *owner=*address;if(!owner)return PC_JF_OK;
    Process *p=&owner->process;PCJitFreeResult *r=p->result;
    if(p->session)return PC_JF_INPUT; // The session owns this lifetime.
    pc_jf_process_cancel(owner);
    if(metal_notifications_cleanup(p)) { r->status=PC_JF_CLEANUP;return PC_JF_CLEANUP; }
#ifdef PC_JF_NATIVE_MEMORY
    if(owner->helper_attached) {
        if(pc_jf_native_memory_detach(owner->helper)!=UC_ERR_OK) { r->status=PC_JF_CLEANUP;return PC_JF_CLEANUP; }
        owner->helper_attached=0;p->native_memory=NULL;
    }
#endif
    for(unsigned i=0;i<JF_USER_WINDOW_LIMIT;i++)if(p->user.windows[i].live)r->outstanding_user_windows++;
    for(unsigned i=0;i<JF_USER_CLASS_LIMIT;i++)if(p->user.classes[i].live)r->outstanding_user_classes++;
    if(p->metal_library_fd>=0) { close(p->metal_library_fd);p->metal_library_fd=-1; }
#ifdef PC_JF_WINSOCK
    if(p->winsock_library_fd>=0) { close(p->winsock_library_fd);p->winsock_library_fd=-1; }
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
    if(p->opengl_library_fd>=0) { close(p->opengl_library_fd);p->opengl_library_fd=-1; }
#endif
#ifdef PC_JF_CRYPT32
    if(p->crypt32_library_fd>=0) { close(p->crypt32_library_fd);p->crypt32_library_fd=-1; }
#endif
#ifdef PC_JF_SHADERS
    if(pc_jf_shader_destroy(&p->shaders)) { r->status=PC_JF_CLEANUP;return PC_JF_CLEANUP; }
#endif
    if(pc_jf_metal_detach_shared_memory(p->metal)) { r->status=PC_JF_CLEANUP;return PC_JF_CLEANUP; }
    pc_jf_files_destroy(p->files);p->files=NULL;
    pc_jf_environment_destroy(p->environment);p->environment=NULL;
    pc_jf_memory_destroy(p->memory);p->memory=NULL;
    for(unsigned i=0;i<JF_THREAD_LIMIT;i++)if(p->threads[i].context) {
        uc_context_free(p->threads[i].context);p->threads[i].context=NULL;
    }
    if(owner->uc && uc_close(owner->uc)!=UC_ERR_OK) { r->status=PC_JF_CLEANUP;return PC_JF_CLEANUP; }
    owner->uc=NULL;
    if(owner->owns_metal) { pc_jf_metal_destroy(p->metal,NULL);p->metal=NULL; }
#ifdef PC_JF_WINSOCK
    if(owner->owns_winsock) { pc_jf_winsock_destroy(p->winsock);p->winsock=NULL; }
#endif
#ifdef PC_JF_OPENGL_LIFECYCLE
    if(owner->owns_opengl) { pc_jf_opengl_destroy(p->opengl);p->opengl=NULL; }
#endif
#ifdef PC_JF_CRYPT32
    if(owner->owns_crypt32) { pc_jf_crypt32_destroy(p->crypt32);p->crypt32=NULL; }
#endif
#ifdef PC_JF_NATIVE_MEMORY
    if(owner->owns_helper) { pc_jf_native_memory_destroy(owner->helper);owner->helper=NULL; }
#endif
    for(size_t i=0;i<p->count;i++)free(p->module_pages[i]);
    process_free_modules(owner);free(owner);*address=NULL;return PC_JF_OK;
}

#include "JitFreeSessionKernel.inc"
#include "JitFreeChildProcessKernel.inc"
#include "JitFreeWineChildLoader.inc"

void pc_jit_free_run_modules(const PCJitFreeModule *modules,size_t count,size_t main_index,
                             const PCJitFreeClockProvider *provider,PCJitFreeResult *r) {
    pc_jit_free_run_process(modules,count,main_index,provider,NULL,r);
}
