// SPDX-License-Identifier: GPL-2.0-or-later
// AMD64 first-chance memory faults, UD2/reserved FF /7 traps and INT 2Dh debug
// service via the Wine dispatcher.
// Layout: pinned ntdll/unix/signal_x86_64.c exc_stack_layout. Host pages stay data.
static int wine_capture_exception_context(uc_engine *uc,Process *p,uint8_t context[0x4d0]) {
    memset(context,0,0x4d0);
    loader_store(context+0x30,0x10000f,4); // FULL | SEGMENTS; no fabricated XSTATE/debug registers.
    static const int registers[]={UC_X86_REG_RAX,UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_RBX,
        UC_X86_REG_RSP,UC_X86_REG_RBP,UC_X86_REG_RSI,UC_X86_REG_RDI,UC_X86_REG_R8,UC_X86_REG_R9,
        UC_X86_REG_R10,UC_X86_REG_R11,UC_X86_REG_R12,UC_X86_REG_R13,UC_X86_REG_R14,UC_X86_REG_R15,UC_X86_REG_RIP};
    for(unsigned i=0;i<17;i++) {
        uint64_t value=0;if(!read_reg(uc,p,registers[i],&value))return 0;
        loader_store(context+0x78+8*i,value,8);
    }
    static const int segments[]={UC_X86_REG_CS,UC_X86_REG_DS,UC_X86_REG_ES,UC_X86_REG_FS,UC_X86_REG_GS,UC_X86_REG_SS};
    for(unsigned i=0;i<6;i++)if(!check(uc,p,uc_reg_read(uc,segments[i],context+0x38+2*i)))return 0;
    uint64_t flags=0;if(!read_reg(uc,p,UC_X86_REG_EFLAGS,&flags))return 0;
    loader_store(context+0x44,flags,4);
    uint32_t mxcsr=0;uint16_t status=0,tag=0;
    if(!check(uc,p,uc_reg_read(uc,UC_X86_REG_MXCSR,&mxcsr)) ||
       !check(uc,p,uc_reg_read(uc,UC_X86_REG_FPSW,&status)) ||
       !check(uc,p,uc_reg_read(uc,UC_X86_REG_FPTAG,&tag)) ||
       !check(uc,p,uc_reg_read(uc,UC_X86_REG_FPCW,context+0x100)) ||
       !check(uc,p,uc_reg_read(uc,UC_X86_REG_FOP,context+0x106)) ||
       !check(uc,p,uc_reg_read(uc,UC_X86_REG_FIP,context+0x108)) ||
       !check(uc,p,uc_reg_read(uc,UC_X86_REG_FDP,context+0x110)))return 0;
    loader_store(context+0x34,mxcsr,4);loader_store(context+0x118,mxcsr,4);
    loader_store(context+0x11c,0xffff,4);loader_store(context+0x102,status,2);
    unsigned top=(status>>11)&7;
    for(unsigned i=0;i<8;i++) {
        if(((tag>>(2*i))&3)!=3)context[0x104]|=(uint8_t)(1U<<i);
        if(!check(uc,p,uc_reg_read(uc,UC_X86_REG_FP0+((top+i)&7),context+0x120+i*16)))return 0;
    }
    for(unsigned i=0;i<16;i++)if(!check(uc,p,uc_reg_read(uc,UC_X86_REG_XMM0+i,context+0x1a0+i*16)))return 0;
    return 1;
}
static void wine_record_fault_context(uc_engine *uc,Process *p,const uint8_t context[0x4d0],
    uint32_t code,uint32_t access,uint64_t address,uint32_t source) {
    PCJitFreeFaultContext *out=&p->result->fault_context;
    uint32_t sequence=out->sequence<UINT32_MAX ? out->sequence+1 : UINT32_MAX;
    memset(out,0,sizeof(*out));out->sequence=sequence;out->source=source;
    out->thread_id=p->threads[p->current_thread].id;
    out->exception_code=code;out->access_type=access;out->fault_address=address;
    out->instruction_pointer=loader_u64(context+0xf8);
    memcpy(out->amd64_context,context,sizeof(out->amd64_context));
    for(unsigned i=0;i<sizeof(out->instruction_bytes) && out->instruction_pointer<=UINT64_MAX-i;i++) {
        uint64_t ip=out->instruction_pointer+i;
        // Best effort only: missing diagnostic bytes must not change the
        // process status or replace the real exception with a capture error.
        if(!guest_access(p,ip,1,UC_PROT_EXEC) || uc_mem_read(uc,ip,out->instruction_bytes+i,1))break;
        out->instruction_byte_count++;
    }
    out->valid=1;
#if defined(PC_JSNOW_NATIVE_MAIN) || defined(PC_JF_FAULT_DIAGNOSTIC)
    if(sequence<=4) {
        // Keep the first fault as well as the final result: guest handlers can
        // recover an earlier exception. Observation must not replace it or
        // alter the handler's decision. Bytes are read only from EXEC pages.
        fprintf(stderr,"[native-original-fault] sequence=%u source=%u tid=%u code=%x pc=%llx address=%llx access=%u registers=",
            sequence,source,out->thread_id,code,(unsigned long long)out->instruction_pointer,
            (unsigned long long)address,access);
        for(unsigned i=0;i<17;i++)fprintf(stderr,"%s%llx",i?",":"",
            (unsigned long long)loader_u64(context+0x78+8*i));
        fprintf(stderr," flags=%x bytes=",loader_u32(context+0x44));
        for(unsigned i=0;i<out->instruction_byte_count;i++)fprintf(stderr,"%02x",out->instruction_bytes[i]);
        fputc('\n',stderr);
        if(access!=8 && out->instruction_pointer>=96 &&
           guest_access(p,out->instruction_pointer-96,160,UC_PROT_READ|UC_PROT_EXEC)) {
            uint8_t bytes[160];uint64_t base=out->instruction_pointer-96;
            if(!uc_mem_read(uc,base,bytes,sizeof(bytes))) {
                fprintf(stderr,"[native-data-fault-code] sequence=%u pc=%llx base=%llx bytes=",sequence,
                    (unsigned long long)out->instruction_pointer,(unsigned long long)base);
                for(unsigned i=0;i<sizeof(bytes);i++)fprintf(stderr,"%02x",bytes[i]);
                fputc('\n',stderr);
            }
        }
    }
    if(access==8 && sequence<=4) {
        // Execute faults may point to readable DATA, so the instruction-only
        // snapshot correctly contains no bytes. Observe permissions and the
        // original stack BEFORE Wine changes context. Never grant EXEC or
        // interpret these data bytes as an instruction that actually ran.
        uint64_t ip=out->instruction_pointer,sp=loader_u64(context+0x98);
        uc_mem_region *regions=NULL;uint32_t count=0;
        fprintf(stderr,"[native-fetch-fault] tid=%u pc=%llx sp=%llx access=%u",
            out->thread_id,(unsigned long long)ip,(unsigned long long)sp,access);
        if(!uc_mem_regions(uc,&regions,&count)) {
            int found=0;
            for(uint32_t i=0;i<count;i++)if(ip>=regions[i].begin && ip<=regions[i].end) {
                fprintf(stderr," mapped=1 begin=%llx end=%llx perms=%u",
                    (unsigned long long)regions[i].begin,(unsigned long long)regions[i].end,regions[i].perms);
                found=1;break;
            }
            if(!found)fputs(" mapped=0",stderr);
            uc_free(regions);
        }
        fputs(" readableData=",stderr);
        for(unsigned i=0;i<32 && ip<=UINT64_MAX-i;i++) {
            uint8_t byte;
            if(!guest_access(p,ip+i,1,UC_PROT_READ) || uc_mem_read(uc,ip+i,&byte,1))break;
            fprintf(stderr,"%02x",byte);
        }
        fputs(" stack=",stderr);
        unsigned windows=0;
        for(unsigned i=0;i<16 && sp<=UINT64_MAX-i*8;i++) {
            uint64_t cell=sp+i*8,value=0;
            if(!guest_access(p,cell,8,UC_PROT_READ) || uc_mem_read(uc,cell,&value,8))break;
            fprintf(stderr,"%s%llx",i?",":"",(unsigned long long)value);
        }
        fputc('\n',stderr);
        for(unsigned i=0;i<16 && windows<2 && sp<=UINT64_MAX-i*8;i++) {
            uint64_t cell=sp+i*8,value=0;
            if(!guest_access(p,cell,8,UC_PROT_READ) || uc_mem_read(uc,cell,&value,8))break;
            if(value<128 || !guest_access(p,value-128,160,UC_PROT_READ|UC_PROT_EXEC))continue;
            uint8_t bytes[160];if(uc_mem_read(uc,value-128,bytes,sizeof(bytes)))continue;
            fprintf(stderr,"[native-fetch-stack-code] slot=%u address=%llx base=%llx bytes=",i,
                (unsigned long long)value,(unsigned long long)(value-128));
            for(unsigned j=0;j<sizeof(bytes);j++)fprintf(stderr,"%02x",bytes[j]);
            fputc('\n',stderr);windows++;
        }
    }
#endif
}
static uint32_t wine_unwind_builtin_lookup(uc_engine *uc,Process *p,uint64_t arguments) {
    // Original NTDLL unix ordinal1 searches native host DWARF when a frame has
    // no PE function entry. This VM contains interpreted guest data only:
    // there can be no native host FDE for its instruction addresses. Report
    // the genuine lookup miss so original Wine performs its normal leaf/PE
    // unwind. STATUS_NOT_IMPLEMENTED incorrectly raises a second exception.
    uint8_t params[24],dispatch[80],context[0x4d0];
    if(!kernel_read(uc,p,arguments,params,sizeof(params)) ||
       !kernel_read(uc,p,loader_u64(params+8),dispatch,sizeof(dispatch)) ||
       !kernel_read(uc,p,loader_u64(params+16),context,sizeof(context)))return NT_ACCESS_VIOLATION;
    if(loader_u32(params)&~3U)return NT_INVALID_PARAMETER;
    if(loader_u64(dispatch+16) || loader_u64(dispatch)!=loader_u64(context+0xf8))return NT_INVALID_PARAMETER;
    return 0xc0000001U; // STATUS_UNSUCCESSFUL: no native unwind metadata, not a completed unwind.
}
static uint32_t wine_debug_write(uc_engine *uc,Process *p,uint64_t arguments) {
    // Pinned NTDLL unixlib.h ordinal2: {const char *str; unsigned int len}.
    // Its Unix implementation returns write(2, str, len), including a byte
    // count, rather than an NTSTATUS success value. Bound each diagnostic.
    uint8_t parameters[16],buffer[512];
    if(!kernel_read(uc,p,arguments,parameters,sizeof(parameters)))return UINT32_MAX;
    uint64_t source=loader_u64(parameters);uint32_t length=loader_u32(parameters+8);
    if(length>65536 || (length && !guest_access(p,source,length,UC_PROT_READ)))return UINT32_MAX;
    uint32_t done=0;
    while(done<length) {
        size_t n=length-done;if(n>sizeof(buffer))n=sizeof(buffer);
        if(uc_mem_read(uc,source+done,buffer,n))return done ? done : UINT32_MAX;
        ssize_t written;
        do { written=write(STDERR_FILENO,buffer,n); } while(written<0 && errno==EINTR);
        if(written<=0)return done ? done : UINT32_MAX;
        done+=(uint32_t)written;
        if((size_t)written<n)return done;
    }
    return done;
}
static int wine_dispatch_hardware_exception(uc_engine *uc,Process *p,uc_err error) {
    if(!p->wine_exception_entry || p->result->status || p->callback_depth)return 0;
    uint32_t access=0,code=NT_ACCESS_VIOLATION,parameters=2;uint64_t breakpoint_argument=0;
    switch(error) {
    case UC_ERR_READ_UNMAPPED:case UC_ERR_READ_PROT:access=0;break;
    case UC_ERR_WRITE_UNMAPPED:case UC_ERR_WRITE_PROT:access=1;break;
    case UC_ERR_FETCH_UNMAPPED:case UC_ERR_FETCH_PROT:access=8;break;
    case UC_ERR_INSN_INVALID: {
        // Adapter limitations must not masquerade as genuine x86 exceptions.
        // UD2 and the reserved FF /7 group are architectural #UD, unlike
        // legal instructions that this adapter has not implemented. Recognize
        // these actual bytes only; other unsupported operations still stop.
        uint64_t ip=0;uint8_t opcode[2];
        if(!read_reg(uc,p,UC_X86_REG_RIP,&ip) || !guest_access(p,ip,2,UC_PROT_EXEC) ||
           !kernel_read(uc,p,ip,opcode,2))return 0;
        if(opcode[0]==0xcd && opcode[1]==0x2d) {
            // INT 2Dh, the Windows debug service interrupt, as pinned Wine
            // (ntdll/unix/signal_x86_64.c handle_interrupt) delivers it with no
            // debugger: resume 3 bytes on (the 2-byte instruction plus the byte
            // Windows skips). Print/symbol services (RAX 1,3,4,5) just continue;
            // anything else raises EXCEPTION_BREAKPOINT at that new address
            // with RAX as its single parameter.
            uint64_t rax=0;
            if(!read_reg(uc,p,UC_X86_REG_RAX,&rax) || !write_reg(uc,p,UC_X86_REG_RIP,ip+3))return 0;
            if(rax==1 || rax==3 || rax==4 || rax==5)return 1;
            code=0x80000003U;parameters=1;breakpoint_argument=rax;
            p->result->fault_instruction_pointer=ip+3;p->result->fault_address=0;p->result->fault_access_type=0;
            break;
        }
        int ud2=opcode[0]==0x0f && opcode[1]==0x0b;
        int reserved_ff=opcode[0]==0xff && (opcode[1]&0x38)==0x38;
        if(!ud2 && !reserved_ff)return 0;
        code=0xc000001dU;parameters=0;
        p->result->fault_instruction_pointer=ip;p->result->fault_address=0;p->result->fault_access_type=0;
        break;
    }
    default:return 0;
    }
    if(code==NT_ACCESS_VIOLATION && !p->memory_fault_pending)return 0;
    JFThread *t=&p->threads[p->current_thread];
    if(t->exception_depth>=16 || p->result->exceptions_dispatched>=256) {
        stop(uc,p,PC_JF_BUDGET);return 0;
    }
    _Alignas(16) uint8_t frame[0x5c0]={0};
    if(!wine_capture_exception_context(uc,p,frame))return 0;
    wine_record_fault_context(uc,p,frame,code,access,
        code==NT_ACCESS_VIOLATION ? p->result->fault_address : 0,1);
    uint64_t sp=loader_u64(frame+0x98),ip=loader_u64(frame+0xf8);
    if(sp<sizeof(frame)+63)return 0;
    uint64_t address=((sp&~UINT64_C(15))-sizeof(frame))&~UINT64_C(63);
    if(!thread_stack_access(p,address,sizeof(frame)) || !guest_access(p,address,sizeof(frame),UC_PROT_WRITE) ||
       !guest_access(p,p->wine_exception_entry,1,UC_PROT_EXEC))return 0;
    // CONTEXT_EX, without XSTATE. All offsets are relative to CONTEXT_EX.
    loader_store(frame+0x4d0,(uint32_t)-0x4d0,4);loader_store(frame+0x4d4,0x4e8,4);
    loader_store(frame+0x4d8,(uint32_t)-0x4d0,4);loader_store(frame+0x4dc,0x4d0,4);
    loader_store(frame+0x4e4,25,4);
    loader_store(frame+0x4f0,code,4);
    loader_store(frame+0x500,ip,8);loader_store(frame+0x508,parameters,4);
    if(code==0x80000003U)loader_store(frame+0x510,breakpoint_argument,8);
    else if(parameters) {
        loader_store(frame+0x510,access,8);loader_store(frame+0x518,p->result->fault_address,8);
    }
    loader_store(frame+0x590,ip,8);loader_store(frame+0x598,loader_u16(frame+0x38),8);
    loader_store(frame+0x5a0,loader_u32(frame+0x44),8);loader_store(frame+0x5a8,sp,8);
    loader_store(frame+0x5b0,loader_u16(frame+0x42),8);
    if(!check(uc,p,uc_mem_write(uc,address,frame,sizeof(frame))) ||
       !write_reg(uc,p,UC_X86_REG_EFLAGS,loader_u32(frame+0x44)&~UINT64_C(0x40500)) ||
       !write_reg(uc,p,UC_X86_REG_RSP,address) ||
       !write_reg(uc,p,UC_X86_REG_RIP,p->wine_exception_entry))return 0;
    t->exception_frames[t->exception_depth++]=address;
    p->result->exceptions_dispatched++;p->result->last_exception_code=code;
    p->memory_fault_pending=0;
#ifdef PC_JF_NT_TRACE
    fprintf(stderr,"[wine-first-chance] pid=%u tid=%u code=%x pc=%llx address=%llx access=%u depth=%u\n",
        kernel_pid(p),t->id,code,(unsigned long long)ip,(unsigned long long)p->result->fault_address,access,t->exception_depth);
#endif
    return 1;
}
#ifdef PC_JSNOW_NATIVE_MAIN
// A bounded diagnostic for Wine's own missing-export exception. Never changes
// its dispatch, return status or process exit. Guest addresses stay checked.
static void wine_trace_stub_name(uc_engine *uc, Process *p, uint64_t address) {
    if(address<65536) { fprintf(stderr,"#%llu",(unsigned long long)address);return; }
    for(unsigned i=0;i<160 && address<=UINT64_MAX-i;i++) {
        uint8_t c=0;
        if(!guest_access(p,address+i,1,UC_PROT_READ) || uc_mem_read(uc,address+i,&c,1)) {
            fputs("<unreadable>",stderr);return;
        }
        if(!c)return;
        fputc(c>=32 && c<127 ? c : '?',stderr);
    }
}
#endif
static uint32_t wine_raise_exception(uc_engine *uc,Process *p,const uint64_t a[11]) {
    uint8_t record[0x98],context[0x4d0];
    if(a[2]>1)return NT_INVALID_PARAMETER;
    if(!kernel_read(uc,p,a[0],record,sizeof(record)) || !kernel_read(uc,p,a[1],context,sizeof(context)))
        return NT_ACCESS_VIOLATION;
    if(loader_u32(record+24)>15)return NT_INVALID_PARAMETER;
#ifdef PC_JSNOW_NATIVE_MAIN
    if(loader_u32(record)==0x80000100U && loader_u32(record+24)>=2) {
        fprintf(stderr,"[native-wine-missing-export] firstChance=%u address=%llx pc=%llx module=",
            (unsigned)a[2],(unsigned long long)loader_u64(record+16),
            (unsigned long long)loader_u64(context+0xf8));
        wine_trace_stub_name(uc,p,loader_u64(record+32));fputs(" function=",stderr);
        wine_trace_stub_name(uc,p,loader_u64(record+40));fputc('\n',stderr);
    }
#endif
    // Software first-chance raises need a separate implementation. Do not
    // report success, resume arbitrarily, or retry a second-chance exception.
    if(a[2])return NT_NOT_IMPLEMENTED;
    wine_record_fault_context(uc,p,context,loader_u32(record),
        loader_u32(record)==NT_ACCESS_VIOLATION && loader_u32(record+24)>=2 ? (uint32_t)loader_u64(record+32) : 0,
        loader_u32(record)==NT_ACCESS_VIOLATION && loader_u32(record+24)>=2 ? loader_u64(record+40) : 0,2);
    p->result->last_exception_code=loader_u32(record);
    p->result->unhandled_exceptions++;
    p->result->fault_instruction_pointer=loader_u64(record+16);
    if(loader_u32(record)==NT_ACCESS_VIOLATION && loader_u32(record+24)>=2)
        p->result->fault_address=loader_u64(record+40);
    stop(uc,p,PC_JF_GUEST_EXCEPTION);
    return 0;
}
