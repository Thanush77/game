// SPDX-License-Identifier: GPL-2.0-or-later
// Tests the production helper with genuine NTDLL dispatcher/syscall bytes.
#include "../RuntimeDeviceProbe/JitFreeModuleBridge.c"
#include "JitFreePEImage.h"
#include <assert.h>
#include <stdio.h>
static unsigned callback_tests;
static int32_t callback_clock(int64_t *stamp) { *stamp=1234;return 0; }
static int64_t time_of_day_value=INT64_C(134039664000000000);
static int32_t time_of_day_status;
static int32_t time_of_day_clock(int64_t *stamp) { *stamp=time_of_day_value;return time_of_day_status; }
static void require(int condition,const char *name) {
    if(!condition) { fprintf(stderr,"FAILED: %s\n",name);exit(1); }
    callback_tests++;
}
static void time_of_day_tests(uc_engine *uc,Process *p) {
    const PCJitFreeClockProvider *previous=p->provider;
    PCJitFreeClockProvider clock={NULL,time_of_day_clock};p->provider=&clock;
    uint64_t old_creation=p->creation_time;p->creation_time=(uint64_t)time_of_day_value-100000000;
    uint64_t a[11]={3,STACK+32000,48,STACK+32100},words[7]={0};uint32_t status=99,length=99;
    uint8_t canary[112];memset(canary,0xa5,sizeof(canary));
    require(!uc_mem_write(uc,a[1],canary,sizeof(canary)),"stage system-time output canaries");
    require(kernel_nt_call(uc,p,0x36,a,&status) && !status,"SystemTimeOfDayInformation handled by real clock provider");
    require(!uc_mem_read(uc,a[1],words,sizeof(words)) && !uc_mem_read(uc,a[3],&length,4),"read time information and required length");
    time_t seconds=(time_t)(time_of_day_value/10000000-INT64_C(11644473600));struct tm local={0};
    require(localtime_r(&seconds,&local)!=NULL,"host timezone available");
    require(words[0]==p->creation_time && words[1]==(uint64_t)time_of_day_value &&
        (int64_t)words[2]==-(int64_t)local.tm_gmtoff*10000000 && !words[3] && !words[4] && !words[5] &&
        words[6]==UINT64_C(0xa5a5a5a5a5a5a5a5) && length==48,"exact AMD64 layout, provider time, timezone, and output boundary");
    time_of_day_value+=10000000;
    require(kernel_nt_call(uc,p,0x36,a,&status) && !status && !uc_mem_read(uc,a[1],words,48) &&
        words[1]==(uint64_t)time_of_day_value && words[0]==p->creation_time,"successive query reads advancing provider, stable boot time");
    PCJitFreeProcess root={0};root.process.creation_time=123456789;
    PCJitFreeSession session={0};session.count=1;session.processes[0]=&root;
    p->session=&session;
    require(kernel_nt_call(uc,p,0x36,a,&status) && !status && !uc_mem_read(uc,a[1],words,48) &&
        words[0]==root.process.creation_time,"child shares actual session startup timestamp");p->session=NULL;
    for(unsigned size=0;size<=48;size++) {
        require(!uc_mem_write(uc,a[1],canary,sizeof(canary)),"reset prefix canary");a[2]=size;
        require(kernel_nt_call(uc,p,0x36,a,&status) && !status && !uc_mem_read(uc,a[3],&length,4) && length==size,"all pinned Wine time prefixes accepted");
        uint8_t tail=0;require(!uc_mem_read(uc,a[1]+size,&tail,1) && tail==0xa5,"prefix never overwrites following byte");
    }
    require(!uc_mem_write(uc,a[1],canary,sizeof(canary)),"reset rejected-query canary");
    a[2]=49;require(kernel_nt_call(uc,p,0x36,a,&status) && status==0xc0000004U &&
        !uc_mem_read(uc,a[3],&length,4) && !length,"oversized time buffer returns original Wine length mismatch");
    a[2]=48;a[1]=0;require(kernel_nt_call(uc,p,0x36,a,&status) && status==NT_ACCESS_VIOLATION,"null time output rejected");
    a[1]=UINT64_MAX-16;require(kernel_nt_call(uc,p,0x36,a,&status) && status==NT_ACCESS_VIOLATION,"overflowing time output rejected");
    a[1]=STACK+32000;a[3]=a[1]+4;
    require(kernel_nt_call(uc,p,0x36,a,&status) && status==NT_INVALID_PARAMETER,"overlapping time/length outputs rejected");
    a[3]=STACK+STACK_BYTES-2;
    require(kernel_nt_call(uc,p,0x36,a,&status) && status==NT_ACCESS_VIOLATION,"partial length output rejected");
    a[3]=STACK+32100;time_of_day_status=(int32_t)0xc0000002U;
    require(kernel_nt_call(uc,p,0x36,a,&status) && status==(uint32_t)time_of_day_status,"clock provider failure is not fabricated success");
    require(!uc_mem_read(uc,a[1],words,sizeof(words)) && words[0]==UINT64_C(0xa5a5a5a5a5a5a5a5),"failed queries do not overwrite time output");
    time_of_day_status=0;a[3]=0;
    require(kernel_nt_call(uc,p,0x36,a,&status) && !status,"optional length pointer supported");
    time_of_day_value=-1;require(kernel_nt_call(uc,p,0x36,a,&status) && status==NT_INVALID_PARAMETER,"invalid provider timestamp rejected");
    time_of_day_value=INT64_C(134039664000000000);p->provider=previous;p->creation_time=old_creation;
}
static void exception_boundary_tests(uc_engine *uc,Process *p) {
    uint32_t saved_cookie=p->pointer_cookie;p->pointer_cookie=0x12345678;
    uint64_t a[11]={UINT64_MAX,36,STACK+32000,4,STACK+32008};uint32_t status=99,value=0,length=0;
    for(unsigned i=0;i<3;i++)require(kernel_nt_call(uc,p,0x19,a,&status) && !status &&
        !uc_mem_read(uc,a[2],&value,4) && value==p->pointer_cookie && !uc_mem_read(uc,a[4],&length,4) && length==4,
        "pointer cookie is stable, exact DWORD size, and independent of query destination");
    a[3]=8;require(kernel_nt_call(uc,p,0x19,a,&status) && status==0xc0000004U,"oversized cookie rejects");
    a[3]=4;a[2]=UINT64_MAX-1;require(kernel_nt_call(uc,p,0x19,a,&status) && status==NT_ACCESS_VIOLATION,"overflowing cookie output rejects");
    a[2]=STACK+32000;a[4]=a[2]+1;require(kernel_nt_call(uc,p,0x19,a,&status) && status==NT_INVALID_PARAMETER,"overlapping cookie outputs reject");
    a[4]=STACK+STACK_BYTES-1;require(kernel_nt_call(uc,p,0x19,a,&status) && status==NT_ACCESS_VIOLATION,"partial cookie length output rejects");
    a[4]=0;a[0]=123;require(kernel_nt_call(uc,p,0x19,a,&status) && status==NT_INVALID_PARAMETER,"cookie cannot query arbitrary process handles");
    a[0]=UINT64_MAX;require(kernel_nt_call(uc,p,0x19,a,&status) && !status,"cookie supports omitted return length");p->pointer_cookie=saved_cookie;

    uc_context *saved=NULL;require(!uc_context_alloc(uc,&saved) && !uc_context_save(uc,saved),"save context around complete AMD64 roundtrip");
    uint64_t regs[16]={0};
    const int ids[]={UC_X86_REG_RAX,UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_RBX,UC_X86_REG_RSP,UC_X86_REG_RBP,
        UC_X86_REG_RSI,UC_X86_REG_RDI,UC_X86_REG_R8,UC_X86_REG_R9,UC_X86_REG_R10,UC_X86_REG_R11,UC_X86_REG_R12,
        UC_X86_REG_R13,UC_X86_REG_R14,UC_X86_REG_R15};
    for(unsigned i=0;i<16;i++) {
        regs[i]=i==4 ? STACK+STACK_BYTES-32 : UINT64_C(0x8765432112340000)+i;
        require(!uc_reg_write(uc,ids[i],&regs[i]),"stage distinct GPRs");
    }
    require(write_reg(uc,p,UC_X86_REG_RIP,p->wine_loader_entry) && write_reg(uc,p,UC_X86_REG_CS,0x33) &&
        write_reg(uc,p,UC_X86_REG_SS,0x2b) && write_reg(uc,p,UC_X86_REG_EFLAGS,0x202),"stage valid control context");
    uint16_t fp_status=3U<<11,tag=0;
    require(!uc_reg_write(uc,UC_X86_REG_FPSW,&fp_status) && !uc_reg_write(uc,UC_X86_REG_FPTAG,&tag),"nonzero x87 TOP and valid physical tags");
    for(unsigned i=0;i<8;i++) {
        uint8_t fp[16]={0};loader_store(fp,UINT64_C(0x8000000000000000)+i,8);loader_store(fp+8,0x3fff,2);
        require(!uc_reg_write(uc,UC_X86_REG_FP0+i,fp),"stage physical x87 values");
    }
    for(unsigned i=0;i<16;i++) {
        uint64_t xmm[2]={i+1,UINT64_MAX-i};require(!uc_reg_write(uc,UC_X86_REG_XMM0+i,xmm),"stage all XMM registers");
    }
    uint8_t context[0x4d0],roundtrip[0x4d0];
    require(wine_capture_exception_context(uc,p,context),"capture complete supported AMD64 context");
    for(unsigned i=0;i<16;i++)require(loader_u64(context+0x78+8*i)==regs[i],"Windows GPR offsets exactly match captured CPU registers");
    for(unsigned i=0;i<8;i++)require(loader_u64(context+0x120+i*16)==UINT64_C(0x8000000000000000)+((3+i)&7),"FXSAVE logical ST order preserves physical TOP rotation");
    require(!uc_mem_write(uc,STACK+16000,context,sizeof(context)),"write owned exception context");
    require(!wine_continue(uc,p,STACK+16000) && wine_capture_exception_context(uc,p,roundtrip) &&
        !memcmp(context,roundtrip,sizeof(context)),"NtContinue restores exact integer, SIMD, x87, segment and control context");
    require(!uc_context_restore(uc,saved) && !uc_context_free(saved),"restore test caller CPU state");p->context_restored=0;

    uint64_t unwind[3]={1,STACK+22000,STACK+23000};uint8_t dispatch[80]={0};
    loader_store(dispatch,loader_u64(context+0xf8),8);
    require(!uc_mem_write(uc,STACK+21000,unwind,sizeof(unwind)) &&
        !uc_mem_write(uc,unwind[1],dispatch,sizeof(dispatch)) && !uc_mem_write(uc,unwind[2],context,sizeof(context)),
        "stage original Wine native unwind lookup ABI");
    require(wine_unwind_builtin_lookup(uc,p,STACK+21000)==0xc0000001U &&
        !uc_mem_read(uc,unwind[2],roundtrip,sizeof(roundtrip)) && !memcmp(roundtrip,context,sizeof(context)),
        "no host FDE exists for interpreted guest code; genuine miss leaves all context registers unchanged");
    require(wine_unwind_builtin_lookup(uc,p,UINT64_MAX-8)==NT_ACCESS_VIOLATION,"overflowing unwind arguments reject");
    unwind[2]=UINT64_MAX-16;require(!uc_mem_write(uc,STACK+21000,unwind,sizeof(unwind)) &&
        wine_unwind_builtin_lookup(uc,p,STACK+21000)==NT_ACCESS_VIOLATION,"invalid unwind context cannot cross host boundary");
    unwind[2]=STACK+23000;unwind[0]=4;require(!uc_mem_write(uc,STACK+21000,unwind,sizeof(unwind)) &&
        wine_unwind_builtin_lookup(uc,p,STACK+21000)==NT_INVALID_PARAMETER,"invalid handler flags cannot fabricate lookup miss");
    unwind[0]=1;loader_store(dispatch+16,0x1234,8);
    require(!uc_mem_write(uc,STACK+21000,unwind,sizeof(unwind)) && !uc_mem_write(uc,unwind[1],dispatch,sizeof(dispatch)) &&
        wine_unwind_builtin_lookup(uc,p,STACK+21000)==NT_INVALID_PARAMETER,"existing PE function entry cannot be discarded by native lookup");

    uint8_t record[0x98]={0};uint64_t raise[11]={STACK+16000,STACK+18000,1};
    loader_store(record,NT_ACCESS_VIOLATION,4);loader_store(record+16,0x123456,8);loader_store(record+24,2,4);
    loader_store(record+32,1,8);loader_store(record+40,0xdeadbeef,8);
    require(!uc_mem_write(uc,raise[0],record,sizeof(record)) && !uc_mem_write(uc,raise[1],context,sizeof(context)),"stage software exception arguments");
    require(wine_raise_exception(uc,p,raise)==NT_NOT_IMPLEMENTED && !p->result->status,"unsupported software first chance is explicit, not fake recovery");
    raise[2]=2;require(wine_raise_exception(uc,p,raise)==NT_INVALID_PARAMETER,"invalid chance parameter rejected");
    raise[2]=0;raise[0]=UINT64_MAX-16;require(wine_raise_exception(uc,p,raise)==NT_ACCESS_VIOLATION,"overflowing exception record rejected");
    raise[0]=STACK+16000;PCJitFreeResult before=*p->result;
    require(!wine_raise_exception(uc,p,raise) && p->result->status==PC_JF_GUEST_EXCEPTION &&
        p->result->unhandled_exceptions==before.unhandled_exceptions+1 && p->result->last_exception_code==NT_ACCESS_VIOLATION &&
        p->result->fault_instruction_pointer==0x123456 && p->result->fault_address==0xdeadbeef,
        "second-chance exception stays fatal and retains exact guest exception record");
    *p->result=before;
}
static uint32_t callback_export(PCJitFreePEImage *image,const char *name) {
    uint8_t *b=image->bytes;uint32_t pe=loader_u32(b+0x3c),rva=loader_u32(b+pe+24+112);
    uint8_t *e=b+rva;uint32_t count=loader_u32(e+24),names=loader_u32(e+32),ordinals=loader_u32(e+36),functions=loader_u32(e+28);
    for(uint32_t i=0;i<count;i++)if(!strcmp((char *)b+loader_u32(b+names+4*i),name))
        return loader_u32(b+functions+4*loader_u16(b+ordinals+2*i));
    fprintf(stderr,"Missing fixture export: %s\n",name);exit(1);
}
static PCJitFreePEImage *callback_image(const char *path) {
    int fd=open(path,O_RDONLY);struct stat st;PCJitFreePEImage *image=NULL;
    require(fd>=0 && !fstat(fd,&st),"open pinned PE");
    require(!pc_jf_pe_read(fd,(uint64_t)st.st_size,&image),"map authored PE");close(fd);return image;
}
typedef struct { uint32_t mode,depth;uint64_t value; } CallbackInput;
#ifdef PC_JF_NT_TRACE
static void user_diagnostic_tests(uc_engine *uc,Process *p) {
    uint64_t sp=STACK+1024,body=STACK+12000,title=STACK+12200,descriptor=STACK+12400;
    uint8_t box[80]={0},us[16]={0};
    const uint16_t message[]={'F','i','l','e',' ',0x03a9,'\n',0};
    const uint16_t caption[]={'G','T','A','"','\\',0};
    require(!uc_mem_write(uc,body,message,sizeof(message)) && !uc_mem_write(uc,title,caption,sizeof(caption)),"stage owned diagnostic strings");
    loader_store(box,80,4);loader_store(box+24,body,8);loader_store(box+32,title,8);loader_store(box+40,0x10,4);
    require(!uc_mem_write(uc,sp+64,box,sizeof(box)),"stage original-size MessageBox candidate");
    loader_store(us,sizeof(caption)-2,2);loader_store(us+2,sizeof(caption),2);loader_store(us+8,title,8);
    require(!uc_mem_write(uc,descriptor,us,sizeof(us)),"stage window title descriptor");
    uint32_t last_error=0x12345678;require(!uc_mem_write(uc,TEB+0x68,&last_error,4),"preserve diagnostic LastError sentinel");
    PCJitFreeResult before=*p->result;FILE *out=tmpfile();require(out!=NULL,"open diagnostic output");
    user_trace_messageboxes(uc,p,sp,out);user_trace_window_name(uc,p,descriptor,out);
    rewind(out);char captured[32768]={0};require(fread(captured,1,sizeof(captured)-1,out)>0,"captured bounded diagnostics");fclose(out);
    require(strstr(captured,"text=\"File \\u03a9\\u000a\"") && strstr(captured,"caption=\"GTA\\\"\\\\\"") && strstr(captured,"[win32-window-title]"),"capture exact escaped original strings");
    uint32_t after=0;require(!uc_mem_read(uc,TEB+0x68,&after,4) && after==last_error && !memcmp(&before,p->result,sizeof(before)),"diagnostics do not change guest errors or result");
    loader_store(box+24,0x123000,8);require(!uc_mem_write(uc,sp+64,box,sizeof(box)),"stage unreadable candidate body");
    loader_store(us+8,0x123000,8);require(!uc_mem_write(uc,descriptor,us,sizeof(us)),"stage unreadable candidate title");
    out=tmpfile();require(out!=NULL,"open rejected diagnostic output");
    user_trace_messageboxes(uc,p,sp,out);user_trace_window_name(uc,p,descriptor,out);
    user_trace_messageboxes(uc,p,UINT64_MAX-32,out);user_trace_window_name(uc,p,0x123000,out);
    require(ftell(out)==0,"invalid and overflowing diagnostic pointers emit nothing");fclose(out);
    require(!uc_mem_read(uc,TEB+0x68,&after,4) && after==last_error && !memcmp(&before,p->result,sizeof(before)),"rejected diagnostic reads leave runtime untouched");
    memset(box,0,sizeof(box));require(!uc_mem_write(uc,sp+64,box,sizeof(box)),"clear authored diagnostic candidate");

    // Independent, guest-owned PE table: exercise bounded runtime lookup
    // without depending on NTDLL's current function layout or disk snapshot.
    uint64_t base=STACK+16384;uint8_t dos[64]={0},nt[168]={0},table[36]={0};
    PCJitFreeModule module={.base=base,.length=4096};uint64_t first=0,last=0;
    loader_store(dos,0x5a4d,2);loader_store(dos+60,64,4);
    loader_store(nt,0x4550,4);loader_store(nt+20,144,2);loader_store(nt+24,0x20b,2);
    loader_store(nt+132,4,4);loader_store(nt+160,256,4);loader_store(nt+164,sizeof(table),4);
    for(unsigned i=0;i<3;i++) { loader_store(table+12*i,512+128*i,4);loader_store(table+12*i+4,576+128*i,4); }
    require(!uc_mem_write(uc,base,dos,sizeof(dos)) && !uc_mem_write(uc,base+64,nt,sizeof(nt)) &&
        !uc_mem_write(uc,base+256,table,sizeof(table)),"stage original-layout exception directory in guest storage");
    for(unsigned i=0;i<3;i++) {
        require(user_trace_function(uc,p,&module,base+512+128*i,&first,&last,NULL) &&
            first==base+512+128*i && last==first+64,"current function table includes begin with exact extent");
        require(!user_trace_function(uc,p,&module,base+576+128*i,&first,&last,NULL),"function end and table gaps are excluded");
    }
    loader_store(nt+164,35,4);require(!uc_mem_write(uc,base+64,nt,sizeof(nt)),"stage malformed table length");
    require(!user_trace_function(uc,p,&module,base+640,&first,&last,NULL),"partial runtime function entry rejected");
    loader_store(nt+164,36,4);loader_store(nt+160,4090,4);
    require(!uc_mem_write(uc,base+64,nt,sizeof(nt)) &&
        !user_trace_function(uc,p,&module,base+640,&first,&last,NULL),"directory crossing image boundary rejected");
    loader_store(nt+160,256,4);loader_store(nt+24,0x10b,2);
    require(!uc_mem_write(uc,base+64,nt,sizeof(nt)) &&
        !user_trace_function(uc,p,&module,base+640,&first,&last,NULL),"32-bit PE is not interpreted as AMD64 unwind metadata");
    loader_store(dos+60,UINT32_MAX,4);require(!uc_mem_write(uc,base,dos,sizeof(dos)) &&
        !user_trace_function(uc,p,&module,base+640,&first,&last,NULL),"invalid NT-header offset rejected before reading");
    module.base=0x123000;require(!user_trace_function(uc,p,&module,module.base+640,&first,&last,NULL),"unowned image header rejected");
    require(!uc_mem_read(uc,TEB+0x68,&after,4) && after==last_error && !memcmp(&before,p->result,sizeof(before)),
        "function diagnostics preserve guest LastError and execution result");
}
static void user_dynamic_image_tests(uc_engine *uc,Process *p,const char *fixture,uint32_t entry) {
    char *parent=strdup(fixture);require(parent && strrchr(parent,'/'),"fixture has an owned directory");
    *strrchr(parent,'/')=0;int root=open(parent,O_RDONLY|O_DIRECTORY);free(parent);
    require(root>=0 && pc_jf_files_create(uc,root,p->result,&p->files)==UC_ERR_OK,"create separate read-only fixture filesystem");close(root);
    uint64_t frame=STACK+24000,object=frame+64,string=frame+128,text=frame+160,io=frame+256;
    const char path[]="\\??\\C:\\callbacks.dll";uint16_t wide[64]={0};
    for(size_t i=0;i<sizeof(path)-1;i++)wide[i]=(unsigned char)path[i];
    uint8_t attributes[48]={0},us[16]={0};loader_store(attributes,48,4);loader_store(attributes+16,string,8);
    loader_store(us,(sizeof(path)-1)*2,2);loader_store(us+2,(sizeof(path)-1)*2,2);loader_store(us+8,text,8);
    require(!uc_mem_write(uc,object,attributes,48) && !uc_mem_write(uc,string,us,16) &&
        !uc_mem_write(uc,text,wide,sizeof(wide)),"stage Windows fixture path descriptors");
    uint64_t a[11]={frame,0x80000000,object,io,0,0x80,1,1,0x60};uint32_t status=0;uc_err error=UC_ERR_OK;
    require(pc_jf_files_nt_call(p->files,0x55,a,environment_access,p,&status,&error) && !status && !error,
        "open unchanged fixture through actual NtCreateFile");
    uint64_t file=0,section=0,base=0x1a0000000,size=0;
    require(!uc_mem_read(uc,frame,&file,8),"read fixture file handle");
    uint64_t create[11]={frame+8,12,0,0,32,0x1000000,file};
    require(pc_jf_files_nt_call(p->files,0x4a,create,environment_access,p,&status,&error) && !status && !error,
        "create genuine executable image section");
    require(!uc_mem_read(uc,frame+8,&section,8) && !uc_mem_write(uc,frame+16,&base,8) &&
        !uc_mem_write(uc,frame+24,&size,8),"stage relocated image view without changing initial module array");
    uint64_t map[11]={section,UINT64_MAX,frame+16,0,0,0,frame+24,2,0,32};
    require(pc_jf_files_nt_call(p->files,0x28,map,environment_access,p,&status,&error) && status==0x40000003 && !error,
        "map original SEC_IMAGE at separate diagnostic address");
    require(!uc_mem_read(uc,frame+24,&size,8) && size,"read live image extent for end-boundary check");
    PCJitFreeResult before=*p->result;PCJitFreeModule found={0};size_t index=0;
    require(user_trace_image(uc,p,base+entry,&found,&index) && found.base==base && index==p->count && found.length>=entry,
        "diagnostic resolves live Wine-loaded DLL outside bootstrap array");
    require(!user_trace_image(uc,p,base,&found,&index),"read-only PE headers cannot become executable stack frames");
    require(!user_trace_image(uc,p,base+size,&found,&index),"image end cannot revive a stale code frame");
    require(!memcmp(&before,p->result,sizeof(before)),"image observer leaves accounting and errors unchanged");
    pc_jf_files_destroy(p->files);p->files=NULL;
    require(!user_trace_image(uc,p,base+entry,&found,&index),"destroyed image capability cannot be observed");
}
#endif
static void atom_name_tests(uc_engine *uc,Process *p) {
    p->user.width=800;p->user.initialized=1;
    JFUserClass *c=&p->user.classes[0];c->live=1;c->atom=0xc001;c->name_chars=5;
    const uint16_t name[]={'H','e','l','l','o',0};memcpy(c->name,name,sizeof(name));
    uint64_t descriptor=STACK+128,buffer=STACK+256,a[3]={0xc001,descriptor,0},value=0;
    uint8_t us[16]={0};loader_store(us+2,32,2);loader_store(us+8,buffer,8);
    require(!uc_mem_write(uc,descriptor,us,sizeof(us)),"stage actual atom UNICODE_STRING");
    require(user_nt_call(uc,p,0x13d1,a,&value) && value==5,"class atom returns original class name length");
    uint16_t output[16]={0};require(!uc_mem_read(uc,buffer,output,sizeof(output)) && !memcmp(output,name,sizeof(name)),"class atom publishes original terminated UTF16");
    a[0]=32770;
    require(user_nt_call(uc,p,0x13d1,a,&value) && value==6,"integer class atom returns decimal name length");
    const uint16_t dialog[]={'#','3','2','7','7','0',0};
    require(!uc_mem_read(uc,buffer,output,sizeof(output)) && !memcmp(output,dialog,sizeof(dialog)),"integer atom has Windows dialog class name");
    for(unsigned capacity=0;capacity<15;capacity++) {
        memset(output,0x5a,sizeof(output));require(!uc_mem_write(uc,buffer,output,sizeof(output)),"poison complete output before bounded atom copy");
        loader_store(us+2,capacity,2);require(!uc_mem_write(uc,descriptor,us,sizeof(us)),"atom name capacity");
        require(user_nt_call(uc,p,0x13d1,a,&value),"bounded atom name handled");
        require(!uc_mem_read(uc,buffer,output,sizeof(output)),"read bounded output");
        if(capacity<2)require(!value && output[0]==0x5a5a,"insufficient buffer leaves output intact");
        else {
            size_t copied=capacity-2;if(copied>12)copied=12;
            require(value==copied/2 && !memcmp(output,dialog,copied/2*2) && !output[copied/2] && output[copied/2+1]==0x5a5a,
                "truncation has exact copied length, NUL, and no trailing write");
        }
    }
    loader_store(us+2,32,2);loader_store(us+8,0x123000,8);require(!uc_mem_write(uc,descriptor,us,sizeof(us)),"invalid output capability");
    require(user_nt_call(uc,p,0x13d1,a,&value) && !value && !p->result->status,"invalid atom output fails without corrupting CPU state");
    a[0]=0;require(user_nt_call(uc,p,0x13d1,a,&value) && !value,"zero atom rejected");
    a[0]=0xc002;require(user_nt_call(uc,p,0x13d1,a,&value) && !value,"unknown string atom rejected");
    c->live=0;a[0]=0xc001;require(user_nt_call(uc,p,0x13d1,a,&value) && !value,"unregistered class atom cannot revive");
    memset(&p->user,0,sizeof(p->user));
}
static void builtin_class_tests(uc_engine *uc,Process *p,uint64_t proc_a,uint64_t proc_w) {
    p->user.width=800;p->user.initialized=1;p->user.module=0x180000000;p->user.next_atom=0xc000;
    for(unsigned i=0;i<17;i++) { p->user.client_a[i]=proc_a;p->user.client_w[i]=proc_w; }
    uint8_t us[16]={0};uint64_t descriptor=STACK+128,definition=STACK+512,menu=STACK+768;
    loader_store(us+8,32770,8);require(!uc_mem_write(uc,descriptor,us,sizeof(us)),"integer dialog class query descriptor");
    uint64_t args[7]={0x140000000,descriptor,definition,menu,0,0,0},value=0;
    require(user_nt_call(uc,p,0x13d8,args,&value) && value==32770,"builtin dialog is a global class with its standard atom");
    uint8_t wc[80];require(!uc_mem_read(uc,definition,wc,sizeof(wc)) && loader_u32(wc)==80 &&
        loader_u32(wc+4)==0x808 && loader_u32(wc+20)==30 && loader_u64(wc+8)==proc_w &&
        loader_u64(wc+24)==p->user.module,"query returns real reviewed Unicode client and original dialog metadata");
    args[4]=1;require(user_nt_call(uc,p,0x13d8,args,&value) && value==32770,"ANSI builtin dialog class query");
    require(!uc_mem_read(uc,definition,wc,sizeof(wc)) && loader_u64(wc+8)==proc_a,"ANSI uses its actual initialized client procedure");
    uint16_t text[]={'#','3','2','7','7','0'};uint64_t buffer=STACK+256;
    loader_store(us,12,2);loader_store(us+2,12,2);loader_store(us+8,buffer,8);
    require(!uc_mem_write(uc,buffer,text,sizeof(text)) && !uc_mem_write(uc,descriptor,us,sizeof(us)),"standard dialog string query");
    JFUserClass *c=user_class(uc,p,descriptor,0);require(c && c->atom==32770 && c->builtin==11,"string query resolves the same live builtin");
    JFUserClass *shadow=&p->user.classes[1];shadow->live=1;shadow->atom=0xc001;shadow->name_chars=6;
    memcpy(shadow->name,text,sizeof(text));loader_store(shadow->definition+24,0x140000000,8);
    require(user_class(uc,p,descriptor,0x140000000)==shadow && user_class(uc,p,descriptor,0x150000000)==c,
        "an application class shadows a builtin only for its own module");
    shadow->live=0;
    args[0]=0;args[4]=0;args[3]=0x123000;
    memset(wc,0x5a,sizeof(wc));require(!uc_mem_write(uc,definition,wc,sizeof(wc)),"poison class output before invalid menu");
    require(user_nt_call(uc,p,0x13d8,args,&value) && !value,"invalid menu output rejects builtin query before publication");
    uint8_t actual[80];require(!uc_mem_read(uc,definition,actual,sizeof(actual)) && !memcmp(actual,wc,sizeof(wc)),"invalid query leaves all class output unchanged");
    memset(&p->user,0,sizeof(p->user));p->user.width=800;p->user.initialized=1;
    require(!user_class(uc,p,descriptor,0),"missing real client procedures cannot fabricate a builtin class");
    memset(&p->user,0,sizeof(p->user));
}
static void callback_test_gate(uc_engine *uc,uint64_t address,uint32_t size,void *opaque) {
    (void)address;(void)size;Process *p=opaque;
    uint64_t sp=0,number=0,target=0,a[4]={0};uint32_t status=NT_NOT_IMPLEMENTED;
    read_reg(uc,p,UC_X86_REG_RSP,&sp);read_reg(uc,p,UC_X86_REG_RAX,&number);
    read_reg(uc,p,UC_X86_REG_R10,&a[0]);read_reg(uc,p,UC_X86_REG_RDX,&a[1]);read_reg(uc,p,UC_X86_REG_R8,&a[2]);
    require(!(sp&15) && kernel_read(uc,p,sp,&target,8),"actual Wine callback syscall frame");
    p->context_restored=0;
    if(!wine_callback_nt_call(uc,p,(uint32_t)number,a,&status) && number==0x5a) {
        uint64_t depth=0;kernel_read(uc,p,a[0],&depth,8);
        CallbackInput input={.mode=depth>1 ? 5 : 1,.depth=depth-1,.value=99};
        uint64_t value=0;uint32_t bytes=0;
        int completed=wine_user_callback(uc,p,0,&input,sizeof(input),&value,sizeof(value),&bytes,&status);
        if(completed && !status && bytes==8)status=kernel_put(uc,p,a[0],100,8);
        else if(!p->result->status)status=NT_INVALID_PARAMETER;
    }
    if(p->result->status || p->context_restored)return;
    write_reg(uc,p,UC_X86_REG_RAX,status);write_reg(uc,p,UC_X86_REG_RSP,sp+8);write_reg(uc,p,UC_X86_REG_RIP,target);
}
static void focus_tests(uc_engine *uc,Process *p,uint64_t callback_table,uint64_t entry,
    uint64_t count_address,uint64_t messages_address) {
    JFUserState old=p->user;
    p->user=(JFUserState){.width=800,.height=600,.dpi=96,.initialized=1};
    p->user.classes[0].live=1;loader_store(p->user.classes[0].definition+8,entry,8);
    JFUserWindow *w=&p->user.windows[0],*other=&p->user.windows[1];
    *w=(JFUserWindow){.live=1,.visible=1,.handle=JF_USER_HANDLE_BASE+JF_USER_HANDLE_STRIDE,.style=0x10000000};
    *other=*w;other->handle+=4;
    for(unsigned i=JF_USER_WINDOW_LIMIT;i<JF_USER_HANDLE_STRIDE/4;i++)
        require(!user_window(p,JF_USER_HANDLE_BASE+JF_USER_HANDLE_STRIDE+i*4),"out-of-range USER handle cannot index past table");
    require(!uc_mem_write(uc,callback_table+4*8,&entry,8),"install authored focus callback in genuine Wine dispatcher");
    uint64_t a[11]={w->handle},value=99;
    require(user_nt_call(uc,p,0x1557,a,&value) && !value && !p->result->status &&
        p->user.focus[0]==w->handle && p->user.active[0]==w->handle && p->user.foreground==w->handle,
        "first focus selects actual owned window and active input queue");
    uint32_t count=0,messages[8]={0};
    require(!uc_mem_read(uc,count_address,&count,4) && count==3 &&
        !uc_mem_read(uc,messages_address,messages,12) && messages[0]==0x1c && messages[1]==6 && messages[2]==7,
        "original callback dispatcher receives activation and focus messages in order");
    require(user_nt_call(uc,p,0x1557,a,&value) && value==w->handle &&
        !uc_mem_read(uc,count_address,&count,4) && count==3,"idempotent focus does not send duplicate callbacks");
    require(user_nt_call(uc,p,0x13fa,a,&value) && value==w->handle,"foreground getter reads actual selection");
    a[0]=0;require(user_nt_call(uc,p,0x144e,a,&value) && value==w->handle,"thread-state focus agrees");
    a[0]=other->handle;require(user_nt_call(uc,p,0x1557,a,&value) && value==w->handle &&
        p->user.focus[0]==other->handle && p->user.foreground==other->handle,"focus transfer returns old window");
    require(!uc_mem_read(uc,count_address,&count,4) && count==7 &&
        !uc_mem_read(uc,messages_address+12,messages,16) && messages[0]==6 && messages[1]==6 && messages[2]==8 && messages[3]==7,
        "focus transfer delivers real deactivation, activation, kill and set callbacks");
    uint8_t info[80];memset(info,0xa5,sizeof(info));loader_store(info,72,4);
    require(!uc_mem_write(uc,STACK+20000,info,sizeof(info)),"stage GUI information canary");
    a[0]=0;a[1]=STACK+20000;
    require(user_nt_call(uc,p,0x13fb,a,&value) && value==1 && !uc_mem_read(uc,a[1],info,sizeof(info)) &&
        loader_u64(info+8)==other->handle && loader_u64(info+16)==other->handle && info[72]==0xa5,
        "GUI information reports foreground queue with exact ABI output bound");
    w->style|=0x08000000U;a[0]=w->handle;
    require(user_nt_call(uc,p,0x1557,a,&value) && !value && p->user.focus[0]==other->handle,
        "disabled window cannot take focus from the active window");w->style&=~0x08000000U;
    a[0]=UINT64_MAX;require(user_nt_call(uc,p,0x1557,a,&value) && !value && p->user.focus[0]==other->handle,
        "invalid focus does not discard current selection");
    a[0]=0;require(user_nt_call(uc,p,0x1557,a,&value) && value==other->handle && !p->user.focus[0] &&
        p->user.active[0]==other->handle,"clearing focus preserves active window");
    require(user_destroy(uc,p,other) && !p->user.foreground && !p->user.active[0],"destroying active window clears selection");
    p->user=old;
}
int main(int argc,char **argv) {
    require(argc==3,"NTDLL and callback PE paths");
    PCJitFreePEImage *images[2]={callback_image(argv[1]),callback_image(argv[2])};
    PCJitFreeModule modules[2]={{0}};
    for(unsigned i=0;i<2;i++)modules[i]=(PCJitFreeModule){.image=images[i]->bytes,.length=images[i]->metadata.size,
        .base=images[i]->metadata.preferred_base,.sections=images[i]->metadata.sections,.section_count=images[i]->metadata.section_count};
    uint64_t ntdll=modules[0].base,fixture=modules[1].base;
    loader_store(modules[1].image+callback_export(images[1],"CallbackReturn"),ntdll+callback_export(images[0],"NtCallbackReturn"),8);
    loader_store(modules[1].image+callback_export(images[1],"CallbackNested"),ntdll+callback_export(images[0],"NtQuerySystemTime"),8);
    loader_store(modules[1].image+callback_export(images[1],"CallbackDelay"),ntdll+callback_export(images[0],"NtDelayExecution"),8);
    uc_engine *uc=NULL;require(!uc_open(UC_ARCH_X86,UC_MODE_64,&uc),"open TCI");
    PCJitFreeResult result={0};Process p={.modules=modules,.count=2,.result=&result,.thread_count=1,.scheduler_active=1,
        .wine_loader_entry=ntdll+callback_export(images[0],"LdrInitializeThunk"),
        .wine_callback_entry=ntdll+callback_export(images[0],"KiUserCallbackDispatcher"),.deadline=now_us()+10000000};
    p.threads[0]=(JFThread){.stack=STACK,.stack_bytes=STACK_BYTES,.teb=TEB,.state=JF_RUNNABLE};
    for(unsigned i=0;i<2;i++)require(!uc_mem_map_ptr(uc,modules[i].base,modules[i].length,7,modules[i].image),"map genuine dispatcher/fixture");
    require(!uc_mem_map(uc,STACK,STACK_BYTES,3) && !uc_mem_map(uc,TEB,TEB_BYTES,3) &&
        !uc_mem_map(uc,GATES,PAGE,5) && !uc_mem_map(uc,SHARED_USER_DATA,2*PAGE,3),"map guest stack and TEB");
    uint64_t peb=TEB+0x2000,table=TEB+0x3000,entry=fixture+callback_export(images[1],"CallbackEntry"),gate_address=SYSCALL_GATE;
    uint8_t enabled=1,ret=0xc3;
    require(!uc_mem_write(uc,TEB+0x60,&peb,8) && !uc_mem_write(uc,peb+0x58,&table,8) &&
        !uc_mem_write(uc,table,&entry,8) && !uc_mem_write(uc,SHARED_USER_DATA+0x308,&enabled,1) &&
        !uc_mem_write(uc,SHARED_USER_DATA+0x1000,&gate_address,8) && !uc_mem_write(uc,SYSCALL_GATE,&ret,1),"original dispatcher environment");
    write_reg(uc,&p,UC_X86_REG_GS_BASE,TEB);
    time_of_day_tests(uc,&p);
    exception_boundary_tests(uc,&p);
#ifdef PC_JF_NT_TRACE
    user_diagnostic_tests(uc,&p);
    user_dynamic_image_tests(uc,&p,argv[2],callback_export(images[1],"CallbackEntry"));
#endif
    atom_name_tests(uc,&p);
    builtin_class_tests(uc,&p,entry,ntdll+callback_export(images[0],"KiUserCallbackDispatcher"));
    uc_hook hook;require(!uc_hook_add(uc,&hook,UC_HOOK_CODE,(void *)callback_test_gate,&p,SYSCALL_GATE,SYSCALL_GATE),"hook actual syscall gate");
    uint64_t original_sp=STACK+STACK_BYTES-128,original_rbx=0x123456789abcdef0ULL;
    require(!uc_mem_write(uc,original_sp,&entry,8),"write parent syscall return");
    for(unsigned mode=0;mode<=5;mode++) {
        write_reg(uc,&p,UC_X86_REG_RIP,SYSCALL_GATE);write_reg(uc,&p,UC_X86_REG_RSP,original_sp);write_reg(uc,&p,UC_X86_REG_RBX,original_rbx);
        CallbackInput input={.mode=mode,.depth=3,.value=99};uint64_t value=0;uint32_t bytes=0,status=0;
        require(wine_user_callback(uc,&p,0,&input,sizeof(input),&value,sizeof(value),&bytes,&status),"original callback completes");
        require(mode ? (!status && bytes==8 && value==(mode==5 ? 101 : 99)) : (status==0x12345678 && !bytes),"callback payload/status isolated");
        uint64_t ip=0,sp=0,rbx=0;read_reg(uc,&p,UC_X86_REG_RIP,&ip);read_reg(uc,&p,UC_X86_REG_RSP,&sp);read_reg(uc,&p,UC_X86_REG_RBX,&rbx);
        require(!result.status && ip==SYSCALL_GATE && sp==original_sp && rbx==original_rbx && !p.callback_frame && !p.callback_depth && !p.context_restored,"parent context restored");
    }
    uint64_t a[3]={0};uint32_t status=0;
    require(wine_callback_nt_call(uc,&p,5,a,&status) && status==0xc0000258U,"return without callback rejected");
    CallbackInput input={.mode=1,.value=99};uint64_t value=0;uint32_t bytes=0;
    write_reg(uc,&p,UC_X86_REG_RSP,STACK+64);
    require(!uc_mem_write(uc,STACK+64,&entry,8),"write stack-overflow caller return");
    require(!wine_user_callback(uc,&p,0,&input,sizeof(input),&value,sizeof(value),&bytes,&status) && status==0xc00000fdU,"callback stack overflow rejected");
    // Use the production syscall gate here: nested USER dispatch cannot be
    // suspended halfway through a host stack frame by the new NT quantum.
    require(!uc_hook_del(uc,hook) && !uc_hook_add(uc,&hook,UC_HOOK_CODE,(void *)gate,&p,SYSCALL_GATE,SYSCALL_GATE),
        "switch callback fixture to production NT call gate");
    PCJitFreeClockProvider clock={NULL,callback_clock};p.provider=&clock;
    write_reg(uc,&p,UC_X86_REG_RSP,original_sp);input.mode=7;
    require(wine_user_callback(uc,&p,0,&input,sizeof(input),&value,sizeof(value),&bytes,&status) &&
        !status && value==699 && bytes==8 && !p.yield_requested && !result.status && result.nt_syscall_calls==601,
        "six hundred native calls inside original Wine callback defer preemption until callback completion");
    focus_tests(uc,&p,table,fixture+callback_export(images[1],"FocusCallbackEntry"),
        fixture+callback_export(images[1],"FocusCallbackCount"),fixture+callback_export(images[1],"FocusCallbackMessages"));
    write_reg(uc,&p,UC_X86_REG_RSP,original_sp);input.mode=6;p.deadline=now_us()+1000;
    require(!wine_user_callback(uc,&p,0,&input,sizeof(input),&value,sizeof(value),&bytes,&status) && result.status==PC_JF_BUDGET && !p.callback_frame,"looping callback bounded");
    uc_close(uc);for(unsigned i=0;i<2;i++)pc_jf_pe_destroy(images[i]);
    printf("{\"passed\":true,\"testCases\":%u,\"originalWineCallbackDispatcher\":true,\"gtaVTested\":false}\n",callback_tests);
    return 0;
}
