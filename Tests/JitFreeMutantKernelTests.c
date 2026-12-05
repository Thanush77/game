// SPDX-License-Identifier: GPL-2.0-or-later
#include "../RuntimeDeviceProbe/JitFreeModuleBridge.c"
#include <stdio.h>
static unsigned checks;
static int32_t test_system_time(int64_t *value) { *value=123456789;return 0; }
static void require(int ok,const char *message) {
    if(!ok) { fprintf(stderr,"FAILED: %s\n",message);exit(1); }checks++;
}
static uint32_t invoke_mutant(uc_engine *uc,Process *p,uint32_t op,uint64_t a0,uint64_t a1,uint64_t a2,uint64_t a3,uint64_t a4) {
    uint64_t a[11]={a0,a1,a2,a3,a4};uint32_t status=99;
    require(kernel_nt_call(uc,p,op,a,&status),"actual kernel handles mutex call");
    require(!p->result->status && !p->result->engine_error,"no engine or memory ownership error");return status;
}
static uint64_t create(uc_engine *uc,Process *p,int owned,uint32_t access) {
    require(!invoke_mutant(uc,p,0x7e,STACK,access,0,owned,0),"create genuine unnamed object");
    uint64_t h=0;require(!uc_mem_read(uc,STACK,&h,8) && kernel_object(p,h),"owned generated handle returned");return h;
}
static uint32_t wait_one(uc_engine *uc,Process *p,uint64_t h,int infinite) {
    return kernel_wait(uc,p,&h,1,0,infinite ? 0 : STACK+128,0);
}
static PCJitFreeThreadSnapshot snapshot_waiter(uc_engine *uc,Process *p,unsigned index) {
    PCJitFreeProcess *owner=calloc(1,sizeof(*owner));
    require(owner!=NULL,"allocate read-only snapshot owner");owner->uc=uc;owner->process=*p;
    PCJitFreeThreadSnapshot first,second;
    require(!pc_jf_process_thread_snapshot(owner,index,&first) &&
        !pc_jf_process_thread_snapshot(owner,index,&second) && !memcmp(&first,&second,sizeof(first)) &&
        !memcmp(&owner->process,p,sizeof(*p)),"repeated snapshots preserve every scheduling/object field");
    free(owner);return first;
}
int main(void) {
    Process *p=calloc(1,sizeof(*p));PCJitFreeResult result={0};uc_engine *uc=NULL;
    require(p!=NULL && !uc_open(UC_ARCH_X86,UC_MODE_64,&uc),"create isolated CPU fixture");
    require(!uc_mem_map(uc,STACK,STACK_BYTES,UC_PROT_ALL),"map caller outputs");
    PCJitFreeClockProvider clock={NULL,test_system_time};
    *p=(Process){.result=&result,.provider=&clock,.thread_start_thunk=1,.scheduler_active=1,.thread_count=3};
    for(unsigned i=0;i<3;i++) {
        p->threads[i].id=i+2;p->threads[i].state=JF_RUNNABLE;
        require(!uc_context_alloc(uc,&p->threads[i].context) && !uc_context_save(uc,p->threads[i].context),"distinct real CPU context per waiter");
    }
    int64_t timeout=0;require(!uc_mem_write(uc,STACK+128,&timeout,8),"zero timeout for nonblocking checks");
    uint64_t h=create(uc,p,1,0x1f0001);JFObject *o=kernel_object(p,h);
    require(o->owner_tid==2 && o->recursion==1,"initial ownership belongs to creator");
    require(!wait_one(uc,p,h,0) && o->recursion==2,"same thread recursively acquires without blocking");
    uint8_t info[16];memset(info,0xaa,sizeof(info));require(!uc_mem_write(uc,STACK+256,info,16),"query output canary");
    require(!invoke_mutant(uc,p,0xc5,h,0,STACK+256,8,STACK+280) && !uc_mem_read(uc,STACK+256,info,16),"read actual mutex state");
    int32_t count=0;memcpy(&count,info,4);
    require(count==-1 && info[4]==1 && info[5]==0 && info[8]==0xaa,"recursive count, owner, abandonment and write boundary");
    p->current_thread=1;
    require(wait_one(uc,p,h,0)==NT_TIMEOUT && o->owner_tid==2,"other thread cannot enter owned mutex");
    require(invoke_mutant(uc,p,0x20,h,0,0,0,0)==0xc0000046U && o->recursion==2,"foreign release rejected without state mutation");
    require(!wait_one(uc,p,h,1) && p->threads[1].state==JF_WAITING,"contention parks the actual waiter");
    PCJitFreeThreadSnapshot saved=snapshot_waiter(uc,p,1);
    require(saved.waiting && saved.wait_count==1 && saved.wait_objects[0].type==JF_OBJECT_MUTANT &&
        saved.wait_objects[0].owner_thread_id==2 && saved.wait_objects[0].recursion==2 &&
        !saved.wait_objects[0].abandoned && !saved.wait_objects[0].target_thread_id,
        "mutex snapshot identifies actual owner and recursion without inventing a wait target");
    p->current_thread=0;
    require(invoke_mutant(uc,p,0x20,h,UINT64_MAX-1,0,0,0)==NT_ACCESS_VIOLATION && o->recursion==2,"invalid previous-count output never unlocks");
    require(!invoke_mutant(uc,p,0x20,h,STACK+288,0,0,0) && !uc_mem_read(uc,STACK+288,&count,4) && count==-1 &&
        o->recursion==1 && p->threads[1].state==JF_WAITING,"first release preserves inner ownership");
    require(!invoke_mutant(uc,p,0x20,h,0,0,0,0) && o->owner_tid==3 && o->recursion==1 && p->threads[1].state==JF_RUNNABLE,
        "last release transfers ownership to parked waiter");
    uint64_t status=99;require(!uc_context_reg_read(p->threads[1].context,UC_X86_REG_RAX,&status) && !status,"woken waiter receives actual successful wait result");
    p->current_thread=2;
    require(!wait_one(uc,p,h,1) && p->threads[2].state==JF_WAITING,"second contender parks");
    p->current_thread=1;
    require(!invoke_mutant(uc,p,0x53,UINT64_MAX-1,42,0,0,0) && o->abandoned && !o->recursion,"terminating owner abandons every owned mutex");
    require(kernel_wake_waiters(uc,p) && p->threads[2].state==JF_RUNNABLE && o->owner_tid==4 && !o->abandoned,
        "abandoned object acquired by next real waiter");
    require(!uc_context_reg_read(p->threads[2].context,UC_X86_REG_RAX,&status) && status==0x80,"abandonment reported instead of ordinary success");
    p->current_thread=2;require(!invoke_mutant(uc,p,0x20,h,0,0,0,0),"release acquired abandoned object");
    p->current_thread=0;require(!wait_one(uc,p,h,0),"original thread reacquires");
    p->threads[1].state=JF_RUNNABLE;p->current_thread=1;
    require(!wait_one(uc,p,h,1),"waiter references object independently of public handle");
    p->current_thread=0;unsigned index=(unsigned)(o-p->objects);
    require(!invoke_mutant(uc,p,0x0f,h,0,0,0,0),"close public handle while waiter retains object");
    saved=snapshot_waiter(uc,p,1);
    require(saved.wait_count==1 && !saved.wait_objects[0].handle_open &&
        saved.wait_objects[0].owner_thread_id==2 && saved.wait_objects[0].recursion==1,
        "closed public handle does not erase retained mutex ownership in snapshot");
    uint64_t other=create(uc,p,0,0x1f0001);
    require(kernel_object(p,other)!=o && !kernel_object(p,h),"closed waiting slot is not reused and stale handle rejects");
    require(!invoke_mutant(uc,p,0x53,UINT64_MAX-1,0,0,0,0) && kernel_wake_waiters(uc,p) && p->threads[1].state==JF_RUNNABLE,
        "closed-handle owner exit still wakes wait reference");
    p->threads[0].state=JF_RUNNABLE;p->current_thread=0;
    uint64_t retained=create(uc,p,0,0x1f0001);
    require(kernel_object(p,retained)!=&p->objects[index],"new owner retains closed mutex even after its wait completes");
    p->current_thread=1;
    require(!invoke_mutant(uc,p,0x53,UINT64_MAX-1,0,0,0,0),"closed acquired mutex releases final owner reference at thread exit");
    p->current_thread=0;
    uint64_t replacement=create(uc,p,0,0x1f0001);
    require(kernel_object(p,replacement)==&p->objects[index] && replacement!=h,"released closed slot reuses generation without resurrecting handle");
    require(invoke_mutant(uc,p,0x20,h,0,0,0,0)==NT_INVALID_HANDLE,"old generation cannot release replacement");
    uint64_t no_wait=create(uc,p,0,1),no_query=create(uc,p,0,0x100000);
    require(wait_one(uc,p,no_wait,0)==0xc0000022U,"wait enforces SYNCHRONIZE access");
    require(invoke_mutant(uc,p,0xc5,no_query,0,STACK+256,8,0)==0xc0000022U,"query enforces MUTANT_QUERY_STATE access");
    uint64_t event=kernel_new_object(p,JF_OBJECT_AUTO_EVENT,0,1),handles[2]={replacement,event};
    require(kernel_wait(uc,p,handles,2,1,STACK+128,0)==NT_TIMEOUT && !kernel_object(p,replacement)->recursion,
        "unsatisfied wait-all does not consume a ready mutex");
    kernel_object(p,event)->value=1;kernel_object(p,replacement)->abandoned=1;
    handles[0]=event;handles[1]=replacement;
    require(!kernel_object(p,replacement)->recursion && kernel_wait(uc,p,handles,2,1,STACK+128,0)==0x80 &&
        kernel_object(p,replacement)->owner_tid==2 && !kernel_object(p,event)->value,"atomic wait-all acquisition reports abandonment");
    o=kernel_object(p,replacement);o->recursion=INT32_MAX;
    require(wait_one(uc,p,replacement,0)==0xc0000191U && o->recursion==INT32_MAX,"recursion limit cannot wrap");
    o->recursion=1;
    require(invoke_mutant(uc,p,0xc5,replacement,1,STACK+256,8,0)==0xc0000003U &&
        invoke_mutant(uc,p,0xc5,replacement,0,STACK+256,7,0)==0xc0000004U,"unsupported query class and incorrect size rejected");
    require(invoke_mutant(uc,p,0xc5,replacement,0,UINT64_MAX-2,8,0)==NT_ACCESS_VIOLATION &&
        invoke_mutant(uc,p,0xc5,replacement,0,STACK+256,8,STACK+257)==NT_INVALID_PARAMETER,"query pointer overflow and overlapping outputs reject");
    unsigned before=p->object_count;
    require(invoke_mutant(uc,p,0x7e,UINT64_MAX,0x1f0001,0,0,0)==NT_ACCESS_VIOLATION && p->object_count==before,"bad handle output cannot create a hidden object");
    uint64_t attributes[6]={48,0,STACK+512,0x80,0,0};require(!uc_mem_write(uc,STACK+384,attributes,sizeof(attributes)),"stage explicitly unsupported named object");
    require(invoke_mutant(uc,p,0x7e,STACK,0x1f0001,STACK+384,0,0)==NT_NOT_IMPLEMENTED && p->object_count==before,
        "named object is not silently converted into isolated unnamed object");
    uint64_t generic=create(uc,p,0,0x10000000);require(kernel_object(p,generic)->maximum==0x1f0001,"generic all maps to actual mutex access bits");
    for(unsigned i=0;i<3;i++)uc_context_free(p->threads[i].context);
    require(!uc_close(uc),"release test CPU");free(p);
    printf("{\"passed\":true,\"checks\":%u,\"unnamedRecursiveMutex\":true,\"namedMutex\":false,\"gtaVTested\":false}\n",checks);
    return 0;
}
