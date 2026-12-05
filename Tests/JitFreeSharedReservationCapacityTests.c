// SPDX-License-Identifier: GPL-2.0-or-later
// Reproduce metadata exhaustion independently of byte or live OS pressure.
#include "JitFreeGuestMemory.h"
#ifdef PC_BLINK_DIRECT_BACKING
#include "BlinkUnicornAdapter.h"
#endif
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define TEB UINT64_C(0x72000000)
int main(int argc,char **argv) {
    assert(argc==2);unsigned capacity=(unsigned)strtoul(argv[1],NULL,10);
    assert(capacity>=256 && capacity<=16384);
    uc_engine *uc=NULL;assert(!uc_open(UC_ARCH_X86,UC_MODE_64,&uc));
#ifdef PC_BLINK_DIRECT_BACKING
    assert(!uc_blink_enable_direct_backing(uc));
#endif
    assert(!uc_mem_map(uc,TEB,4096,3));
    uint32_t last_error=0x76543210;assert(!uc_mem_write(uc,TEB+0x68,&last_error,4));
    PCJitFreeResult result={0};
    PCJitFreeGuestMemory *m=pc_jf_memory_create(uc,TEB,128*1024*1024,&result);assert(m);
    assert(result.reservation_slot_limit==capacity);
    // A real PRIVATE reservation shares the metadata table with GPU views.
    uint64_t args[4]={0,4096,0x3000,4},private_base=0;
    assert(!pc_jf_memory_call(m,PC_JF_VIRTUAL_ALLOC,args,&private_base) && private_base);
    void *storage=NULL;assert(!posix_memalign(&storage,4096,(size_t)capacity*4096+16384));
    memset(storage,0,(size_t)capacity*4096+16384);
    uint64_t *bases=calloc(capacity,sizeof(*bases));assert(bases);
    for(unsigned i=0;i<capacity-1;i++)
        assert(!pc_jf_memory_map_shared(m,(char *)storage+i*4096,4096,bases+i));
    assert(result.peak_guest_reservation_count==capacity);
    uint64_t rejected=0xfeed;
    assert(pc_jf_memory_map_shared(m,(char *)storage+(size_t)capacity*4096,16384,&rejected)==UC_ERR_NOMEM);
    assert(rejected==0xfeed && result.shared_mapping_failures==1 &&
        result.last_shared_mapping_stage==PC_JF_SHARED_MAP_SLOTS &&
        result.last_shared_reservation_count==capacity && result.shared_reservation_slot_failures==1 &&
        result.shared_reserved_bytes_at_failure==(uint64_t)capacity*4096);
    // Freeing one shared slot admits a new view without increasing byte budget.
    unsigned middle=(capacity-1)/2;
    assert(!pc_jf_memory_unmap_shared(m,bases[middle],4096));
    assert(!pc_jf_memory_map_shared(m,(char *)storage+middle*4096,4096,bases+middle));
    assert(result.peak_guest_reservation_count==capacity);
    uint64_t marker=UINT64_C(0x8877665544332211),readback=0;
    assert(!uc_mem_write(uc,bases[0],&marker,8));
    assert(!uc_mem_read(uc,bases[0],&readback,8) && readback==marker);
    assert(!uc_mem_read(uc,TEB+0x68,&last_error,4) && last_error==0x76543210);
    for(unsigned i=0;i<capacity-1;i++)assert(!pc_jf_memory_unmap_shared(m,bases[i],4096));
    uint64_t freed=0;args[0]=private_base;args[1]=0;args[2]=0x8000;
    assert(!pc_jf_memory_call(m,PC_JF_VIRTUAL_FREE,args,&freed) && freed);
    pc_jf_memory_destroy(m);assert(!result.outstanding_guest_reserved_bytes);
    assert(!uc_close(uc));free(bases);free(storage);
    // Byte admission remains independent of metadata capacity.
    assert(!uc_open(UC_ARCH_X86,UC_MODE_64,&uc));
#ifdef PC_BLINK_DIRECT_BACKING
    assert(!uc_blink_enable_direct_backing(uc));
#endif
    assert(!uc_mem_map(uc,TEB,4096,3));
    memset(&result,0,sizeof(result));m=pc_jf_memory_create(uc,TEB,4096,&result);assert(m);
    assert(!posix_memalign(&storage,4096,8192));memset(storage,0,8192);
    uint64_t base=0;assert(!pc_jf_memory_map_shared(m,storage,4096,&base));rejected=0xfeed;
    assert(pc_jf_memory_map_shared(m,(char *)storage+4096,4096,&rejected)==UC_ERR_NOMEM && rejected==0xfeed);
    assert(result.last_shared_mapping_stage==PC_JF_SHARED_MAP_BYTES &&
        result.last_shared_reservation_count==1 && !result.shared_reservation_slot_failures);
    assert(!pc_jf_memory_unmap_shared(m,base,4096));pc_jf_memory_destroy(m);assert(!uc_close(uc));free(storage);
    printf("{\"passed\":true,\"reservationCapacity\":%u,\"sharedAndPrivateTable\":true,\"slotAndByteFailureDistinguished\":true,\"byteBudgetUnchanged\":true,\"slotReuse\":true,\"lastErrorPreserved\":true,\"cleanup\":true}\n",capacity);
    return 0;
}
