// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeGuestMemory.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#define TEB UINT64_C(0x72000000)
int32_t NtQueryPerformanceCounter(int64_t *v,int64_t *f) { *v=1;if(f)*f=10000000;return 0; }
int32_t NtQuerySystemTime(int64_t *v) { *v=1;return 0; }
static uint64_t call(PCJitFreeGuestMemory *m,uint32_t f,uint64_t x,uint64_t n,uint64_t flags) {
    uint64_t a[4]={x,n,flags,4},r=0;assert(!pc_jf_memory_call(m,f,a,&r));return r;
}
int main(int argc,char **argv) {
    assert(argc==2);unsigned capacity=(unsigned)strtoul(argv[1],NULL,10);
    assert(capacity>=256 && capacity<=16384);
    uc_engine *uc=NULL;assert(!uc_open(UC_ARCH_X86,UC_MODE_64,&uc));assert(!uc_mem_map(uc,TEB,4096,3));
    PCJitFreeResult result={0};PCJitFreeGuestMemory *m=pc_jf_memory_create(uc,TEB,64*1024*1024,&result);assert(m);
    uint64_t *bases=calloc(capacity,sizeof(*bases));assert(bases);
    for(unsigned i=0;i<capacity;i++) { bases[i]=call(m,PC_JF_VIRTUAL_ALLOC,0,4096,0x3000);assert(bases[i]); }
    assert(!call(m,PC_JF_VIRTUAL_ALLOC,0,4096,0x3000));
    assert(result.memory_allocation_failures==1 && result.last_allocation_error==8 &&
        result.reserved_bytes_at_allocation_failure==(uint64_t)capacity*4096);
    uint64_t marker=UINT64_C(0x123456789abcdef0),value=0;
    assert(!uc_mem_write(uc,bases[0],&marker,8));
    assert(call(m,PC_JF_VIRTUAL_FREE,bases[capacity/2],0,0x8000));
    bases[capacity/2]=call(m,PC_JF_VIRTUAL_ALLOC,0,4096,0x3000);assert(bases[capacity/2]);
    assert(!uc_mem_read(uc,bases[0],&value,8) && value==marker);
    for(unsigned i=0;i<capacity;i++) assert(call(m,PC_JF_VIRTUAL_FREE,bases[i],0,0x8000));
    free(bases);pc_jf_memory_destroy(m);assert(!result.outstanding_guest_reserved_bytes);assert(!uc_close(uc));
    printf("{\"passed\":true,\"reservationCapacity\":%u,\"byteBudgetUnchanged\":true,\"slotReuse\":true,\"liveBytesPreserved\":true,\"cleanup\":true}\n",capacity);
    return 0;
}
