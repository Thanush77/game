// SPDX-License-Identifier: GPL-2.0-or-later
// Real owned thread contexts/TEBs, capacity rejection and retained exit handles.
#include "../RuntimeDeviceProbe/JitFreeModuleBridge.c"
#include <stdio.h>
static unsigned tests;
#define REQUIRE(c) do { if(!(c)) { fprintf(stderr,"thread capacity failed line %d\n",__LINE__);exit(1); }tests++; } while(0)
static int32_t wall(int64_t *value) { *value=123456789;return 0; }
static int32_t counter(int64_t *value,int64_t *frequency) { *value=10;if(frequency)*frequency=1000000;return 0; }
static uint64_t word(uc_engine *uc,uint64_t address) {
    uint64_t value=0;REQUIRE(!uc_mem_read(uc,address,&value,8));return value;
}
int main(void) {
    uc_engine *uc=NULL;REQUIRE(!uc_open(UC_ARCH_X86,UC_MODE_64,&uc));
    uint8_t *image=calloc(1,8192);REQUIRE(image);image[4096]=0xc3;
    PCJitFreeSection section={4096,4096,UC_PROT_READ|UC_PROT_EXEC};
    PCJitFreeModule module={.image=image,.base=0x140000000ULL,.length=8192,.entry_rva=4096,.sections=&section,.section_count=1};
    REQUIRE(!uc_mem_map_ptr(uc,module.base,module.length,UC_PROT_ALL,image) &&
        !uc_mem_map(uc,STACK,STACK_BYTES,3) && !uc_mem_map(uc,TEB,TEB_BYTES,3));
    PCJitFreeResult result={0};PCJitFreeClockProvider provider={counter,wall};
    Process *p=calloc(1,sizeof(*p));REQUIRE(p);
    *p=(Process){.modules=&module,.count=1,.result=&result,.provider=&provider,.thread_count=1,
        .scheduler_active=1,.thread_start_thunk=module.base+4096,.process_id=5,.first_thread_id=1026};
    p->threads[0]=(JFThread){.stack=STACK,.stack_bytes=STACK_BYTES,.teb=TEB,.state=JF_RUNNABLE,.id=1026};
    const uint16_t path[]={'C',':','\\','t','.','e','x','e'},directory[]={'C',':','\\'},empty[]={0,0};
    const char *names[]={"t.exe"};PCJitFreeProcessConfig config={.image_path=path,.image_path_chars=8,
        .command_line=path,.command_line_chars=8,.current_directory=directory,.current_directory_chars=3,
        .environment=empty,.environment_chars=2,.module_names=names,.module_name_count=1,.locale_id=0x409};
    REQUIRE(!pc_jf_environment_create(uc,&config,&module,1,0,TEB,&p->environment));
    uint64_t original_sp=STACK+512,original_pc=module.base+4096,original_rax=0xabcd;
    write_reg(uc,p,UC_X86_REG_RSP,original_sp);write_reg(uc,p,UC_X86_REG_RIP,original_pc);
    write_reg(uc,p,UC_X86_REG_RAX,original_rax);write_reg(uc,p,UC_X86_REG_GS_BASE,TEB);
    uint64_t a[11]={STACK+4096,0x1fffff,0,UINT64_MAX,module.base+4096,0x11223344,1,0,0x24000,0,0};
    uint64_t handles[JF_THREAD_LIMIT]={0};
    for(unsigned i=1;i<JF_THREAD_LIMIT;i++) {
        REQUIRE(!kernel_create_thread(uc,p,a) && !result.status);
        handles[i]=word(uc,a[0]);JFThread *t=kernel_thread(p,handles[i]);
        REQUIRE(t==&p->threads[i] && t->context && t->id==1026+i && t->suspended==1 && t->state==JF_RUNNABLE);
        REQUIRE(word(uc,t->teb+0x30)==t->teb && word(uc,t->teb+0x40)==5 && word(uc,t->teb+0x48)==t->id);
        uint64_t sp=0,pc=0,gs=0;
        REQUIRE(!uc_context_reg_read(t->context,UC_X86_REG_RSP,&sp) &&
            !uc_context_reg_read(t->context,UC_X86_REG_RIP,&pc) && !uc_context_reg_read(t->context,UC_X86_REG_GS_BASE,&gs));
        REQUIRE(sp==t->stack+t->stack_bytes-40 && pc==module.base+4096 && gs==t->teb);
        read_reg(uc,p,UC_X86_REG_RSP,&sp);read_reg(uc,p,UC_X86_REG_RIP,&pc);read_reg(uc,p,UC_X86_REG_RAX,&gs);
        REQUIRE(sp==original_sp && pc==original_pc && gs==original_rax && !p->current_thread);
        REQUIRE(result.threads_created==i && result.outstanding_threads==i && result.outstanding_kernel_handles==i);
    }
    uint64_t sentinel=0x1122334455667788ULL;REQUIRE(!uc_mem_write(uc,a[0],&sentinel,8));
    REQUIRE(kernel_create_thread(uc,p,a)==NT_NO_MEMORY && word(uc,a[0])==sentinel &&
        result.threads_created==JF_THREAD_LIMIT-1 && p->thread_count==JF_THREAD_LIMIT && !result.status);
    // Exited records deliberately remain distinct while handles can query/wait
    // for them. Expanding capacity cannot recycle an identity underneath a user.
    for(unsigned i=1;i<JF_THREAD_LIMIT;i++) {
        uint64_t terminate[11]={handles[i],i};uint32_t status=99;
        REQUIRE(kernel_nt_call(uc,p,0x53,terminate,&status) && !status);
        REQUIRE(kernel_thread(p,handles[i])==&p->threads[i] && p->threads[i].exit_code==i &&
            object_ready(p,kernel_object(p,handles[i]),&p->threads[p->current_thread]));
        REQUIRE(kernel_wait(uc,p,&handles[i],1,0,0,0)==0 && p->threads[0].state==JF_RUNNABLE);
        uint64_t close_args[11]={handles[i]};REQUIRE(kernel_nt_call(uc,p,0x0f,close_args,&status) && !status && !kernel_object(p,handles[i]));
    }
    REQUIRE(!result.outstanding_threads && !result.outstanding_kernel_handles && result.threads_exited==JF_THREAD_LIMIT-1);
    for(unsigned i=1;i<JF_THREAD_LIMIT;i++)REQUIRE(!uc_context_free(p->threads[i].context));
    pc_jf_environment_destroy(p->environment);REQUIRE(!uc_close(uc));free(image);free(p);
    printf("{\"passed\":true,\"checks\":%u,\"threadSlotLimit\":%u,\"gtaVTested\":false}\n",tests,JF_THREAD_LIMIT);
}
