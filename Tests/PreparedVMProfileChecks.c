#include <sys/mman.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>
static unsigned fail_map,live_maps,map_calls;
static void *profile_map(void *address,size_t bytes,int protection,int flags,int fd,off_t offset) {
    assert(!address && protection==(PROT_READ|PROT_WRITE) && (flags&MAP_ANON) && !(flags&MAP_FIXED));map_calls++;
    if(fail_map)return MAP_FAILED;
    void *p=mmap(address,bytes,protection,flags,fd,offset);if(p!=MAP_FAILED)live_maps++;return p;
}
static int profile_unmap(void *address,size_t bytes) {
    assert(address && bytes && live_maps);int result=munmap(address,bytes);if(!result)live_maps--;return result;
}
#define mmap profile_map
#define munmap profile_unmap
#include "PreparedPE.c"
#undef mmap
#undef munmap
static JNPreparedSession *make(void) {
    int status=-1;JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&status);
    assert(s && !status);return s;
}
int main(void) {
    JNPreparedSession *s=make();JNPreparedCPU *cpu=&s->cpu;uint32_t old=0;unsigned checks=0;
    const uint64_t sizes[]={0x1d201000,0x801000,0x69000,0x10001000,0x69000,0x10001000};
    const uint64_t addresses[]={0x3000000000,0x301d210000,0x301da20000,0x301da90000,0x302daa0000,0x302db10000};
    for(unsigned i=0;i<6;i++) {
        uint64_t out=0;assert(!jn_prepared_allocate_memory(cpu,0,sizes[i],0x3000,4,&out) && out==addresses[i]);
        assert(!jn_prepared_protect_memory(cpu,out+sizes[i]-4096,4096,1,&old) && old==4);
        assert(!jn_prepared_memory(cpu,out+sizes[i]-4096,1,0));checks++;
    }
    assert(cpu->context->process->virtual_bytes==UINT64_C(0x3dad6000) && live_maps==6);
    uint64_t out=0xfeed;unsigned maps=map_calls;uint32_t error=jn_prepared_allocate_memory(cpu,0,0xac01000,0x3000,4,&out);
#if defined(JN_PREPARED_MAC_STARTUP_VM_2G)
    assert(JN_PREPARED_VM_LIMIT==UINT64_C(0x80000000) && !error && out==UINT64_C(0x303db20000));
    assert(map_calls==maps+1 && live_maps==7 && cpu->context->process->virtual_bytes==UINT64_C(0x486d7000));
    uint8_t *first=jn_prepared_memory(cpu,out,1,1),*last=jn_prepared_memory(cpu,out+0xac00000-1,1,1);assert(first && last && !*first && !*last);
    *first=0x39;*last=0x94;assert(!jn_prepared_protect_memory(cpu,out+0xac00000,4096,1,&old) && old==4);
    assert(!jn_prepared_memory(cpu,out+0xac00000,1,0));
    assert(*jn_prepared_memory(cpu,out,1,0)==0x39 && *jn_prepared_memory(cpu,out+0xac00000-1,1,0)==0x94);
    assert(!jn_prepared_free_memory(cpu,out,0,0x8000) && cpu->context->process->virtual_bytes==UINT64_C(0x3dad6000));
    assert(!jn_prepared_memory(cpu,out,1,0) && live_maps==6);checks+=4;
#else
    assert(JN_PREPARED_VM_LIMIT==UINT64_C(0x40000000) && error==8 && out==0xfeed);
    assert(map_calls==maps && live_maps==6 && cpu->context->process->virtual_bytes==UINT64_C(0x3dad6000));checks++;
#endif
    out=0xfeed;maps=map_calls;uint64_t used=cpu->context->process->virtual_bytes;
    assert(jn_prepared_allocate_memory(cpu,0,JN_PREPARED_VM_LIMIT,0x3000,4,&out)==8 && out==0xfeed && map_calls==maps);
    assert(cpu->context->process->virtual_bytes==used && live_maps==6);checks++;
    fail_map=1;
    assert(jn_prepared_allocate_memory(cpu,0,4096,0x3000,4,&out)==8 && out==0xfeed);
    assert(cpu->context->process->virtual_bytes==used && live_maps==6);fail_map=0;checks++;
    assert(jn_prepared_allocate_memory(cpu,0,4096,0x3000,0x40,&out)==50 && out==0xfeed);
    assert(!jn_prepared_memory(cpu,0x18,4,1));checks++;
    for(unsigned i=0;i<6;i++)assert(!jn_prepared_memory(cpu,addresses[i]+sizes[i]-4096,1,0));checks++;
    jn_prepared_session_destroy(s);assert(!live_maps);checks++;
    printf("{\"checks\":%u,\"vmLimit\":%llu,\"originalSixAllocationSizesAndGuards\":true,\"reachedAllocationPolicyChecked\":true,\"quotaAndHostFailuresAtomic\":true,\"nonExecutableAndNullAccessRetained\":true,\"allHostMappingsReleased\":true,\"gameExecuted\":false}\n",checks,(unsigned long long)JN_PREPARED_VM_LIMIT);
}
