// SPDX-License-Identifier: GPL-2.0-or-later
// The production NT dispatcher with real mapped pages and owned thread state.
#include "../RuntimeDeviceProbe/JitFreeModuleBridge.c"
#include <stdio.h>
#define TEST_BASE UINT64_C(0x64000000)
#define OUTPUT (TEST_BASE+4096)
#define LENGTH (OUTPUT+4000)
static unsigned checks;
static void require(int condition,const char *label) {
    if(!condition) { fprintf(stderr,"FAILED: %s\n",label);exit(1); }
    checks++;
}
static uint64_t word(uc_engine *uc,uint64_t address,size_t size) {
    uint64_t value=0;require(!uc_mem_read(uc,address,&value,size),"read actual guest record");return value;
}
static uint32_t invoke(uc_engine *uc,Process *p,uint64_t output,uint64_t bytes,uint64_t length) {
    uint64_t a[11]={5,output,bytes,length};uint32_t status=UINT32_MAX;
    require(kernel_nt_call(uc,p,0x36,a,&status),"production SystemProcessInformation dispatch");return status;
}
int main(void) {
    uc_engine *uc=NULL;PCJitFreeResult result={0};
    PCJitFreeSection sections[2]={{0,4096,UC_PROT_READ},{4096,4096,UC_PROT_READ|UC_PROT_WRITE}};
    PCJitFreeModule module={.base=TEST_BASE,.length=8192,.sections=sections,.section_count=2};
    Process p={.modules=&module,.count=1,.result=&result,.thread_start_thunk=1,.thread_count=3,.thread_high_watermark=3,
               .process_name={'r','e','a','l','.','e','x','e'},.process_name_chars=8,.creation_time=133000000000000000ULL};
    p.threads[0]=(JFThread){.id=2,.state=JF_RUNNABLE,.entry=0x140001000,.creation_time=p.creation_time};
    p.threads[1]=(JFThread){.id=3,.state=JF_WAITING,.entry=0x140002000,.creation_time=p.creation_time+10};
    p.threads[2]=(JFThread){.id=4,.state=JF_EXITED,.entry=0x140003000};
    require(!uc_open(UC_ARCH_X86,UC_MODE_64,&uc),"open real CPU memory API");
    require(!uc_mem_map(uc,TEST_BASE,8192,UC_PROT_ALL),"map isolated read/write boundary pages");
    unsigned char poison[4096];memset(poison,0xa5,sizeof(poison));
    require(!uc_mem_write(uc,OUTPUT,poison,sizeof(poison)),"seed output sentinel");
    require(invoke(uc,&p,0,0,LENGTH)==0xc0000004U,"size query reports length mismatch");
    unsigned required=(unsigned)word(uc,LENGTH,4);
    require(required==520 && word(uc,LENGTH+4,4)==0xa5a5a5a5,"exact AMD64 length and four-byte ReturnLength");
    require(word(uc,OUTPUT,8)==UINT64_C(0xa5a5a5a5a5a5a5a5),"short buffer remains untouched");
    require(invoke(uc,&p,OUTPUT,required-1,0)==0xc0000004U,"short buffer works without ReturnLength");
    require(invoke(uc,&p,OUTPUT,required,TEST_BASE)==NT_ACCESS_VIOLATION,"read-only ReturnLength rejects atomically");
    require(word(uc,OUTPUT,8)==UINT64_C(0xa5a5a5a5a5a5a5a5),"invalid ReturnLength leaves process record unchanged");
    require(invoke(uc,&p,TEST_BASE,required,LENGTH)==NT_ACCESS_VIOLATION,"read-only process output rejected");
    require(invoke(uc,&p,OUTPUT+4000,required,LENGTH)==NT_ACCESS_VIOLATION,"cross-page unmapped output rejected");
    require(invoke(uc,&p,OUTPUT,required,OUTPUT+16)==NT_INVALID_PARAMETER,"overlapping outputs rejected");
    require(invoke(uc,&p,OUTPUT,UINT64_C(0xfeed000000000000)|required,LENGTH)==0,"ULONG ignores unrelated upper argument bits");
    require(word(uc,OUTPUT,4)==0 && word(uc,OUTPUT+4,4)==2,"single actual process and only live threads");
    require(word(uc,OUTPUT+0x50,8)==1 && word(uc,OUTPUT+0x58,8)==0,"actual guest PID and parent");
    require(word(uc,OUTPUT+0x20,8)==p.creation_time && word(uc,OUTPUT+0x14,4)==3,"actual creation time and thread high-water mark");
    require(word(uc,OUTPUT+0x38,2)==16 && word(uc,OUTPUT+0x3a,2)==18,"UTF-16 descriptor includes only terminator capacity");
    uint64_t name=word(uc,OUTPUT+0x40,8);uint16_t text[9]={0};
    require(name==OUTPUT+0x1a0 && !uc_mem_read(uc,name,text,sizeof(text)) &&
            !memcmp(text,p.process_name,16) && !text[8],"bounded real basename within the caller's output");
    for(unsigned i=0;i<2;i++) {
        uint64_t thread=OUTPUT+0x100+i*0x50;
        require(word(uc,thread+0x28,8)==1 && word(uc,thread+0x30,8)==i+2,"actual process/thread client IDs");
        require(word(uc,thread+0x20,8)==p.threads[i].entry && word(uc,thread+0x10,8)==p.threads[i].creation_time,
                "actual thread start address and creation time");
        require(word(uc,thread+0x44,4)==(i ? 5 : 2),"current running thread versus waiting worker");
    }
    uint64_t handle=kernel_new_object(&p,JF_OBJECT_MANUAL_EVENT,0,1);
    require(handle && invoke(uc,&p,OUTPUT,4096,0)==0 && word(uc,OUTPUT+0x60,4)==1,"real owned kernel handle count");
    uint64_t close_args[11]={handle};uint32_t status=99;
    require(kernel_nt_call(uc,&p,0x0f,close_args,&status) && !status,"release genuinely owned handle");
    p.threads[1].state=JF_EXITED;
    require(invoke(uc,&p,OUTPUT,4096,0)==0 && word(uc,OUTPUT+4,4)==1 && word(uc,OUTPUT+0x60,4)==0,
            "new snapshot observes exited worker and released handle");
    uint64_t cid[2]={1,0},open_args[11]={OUTPUT+3500,0x10,0,TEST_BASE+32};
    require(!uc_mem_write(uc,TEST_BASE+32,cid,sizeof(cid)),"store genuine current-process client ID");
    require(kernel_nt_call(uc,&p,0x26,open_args,&status) && status==0,"open genuine current guest process");
    uint64_t process_handle=word(uc,open_args[0],8),read_args[11]={process_handle,TEST_BASE+32,OUTPUT+3600,16,OUTPUT+3650};
    require(kernel_nt_call(uc,&p,0x3f,read_args,&status) && !status && word(uc,OUTPUT+3600,8)==1 &&
            word(uc,OUTPUT+3650,8)==16,"read actual guest memory through owned process handle");
    uint64_t query_args[11]={process_handle,0,OUTPUT,48,0};
    require(kernel_nt_call(uc,&p,0x19,query_args,&status) && status==0xc0000022U,"read permission cannot grant process-query rights");
    require(kernel_process_access(&p,process_handle,1)==0xc0000022U,"read permission cannot terminate process");
    cid[0]=999;require(!uc_mem_write(uc,TEST_BASE+32,cid,sizeof(cid)),"store nonexistent guest PID");
    require(kernel_nt_call(uc,&p,0x26,open_args,&status) && status==0xc000000bU &&
            word(uc,open_args[0],8)==process_handle && result.outstanding_kernel_handles==1,"unknown process never creates a phantom handle");
    open_args[0]=TEST_BASE;
    require(kernel_nt_call(uc,&p,0x26,open_args,&status) && status==NT_ACCESS_VIOLATION,"read-only handle output rejected");
    open_args[0]=OUTPUT+3500;open_args[3]=TEST_BASE+8190;
    require(kernel_nt_call(uc,&p,0x26,open_args,&status) && status==NT_ACCESS_VIOLATION,"truncated client ID rejected");
    open_args[3]=OUTPUT+3500;
    require(kernel_nt_call(uc,&p,0x26,open_args,&status) && status==NT_INVALID_PARAMETER,"overlapping handle/client-ID spans rejected");
    close_args[0]=process_handle;
    require(kernel_nt_call(uc,&p,0x0f,close_args,&status) && !status,"release independently owned process handle");
    require(kernel_nt_call(uc,&p,0x3f,read_args,&status) && status==NT_INVALID_HANDLE,"stale process handle cannot read memory");
    require(kernel_process_access(&p,UINT64_MAX,0x10)==0,"current-process pseudo-handle keeps original semantics");
    p.thread_count=16;p.thread_high_watermark=16;p.current_thread=15;p.process_name_chars=1023;
    for(unsigned i=0;i<16;i++)p.threads[i]=(JFThread){.id=i+2,.state=JF_RUNNABLE};
    for(unsigned i=0;i<1023;i++)p.process_name[i]='x';
    require(invoke(uc,&p,OUTPUT,4096,LENGTH)==0 && word(uc,LENGTH,4)==3664 && word(uc,OUTPUT+4,4)==16,
            "maximum bounded UTF-16 name and real live thread array");
    require(word(uc,OUTPUT+0x40,8)==OUTPUT+0x600 && word(uc,OUTPUT+0x600+2046,2)==0,"maximum name terminator stays in output");
    uint64_t other[11]={0,OUTPUT,64,0};
    require(!kernel_nt_call(uc,&p,0x36,other,&status),"other system classes retain original provider ownership");
    require(!result.status && !result.engine_error && !result.outstanding_kernel_handles,"no CPU fault or leaked owned handle");
    require(!uc_close(uc),"release CPU pages");
    printf("{\"passed\":true,\"checks\":%u,\"productionSystemProcessInformation\":true,\"gtaVTested\":false}\n",checks);
    return 0;
}
