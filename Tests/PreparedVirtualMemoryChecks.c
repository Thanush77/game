#include <sys/mman.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>
static unsigned fail_map,live_maps,map_calls,unmap_calls;
static void *test_vm_map(void *address,size_t bytes,int protection,int flags,int fd,off_t offset) {
    assert(!address && protection==(PROT_READ|PROT_WRITE) && (flags&MAP_ANON) && !(flags&MAP_FIXED));
    map_calls++;
    if(fail_map)return MAP_FAILED;
    void *p=mmap(address,bytes,protection,flags,fd,offset);if(p!=MAP_FAILED)live_maps++;return p;
}
static int test_vm_unmap(void *address,size_t bytes) {
    assert(address && bytes && live_maps);unmap_calls++;
    int result=munmap(address,bytes);if(!result)live_maps--;return result;
}
#define mmap test_vm_map
#define munmap test_vm_unmap
#include "PreparedPE.c"
#undef mmap
#undef munmap
static JNPreparedSession *make(void) {
    int status=-1;JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&status);
    assert(s && !status);return s;
}
static JNPreparedMemoryRegion query(JNPreparedCPU *cpu,uint64_t address) {
    JNPreparedMemoryRegion q={0};assert(jn_prepared_query_memory(cpu,address,&q));return q;
}
static uint64_t allocate(JNPreparedCPU *cpu,uint64_t base,uint64_t size,unsigned kind,unsigned mode) {
    uint64_t value=0;assert(!jn_prepared_allocate_memory(cpu,base,size,kind,mode,&value));return value;
}
int main(void) {
    JNPreparedSession *s=make();JNPreparedCPU *cpu=&s->cpu;
    unsigned checks=0;uint32_t old=0;uint64_t out=0xfeed;
    uint64_t a=allocate(cpu,0,0x1d201000,0x3000,4);
    assert(a==JN_PREPARED_VM_BASE && !(a&65535));checks++;
    JNPreparedMemoryRegion q=query(cpu,a+17);
    assert(q.base==a && q.allocation==a && q.bytes==0x1d201000 && q.initial==4 && q.state==0x1000 && q.protection==4 && q.type==0x20000);checks++;
    const uint64_t offsets[]={0,4095,4096,0x1d1fffff,0x1d200000,0x1d200fff};
    for(unsigned i=0;i<6;i++) {
        uint8_t *p=jn_prepared_memory(cpu,a+offsets[i],1,1);assert(p && !*p);*p=(uint8_t)(i+20);checks++;
    }
    assert(!jn_prepared_protect_memory(cpu,a+0x1d200000,4096,1,&old) && old==4);checks++;
    assert(!jn_prepared_memory(cpu,a+0x1d200000,1,0) && !jn_prepared_memory(cpu,a+0x1d200fff,1,1));checks++;
    assert(!jn_prepared_memory(cpu,a+0x1d1fffff,2,0) && *jn_prepared_memory(cpu,a+0x1d1fffff,1,0)==23);checks++;
    q=query(cpu,a+0x1d200fff);assert(q.bytes==4096 && q.protection==1 && q.initial==4);checks++;
    assert(!jn_prepared_protect_memory(cpu,a+0x1d200000,4096,4,&old) && old==1 && *jn_prepared_memory(cpu,a+0x1d200fff,1,0)==25);checks++;
    assert(jn_prepared_allocate_memory(cpu,a,4096,0x2000,4,&out)==487 && out==0xfeed);checks++;
    assert(jn_prepared_allocate_memory(cpu,0,JN_PREPARED_VM_LIMIT,0x3000,4,&out)==8 && out==0xfeed);checks++;
    assert(jn_prepared_allocate_memory(cpu,UINT64_MAX,2,0x3000,4,&out)==87 && out==0xfeed);checks++;
    assert(jn_prepared_allocate_memory(cpu,0,UINT64_MAX,0x3000,4,&out)==87);checks++;
    assert(jn_prepared_allocate_memory(cpu,0,0,0x3000,4,&out)==87);checks++;
    assert(jn_prepared_allocate_memory(cpu,0,4096,0x203000,4,&out)==50);checks++;
    assert(jn_prepared_allocate_memory(cpu,0,4096,0x3000,0x40,&out)==50);checks++;
    assert(jn_prepared_free_memory(cpu,a,4096,0x4000)==50 && query(cpu,a).protection==4);checks++;
    assert(jn_prepared_free_memory(cpu,a,1,0x8000)==87 && jn_prepared_free_memory(cpu,a+4096,0,0x8000)==487);checks++;
    assert(!jn_prepared_free_memory(cpu,a,0,0x8000) && !live_maps);checks++;
    assert(!jn_prepared_memory(cpu,a,1,0) && query(cpu,a).state==0x10000);checks++;
    uint64_t b=allocate(cpu,a+3,65534,0x2000,2);
    assert(b==a && query(cpu,b).bytes==69632 && query(cpu,b).initial==2 && !query(cpu,b).protection);checks++;
    assert(!jn_prepared_memory(cpu,b,1,0));checks++;
    assert(allocate(cpu,b+4097,1,0x1000,4)==b+4096 && !*jn_prepared_memory(cpu,b+4097,1,0));checks++;
    *jn_prepared_memory(cpu,b+4097,1,1)=59;
    assert(allocate(cpu,b+4097,1,0x1000,4)==b+4096 && *jn_prepared_memory(cpu,b+4097,1,0)==59);checks++;
    old=0xfeed;assert(jn_prepared_protect_memory(cpu,b+4095,2,2,&old)==487 && old==0xfeed && query(cpu,b+4096).protection==4);checks++;
    assert(jn_prepared_allocate_memory(cpu,b,8192,0x1000,2,&out)==50 && query(cpu,b).state==0x2000);checks++;
    assert(allocate(cpu,b+12288,4096,0x1000,2)==b+12288);checks++;
    assert(jn_prepared_memory(cpu,b+12288,1,0) && !jn_prepared_memory(cpu,b+12288,1,1));checks++;
    /* Different 4KiB subpages of the same 16KiB span retain their independent
     * state/content. These operations may not issue subpage host map calls. */
    unsigned maps=map_calls,unmaps=unmap_calls;
    assert(!jn_prepared_protect_memory(cpu,b+4096,4096,1,&old) && old==4);
    assert(!jn_prepared_memory(cpu,b+4096,1,0) && jn_prepared_memory(cpu,b+12288,1,0));
    assert(!jn_prepared_protect_memory(cpu,b+4096,4096,4,&old) && *jn_prepared_memory(cpu,b+4097,1,0)==59);
    assert(map_calls==maps && unmap_calls==unmaps);checks++;
    uint64_t c=allocate(cpu,a+131072,4096,0x3000,4);
    old=0xfeed;assert(jn_prepared_protect_memory(cpu,b+65536,131072,2,&old)==487 && old==0xfeed && query(cpu,c).protection==4);checks++;
    JNPreparedSession *other=make();assert(!jn_prepared_memory(&other->cpu,b+4097,1,0));
    uint64_t same=allocate(&other->cpu,0,8192,0x3000,4);assert(same==b && !*jn_prepared_memory(&other->cpu,b+4097,1,0));
    jn_prepared_session_destroy(other);checks++;
    JNPreparedCallback entry={jn_prepared_entry,{0}};int status=-1;
    JNPreparedSession *worker=jn_prepared_worker_create(s,&entry,&status);assert(worker && !status);
    assert(jn_prepared_memory(&worker->cpu,b+4097,1,0)==jn_prepared_memory(cpu,b+4097,1,0));
    assert(!jn_prepared_protect_memory(&worker->cpu,b+4096,4096,2,&old) && !jn_prepared_memory(cpu,b+4097,1,1));checks++;
    /* Root release does not destroy the process's allocations while a worker
     * still owns the process; the last session performs complete cleanup. */
    jn_prepared_session_destroy(s);assert(*jn_prepared_memory(&worker->cpu,b+4097,1,0)==59);checks++;
    jn_prepared_session_cancel(worker);assert(!jn_prepared_session_release(worker) && !live_maps);checks++;
    s=make();cpu=&s->cpu;fail_map=1;
    assert(jn_prepared_allocate_memory(cpu,0,4096,0x3000,4,&out)==8 && out==0xfeed && !live_maps);
    assert(cpu->context->process->virtual_bytes==0 && query(cpu,a).state==0x10000);fail_map=0;checks++;
    uint64_t addresses[JN_PREPARED_VM_ALLOCATIONS];
    for(unsigned i=0;i<JN_PREPARED_VM_ALLOCATIONS;i++)addresses[i]=allocate(cpu,0,1,0x3000,4);
    assert(jn_prepared_allocate_memory(cpu,0,1,0x3000,4,&out)==8 && out==0xfeed);checks++;
    assert(!jn_prepared_free_memory(cpu,addresses[0],0,0x8000));
    assert(allocate(cpu,0,1,0x3000,4)==addresses[0]);checks++;
    jn_prepared_session_destroy(s);assert(!live_maps);checks++;
    printf("{\"checks\":%u,\"largeRequestBytes\":488640512,\"hostMappingsReleased\":true,\"gameExecuted\":false}\n",checks);
}
