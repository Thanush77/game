// SPDX-License-Identifier: GPL-2.0-or-later
// A bounded, headless USER kernel for original interpreted AMD64 user32.
// Classes, windows, geometry, same-thread messages and guest callbacks have
// real state. An optional provider supplies async key polling only. Raw input,
// keyboard messages, desktop composition and cross-thread sends
// are not supplied by this backend; no native Wine structure receives a guest
// pointer. Opt-in only. Original user32 owns WNDPROC invocation/marshalling.
#define JF_USER_HANDLE_BASE 0x55400000ULL
#define JF_USER_HANDLE_STRIDE (JF_USER_WINDOW_LIMIT*4ULL)
#define JF_USER_PROC_BASE UINT64_C(0xffff0000)
#ifdef PC_JF_NT_TRACE
// Diagnostic reads never enter user_read/check: observing a missing or stale
// pointer must not change LastError, CPU state, or the guest's failure path.
static int user_trace_read(uc_engine *uc,const Process *p,uint64_t address,void *data,size_t bytes) {
    return guest_access(p,address,bytes,UC_PROT_READ) && uc_mem_read(uc,address,data,bytes)==UC_ERR_OK;
}
static int user_trace_text(uc_engine *uc,const Process *p,uint64_t address,uint16_t text[2048],size_t *count) {
    *count=0;
    if(address<0x10000 || address>UINT64_MAX-4096)return 0;
    for(size_t i=0;i<2048;i++) {
        if(!user_trace_read(uc,p,address+i*2,text+i,2))return 0;
        if(!text[i]) { *count=i;return 1; }
    }
    return 0;
}
static void user_trace_print(FILE *out,const uint16_t *text,size_t count) {
    fputc('"',out);
    for(size_t i=0;i<count;i++) {
        if(text[i]=='"' || text[i]=='\\') { fputc('\\',out);fputc(text[i],out); }
        else if(text[i]>=32 && text[i]<127)fputc(text[i],out);
        else fprintf(out,"\\u%04x",text[i]);
    }
    fputc('"',out);
}
static int user_trace_function(uc_engine *uc,const Process *p,const PCJitFreeModule *m,
                               uint64_t pc,uint64_t *begin,uint64_t *end,uint32_t *unwind) {
    // Read the current AMD64 PE exception directory, never an old disk/shadow
    // copy. A matching RUNTIME_FUNCTION is a code range, not a stack unwind.
    uint8_t dos[64],nt[168],entry[12];
    if(!range(pc,1,m->base,m->length) || !user_trace_read(uc,p,m->base,dos,sizeof(dos)) ||
       loader_u16(dos)!=0x5a4d)return 0;
    uint32_t pe=loader_u32(dos+60);
    if(!range(m->base+pe,sizeof(nt),m->base,m->length) ||
       !user_trace_read(uc,p,m->base+pe,nt,sizeof(nt)) || loader_u32(nt)!=0x4550 ||
       loader_u16(nt+20)<144 || loader_u16(nt+24)!=0x20b || loader_u32(nt+132)<4)return 0;
    uint32_t directory=loader_u32(nt+160),bytes=loader_u32(nt+164);
    if(!directory || !bytes || bytes%12 || bytes>12*1048576U ||
       !range(m->base+directory,bytes,m->base,m->length))return 0;
    uint64_t rva=pc-m->base;size_t low=0,high=bytes/12;
    // At most 21 checked reads even for the largest allowed table.
    while(low<high) {
        size_t middle=low+(high-low)/2;
        if(!user_trace_read(uc,p,m->base+directory+middle*12,entry,sizeof(entry)))return 0;
        uint32_t first=loader_u32(entry),last=loader_u32(entry+4);
        if(first>=last || !range(m->base+first,last-first,m->base,m->length))return 0;
        if(rva<first)high=middle;
        else if(rva>=last)low=middle+1;
        else { *begin=m->base+first;*end=m->base+last;if(unwind)*unwind=loader_u32(entry+8);return 1; }
    }
    return 0;
}
static int user_trace_image(uc_engine *uc,const Process *p,uint64_t pc,
                            PCJitFreeModule *image,size_t *index) {
    if(!guest_access(p,pc,1,UC_PROT_EXEC))return 0;
    for(size_t i=0;i<p->count;i++)if(range(pc,1,p->modules[i].base,p->modules[i].length)) {
        *image=p->modules[i];*index=i;return 1;
    }
    PCJitFreeMemoryRegion region={0};uint64_t next=0;uint8_t dos[64],nt[88];
    // Original Wine loads DLLs through SEC_IMAGE, outside the initial module
    // array. Include these live owned images rather than hiding USER frames.
    if(pc_jf_files_query_region(p->files,pc,&region,&next)!=1 || region.type!=0x1000000 ||
       !user_trace_read(uc,p,region.allocation_base,dos,sizeof(dos)) || loader_u16(dos)!=0x5a4d)return 0;
    uint32_t pe=loader_u32(dos+60);
    if(pe>1024*1024 || !user_trace_read(uc,p,region.allocation_base+pe,nt,sizeof(nt)) ||
       loader_u32(nt)!=0x4550 || loader_u16(nt+24)!=0x20b)return 0;
    uint32_t bytes=loader_u32(nt+80);
    if(!bytes || bytes>256*1024*1024U || !range(pc,1,region.allocation_base,bytes))return 0;
    *image=(PCJitFreeModule){.base=region.allocation_base,.length=bytes};*index=p->count;return 1;
}
static void user_trace_code_context(uc_engine *uc,const Process *p,const PCJitFreeModule *m,size_t module,
                                    uint64_t slot,uint64_t pc,FILE *out) {
    uint64_t begin=0,end=0;uint32_t unwind=0;
    int function=user_trace_function(uc,p,m,pc,&begin,&end,&unwind);
    uint64_t start=pc-m->base>=128 ? pc-128 : m->base;
    if(function && pc-begin<=896)start=begin;
    uint8_t code[1024],stack[64];size_t bytes=function ? sizeof(code) : 384;
    if(function && end-start<bytes)bytes=(size_t)(end-start);
    if(m->length-(start-m->base)<bytes)bytes=m->length-(start-m->base);
    // A context is all-or-nothing and cannot read a non-executable neighbour.
    if(bytes && guest_access(p,start,bytes,UC_PROT_EXEC) &&
       user_trace_read(uc,p,start,code,bytes)) {
        fprintf(out,"[win32-code-context] slot=%llx module=%zu pc=%llx start=%llx function=%u begin=%llx end=%llx bytes=",
            (unsigned long long)slot,module,(unsigned long long)pc,(unsigned long long)start,function,
            (unsigned long long)begin,(unsigned long long)end);
        for(size_t i=0;i<bytes;i++)fprintf(out,"%02x",code[i]);fputc('\n',out);
    }
    uint8_t info[528]={0};
    if(function && !(unwind&3) && range(m->base+unwind,4,m->base,m->length) &&
       user_trace_read(uc,p,m->base+unwind,info,4)) {
        // Preserve original metadata for an offline, checked unwind. This
        // observer itself does not infer frames or execute exception handlers.
        size_t info_bytes=4+((info[2]+1U)&~1U)*2+((info[0]&0x20) ? 12 : (info[0]&0x18) ? 4 : 0);
        if(info_bytes<=sizeof(info) && range(m->base+unwind,info_bytes,m->base,m->length) &&
           user_trace_read(uc,p,m->base+unwind,info,info_bytes)) {
            fprintf(out,"[win32-unwind-context] module=%zu pc=%llx begin=%llx end=%llx info=%llx bytes=",
                module,(unsigned long long)pc,(unsigned long long)begin,(unsigned long long)end,
                (unsigned long long)(m->base+unwind));
            for(size_t i=0;i<info_bytes;i++)fprintf(out,"%02x",info[i]);fputc('\n',out);
        }
    }
    if(thread_stack_access(p,slot,sizeof(stack)) && user_trace_read(uc,p,slot,stack,sizeof(stack))) {
        fprintf(out,"[win32-stack-context] slot=%llx bytes=",(unsigned long long)slot);
        for(size_t i=0;i<sizeof(stack);i++)fprintf(out,"%02x",stack[i]);fputc('\n',out);
    }
}
static void user_trace_messageboxes(uc_engine *uc,const Process *p,uint64_t sp,FILE *out) {
    // Wine MessageBoxEx/Indirect keep their 80-byte AMD64 MSGBOXPARAMSW on
    // the current stack. These are candidates, not inferred activation or
    // protection failures. At most four, within the next 8 KiB of owned stack.
    unsigned found=0;
    if(sp>UINT64_MAX-8192)return;
    for(size_t offset=0;offset+80<=8192 && found<4;offset+=8) {
        uint8_t box[80];uint16_t text[2048],caption[2048];size_t count=0,caption_count=0;
        uint64_t at=sp+offset;
        if(!thread_stack_access(p,at,sizeof(box)))break;
        if(!user_trace_read(uc,p,at,box,sizeof(box)))continue;
        if(loader_u32(box)!=80 || !user_trace_text(uc,p,loader_u64(box+24),text,&count) || !count)continue;
        uint64_t title=loader_u64(box+32);
        if(title && !user_trace_text(uc,p,title,caption,&caption_count))continue;
        fprintf(out,"[win32-messagebox-candidate] stack=%llx style=%x text=",(unsigned long long)at,loader_u32(box+40));
        user_trace_print(out,text,count);fputs(" caption=",out);user_trace_print(out,caption,caption_count);fputc('\n',out);
        found++;
    }
    if(found) {
        static const int registers[]={UC_X86_REG_RIP,UC_X86_REG_RAX,UC_X86_REG_RCX,UC_X86_REG_RDX,
            UC_X86_REG_RBX,UC_X86_REG_RSP,UC_X86_REG_RBP,UC_X86_REG_RSI,UC_X86_REG_RDI,
            UC_X86_REG_R8,UC_X86_REG_R9,UC_X86_REG_R10,UC_X86_REG_R11,UC_X86_REG_R12,
            UC_X86_REG_R13,UC_X86_REG_R14,UC_X86_REG_R15};
        static const char *names[]={"rip","rax","rcx","rdx","rbx","rsp","rbp","rsi","rdi",
            "r8","r9","r10","r11","r12","r13","r14","r15"};
        fputs("[win32-register-context]",out);
        for(unsigned i=0;i<sizeof(registers)/sizeof(registers[0]);i++) {
            uint64_t value=0;if(uc_reg_read(uc,registers[i],&value)==UC_ERR_OK)
                fprintf(out," %s=%llx",names[i],(unsigned long long)value);
        }
        fputc('\n',out);
        for(size_t offset=0;offset<8192;offset+=64) {
            uint8_t bytes[64];uint64_t at=sp+offset;
            if(!thread_stack_access(p,at,sizeof(bytes)) || !user_trace_read(uc,p,at,bytes,sizeof(bytes)))break;
            fprintf(out,"[win32-owned-stack] start=%llx bytes=",(unsigned long long)at);
            for(size_t i=0;i<sizeof(bytes);i++)fprintf(out,"%02x",bytes[i]);fputc('\n',out);
        }
        uint64_t teb=p->thread_count ? p->threads[p->current_thread].teb : TEB;
        uint32_t error=0,status=0;
        if(user_trace_read(uc,p,teb+0x68,&error,4) && user_trace_read(uc,p,teb+0x1250,&status,4))
            fprintf(out,"[win32-error-context] pid=%u tid=%u teb=%llx lastError=%x lastStatus=%x\n",
                kernel_pid(p),p->thread_count ? p->threads[p->current_thread].id : 0,
                (unsigned long long)teb,error,status);
        // Raw stack words that point into owned executable images. They may
        // include stale words; this is explicitly not an unwound backtrace.
        unsigned published=0;
        for(size_t offset=0;offset+8<=8192 && published<48;offset+=8) {
            uint64_t word=0,at=sp+offset;
            if(!thread_stack_access(p,at,8))break;
            if(!user_trace_read(uc,p,at,&word,8))continue;
            PCJitFreeModule image={0};size_t module=0;
            if(user_trace_image(uc,p,word,&image,&module)) {
                uint8_t code[16]={0};
                if(!user_trace_read(uc,p,word,code,sizeof(code)))continue;
                fprintf(out,"[win32-executable-stack-word] slot=%llx module=%zu base=%llx pc=%llx rva=%llx bytes=",
                    (unsigned long long)at,module,(unsigned long long)image.base,(unsigned long long)word,(unsigned long long)(word-image.base));
                for(unsigned i=0;i<sizeof(code);i++)fprintf(out,"%02x",code[i]);fputc('\n',out);
                user_trace_code_context(uc,p,&image,module,at,word,out);published++;
            }
        }
    }
}
static void user_trace_window_name(uc_engine *uc,const Process *p,uint64_t descriptor,FILE *out) {
    uint8_t us[16];uint16_t text[JF_USER_NAME_LIMIT];
    if(!descriptor || !user_trace_read(uc,p,descriptor,us,sizeof(us)))return;
    unsigned length=loader_u16(us);uint64_t buffer=loader_u64(us+8);
    if((length&1) || length>sizeof(text) || loader_u16(us+2)<length ||
       (length && !user_trace_read(uc,p,buffer,text,length)))return;
    fputs("[win32-window-title] ",out);user_trace_print(out,text,length/2);fputc('\n',out);
}
#endif
static int user_proc_index(const Process *p,uint64_t handle) {
    if((handle>>16)!=0xffff || (handle&0xffff)>=p->user.proc_count)return -1;
    return (int)(handle&0xffff);
}
static int user_error(uc_engine *uc,Process *p,uint32_t error) {
    uint64_t teb=p->thread_count ? p->threads[p->current_thread].teb : TEB;
    return check(uc,p,uc_mem_write(uc,teb+0x68,&error,4));
}
static int user_read(uc_engine *uc,Process *p,uint64_t address,void *value,size_t bytes) {
    if(!guest_access(p,address,bytes,UC_PROT_READ)) {
        p->result->rejected_pointers++;user_error(uc,p,998);return 0;
    }
    return check(uc,p,uc_mem_read(uc,address,value,bytes));
}
static int user_write(uc_engine *uc,Process *p,uint64_t address,const void *value,size_t bytes) {
    if(!guest_access(p,address,bytes,UC_PROT_WRITE)) {
        p->result->rejected_pointers++;user_error(uc,p,998);return 0;
    }
    return check(uc,p,uc_mem_write(uc,address,value,bytes));
}
#include "JitFreeGdiKernel.inc"
static int user_name(uc_engine *uc,Process *p,uint64_t pointer,uint16_t *name,size_t *chars,uint64_t *atom) {
    uint8_t us[16];*chars=0;*atom=0;
    if(!user_read(uc,p,pointer,us,sizeof(us)))return 0;
    unsigned length=loader_u16(us),maximum=loader_u16(us+2);
    uint64_t buffer=loader_u64(us+8);
    if(buffer && buffer<=0xffff && !length) { *atom=buffer;return 1; }
    if((length&1) || maximum<length || length>2*(JF_USER_NAME_LIMIT-1) || (!buffer && length)) {
        user_error(uc,p,87);return 0;
    }
    if(length && !user_read(uc,p,buffer,name,length))return 0;
    *chars=length/2;name[*chars]=0;return 1;
}
static uint16_t user_fold(uint16_t value) { return value>='a' && value<='z' ? value-32 : value; }
// Metadata and real original user32 client procedures, following the pinned
// win32u builtin descriptors. This supplies class QUERY semantics only;
// painting, cursor handles and window-extra storage remain unsupported.
static JFUserClass *user_builtin_class(Process *p,const uint16_t *name,size_t chars,uint64_t atom) {
    static const struct { const char *name;unsigned procedure,style,extra,atom; } descriptions[]={
        {"Button",7,0x8b,20,0},{"ComboBox",8,0x88,8,0},{"ComboLBox",9,0x808,8,0},
        {"#32770",10,0x808,30,32770},{"#32772",5,0,0,32772},{"IME",15,0,16,0},
        {"ListBox",12,8,8,0},{"#32768",2,0x20808,8,32768},{"MDIClient",13,0,16,0},
        {"ScrollBar",0,0x8b,28,0},{"Static",14,0x88,16,0},
    };
    if(!p->user.initialized)return NULL;
    for(unsigned i=0;i<sizeof(descriptions)/sizeof(descriptions[0]);i++) {
        size_t length=strlen(descriptions[i].name);int match=atom ? atom==descriptions[i].atom : chars==length;
        if(!atom && match)for(size_t j=0;j<length;j++)if(user_fold(name[j])!=user_fold((uint16_t)descriptions[i].name[j])) { match=0;break; }
        if(!match)continue;
        unsigned procedure=descriptions[i].procedure;
        if(!guest_access(p,p->user.client_w[procedure],1,UC_PROT_EXEC) ||
           !guest_access(p,p->user.client_a[procedure],1,UC_PROT_EXEC))return NULL;
        for(unsigned j=0;j<JF_USER_CLASS_LIMIT;j++)if(!p->user.classes[j].live) {
            JFUserClass *c=&p->user.classes[j];
            if(!descriptions[i].atom && p->user.next_atom>=0xffff)return NULL;
            memset(c,0,sizeof(*c));c->live=1;c->builtin=procedure+1;c->name_chars=length;
            c->atom=descriptions[i].atom ? descriptions[i].atom : ++p->user.next_atom;
            for(size_t k=0;k<length;k++)c->name[k]=(uint16_t)descriptions[i].name[k];
            loader_store(c->definition,80,4);loader_store(c->definition+4,descriptions[i].style,4);
            loader_store(c->definition+8,p->user.client_w[procedure],8);
            loader_store(c->definition+20,descriptions[i].extra,4);loader_store(c->definition+24,p->user.module,8);
            return c;
        }
        return NULL;
    }
    return NULL;
}
static JFUserClass *user_class(uc_engine *uc,Process *p,uint64_t name,uint64_t instance) {
    uint16_t value[JF_USER_NAME_LIMIT];size_t count;uint64_t atom;
    if(!user_name(uc,p,name,value,&count,&atom))return NULL;
    // An application class shadows a builtin with the same name.
    for(unsigned pass=0;pass<2;pass++)for(unsigned i=0;i<JF_USER_CLASS_LIMIT;i++) {
        JFUserClass *c=&p->user.classes[i];
        if((c->builtin!=0)!=(pass!=0))continue;
        if(!c->live || (!c->builtin && instance && instance!=loader_u64(c->definition+24)))continue;
        if(atom==c->atom)return c;
        if(atom || count!=c->name_chars)continue;
        size_t j=0;for(;j<count;j++)if(user_fold(value[j])!=user_fold(c->name[j]))break;
        if(j==count)return c;
    }
    JFUserClass *builtin=user_builtin_class(p,value,count,atom);if(builtin)return builtin;
    user_error(uc,p,1411);
    return NULL;
}
static JFUserWindow *user_window(Process *p,uint64_t handle) {
    if(handle<JF_USER_HANDLE_BASE || (handle-JF_USER_HANDLE_BASE)%4)return NULL;
    uint64_t token=handle-JF_USER_HANDLE_BASE;
    unsigned index=(unsigned)((token%JF_USER_HANDLE_STRIDE)/4);
    if(index>=JF_USER_WINDOW_LIMIT)return NULL;
    JFUserWindow *w=&p->user.windows[index];
    return w->live && w->handle==handle ? w : NULL;
}
static void user_params(Process *p,JFUserWindow *w,uint32_t message,uint64_t wp,uint64_t lp,uint8_t params[72]) {
    uint64_t proc=loader_u64(p->user.classes[w->class_index].definition+8);
    memset(params,0,72);
    loader_store(params,proc,8);loader_store(params+8,w->handle,8);loader_store(params+16,message,4);
    loader_store(params+24,wp,8);loader_store(params+32,lp,8);
    loader_store(params+44,p->user.classes[w->class_index].ansi,4);
    loader_store(params+48,1,4);loader_store(params+52,0x6010,4); // Unicode, 96-DPI unaware.
    unsigned ansi=p->user.classes[w->class_index].ansi;
    loader_store(params+56,ansi ? proc : 0,8);loader_store(params+64,ansi ? 0 : proc,8);
}
static int user_callback(uc_engine *uc,Process *p,JFUserWindow *w,uint32_t msg,uint64_t wp,uint64_t lp,
                         void *packed,size_t packed_bytes,uint64_t *value) {
    uint8_t payload[1280]={0},returned[1280]={0};uint32_t bytes=0,status=0;
    if(packed_bytes>sizeof(payload)-80) { user_error(uc,p,87);return 0; }
    user_params(p,w,msg,wp,lp,payload);
    size_t length=72;
    if(packed_bytes) { memcpy(payload+80,packed,packed_bytes);length=80+packed_bytes; }
    if(!wine_user_callback(uc,p,4,payload,(uint32_t)length,returned,sizeof(returned),&bytes,&status) || status || bytes<8) {
        if(!p->result->status)user_error(uc,p,120);return 0;
    }
    if(packed_bytes) {
        if(bytes!=8+packed_bytes) { user_error(uc,p,13);return 0; }
        memcpy(packed,returned+8,packed_bytes);
    }
    *value=loader_u64(returned);return 1;
}
static int user_create_callback(uc_engine *uc,Process *p,JFUserWindow *w,uint32_t msg,uint64_t *value) {
    JFUserClass *c=&p->user.classes[w->class_index];uint8_t packed[1120]={0};
    loader_store(packed,w->cookie,8);loader_store(packed+8,w->instance,8);
    loader_store(packed+32,(uint32_t)w->height,4);loader_store(packed+36,(uint32_t)w->width,4);
    loader_store(packed+40,(uint32_t)w->y,4);loader_store(packed+44,(uint32_t)w->x,4);
    loader_store(packed+48,w->style,4);loader_store(packed+56,1ULL<<32,8);loader_store(packed+64,1ULL<<32,8);
    loader_store(packed+72,w->ex_style,4);
    size_t title=(w->title_chars+1)*2,class_bytes=(c->name_chars+1)*2;
    memcpy(packed+80,w->title,title);memcpy(packed+80+title,c->name,class_bytes);
    return user_callback(uc,p,w,msg,0,0,packed,80+title+class_bytes,value);
}
static int user_activate_owned(uc_engine *uc,Process *p,uint64_t handle,uint64_t *previous) {
    JFUserWindow *next=handle ? user_window(p,handle) : NULL;
    unsigned thread=p->current_thread;uint64_t ignored=0;
    if(handle && (!next || next->destroying)) { user_error(uc,p,1400);return 0; }
    // Input queues are currently per thread. Cross-thread input attachment
    // requires its own lifecycle; do not silently send on the wrong queue.
    if(next && next->thread!=thread) { user_error(uc,p,5);return 0; }
    if(next && (next->style&(0x08000000U|0x20000000U)))return 0;
    *previous=p->user.active[thread];if(*previous==handle)return 1;
    JFUserWindow *old=user_window(p,*previous);
    p->user.active[thread]=handle;
    uint64_t foreground=p->user.foreground;
    if(handle || foreground==*previous)p->user.foreground=handle;
    if(old && !user_callback(uc,p,old,6,0,handle,NULL,0,&ignored))return 0; // WM_ACTIVATE
    next=handle ? user_window(p,handle) : NULL;
    if(next && p->user.active[thread]==handle) {
        if(!foreground && !user_callback(uc,p,next,0x1c,1,0,NULL,0,&ignored))return 0; // WM_ACTIVATEAPP
        if(user_window(p,handle)==next && p->user.active[thread]==handle &&
           !user_callback(uc,p,next,6,1,*previous,NULL,0,&ignored))return 0;
    }
    return 1;
}
static int user_focus_owned(uc_engine *uc,Process *p,uint64_t handle,uint64_t *previous) {
    JFUserWindow *next=handle ? user_window(p,handle) : NULL;
    unsigned thread=p->current_thread;uint64_t ignored=0;
    if(handle && (!next || next->destroying)) { user_error(uc,p,1400);return 0; }
    if(next && next->thread!=thread) { user_error(uc,p,5);return 0; }
    *previous=p->user.focus[thread];if(*previous==handle)return 1;
    if(next && (next->style&(0x08000000U|0x20000000U)))return 0;
    if(handle && !user_activate_owned(uc,p,handle,&ignored))return 0;
    next=handle ? user_window(p,handle) : NULL;
    if(handle && (!next || p->user.active[thread]!=handle))return 0;
    JFUserWindow *old=user_window(p,*previous);
    p->user.focus[thread]=handle;
    if(old && !user_callback(uc,p,old,8,handle,0,NULL,0,&ignored))return 0; // WM_KILLFOCUS
    next=handle ? user_window(p,handle) : NULL;
    if(next && p->user.focus[thread]==handle &&
       !user_callback(uc,p,next,7,*previous,0,NULL,0,&ignored))return 0; // WM_SETFOCUS
    return 1;
}
static int user_destroy_kind(uc_engine *uc,Process *p,JFUserWindow *w,int fully_created) {
    uint64_t value=0;
    if(w->thread!=p->current_thread || w->destroying) { user_error(uc,p,5);return 0; }
    w->destroying=1;
    if(p->user.focus[p->current_thread]==w->handle &&
       !user_focus_owned(uc,p,0,&value))return 0;
    if(p->user.active[p->current_thread]==w->handle)p->user.active[p->current_thread]=0;
    if(p->user.foreground==w->handle)p->user.foreground=0;
    int completed=(!fully_created || user_callback(uc,p,w,2,0,0,NULL,0,&value)) &&
        user_callback(uc,p,w,0x82,0,0,NULL,0,&value);
    w->live=0;
    p->result->user_windows_destroyed++;
    for(unsigned i=0;i<p->user.message_count;) {
        if(p->user.messages[i].hwnd!=w->handle) { i++;continue; }
        memmove(p->user.messages+i,p->user.messages+i+1,(p->user.message_count-i-1)*sizeof(JFUserMessage));
        p->user.message_count--;
    }
    return completed;
}
static int user_destroy(uc_engine *uc,Process *p,JFUserWindow *w) { return user_destroy_kind(uc,p,w,1); }
static int user_default_coord(int32_t coordinate) {
    return coordinate==INT32_MIN || coordinate==0x8000;
}
static int user_create_geometry(uc_engine *uc,Process *p,uint32_t style,const uint64_t *a,
                                int32_t geometry[4],unsigned *show) {
    // Follow pinned win32u/window.c fix_cs_coordinates. Only the low DWORD of
    // these INT arguments belongs to the ABI; upper stack-slot bytes are not
    // coordinates. This desktop has one work area, starting at (0,0).
    int64_t x=(int32_t)a[5],y=(int32_t)a[6],width=(int32_t)a[7],height=(int32_t)a[8];
    *show=5;
    if(style&0xc0000000U) {
        if(user_default_coord((int32_t)x))x=y=0;
        if(user_default_coord((int32_t)width))width=height=0;
    } else if(user_default_coord((int32_t)x) || user_default_coord((int32_t)width) ||
              user_default_coord((int32_t)height)) {
        uint64_t teb=p->thread_count ? p->threads[p->current_thread].teb : TEB;
        uint8_t pointer[8],startup[32];
        if(!user_read(uc,p,teb+0x60,pointer,8))return 0;
        uint64_t peb=loader_u64(pointer);
        if(peb>UINT64_MAX-0x28 || !user_read(uc,p,peb+0x20,pointer,8))return 0;
        uint64_t params=loader_u64(pointer);
        if(params>UINT64_MAX-0xa8 || !user_read(uc,p,params+0x88,startup,sizeof(startup)))return 0;
        uint32_t flags=loader_u32(startup+28);
        if(user_default_coord((int32_t)x)) {
            if(!user_default_coord((int32_t)y))*show=(uint32_t)y;
            x=(flags&4) ? (int32_t)loader_u32(startup) : 0;
            y=(flags&4) ? (int32_t)loader_u32(startup+4) : 0;
        }
        if(user_default_coord((int32_t)width)) {
            width=(flags&2) ? (int32_t)loader_u32(startup+8) : (int64_t)p->user.width*3/4-x;
            height=(flags&2) ? (int32_t)loader_u32(startup+12) : (int64_t)p->user.height*3/4-y;
        } else if(user_default_coord((int32_t)height))height=(int64_t)p->user.height*3/4-y;
    }
    // Zero-size/child windows, minimization and maximization still require
    // their own surface/state implementation. Never silently clamp geometry.
    if(width<=0 || height<=0 || width>16384 || height>16384 ||
       x < -16384 || x>16384 || y < -16384 || y>16384 ||
       ((style&0x10000000U) && *show!=0 && *show!=1 && *show!=5)) {
        user_error(uc,p,120);return 0;
    }
    geometry[0]=(int32_t)x;geometry[1]=(int32_t)y;
    geometry[2]=(int32_t)width;geometry[3]=(int32_t)height;return 1;
}
static int user_nt_call(uc_engine *uc,Process *p,uint32_t number,const uint64_t *a,uint64_t *value) {
    if(!p->user.width || (number&0xf000)!=0x1000)return 0;
    if(gdi_nt_call(uc,p,number,a,value))return 1;
    *value=0;
    if(number==0x13d0 && p->keyboard.read_async_key) { // NtUserGetAsyncKeyState
        // Windows takes a signed INT; the high half of an AMD64 argument slot
        // is not part of that type. No guest pointer is passed to the provider.
        int32_t key=(int32_t)a[0];
        if((uint32_t)key<256)*value=p->keyboard.read_async_key(p->keyboard.context,key)&0x8001U;
        return 1;
    }
    if(number==0x147a) {
        *value=NT_ACCESS_VIOLATION;
        uint64_t ca[17],cw[17],workers[11];
        if(!a[3] || !user_read(uc,p,a[0],ca,sizeof(ca)) || !user_read(uc,p,a[1],cw,sizeof(cw)) ||
           !user_read(uc,p,a[2],workers,sizeof(workers)))return 1;
        const uint64_t *arrays[]={ca,cw,workers};const unsigned counts[]={17,17,11};
        for(unsigned i=0;i<3;i++)for(unsigned j=0;j<counts[i];j++)
            if(arrays[i][j] && !guest_access(p,arrays[i][j],1,UC_PROT_EXEC)) { user_error(uc,p,998);return 1; }
        if(p->user.initialized && p->user.module!=a[3]) { *value=NT_INVALID_PARAMETER;return 1; }
        memcpy(p->user.client_a,ca,sizeof(ca));memcpy(p->user.client_w,cw,sizeof(cw));
        memcpy(p->user.workers,workers,sizeof(workers));p->user.module=a[3];p->user.initialized=1;
        *value=0;
        return 1; // NTSTATUS_SUCCESS, after retaining validated client tables.
    }
    if(number==0x144b) {
        if(a[0] && a[0]!=UINT64_MAX) { user_error(uc,p,6);return 1; }
        *value=p->user.dpi;return 1;
    }
    if(number==0x1435) {
        if(a[0] && a[0]!=UINT64_MAX) { user_error(uc,p,6);return 1; }
        *value=0x6010;return 1;
    }
    if(number==0x133d) {
        if(a[1]==9 && a[0]<=1) { *value=a[0] ? p->user.height : p->user.width;return 1; }
        if(a[1]==12) {
            uint64_t teb=p->threads[p->current_thread].teb;uint32_t previous=0,context=(uint32_t)a[0];
            if(!user_read(uc,p,teb+0x830,&previous,4))return 1;
            if(!user_write(uc,p,teb+0x830,&context,4))return 1;
            *value=previous;return 1;
        }
        return 0;
    }
    if(!p->user.initialized)return 0;
    if(number==0x13fa) { *value=p->user.foreground;return 1; } // NtUserGetForegroundWindow
    if(number==0x144e) { // NtUserGetThreadState, owned input queue queries.
        if(a[0]==0) { *value=p->user.focus[p->current_thread];return 1; }
        if(a[0]==1) { *value=p->user.active[p->current_thread];return 1; }
        if(a[0]==10) {
            JFUserWindow *w=user_window(p,p->user.foreground);
            *value=w && w->thread==p->current_thread;return 1;
        }
        return 0;
    }
    if(number==0x13fb) { // Exact Win64 GUITHREADINFO used by original GetFocus.
        uint8_t info[72]={0};uint32_t bytes=0;
        if(!user_read(uc,p,a[1],&bytes,4))return 1;
        if(bytes!=sizeof(info)) { user_error(uc,p,87);return 1; }
        unsigned index=PC_JF_THREAD_LIMIT;
        if(!(uint32_t)a[0]) {
            JFUserWindow *w=user_window(p,p->user.foreground);if(w)index=w->thread;
        } else for(unsigned i=0;i<p->thread_count;i++)if(p->threads[i].id==(uint32_t)a[0]) { index=i;break; }
        loader_store(info,sizeof(info),4);
        if(index<PC_JF_THREAD_LIMIT) {
            loader_store(info+8,p->user.active[index],8);loader_store(info+16,p->user.focus[index],8);
        }
        if(user_write(uc,p,a[1],info,sizeof(info)))*value=1;
        return 1;
    }
    if(number==0x1557 || number==0x1532) {
        uint64_t previous=0;
        if(number==0x1557 ? user_focus_owned(uc,p,a[0],&previous) :
                           user_activate_owned(uc,p,a[0],&previous))*value=previous;
        return 1;
    }
    if(number==0x13d1) { // NtUserGetAtomName, genuine Wine UNICODE_STRING ABI.
        uint16_t name[JF_USER_NAME_LIMIT]={0};size_t chars=0;
        uint16_t atom=(uint16_t)a[0];
        if(!atom) { user_error(uc,p,87);return 1; }
        if(atom<0xc000) {
            // Integer atoms have their standard decimal '#number' name.
            uint16_t digits[5];unsigned count=0,n=atom;
            do { digits[count++]=(uint16_t)('0'+n%10);n/=10; } while(n);
            name[chars++]='#';while(count)name[chars++]=digits[--count];
        } else {
            for(unsigned i=0;i<JF_USER_CLASS_LIMIT;i++) {
                const JFUserClass *c=&p->user.classes[i];
                if(c->live && c->atom==atom) { chars=c->name_chars;memcpy(name,c->name,chars*2);break; }
            }
            if(!chars) { user_error(uc,p,6);return 1; }
        }
        uint8_t descriptor[16];if(!user_read(uc,p,a[1],descriptor,sizeof(descriptor)))return 1;
        unsigned capacity=loader_u16(descriptor+2);uint64_t buffer=loader_u64(descriptor+8);
        if(capacity<2) { user_error(uc,p,122);return 1; }
        size_t copied=chars*2;if(copied>capacity-2)copied=capacity-2;
        // Match original Wine's byte-count truncation; its terminator is at
        // floor(copied/2). Validate the entire destination before writing.
        size_t output=(copied/2)*2+2;
        if(!guest_access(p,buffer,output,UC_PROT_WRITE)) { user_error(uc,p,998);return 1; }
        uint8_t packed[JF_USER_NAME_LIMIT*2]={0};memcpy(packed,name,copied);
        memset(packed+(copied/2)*2,0,2);
        if(user_write(uc,p,buffer,packed,output))*value=copied/2;
        return 1;
    }
    if(number==0x14eb) {
        uint8_t wc[80];uint16_t name[JF_USER_NAME_LIMIT];size_t count;uint64_t atom;
        if(!user_read(uc,p,a[0],wc,sizeof(wc)) || !user_name(uc,p,a[1],name,&count,&atom))return 1;
        if(loader_u32(wc)!=80 || atom || !count || loader_u32(wc+16) || loader_u32(wc+20) ||
           loader_u64(wc+56) || (uint32_t)a[4] || (uint32_t)a[5]>1 || a[6]) { user_error(uc,p,120);return 1; }
        uint64_t proc=loader_u64(wc+8);int proc_index=user_proc_index(p,proc);unsigned ansi=(unsigned)a[5];
        if(proc_index>=0) { proc=p->user.procedures[proc_index].function;ansi=p->user.procedures[proc_index].ansi; }
        if(!guest_access(p,proc,1,UC_PROT_EXEC)) { user_error(uc,p,998);return 1; }
        JFUserClass *existing=user_class(uc,p,a[1],loader_u64(wc+24));
        if(existing && !existing->builtin) { user_error(uc,p,1410);return 1; }
        if(proc_index<0) {
            for(unsigned i=0;i<p->user.proc_count;i++)if(p->user.procedures[i].function==proc && p->user.procedures[i].ansi==ansi) { proc_index=(int)i;break; }
        }
        for(unsigned i=0;i<JF_USER_CLASS_LIMIT;i++)if(!p->user.classes[i].live) {
            JFUserClass *c=&p->user.classes[i];
            if(p->user.next_atom>=0xffff) { user_error(uc,p,8);return 1; }
            if(proc_index<0) {
                if(p->user.proc_count==JF_USER_PROC_LIMIT) { user_error(uc,p,8);return 1; }
                proc_index=(int)p->user.proc_count++;
                p->user.procedures[proc_index].function=proc;p->user.procedures[proc_index].ansi=ansi;
            }
            c->live=1;c->builtin=0;c->atom=++p->user.next_atom;c->name_chars=count;c->ansi=ansi;c->proc_index=(unsigned)proc_index;
            loader_store(wc+8,proc,8);
            memcpy(c->name,name,(count+1)*2);memcpy(c->definition,wc,80);*value=c->atom;return 1;
        }
        user_error(uc,p,8);return 1;
    }
    if(number==0x13d8) {
        JFUserClass *c=user_class(uc,p,a[1],a[0]);
        if(!c)return 1;
        if((uint32_t)a[4]>1) { user_error(uc,p,120);return 1; }
        if(!guest_access(p,a[2],80,UC_PROT_WRITE) || (a[3] && !guest_access(p,a[3],24,UC_PROT_WRITE))) {
            user_error(uc,p,998);return 1;
        }
        uint8_t definition[80];memcpy(definition,c->definition,80);
        // Wine returns a stable procedure handle when its caller asks for the
        // other encoding. Original CallWindowProc uses NtUserMessageCall to
        // resolve that handle and owns the A/W message conversion.
        if(c->builtin)loader_store(definition+8,(a[4] ? p->user.client_a : p->user.client_w)[c->builtin-1],8);
        else if((uint32_t)a[4]!=c->ansi)loader_store(definition+8,JF_USER_PROC_BASE+c->proc_index,8);
        if(!user_write(uc,p,a[2],definition,80))return 1;
        const uint8_t menu[24]={0};if(a[3] && !user_write(uc,p,a[3],menu,24))return 1;
        *value=c->atom;return 1;
    }
    if(number==0x15df) {
        JFUserClass *c=user_class(uc,p,a[0],a[1]);
        if(c && c->builtin) { user_error(uc,p,1411);return 1; }
        if(!c)return 1;
        unsigned index=(unsigned)(c-p->user.classes);
        for(unsigned i=0;i<JF_USER_WINDOW_LIMIT;i++)if(p->user.windows[i].live && p->user.windows[i].class_index==index) {
            user_error(uc,p,1412);return 1;
        }
        const uint8_t menu[24]={0};if(!user_write(uc,p,a[2],menu,24))return 1;
        c->live=0;*value=1;return 1;
    }
    if(number==0x136b) {
        JFUserClass *c=user_class(uc,p,a[1],a[11]);
        uint16_t title[JF_USER_NAME_LIMIT]={0};size_t chars=0;uint64_t atom=0;
#ifdef PC_JF_NT_TRACE
        user_trace_window_name(uc,p,a[3],stderr);
#endif
        if(!c)return 1;
        // Builtin class metadata has no backing for control-specific extra
        // state or GDI painting yet; do not claim a control was created.
        if(c->builtin) { user_error(uc,p,120);return 1; }
        if(a[3] && !user_name(uc,p,a[3],title,&chars,&atom))return 1;
        if(atom || a[9] || a[10] || (uint32_t)a[13] || (uint32_t)a[16]>1 || (a[4]&0x40000000ULL)) {
            user_error(uc,p,120);return 1;
        }
        int32_t geometry[4];unsigned show;
        if(!user_create_geometry(uc,p,(uint32_t)a[4],a,geometry,&show))return 1;
        JFUserWindow *w=NULL;
        for(unsigned i=0;i<JF_USER_WINDOW_LIMIT;i++)if(!p->user.windows[i].live && p->user.windows[i].generation<0xffff) {
            w=&p->user.windows[i];unsigned generation=w->generation+1;memset(w,0,sizeof(*w));
            w->generation=generation;w->handle=JF_USER_HANDLE_BASE+generation*JF_USER_HANDLE_STRIDE+i*4;break;
        }
        if(!w) { user_error(uc,p,8);return 1; }
        w->live=1;w->class_index=(unsigned)(c-p->user.classes);w->thread=p->current_thread;
        w->ex_style=(uint32_t)a[0];w->style=(uint32_t)a[4];w->x=geometry[0];w->y=geometry[1];
        w->width=geometry[2];w->height=geometry[3];w->instance=a[14] ? a[14] : a[11];w->cookie=a[12];
        memcpy(w->title,title,(chars+1)*2);w->title_chars=chars;
        uint64_t reply=0,handle=w->handle;
        if(!user_create_callback(uc,p,w,0x81,&reply) || !reply) {
            if(w->live && w->handle==handle && !p->result->status)user_destroy_kind(uc,p,w,0);
            return 1;
        }
        if(!w->live || w->handle!=handle)return 1;
        int32_t rect[4]={w->x,w->y,w->x+w->width,w->y+w->height};
        if(!user_callback(uc,p,w,0x83,0,0,rect,sizeof(rect),&reply)) {
            if(w->live && w->handle==handle && !p->result->status)user_destroy_kind(uc,p,w,0);return 1;
        }
        if(!w->live || w->handle!=handle)return 1;
        // This first backend has no decoration/surface offset state. Preserve
        // the returned rectangle only when it equals the supported geometry;
        // custom nonclient layouts fail explicitly instead of being ignored.
        if(rect[0]!=w->x || rect[1]!=w->y || rect[2]!=w->x+w->width || rect[3]!=w->y+w->height) {
            user_destroy_kind(uc,p,w,0);user_error(uc,p,120);return 1;
        }
        if(!user_create_callback(uc,p,w,1,&reply) || (int64_t)reply==-1) {
            if(w->live && w->handle==handle && !p->result->status)user_destroy_kind(uc,p,w,0);return 1;
        }
        if(!w->live || w->handle!=handle)return 1;
        if(!user_callback(uc,p,w,5,0,(uint32_t)w->width|((uint32_t)w->height<<16),NULL,0,&reply)) {
            if(w->live && w->handle==handle && !p->result->status)user_destroy(uc,p,w);return 1;
        }
        if(!w->live || w->handle!=handle)return 1;
        if(!user_callback(uc,p,w,3,0,(uint16_t)w->x|((uint32_t)(uint16_t)w->y<<16),NULL,0,&reply)) {
            if(w->live && w->handle==handle && !p->result->status)user_destroy(uc,p,w);return 1;
        }
        if(!w->live || w->handle!=handle)return 1;
        if((w->style&0x10000000U) && show) {
            if(!user_callback(uc,p,w,24,1,0,NULL,0,&reply)) {
                if(w->live && w->handle==handle && !p->result->status)user_destroy(uc,p,w);return 1;
            }
            if(!w->live || w->handle!=handle)return 1;
            w->visible=1;
        }
        p->result->user_windows_created++;*value=w->handle;return 1;
    }
    if(number==0x14b5) {
        JFUserWindow *w=user_window(p,a[0]);uint32_t type=(uint32_t)a[5],msg=(uint32_t)a[1];
        if(type==0x2ab) { // Original NtUserCallWindowProc, no guest code skipped.
            uint8_t params[72];
            if((uint32_t)a[6]>1 || (a[0] && !w) || (w && w->thread!=p->current_thread)) { user_error(uc,p,1400);return 1; }
            if(!user_read(uc,p,a[4],params,72) || !guest_access(p,a[4],72,UC_PROT_WRITE)) { user_error(uc,p,998);return 1; }
            uint64_t function=loader_u64(params);int index=user_proc_index(p,function);
            unsigned ansi=(unsigned)a[6];uint64_t proc=function;
            if(index>=0) { proc=p->user.procedures[index].function;ansi=p->user.procedures[index].ansi; }
            if(!guest_access(p,proc,1,UC_PROT_EXEC)) { user_error(uc,p,998);return 1; }
            memset(params,0,72);loader_store(params,function,8);loader_store(params+8,a[0],8);loader_store(params+16,msg,4);
            loader_store(params+24,a[2],8);loader_store(params+32,a[3],8);
            loader_store(params+40,a[6],4);loader_store(params+44,ansi,4);
            loader_store(params+48,1,4);loader_store(params+52,0x6010,4);
            loader_store(params+56,index<0 || ansi ? proc : 0,8);loader_store(params+64,index<0 || !ansi ? proc : 0,8);
            if(user_write(uc,p,a[4],params,72))*value=1;
            return 1;
        }
        if(!w) { user_error(uc,p,1400);return 1; }
        if(type==0x303 || type==0x304)return 1; // Optional tracing has no state mutation.
        if(type==0x29e) {
            if(msg==0x81 || msg==0x86)*value=1;
            else if(msg==0x82 || msg==1 || msg==2 || msg==3 || msg==5 || msg==6 || msg==7 || msg==8 || msg==24 || msg==0x1c || msg==0x83 || msg>=0x400) { }
            else return 0;
            return 1;
        }
        if(type!=0x2b1 && type!=0x3001)return 0;
        if((uint32_t)a[6] || w->thread!=p->current_thread) { user_error(uc,p,120);return 1; }
        uint8_t params[72];user_params(p,w,msg,a[2],a[3],params);
        if(!a[4]) {
            if(type==0x3001) { user_error(uc,p,998);return 1; }
            uint64_t reply=0;if(user_callback(uc,p,w,msg,a[2],a[3],NULL,0,&reply))*value=reply;
        } else if(user_write(uc,p,a[4],params,72)) {
            if(type==0x3001) { uint32_t mapping=4;loader_store(params+48,mapping,4);
                if(user_write(uc,p,a[4],params,72))*value=1; }
        }
        return 1;
    }
    if(number==0x14d0) {
        JFUserWindow *w=user_window(p,a[0]);
        if(!w) { user_error(uc,p,1400);return 1; }
        uint32_t message=(uint32_t)a[1];
        // Pointer-bearing system messages require their own owned payload and
        // lifetime semantics. This queue stores only application-defined data.
        if(message<0x400 || message>0xffff) { user_error(uc,p,120);return 1; }
        if(p->user.message_count==JF_USER_MESSAGE_LIMIT) { user_error(uc,p,1816);return 1; }
        JFUserMessage *m=&p->user.messages[p->user.message_count++];
        *m=(JFUserMessage){.hwnd=w->handle,.message=message,.wparam=a[2],.lparam=a[3],.time=(uint32_t)(now_us()/1000)};
        *value=1;return 1;
    }
    if(number==0x14ca) {
        if(a[1] && !user_window(p,a[1])) { user_error(uc,p,1400);return 1; }
        if((uint32_t)a[4]&~1U || (uint32_t)a[2]>0xffff || (uint32_t)a[3]>0xffff ||
           ((uint32_t)a[3] && (uint32_t)a[3]<(uint32_t)a[2])) { user_error(uc,p,87);return 1; }
        for(unsigned i=0;i<p->user.message_count;i++) {
            JFUserMessage *m=&p->user.messages[i];JFUserWindow *w=user_window(p,m->hwnd);
            if(!w || w->thread!=p->current_thread || (a[1] && a[1]!=m->hwnd) ||
               (((uint32_t)a[2] || (uint32_t)a[3]) && (m->message<(uint32_t)a[2] || m->message>(uint32_t)a[3])))continue;
            uint8_t msg[48]={0};loader_store(msg,m->hwnd,8);loader_store(msg+8,m->message,4);
            loader_store(msg+16,m->wparam,8);loader_store(msg+24,m->lparam,8);loader_store(msg+32,m->time,4);
            loader_store(msg+36,(uint32_t)m->x,4);loader_store(msg+40,(uint32_t)m->y,4);
            if(!user_write(uc,p,a[0],msg,48))return 1;
            if(a[4]&1) { memmove(m,m+1,(p->user.message_count-i-1)*sizeof(*m));p->user.message_count--; }
            *value=1;return 1;
        }
        return 1;
    }
    if(number==0x15d8) {
        uint8_t msg[48];if(!user_read(uc,p,a[0],msg,48))return 1;
        uint32_t code=loader_u32(msg+8);
        if(code>=0x100 && code<=0x109)return 0; // Keyboard-to-character translation pending.
        return 1;
    }
    if(number==0x1332 || number==0x1336 || number==0x1384 || number==0x15bd || number==0x14e9) {
        JFUserWindow *w=user_window(p,a[0]);
        if(!w) { user_error(uc,p,1400);return 1; }
        if(number==0x1384) { *value=user_destroy(uc,p,w);return 1; }
        if(number==0x1332) {
            switch((uint32_t)a[1]) {
            case 2:*value=p->user.dpi;break;case 5:*value=0;break;case 6:*value=0x6010;break;
            case 9:*value=w->title_chars;break;
            case 10:*value=1;break;
            case 11:*value=!(w->style&0x08000000U);break; // WS_DISABLED
            case 12:*value=!p->user.classes[w->class_index].ansi;break;
            case 13:*value=w->visible;break;
            case 14: { uint64_t previous=0;*value=user_activate_owned(uc,p,w->handle,&previous);break; }
            case 15:case 16:*value=w->handle;break;case 17:*value=w->thread==p->current_thread ? w->handle : 0;break;
            default:return 0;
            }
            return 1;
        }
        if(number==0x1336) {
            unsigned operation=(uint32_t)a[2];
            if(operation==0 || operation==23) { // ClientToScreen / ScreenToClient
                int32_t point[2];if(!user_read(uc,p,a[1],point,sizeof(point)))return 1;
                int64_t x=(int64_t)point[0]+(operation==0 ? (int64_t)w->x : -(int64_t)w->x);
                int64_t y=(int64_t)point[1]+(operation==0 ? (int64_t)w->y : -(int64_t)w->y);
                if(x<INT32_MIN || x>INT32_MAX || y<INT32_MIN || y>INT32_MAX) { user_error(uc,p,87);return 1; }
                point[0]=(int32_t)x;point[1]=(int32_t)y;
                if(user_write(uc,p,a[1],point,sizeof(point)))*value=1;return 1;
            }
            if(operation>=9 && operation<=12) { // GetWindowLong[A/W]/Ptr[A/W]
                JFUserClass *c=&p->user.classes[w->class_index];
                switch((int32_t)a[1]) {
                case -20:*value=w->ex_style;break;
                case -16:*value=w->style;break;
                case -6:*value=w->instance;break;
                case -8:case -12:*value=0;break; // only top-level, unowned windows supported
                case -4:
                    *value=((operation==9 || operation==11)!=c->ansi) ?
                        JF_USER_PROC_BASE+c->proc_index : loader_u64(c->definition+8);
                    break;
                default:user_error(uc,p,1413);return 1; // invalid index; no extra window bytes
                }
                if(operation==9 || operation==10)*value=(uint32_t)*value;
                return 1;
            }
            if((uint32_t)a[2]!=13 && (uint32_t)a[2]!=14 && (uint32_t)a[2]!=15)return 0;
            uint8_t params[16];if(!user_read(uc,p,a[1],params,16))return 1;
            int32_t rect[4]={0,0,w->width,w->height};
            if((uint32_t)a[2]==13) { rect[0]=w->x;rect[1]=w->y;rect[2]+=w->x;rect[3]+=w->y; }
            if(user_write(uc,p,loader_u64(params),rect,sizeof(rect)))*value=1;return 1;
        }
        if(w->thread!=p->current_thread) { user_error(uc,p,5);return 1; }
        if(number==0x15bd) {
            if((uint32_t)a[1]!=0 && (uint32_t)a[1]!=1 && (uint32_t)a[1]!=5) { user_error(uc,p,120);return 1; }
            uint64_t reply=0,handle=w->handle;unsigned old=w->visible,new_visible=(uint32_t)a[1]!=0;
            if(old!=new_visible) {
                if(!user_callback(uc,p,w,24,new_visible,0,NULL,0,&reply))return 1;
                if(!w->live || w->handle!=handle)return 1;
                w->visible=new_visible;
            }
            *value=old;return 1;
        }
        // No update region exists in this headless lifecycle backend. GDI
        // invalidation/erase/paint requests are rejected explicitly.
        if(a[1] || a[2] || ((uint32_t)a[3]&~0x180U)) { user_error(uc,p,120);return 1; }
        *value=1;return 1;
    }
    return 0;
}
