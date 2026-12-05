// SPDX-License-Identifier: GPL-2.0-or-later
// Real checked CPU mappings: reserve address space, touch only bounded pages.
#include "JitFreeGuestMemory.h"
#include "BlinkUnicornAdapter.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define TEB UINT64_C(0x72000000)
#define GIB UINT64_C(1073741824)
int32_t NtQueryPerformanceCounter(int64_t *v,int64_t *f) { *v=1;if(f)*f=10000000;return 0; }
int32_t NtQuerySystemTime(int64_t *v) { *v=1;return 0; }
static uint64_t call(PCJitFreeGuestMemory *m,uint32_t f,uint64_t a,uint64_t b,uint64_t c) {
    uint64_t args[4]={a,b,c,4},r=0;assert(!pc_jf_memory_call(m,f,args,&r));return r;
}
int main(void) {
    uc_engine *uc=NULL;assert(!uc_open(UC_ARCH_X86,UC_MODE_64,&uc));
    assert(!uc_blink_enable_direct_backing(uc));assert(!uc_mem_map(uc,TEB,4096,3));
    PCJitFreeResult result={0};
    assert(PC_JF_PRIVATE_MEMORY_MAX_BYTES==3*GIB);
    PCJitFreeGuestMemory *m=pc_jf_memory_create(uc,TEB,3*GIB,&result);assert(m);
    assert(!pc_jf_memory_create(uc,TEB,3*GIB+4096,&result));
    const uint64_t size=3*GIB-16384;
    uint64_t base=call(m,PC_JF_VIRTUAL_ALLOC,0,size,0x2000);assert(base);
    uint64_t page=base+2*GIB;assert(call(m,PC_JF_VIRTUAL_ALLOC,page,4096,0x1000)==page);
    uint64_t marker=UINT64_C(0x42abcdef12345678),observed=0;
    assert(!uc_mem_write(uc,page,&marker,8));assert(!uc_mem_read(uc,page,&observed,8) && observed==marker);
    void *storage=NULL;assert(!posix_memalign(&storage,16384,16384));memset(storage,0x5a,16384);
    uint64_t shared=0;assert(!pc_jf_memory_map_shared(m,storage,16384,&shared));
    assert(uc_blink_is_direct_backed(uc,shared,16384));
    assert(pc_jf_memory_access(m,shared,16384,3) && !pc_jf_memory_access(m,shared,1,4));
    uint32_t sentinel=0x1234abcd,last=0;assert(!uc_mem_write(uc,TEB+0x68,&sentinel,4));
    uint64_t rejected=0xfeed;assert(pc_jf_memory_map_shared(m,storage,16384,&rejected)==UC_ERR_NOMEM && rejected==0xfeed);
    assert(result.shared_mapping_failures==1 && result.last_shared_mapping_error==UC_ERR_NOMEM &&
        result.shared_reserved_bytes_at_failure==3*GIB && result.last_failed_shared_mapping_bytes==16384);
    assert(!uc_mem_read(uc,TEB+0x68,&last,4) && last==sentinel);
    assert(!uc_mem_read(uc,page,&observed,8) && observed==marker);
    assert(!pc_jf_memory_unmap_shared(m,shared,16384));
    assert(call(m,PC_JF_VIRTUAL_FREE,base,0,0x8000));
    pc_jf_memory_destroy(m);assert(!result.outstanding_guest_reserved_bytes);free(storage);
    // The aggregate cap also includes modules and externally owned data.
    const uint64_t aggregate=4*GIB-4096,at=UINT64_C(0x500000000);
    assert(!uc_mem_map(uc,at,aggregate,UC_PROT_NONE));
    assert(uc_mem_map(uc,at+aggregate,4096,UC_PROT_NONE)==UC_ERR_NOMEM);
    assert(!uc_mem_unmap(uc,at,aggregate));assert(!uc_mem_map(uc,at,4096,3));
    assert(!uc_mem_write(uc,at,&marker,8));assert(!uc_mem_read(uc,at,&observed,8) && observed==marker);
    assert(!uc_close(uc));
    puts("{\"passed\":true,\"privateReservationBytes\":3221225472,\"aggregateMappingBytes\":4294967296,\"largeReservationAndHighPageCommit\":true,\"exactBudgetEnforcement\":true,\"sharedFailurePreservesLastError\":true,\"liveBytesPreserved\":true,\"cleanupAndReuse\":true,\"gameplayQualified\":false}");
}
