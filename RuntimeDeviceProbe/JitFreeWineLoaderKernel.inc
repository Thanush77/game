// SPDX-License-Identifier: GPL-2.0-or-later
// Normal AMD64 Wine startup and NT context transfer, interpreted as data.
// Included after the checked thread-kernel helpers.
static uint16_t loader_u16(const uint8_t *p) { uint16_t v;memcpy(&v,p,2);return v; }
static uint32_t loader_u32(const uint8_t *p) { uint32_t v;memcpy(&v,p,4);return v; }
static uint64_t loader_u64(const uint8_t *p) { uint64_t v;memcpy(&v,p,8);return v; }
static void loader_store(uint8_t *p,uint64_t value,size_t bytes) { memcpy(p,&value,bytes); }
static int wine_refresh_shared_time(uc_engine *uc,Process *p) {
    uint64_t microseconds=now_us();int64_t wall=0;
    int32_t status=p->provider->system_time(&wall);
    if(!microseconds || microseconds>UINT64_MAX/10 || status || wall<0) {
        p->result->last_nt_status=(uint32_t)status;stop(uc,p,PC_JF_INITIALIZATION);return 0;
    }
    // All guest threads are paused while the scheduler publishes this page.
    // KSYSTEM_TIME contains low/high/high copies; original Wine reads those
    // directly instead of making clock syscalls. TickCount is milliseconds,
    // InterruptTime is 100-ns monotonic units, SystemTime is real FILETIME.
    const uint64_t values[]={(uint64_t)wall,microseconds*10,microseconds/1000};
    const uint64_t offsets[]={0x14,0x8,0x320};
    for(unsigned i=0;i<3;i++) {
        uint32_t time[3]={(uint32_t)values[i],(uint32_t)(values[i]>>32),(uint32_t)(values[i]>>32)};
        if(!check(uc,p,uc_mem_write(uc,SHARED_USER_DATA+offsets[i],time,sizeof(time))))return 0;
    }
    uint32_t low=(uint32_t)values[2],multiplier=1U<<24;
    return check(uc,p,uc_mem_write(uc,SHARED_USER_DATA,&low,4)) &&
        check(uc,p,uc_mem_write(uc,SHARED_USER_DATA+4,&multiplier,4));
}

static int wine_prepare_thread(uc_engine *uc,Process *p,JFThread *t,uint64_t entry,uint64_t parameter) {
    _Alignas(16) uint8_t context[0x4d0]={0};
    uint64_t top=t->stack+t->stack_bytes,address=top-0x500,sp=address-8;
    loader_store(context+0x30,0x10000b,4); // CONTEXT_AMD64_FULL
    loader_store(context+0x34,0x1f80,4);
    loader_store(context+0x38,0x33,2);
    loader_store(context+0x3a,0x2b,2);loader_store(context+0x3c,0x2b,2);
    loader_store(context+0x40,0x2b,2);loader_store(context+0x42,0x2b,2);
    loader_store(context+0x44,0x202,4);
    loader_store(context+0x80,entry,8);loader_store(context+0x88,parameter,8);
    loader_store(context+0x98,top-0x28,8);loader_store(context+0xf8,p->wine_user_thread_entry,8);
    loader_store(context+0x100,0x27f,2);loader_store(context+0x118,0x1f80,4);
    return check(uc,p,uc_mem_write(uc,address,context,sizeof(context))) &&
        write_reg(uc,p,UC_X86_REG_CS,0x33) && write_reg(uc,p,UC_X86_REG_SS,0x2b) &&
        write_reg(uc,p,UC_X86_REG_GS_BASE,t->teb) && write_reg(uc,p,UC_X86_REG_RSP,sp) &&
        write_reg(uc,p,UC_X86_REG_RCX,address) && write_reg(uc,p,UC_X86_REG_RDX,0) &&
        write_reg(uc,p,UC_X86_REG_R8,0) && write_reg(uc,p,UC_X86_REG_R9,0) &&
        write_reg(uc,p,UC_X86_REG_RIP,p->wine_loader_entry);
}
static uint32_t wine_continue(uc_engine *uc,Process *p,uint64_t pointer) {
    _Alignas(16) uint8_t context[0x4d0];
    if(!kernel_read(uc,p,pointer,context,sizeof(context)))return NT_ACCESS_VIOLATION;
    uint32_t flags=loader_u32(context+0x30);
    // Startup uses FULL; Wine's unchanged RtlCaptureContext adds SEGMENTS.
    // Other control formats, debug/XSTATE and exception state need their own
    // implementation. Reject them before changing any architectural state.
    if(flags!=0x10000bU && flags!=0x10000fU)return NT_NOT_IMPLEMENTED;
    uint64_t ip=loader_u64(context+0xf8),sp=loader_u64(context+0x98);
    if((flags&1) && (!guest_access(p,ip,1,UC_PROT_EXEC) ||
        !thread_stack_access(p,sp,8) || loader_u16(context+0x38)!=0x33 || loader_u16(context+0x42)!=0x2b))
        return NT_ACCESS_VIOLATION;
    uint32_t mxcsr=loader_u32(context+0x34);
    if(mxcsr&~0xffffU)return NT_INVALID_PARAMETER;
    uint16_t segments[4]={loader_u16(context+0x3a),loader_u16(context+0x3c),
        loader_u16(context+0x3e),loader_u16(context+0x40)};
    uint64_t fs_base=0;
    if(flags&4) {
        // DS/ES are flat user data selectors. This bounded AMD64 process has
        // no GDT for non-null FS/GS descriptor loads (including WOW64 FS).
        if((segments[0] && segments[0]!=0x2b) || (segments[1] && segments[1]!=0x2b))
            return NT_ACCESS_VIOLATION;
        if(segments[2] || segments[3])return NT_NOT_IMPLEMENTED;
        if(!read_reg(uc,p,UC_X86_REG_FS_BASE,&fs_base))return NT_ACCESS_VIOLATION;
    }
    static const int integer_registers[]={UC_X86_REG_RAX,UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_RBX,
        UC_X86_REG_RBP,UC_X86_REG_RSI,UC_X86_REG_RDI,UC_X86_REG_R8,UC_X86_REG_R9,UC_X86_REG_R10,
        UC_X86_REG_R11,UC_X86_REG_R12,UC_X86_REG_R13,UC_X86_REG_R14,UC_X86_REG_R15};
    static const unsigned offsets[]={0x78,0x80,0x88,0x90,0xa0,0xa8,0xb0,0xb8,0xc0,0xc8,0xd0,0xd8,0xe0,0xe8,0xf0};
    if(flags&2)for(size_t i=0;i<sizeof(offsets)/sizeof(offsets[0]);i++)
        if(!write_reg(uc,p,integer_registers[i],loader_u64(context+offsets[i])))return NT_ACCESS_VIOLATION;
    if(flags&8) {
        if(!check(uc,p,uc_reg_write(uc,UC_X86_REG_MXCSR,&mxcsr)))return NT_ACCESS_VIOLATION;
        uint16_t control=loader_u16(context+0x100),status=loader_u16(context+0x102),tag=0;
        unsigned top=(status>>11)&7;
        uint16_t opcode=loader_u16(context+0x106);
        // Pinned Unicorn's long-mode FXSAVE stores these two fields as 64-bit
        // pointers. Its typed register API exposes FIP/FDP as uint64_t.
        uint64_t fp_ip=loader_u64(context+0x108),fp_dp=loader_u64(context+0x110);
        for(unsigned i=0;i<8;i++) {
            unsigned kind=3;
            if(context[0x104]&(1U<<i)) {
                const uint8_t *fp=context+0x120+((i+8-top)&7)*16;
                uint64_t significand=loader_u64(fp);unsigned exponent=loader_u16(fp+8)&0x7fff;
                kind=!exponent && !significand ? 1 :
                    !exponent || exponent==0x7fff || !(significand&(1ULL<<63)) ? 2 : 0;
            }
            tag|=(uint16_t)(kind<<(i*2));
        }
        if(!check(uc,p,uc_reg_write(uc,UC_X86_REG_FPCW,&control)) ||
           !check(uc,p,uc_reg_write(uc,UC_X86_REG_FPSW,&status)) ||
           !check(uc,p,uc_reg_write(uc,UC_X86_REG_FPTAG,&tag)) ||
           !check(uc,p,uc_reg_write(uc,UC_X86_REG_FOP,&opcode)) ||
           !check(uc,p,uc_reg_write(uc,UC_X86_REG_FIP,&fp_ip)) ||
           !check(uc,p,uc_reg_write(uc,UC_X86_REG_FDP,&fp_dp)))return NT_ACCESS_VIOLATION;
        // FXSAVE's ST(i) array is logical; Unicorn's FP(i) addresses physical
        // registers. Preserve the rotation for a captured nonzero x87 TOP.
        for(unsigned i=0;i<8;i++)if(!check(uc,p,uc_reg_write(uc,UC_X86_REG_FP0+((top+i)&7),context+0x120+i*16)))return NT_ACCESS_VIOLATION;
        for(unsigned i=0;i<16;i++)if(!check(uc,p,uc_reg_write(uc,UC_X86_REG_XMM0+i,context+0x1a0+i*16)))return NT_ACCESS_VIOLATION;
    }
    if(flags&4) {
        static const int segment_registers[]={UC_X86_REG_DS,UC_X86_REG_ES,UC_X86_REG_FS,UC_X86_REG_GS};
        for(unsigned i=0;i<4;i++)if(!check(uc,p,uc_reg_write(uc,segment_registers[i],&segments[i])))
            return NT_ACCESS_VIOLATION;
        // FS/GS selector writes can replace bases. Keep the thread's original
        // FS base and restore the scheduler-owned TEB binding explicitly.
        if(!write_reg(uc,p,UC_X86_REG_FS_BASE,fs_base) ||
           !write_reg(uc,p,UC_X86_REG_GS_BASE,p->threads[p->current_thread].teb))return NT_ACCESS_VIOLATION;
    }
    if(flags&1) {
        uint64_t eflags=loader_u32(context+0x44);
        if(!write_reg(uc,p,UC_X86_REG_EFLAGS,eflags) || !write_reg(uc,p,UC_X86_REG_RSP,sp) ||
           !write_reg(uc,p,UC_X86_REG_RIP,ip))return NT_ACCESS_VIOLATION;
    }
    p->context_restored=1;
    JFThread *thread=&p->threads[p->current_thread];
    unsigned resumed=0;
    while(thread->exception_depth && sp>=thread->exception_frames[thread->exception_depth-1]+0x5c0) {
        thread->exception_depth--;resumed=1;
    }
    p->result->exceptions_continued+=resumed;
    return 0;
}
static uint32_t wine_page_protection(unsigned permission) {
    if(permission&UC_PROT_EXEC)return permission&UC_PROT_WRITE ? 0x40 : permission&UC_PROT_READ ? 0x20 : 0x10;
    return permission&UC_PROT_WRITE ? 4 : permission&UC_PROT_READ ? 2 : 1;
}
static int wine_protect_module(uc_engine *uc,Process *p,const uint64_t a[11],uint32_t *status) {
    uint64_t address=0,bytes=0;
    if(a[0]!=UINT64_MAX) { *status=NT_INVALID_HANDLE;return 1; }
    if(!kernel_read(uc,p,a[1],&address,8) || !kernel_read(uc,p,a[2],&bytes,8)) {
        *status=NT_ACCESS_VIOLATION;return 1;
    }
#ifdef PC_JF_NT_TRACE
    fprintf(stderr,"[image-protect] pid=%u base=%llx bytes=%llx protect=%x\n",kernel_pid(p),
        (unsigned long long)address,(unsigned long long)bytes,(uint32_t)a[3]);
#endif
    size_t module=p->count;
    for(size_t i=0;i<p->count;i++)if(range(address,1,p->modules[i].base,p->modules[i].length)) { module=i;break; }
    if(module==p->count)return 0;
    if(!bytes || bytes>UINT64_MAX-address || address+bytes>UINT64_MAX-(PAGE-1)) {
        *status=NT_INVALID_PARAMETER;return 1;
    }
    uint64_t base=address&~(PAGE-1),end=(address+bytes+PAGE-1)&~(PAGE-1),length=end-base;
    const PCJitFreeModule *m=&p->modules[module];
#ifdef PC_JF_NT_TRACE
    fprintf(stderr,"[image-protect-region] pid=%u rounded=%llx..%llx module=%llx+%llx\n",kernel_pid(p),
        (unsigned long long)base,(unsigned long long)end,(unsigned long long)m->base,(unsigned long long)m->length);
#endif
    if(!range(base,(size_t)length,m->base,m->length)) { *status=0xc0000018U;return 1; }
    uint32_t protection=(uint32_t)a[3],permission=protection==1 ? 0 : protection==2 ? 1 :
        protection==4 || protection==8 ? 3 : protection==0x10 ? 4 : protection==0x20 ? 5 :
        protection==0x40 || protection==0x80 ? 7 : UINT32_MAX;
    if(permission==UINT32_MAX) { *status=0xc0000045U;return 1; }
    if(!guest_access(p,a[1],8,UC_PROT_WRITE) || !guest_access(p,a[2],8,UC_PROT_WRITE) ||
       !guest_access(p,a[4],4,UC_PROT_WRITE)) { *status=NT_ACCESS_VIOLATION;return 1; }
    // In/out cells must stay available after protection changes. Reject the
    // unsupported aliasing case explicitly, as other memory providers do.
    if((a[1]<end && base<a[1]+8) || (a[2]<end && base<a[2]+8) || (a[4]<end && base<a[4]+4) ||
       (a[1]<a[2]+8 && a[2]<a[1]+8) || (a[1]<a[4]+4 && a[4]<a[1]+8) ||
       (a[2]<a[4]+4 && a[4]<a[2]+8)) { *status=NT_NOT_IMPLEMENTED;return 1; }
    uint32_t old=p->module_pages[module][(base-m->base)/PAGE];
    if(!check(uc,p,uc_ctl_remove_cache(uc,base,end)) ||
       !check(uc,p,uc_mem_protect(uc,base,(size_t)length,permission))) { *status=NT_ACCESS_VIOLATION;return 1; }
    for(size_t page=(base-m->base)/PAGE;page<(end-m->base)/PAGE;page++)p->module_pages[module][page]=protection;
    if((*status=kernel_put(uc,p,a[1],base,8)) || (*status=kernel_put(uc,p,a[2],length,8)) ||
       (*status=kernel_put(uc,p,a[4],old,4)))return 1;
    *status=0;return 1;
}
static void wine_query_fixed_region(uint64_t page,uint64_t allocation,size_t bytes,uint32_t protection,
    PCJitFreeMemoryRegion *info,uint64_t *next) {
    if(!bytes)return;
    if(allocation>page && allocation<*next)*next=allocation;
    if(range(page,1,allocation,bytes))
        *info=(PCJitFreeMemoryRegion){.base=page,.allocation_base=allocation,.region_size=allocation+bytes-page,
            .allocation_protect=protection,.state=0x1000,.protect=protection,.type=0x20000};
}
static uint32_t wine_owned_memory_region(uc_engine *target_uc,Process *p,Process *target,uint64_t page,PCJitFreeMemoryRegion *output) {
    const uint64_t limit=UINT64_C(0x00007fffffff0000);
    uint64_t next=limit;
    PCJitFreeMemoryRegion info={0},part={0};uint64_t candidate=limit;
    if(target->memory) {
        int found=pc_jf_memory_query_region(target->memory,page,&part,&candidate);
        if(found<0) return NT_INVALID_PARAMETER;
        if(found)info=part;if(candidate<next)next=candidate;
    }
    if(target->files) {
        int found=pc_jf_files_query_region(target->files,page,&part,&candidate);
        if(found<0) return NT_INVALID_PARAMETER;
        if(found)info=part;if(candidate<next)next=candidate;
    }
    for(size_t i=0;i<target->count;i++) {
        const PCJitFreeModule *m=&target->modules[i];
        if(m->base>page && m->base<next)next=m->base;
        if(!range(page,1,m->base,m->length))continue;
        if(!target->module_pages[i]) return NT_NOT_IMPLEMENTED;
        size_t first=(page-m->base)/PAGE,last=first+1;
        uint32_t protect=target->module_pages[i][first];
        while(last<m->length/PAGE && target->module_pages[i][last]==protect)last++;
        info=(PCJitFreeMemoryRegion){.base=page,.allocation_base=m->base,
            .region_size=m->base+last*PAGE-page,.allocation_protect=0x80,
            .state=0x1000,.protect=protect,.type=0x1000000};
    }
    wine_query_fixed_region(page,STACK,STACK_BYTES,4,&info,&next);
    wine_query_fixed_region(page,GATES,PAGE,0x20,&info,&next);
    wine_query_fixed_region(page,TEB,TEB_BYTES,4,&info,&next);
    wine_query_fixed_region(page,TLS_VECTOR,2*PAGE,4,&info,&next);
    wine_query_fixed_region(page,TLS_DATA,target->tls_bytes,4,&info,&next);
    wine_query_fixed_region(page,SHARED_USER_DATA,2*PAGE,2,&info,&next);
    for(unsigned i=1;i<target->thread_count;i++) {
        wine_query_fixed_region(page,target->threads[i].stack,target->threads[i].stack_bytes,4,&info,&next);
        wine_query_fixed_region(page,target->threads[i].teb,TEB_BYTES,4,&info,&next);
    }
    if(target->environment) {
        uint64_t base=0,bytes=0;uint32_t protection=0;
        int found=pc_jf_environment_query_region(target->environment,page,&base,&bytes,&protection,&candidate);
        if(found<0) return NT_INVALID_PARAMETER;
        if(candidate<next)next=candidate;
        if(found)wine_query_fixed_region(page,base,(size_t)bytes,protection,&info,&next);
    }
    if(!info.region_size) {
        // Engine maps are a final exclusion check, never invented ownership.
        // A bootstrap allocation not described above fails honestly; only a
        // verified unmapped hole becomes MEM_FREE.
        uc_mem_region *regions=NULL;uint32_t count=0;
        if(!check(target_uc,p,uc_mem_regions(target_uc,&regions,&count))) return NT_ACCESS_VIOLATION;
        int unknown=0;
        for(uint32_t i=0;i<count;i++) {
            if(page>=regions[i].begin && page<=regions[i].end)unknown=1;
            if(regions[i].begin>page && regions[i].begin<next)next=regions[i].begin;
        }
        uc_free(regions);
        if(unknown) return NT_NOT_IMPLEMENTED;
        info=(PCJitFreeMemoryRegion){.base=page,.region_size=next-page,.state=0x10000,.protect=1};
    }
    *output=info;return 0;
}
static int wine_query_module(uc_engine *uc,Process *p,const uint64_t a[11],uint32_t *status) {
    if((uint32_t)a[2])return 0; // Other classes keep their reviewed provider path.
    Process *target=p;uc_engine *target_uc=uc;
    if(a[0]!=UINT64_MAX) {
        if((*status=kernel_process_access(p,a[0],0x400)))return 1;
        target=kernel_process_target(p,a[0]);
        PCJitFreeProcess *owner=target ? pc_jf_session_process(p->session,kernel_pid(target)) : NULL;
        if(!owner) { *status=NT_INVALID_HANDLE;return 1; }
        target_uc=owner->uc;
    }
    const uint64_t limit=UINT64_C(0x00007fffffff0000);
    if(a[1]>=limit) { *status=NT_INVALID_PARAMETER;return 1; }
    if(a[4]<48) { *status=0xc0000004U;return 1; }
    if(!guest_access(p,a[3],48,UC_PROT_WRITE) || (a[5] && !guest_access(p,a[5],8,UC_PROT_WRITE))) {
        *status=NT_ACCESS_VIOLATION;return 1;
    }
    if(a[5] && a[3]<a[5]+8 && a[5]<a[3]+48) { *status=NT_INVALID_PARAMETER;return 1; }
    PCJitFreeMemoryRegion info={0};
    *status=wine_owned_memory_region(target_uc,p,target,a[1]&~(PAGE-1),&info);
    if(*status)return 1;
    uint8_t output[48]={0};
    loader_store(output,info.base,8);loader_store(output+8,info.allocation_base,8);
    loader_store(output+16,info.allocation_protect,4);loader_store(output+24,info.region_size,8);
    loader_store(output+32,info.state,4);loader_store(output+36,info.protect,4);loader_store(output+40,info.type,4);
#ifdef PC_JF_NT_TRACE
    fprintf(stderr,"[memory-query-region] caller=%u target=%u base=%llx bytes=%llx allocation=%llx state=%x protection=%x type=%x\n",
        kernel_pid(p),kernel_pid(target),(unsigned long long)info.base,(unsigned long long)info.region_size,
        (unsigned long long)info.allocation_base,info.state,info.protect,info.type);
#endif
    if(!check(uc,p,uc_mem_write(uc,a[3],output,sizeof(output)))) { *status=NT_ACCESS_VIOLATION;return 1; }
    *status=a[5] ? kernel_put(uc,p,a[5],sizeof(output),8) : 0;return 1;
}
static int wine_loader_nt_call(uc_engine *uc,Process *p,uint32_t number,const uint64_t a[11],uint32_t *status) {
    if(!p->wine_loader_entry)return 0;
    if(number==0x23)return wine_query_module(uc,p,a,status);
    if(number==0x50)return wine_protect_module(uc,p,a,status);
    if(number==0x93) {
        // Original x64 Wine needs no host I-cache maintenance. This CPU is an
        // interpreter, but Blink caches decoded instructions, so invalidate
        // the actual target engine instead of fabricating a successful flush.
        // No host executable memory is allocated or changed.
        if((*status=kernel_process_access(p,a[0],0x8)))return 1;
        Process *target=kernel_process_target(p,a[0]);uc_engine *target_uc=uc;
        if(!target) { *status=NT_INVALID_HANDLE;return 1; }
        if(target!=p) {
            PCJitFreeProcess *owner=pc_jf_session_process(p->session,kernel_pid(target));
            if(!owner) { *status=NT_INVALID_HANDLE;return 1; }
            target_uc=owner->uc;
        }
        uc_err error=uc_ctl_flush_tb(target_uc);
        *status=error ? NT_NOT_IMPLEMENTED : 0;return 1;
    }
    if(number==0x43) {
        // Original Wine startup requests TestAlert=TRUE. This kernel rejects
        // every APC-enqueue syscall, so its APC queue is empty. If enqueue is
        // implemented later, pending callbacks must be dispatched here before
        // restoring the context. WaitOnAddress alerts are a separate mechanism.
        *status=wine_continue(uc,p,a[0]);return 1;
    }
    if(number==0xcf && p->wine_exception_entry) {
        *status=wine_raise_exception(uc,p,a);return 1;
    }
    if(number!=0x2c)return 0;
    uint64_t process_handle=a[0];
    Process *target=p;
    if(process_handle && process_handle!=UINT64_MAX) {
        if((*status=kernel_process_access(p,process_handle,1)))return 1;
        target=kernel_process_target(p,process_handle);
        if(!target) { *status=NT_INVALID_HANDLE;return 1; }
        process_handle=UINT64_MAX;
    }
    for(unsigned i=0;i<target->thread_count;i++) {
        if(!process_handle && i==target->current_thread)continue;
        JFThread *t=&target->threads[i];
        if(t->state!=JF_EXITED) {
            kernel_abandon_mutants(target,t);
            t->state=JF_EXITED;t->exit_code=(uint32_t)a[1];target->result->threads_exited++;
            if(i)target->result->outstanding_threads--;
        }
    }
    *status=0;
    if(process_handle) {
        target->returned=1;target->return_value=(uint32_t)a[1];
        if(target==p) { p->yield_requested=1;uc_emu_stop(uc); }
        else {
            PCJitFreeProcess *owner=pc_jf_session_process(p->session,kernel_pid(target));
            target->result->returned=1;target->result->return_value=target->return_value;owner->state=PC_JF_PROCESS_EXITED;
        }
    }
    return 1;
}
