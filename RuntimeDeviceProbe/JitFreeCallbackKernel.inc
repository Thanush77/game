// SPDX-License-Identifier: GPL-2.0-or-later
// Synchronous, bounded AMD64 callbacks through original KiUserCallbackDispatcher.
// Include after JitFreeWineLoaderKernel.inc. Process supplies wine_callback_entry,
// callback_frame, callback_depth and callback_slices; no native guest pointers.
#define JF_CALLBACK_DEPTH_LIMIT 16U
#define JF_CALLBACK_DATA_LIMIT 65536U
#define JF_CALLBACK_SLICE_LIMIT 20000ULL

struct JFCallbackFrame {
    struct JFCallbackFrame *previous;
    unsigned thread,done;
    void *result;
    size_t capacity;
    uint32_t bytes,status;
};

// This hook must precede every other NT provider so unsupported scheduling
// cannot mutate a thread while its calling kernel handler is on the host stack.
static int wine_callback_nt_call(uc_engine *uc,Process *p,uint32_t number,
                                 const uint64_t *a,uint32_t *status) {
    struct JFCallbackFrame *frame=p->callback_frame;
    if(number==0x05) {
        if(!frame || frame->thread!=p->current_thread || frame->done) {
            *status=0xc0000258U;return 1; // STATUS_NO_CALLBACK_ACTIVE
        }
        uint32_t bytes=(uint32_t)a[1];
        if(bytes>frame->capacity) { *status=0xc0000023U;return 1; }
        if(bytes && !guest_access(p,a[0],bytes,UC_PROT_READ)) {
            *status=NT_ACCESS_VIOLATION;return 1;
        }
        if(bytes && !check(uc,p,uc_mem_read(uc,a[0],frame->result,bytes))) {
            *status=NT_ACCESS_VIOLATION;return 1;
        }
        frame->bytes=bytes;frame->status=(uint32_t)a[2];frame->done=1;
        // Stop before the ordinary syscall epilogue returns into the dispatcher.
        p->context_restored=1;*status=0;uc_emu_stop(uc);return 1;
    }
    if(!frame)return 0;
    if(frame->thread!=p->current_thread) { stop(uc,p,PC_JF_ABI);*status=NT_NOT_IMPLEMENTED;return 1; }
    switch(number) {
    case 0x04:case 0x5b:case 0xff: // object/address waits
    case 0x34:case 0x46:          // delay/yield
    case 0x52:case 0xf5:          // resume/suspend
    case 0x85:                   // thread creation
    case 0x53:case 0x2c:          // thread/process termination
    case 0x43:                   // context replacement
        *status=NT_NOT_IMPLEMENTED;return 1;
    default:return 0;
    }
}

// Call only from a synchronous NT handler at SYSCALL_GATE. The complete raw
// caller context is restored; its ordinary handler then supplies the syscall
// result and advances RIP/RSP. Callback return status and bytes are independent.
static int wine_user_callback(uc_engine *uc,Process *p,uint32_t id,
                              const void *payload,uint32_t length,void *result,
                              size_t capacity,uint32_t *bytes,uint32_t *status) {
    if(!bytes || !status)return 0;
    *bytes=0;*status=NT_INVALID_PARAMETER;
    if(!p->wine_loader_entry || !p->wine_callback_entry || !p->scheduler_active ||
       p->current_thread>=p->thread_count || (length && !payload) ||
       (capacity && !result) || length>JF_CALLBACK_DATA_LIMIT || capacity>JF_CALLBACK_DATA_LIMIT || id>=1024)return 0;
    if(p->callback_depth>=JF_CALLBACK_DEPTH_LIMIT) { *status=0xc00000fdU;return 0; }
    if(p->callback_frame && p->callback_frame->thread!=p->current_thread) { stop(uc,p,PC_JF_ABI);return 0; }
    uint64_t ip=0,sp=0,target=0,eflags=0,peb=0,table=0,entry=0,exception_list=0;
    JFThread *thread=&p->threads[p->current_thread];
    if(!read_reg(uc,p,UC_X86_REG_RIP,&ip) || !read_reg(uc,p,UC_X86_REG_RSP,&sp) ||
       !read_reg(uc,p,UC_X86_REG_EFLAGS,&eflags))return 0;
    if(ip!=SYSCALL_GATE || (sp&15) || !thread_stack_access(p,sp,16) ||
       !guest_access(p,p->wine_callback_entry,1,UC_PROT_EXEC)) { *status=NT_INVALID_PARAMETER;return 0; }
    if(!kernel_read(uc,p,sp,&target,8) || !guest_access(p,target,1,UC_PROT_EXEC) ||
       !kernel_read(uc,p,thread->teb,&exception_list,8) || !kernel_read(uc,p,thread->teb+0x60,&peb,8) ||
       peb>UINT64_MAX-0x58 || !kernel_read(uc,p,peb+0x58,&table,8) ||
       table>UINT64_MAX-(uint64_t)id*8 || !kernel_read(uc,p,table+(uint64_t)id*8,&entry,8) ||
       !guest_access(p,entry,1,UC_PROT_EXEC)) { *status=NT_ACCESS_VIOLATION;return 0; }
    uint64_t required=0x58ULL+length;
    if(sp<required) { *status=0xc00000fdU;return 0; }
    uint64_t base=(sp-required)&~15ULL;
    // Reserve the dispatcher's first call frame as well as the copied payload.
    if(base<40 || !thread_stack_access(p,base-40,(size_t)(sp-base)+40)) {
        *status=0xc00000fdU;return 0;
    }
    uint8_t header[0x58]={0};
    loader_store(header+0x20,base+sizeof(header),8);
    loader_store(header+0x28,length,4);loader_store(header+0x2c,id,4);
    loader_store(header+0x30,target,8);loader_store(header+0x38,0x33,8);
    loader_store(header+0x40,eflags,8);loader_store(header+0x48,sp+8,8);loader_store(header+0x50,0x2b,8);
    uc_context *saved=NULL;
    if(!check(uc,p,uc_context_alloc(uc,&saved)))return 0;
    if(!check(uc,p,uc_context_save(uc,saved))) { uc_context_free(saved);return 0; }
    unsigned saved_yield=p->yield_requested,saved_restored=p->context_restored;
    struct JFCallbackFrame frame={.previous=p->callback_frame,.thread=p->current_thread,.result=result,.capacity=capacity};
    p->callback_frame=&frame;p->callback_depth++;
    if(p->callback_depth>p->result->user_callback_max_depth)p->result->user_callback_max_depth=p->callback_depth;
    p->yield_requested=0;p->context_restored=0;
    int ready=check(uc,p,uc_mem_write(uc,base,header,sizeof(header))) &&
        (!length || check(uc,p,uc_mem_write(uc,base+sizeof(header),payload,length))) &&
        write_reg(uc,p,UC_X86_REG_RSP,base) && write_reg(uc,p,UC_X86_REG_RIP,p->wine_callback_entry);
    while(ready && !frame.done && !p->result->status) {
        uint64_t now=now_us();
        if(!now || now>=p->deadline || p->callback_slices>=JF_CALLBACK_SLICE_LIMIT) { stop(uc,p,PC_JF_BUDGET);break; }
        if(!read_reg(uc,p,UC_X86_REG_RIP,&ip))break;
        p->callback_slices++;
        // Unicorn's timeout thread/handle is global, not nested. Keep the outer
        // timer, use bounded instruction slices, and check its shared deadline.
        if(!check(uc,p,uc_emu_start(uc,ip,UINT64_MAX,0,20000)))break;
        if(thread->state!=JF_RUNNABLE || p->yield_requested || p->returned || p->current_thread!=frame.thread) {
            stop(uc,p,PC_JF_ABI);break;
        }
    }
    p->callback_frame=frame.previous;p->callback_depth--;
    int restored=check(uc,p,uc_context_restore(uc,saved));
    uc_context_free(saved);
    if(restored)restored=check(uc,p,uc_mem_write(uc,thread->teb,&exception_list,8));
    p->yield_requested=saved_yield;p->context_restored=saved_restored;
    if(!restored || p->result->status || !frame.done)return 0;
    *bytes=frame.bytes;*status=frame.status;
    p->result->user_callbacks_completed++;
    return 1;
}
