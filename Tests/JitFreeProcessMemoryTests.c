// SPDX-License-Identifier: GPL-2.0-or-later
#include "../RuntimeDeviceProbe/JitFreeModuleBridge.c"
#include <stdio.h>
static unsigned checks;
static void need(int ok,const char *why) { checks++;if(!ok) { fprintf(stderr,"VM counters: %s\n",why);exit(1); } }
static PCJitFreeProcess *new_process(PCJitFreeResult *result,unsigned pid) {
    PCJitFreeProcess *o=calloc(1,sizeof(*o));need(o && !uc_open(UC_ARCH_X86,UC_MODE_64,&o->uc),"own CPU/address space");
    need(!uc_mem_map(o->uc,STACK,STACK_BYTES,UC_PROT_ALL) && !uc_mem_map(o->uc,TEB,TEB_BYTES,UC_PROT_ALL),"map real private bootstrap storage");
    o->process=(Process){.result=result,.process_id=pid,.thread_start_thunk=1,.thread_count=1};
    o->process.memory=pc_jf_memory_create(o->uc,TEB,16*1024*1024,result);need(o->process.memory!=NULL,"private reservation owner");return o;
}
static void drop(PCJitFreeProcess *o) { pc_jf_memory_destroy(o->process.memory);uc_close(o->uc);free(o); }
static uint32_t query(PCJitFreeProcess *o,uint64_t handle,uint32_t bytes,uint64_t out,uint64_t length) {
    uint64_t a[11]={handle,3,out,bytes,length};uint32_t status=99;
    need(kernel_nt_call(o->uc,&o->process,0x19,a,&status),"actual class3 NT dispatch");return status;
}
static void counters(PCJitFreeProcess *o,uint64_t handle,uint64_t out[12]) {
    need(!query(o,handle,96,STACK,STACK+256),"VM_COUNTERS_EX success");
    need(!uc_mem_read(o->uc,STACK,out,96),"read exact packed counters");
    uint32_t size=0;need(!uc_mem_read(o->uc,STACK+256,&size,4) && size==96,"EX return length");
}
static uint64_t memory(PCJitFreeProcess *o,uint32_t fn,uint64_t a0,uint64_t a1,uint64_t a2,uint64_t a3) {
    uint64_t a[4]={a0,a1,a2,a3},r=0;need(!pc_jf_memory_call(o->process.memory,fn,a,&r),"real VM mutation");return r;
}
int main(void) {
    PCJitFreeResult result={0};PCJitFreeProcess *o=new_process(&result,1);uint64_t a[12],b[12];
    counters(o,UINT64_MAX,a);uint64_t baseline=STACK_BYTES+TEB_BYTES;
    need(a[1]==baseline && a[4]==baseline && a[9]==baseline && a[11]==baseline,"initial counters describe only this VM");
    uint64_t reserve=memory(o,PC_JF_VIRTUAL_ALLOC,0,65536,0x2000,4);need(reserve!=0,"reserve without commit");
    counters(o,UINT64_MAX,b);need(b[1]==a[1]+65536 && b[4]==a[4] && b[11]==a[11],"reservation is not committed working set");
    need(memory(o,PC_JF_VIRTUAL_ALLOC,reserve,8192,0x1000,1)==reserve,"commit even PAGE_NOACCESS backing");
    counters(o,UINT64_MAX,b);need(b[4]==a[4]+8192 && b[11]==a[11]+8192 && b[9]==b[11],"committed inaccessible pages still consume private backing");
    need(memory(o,PC_JF_VIRTUAL_FREE,reserve,4096,0x4000,0)==1,"decommit one page");
    counters(o,UINT64_MAX,b);need(b[1]==a[1]+65536 && b[4]==a[4]+4096 && b[11]==a[11]+4096 && b[10]==a[11]+8192,
        "decommit lowers charge while reservation and observed peak remain");
    need(memory(o,PC_JF_VIRTUAL_FREE,reserve,0,0x8000,0)==1,"release reservation");counters(o,UINT64_MAX,b);
    need(b[1]==a[1] && b[4]==a[4] && b[11]==a[11] && b[0]==baseline+65536,"release restores live totals without losing observed high water");
    void *storage=NULL;need(!posix_memalign(&storage,4096,16384),"aligned native shared storage");memset(storage,0,16384);
    uint64_t shared=0;need(!pc_jf_memory_map_shared(o->process.memory,storage,16384,&shared),"map genuine borrowed data");
    counters(o,UINT64_MAX,b);need(b[1]==baseline+16384 && b[4]==baseline+16384 && b[11]==baseline,"shared commit is not private commit");
    need(!pc_jf_memory_unmap_shared(o->process.memory,shared,16384),"detach shared storage");free(storage);
    uint8_t canary[128];memset(canary,0xab,sizeof(canary));need(!uc_mem_write(o->uc,STACK,canary,sizeof(canary)),"legacy output canary");
    need(!query(o,UINT64_MAX,88,STACK,STACK+256) && !uc_mem_read(o->uc,STACK,canary,128) && canary[88]==0xab,"legacy88-byte output never writes EX field");
    need(query(o,UINT64_MAX,87,STACK,STACK+256)==0xc0000004U,"short size rejected");
    uint32_t length=0;need(!uc_mem_read(o->uc,STACK+256,&length,4) && length==96,"short query reports required extended size");
    memset(canary,0xab,sizeof(canary));uc_mem_write(o->uc,STACK,canary,sizeof(canary));
    need(query(o,UINT64_MAX,89,STACK,STACK+256)==0xc0000004U && !uc_mem_read(o->uc,STACK,canary,128) &&
        canary[89]==0xab,"Wine partial89-byte behavior stays within caller length");
    need(query(o,UINT64_MAX,120,STACK,STACK+256)==0xc0000004U && !uc_mem_read(o->uc,STACK,canary,128) &&
        canary[96]==0xab,"oversized query copies only known96-byte ABI");
    need(query(o,UINT64_MAX,96,UINT64_MAX-7,0)==NT_ACCESS_VIOLATION &&
        query(o,UINT64_MAX,96,STACK,UINT64_MAX)==NT_ACCESS_VIOLATION,"overflow and invalid return pointer reject");
    need(query(o,UINT64_MAX,96,STACK,STACK+4)==NT_INVALID_PARAMETER,"overlapping outputs reject");
    need(query(o,0,96,STACK,0)==NT_INVALID_HANDLE,"unknown process never gets host counters");
    uint64_t denied=kernel_new_object(&o->process,JF_OBJECT_PROCESS,0,0x10);
    need(query(o,denied,96,STACK,0)==0xc0000022U,"remote query requires process query rights");
    uint64_t wrong=kernel_new_object(&o->process,JF_OBJECT_MANUAL_EVENT,0,1);
    need(query(o,wrong,96,STACK,0)==0xc0000024U,"wrong object type rejected");
    PCJitFreeResult child_result={0};PCJitFreeProcess *child=new_process(&child_result,2);
    PCJitFreeSession *session=calloc(1,sizeof(*session));need(session!=NULL,"owned session");
    session->processes[0]=o;session->processes[1]=child;session->count=2;o->process.session=session;child->process.session=session;
    need(memory(child,PC_JF_VIRTUAL_ALLOC,0,65536,0x3000,4)!=0,"child private memory is independent");
    uint64_t h=kernel_new_object(&o->process,JF_OBJECT_PROCESS,0,0x1000);kernel_object(&o->process,h)->target_pid=2;
    uint64_t marker=0xdeadbeef;need(!uc_mem_write(child->uc,STACK,&marker,8),"child caller-output canary");
    counters(o,h,b);need(b[1]==baseline+65536 && b[11]==baseline+65536,"limited-query handle reports actual child VM");
    uint64_t readback=0;need(!uc_mem_read(child->uc,STACK,&readback,8) && readback==marker,"foreign query writes only caller memory");
    counters(o,UINT64_MAX,b);need(b[1]==baseline,"parent counters do not include child engine allocation");
    o->process.session=NULL;child->process.session=NULL;free(session);drop(child);
    need(!result.status && !result.engine_error && !child_result.status,"query never masks an engine fault");drop(o);
    printf("{\"passed\":true,\"checks\":%u,\"scope\":\"Actual owned guest VM reservation/commit/shared accounting and checked AMD64 ProcessVmCounters; not GTA startup\"}\n",checks);return 0;
}
