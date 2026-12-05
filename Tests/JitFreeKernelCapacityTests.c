// SPDX-License-Identifier: GPL-2.0-or-later
// Genuine production NT object-table semantics with authored caller memory.
// No GTA state, executable allocation, or simulated game success.
#include "../RuntimeDeviceProbe/JitFreeModuleBridge.c"
#include <stdio.h>
#define TEST_PAGE UINT64_C(0x64000000)
static unsigned checks;
static void require(int v,const char *name) {
    checks++;if(!v){fprintf(stderr,"kernel capacity: %s\n",name);exit(1);}
}
static uint32_t invoke(uc_engine *uc,Process *p,unsigned code,const uint64_t a[11]) {
    uint32_t status=UINT32_MAX;
    require(kernel_nt_call(uc,p,code,a,&status),"production kernel handles owned call");
    require(!p->result->status && !p->result->engine_error,"object calls preserve healthy CPU state");
    return status;
}
int main(void) {
    uc_engine *uc=NULL;require(!uc_open(UC_ARCH_X86,UC_MODE_64,&uc),"open checked CPU");
    uint8_t *data=calloc(1,4096);require(data!=NULL,"allocate caller memory");
    require(!uc_mem_map_ptr(uc,TEST_PAGE,4096,UC_PROT_ALL,data),"map independent caller page");
    PCJitFreeSection section={.size=4096,.protection=UC_PROT_ALL};
    PCJitFreeModule module={.image=data,.length=4096,.base=TEST_PAGE,.sections=&section,.section_count=1};
    PCJitFreeResult result={0};Process *p=calloc(1,sizeof(*p));require(p!=NULL,"allocate owned process state");
    *p=(Process){.modules=&module,.count=1,.result=&result,.thread_start_thunk=TEST_PAGE+128,
        .scheduler_active=1,.thread_count=1};p->threads[0].state=JF_RUNNABLE;
    uint64_t handles[JF_OBJECT_LIMIT]={0},args[11]={TEST_PAGE,0x1fffff,0,0,1};
    for(unsigned i=0;i<JF_OBJECT_LIMIT;i++) {
        require(invoke(uc,p,0x48,args)==0,"create every actual bounded event slot");
        require(!uc_mem_read(uc,TEST_PAGE,handles+i,8) && kernel_object(p,handles[i]),"output names a live owned object");
        require(!i || handles[i]!=handles[i-1],"simultaneously live handles stay distinct");
        require(kernel_wait(uc,p,handles+i,1,0,0,0)==0 && p->threads[0].state==JF_RUNNABLE,"signaled event completes its real wait");
    }
    require(p->object_count==JF_OBJECT_LIMIT && result.outstanding_kernel_handles==JF_OBJECT_LIMIT,"exact table accounting");
    uint64_t sentinel=UINT64_C(0xabcdef1234567890);require(!uc_mem_write(uc,TEST_PAGE,&sentinel,8),"seed rejected output");
    require(invoke(uc,p,0x48,args)==NT_NO_MEMORY,"full table rejects another object");
    uint64_t actual=0;require(!uc_mem_read(uc,TEST_PAGE,&actual,8) && actual==sentinel,"capacity rejection leaves output unchanged");
    uint64_t thread[11]={TEST_PAGE,0x1fffff,0,UINT64_MAX,TEST_PAGE+128,0,1,0,0x24000,0,0};
    require(invoke(uc,p,0x85,thread)==NT_NO_MEMORY && p->thread_count==1 && !result.threads_created,
        "exhausted objects reject the observed-sized thread request without partial ownership");
    // A pending waiter holds an independent reference after its handle closes.
    p->threads[0].state=JF_WAITING;p->threads[0].wait_count=1;p->threads[0].wait_objects[0]=0;
    uint64_t close_args[11]={handles[0]};require(invoke(uc,p,0x0f,close_args)==0,"close referenced handle");
    require(!kernel_object(p,handles[0]) && kernel_available_object(p)==JF_OBJECT_LIMIT,"closed wait target is not recycled");
    require(invoke(uc,p,0x48,args)==NT_NO_MEMORY,"outstanding wait reference retains capacity");
    p->threads[0].state=JF_RUNNABLE;p->threads[0].wait_count=0;
    require(invoke(uc,p,0x48,args)==0 && !uc_mem_read(uc,TEST_PAGE,&actual,8),"completed wait releases reusable slot");
    require(actual!=handles[0] && !kernel_object(p,handles[0]),"generation rejects stale handles");handles[0]=actual;
    for(unsigned i=0;i<JF_OBJECT_LIMIT;i++) {
        close_args[0]=handles[i];require(invoke(uc,p,0x0f,close_args)==0,"close every live event");
        require(!kernel_object(p,handles[i]),"closed object loses its live identity");
    }
    require(!result.outstanding_kernel_handles,"all independently owned handles released");
    for(unsigned repeat=0;repeat<JF_OBJECT_LIMIT*2;repeat++) {
        require(invoke(uc,p,0x48,args)==0 && !uc_mem_read(uc,TEST_PAGE,&actual,8),"create beyond lifetime slot count");
        require(actual!=handles[0] && !kernel_object(p,handles[0]),"repeated generations never revive old handle");
        close_args[0]=actual;require(invoke(uc,p,0x0f,close_args)==0,"release repeated object");
    }
    require(!result.outstanding_kernel_handles && !result.threads_created,"final ownership and thread accounting");
    require(!uc_close(uc),"close VM before releasing caller backing");free(data);free(p);
    printf("{\"passed\":true,\"checks\":%u,\"objectLimit\":%u,\"gtaVTested\":false}\n",checks,JF_OBJECT_LIMIT);
    return 0;
}
