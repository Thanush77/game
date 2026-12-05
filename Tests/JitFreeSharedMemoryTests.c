// SPDX-License-Identifier: GPL-2.0-or-later
// Real interpreter loads/stores against externally owned shared data storage.
#include "JitFreeGuestMemory.h"
#ifdef PC_BLINK_DIRECT_BACKING
#include "BlinkUnicornAdapter.h"
#endif
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define TEB UINT64_C(0x72000000)
#define CODE UINT64_C(0x74000000)
static unsigned checks;
static void check(int ok,const char *why) {
    checks++;if(!ok){fprintf(stderr,"shared memory: %s\n",why);exit(1);}
}
static uint64_t call(PCJitFreeGuestMemory *m,uint32_t op,uint64_t a,uint64_t b,uint64_t c,uint64_t d) {
    uint64_t args[4]={a,b,c,d},result=0;
    check(!pc_jf_memory_call(m,op,args,&result),"memory API transport");return result;
}
int main(void) {
    uc_engine *uc=NULL;PCJitFreeResult result={0};
    check(!uc_open(UC_ARCH_X86,UC_MODE_64,&uc),"open interpreter");
#ifdef PC_BLINK_DIRECT_BACKING
    check(!uc_blink_enable_direct_backing(uc),"enable direct data pages");
#endif
    check(!uc_mem_map(uc,TEB,4096,3) && !uc_mem_map(uc,CODE,4096,7),"fixture data and interpreted code");
    PCJitFreeGuestMemory *m=pc_jf_memory_create(uc,TEB,32768,&result);check(m!=NULL,"process memory owner");
    void *storage=NULL;check(!posix_memalign(&storage,16384,16384),"aligned external storage");
    memset(storage,0xa7,16384);uint64_t address=0xfeed,other=0xbeef;
    check(pc_jf_memory_map_shared(m,(char *)storage+1,4096,&address)==UC_ERR_ARG && address==0xfeed,"unaligned storage rejected transactionally");
    check(pc_jf_memory_map_shared(m,storage,4095,&address)==UC_ERR_ARG && address==0xfeed,"partial page rejected");
    check(!pc_jf_memory_map_shared(m,storage,16384,&address) && address!=(uint64_t)(uintptr_t)storage,"distinct guest mapping allocated");
#ifdef PC_BLINK_DIRECT_BACKING
    check(uc_blink_is_direct_backed(uc,address,16384) && !uc_blink_is_direct_backed(uc,TEB,4096),"real shared data with no mirror");
#endif
    PCJitFreeMemoryRegion region;uint64_t next;
    check(pc_jf_memory_query_region(m,address,&region,&next)==1 && region.type==0x40000 &&
          region.state==0x1000 && region.protect==4 && region.region_size==16384,"VirtualQuery describes shared mapped data");
    check(pc_jf_memory_access(m,address,16384,3) && !pc_jf_memory_access(m,address,1,4),"guest storage is RW and non-executable");
    uint64_t gpu_value=UINT64_C(0x123456789abcdef0),observed=0;
    memcpy((char *)storage+8,&gpu_value,8);
    uint8_t program[]={0x48,0xbb,0,0,0,0,0,0,0,0,0xc7,0x03,0x78,0x56,0x34,0x12,0x48,0x8b,0x43,0x08};
    memcpy(program+2,&address,8);
    check(!uc_mem_write(uc,CODE,program,sizeof(program)),"load original authored x86 instructions");
    check(!uc_emu_start(uc,CODE,CODE+sizeof(program),1000000,3),"execute real interpreter store and load");
    check(!uc_reg_read(uc,UC_X86_REG_RAX,&observed) && observed==gpu_value,"guest instruction observes external completed write");
    uint32_t cpu_value=0;memcpy(&cpu_value,storage,4);
    check(cpu_value==0x12345678,"native storage observes interpreted CPU store");
    check(!call(m,PC_JF_VIRTUAL_FREE,address,0,0x8000,0),"guest cannot free provider-owned memory");
    check(!call(m,PC_JF_VIRTUAL_FREE,address,4096,0x4000,0),"guest cannot decommit provider-owned memory");
    check(!call(m,PC_JF_VIRTUAL_PROTECT,address,4096,64,TEB),"guest cannot turn shared data into executable pages");
    check(!call(m,PC_JF_VIRTUAL_ALLOC,address,4096,0x1000,4),"guest cannot recommit provider reservation");
    uint64_t private_address=call(m,PC_JF_VIRTUAL_ALLOC,0,4096,0x3000,4);
    check(private_address && (private_address<address || private_address>=address+16384),"private allocator respects shared mapping");
    void *second=NULL;check(!posix_memalign(&second,16384,16384),"second external storage");
    check(pc_jf_memory_map_shared(m,second,16384,&other)==UC_ERR_NOMEM && other==0xbeef,"shared and private maps use one process budget");
    check(result.shared_mapping_failures==1 && result.last_shared_mapping_error==UC_ERR_NOMEM &&
        result.last_failed_shared_mapping_bytes==16384 && result.shared_reserved_bytes_at_failure==20480,
        "shared-map budget failure recorded separately from Windows allocation failures");
    check(pc_jf_memory_unmap_shared(m,address,4096)==UC_ERR_ARG,"partial owner unmap rejected");
    check(!pc_jf_memory_unmap_shared(m,address,16384),"owner detaches mapping");
    check(!pc_jf_memory_access(m,address,1,1) && uc_mem_read(uc,address,&observed,8)==UC_ERR_READ_UNMAPPED,"retired guest pointer inaccessible");
    check(cpu_value==0x12345678 && *(uint32_t *)storage==cpu_value,"unmap preserves caller-owned storage");
    check(!pc_jf_memory_map_shared(m,second,16384,&other),"unmap returns reservation budget");
    check(!pc_jf_memory_unmap_shared(m,other,16384),"second mapping detached");
    check(call(m,PC_JF_VIRTUAL_FREE,private_address,0,0x8000,0)==1,"private ownership still works");
    pc_jf_memory_destroy(m);check(!uc_close(uc),"close interpreter before external storage freed");
    free(storage);free(second);
#ifdef PC_BLINK_DIRECT_BACKING
    check(!uc_open(UC_ARCH_X86,UC_MODE_64,&uc) && !uc_mem_map(uc,TEB,4096,3),"mirror-only fixture");
    m=pc_jf_memory_create(uc,TEB,16384,&result);check(m!=NULL,"mirror process owner");
    check(!posix_memalign(&storage,16384,16384),"mirror storage");memset(storage,0,16384);address=0xfeed;
    check(pc_jf_memory_map_shared(m,storage,16384,&address)==UC_ERR_ARG && address==0xfeed,
          "shared GPU mapping cannot silently use a stale mirror");
    check(!uc_blink_is_direct_backed(uc,0x300000000ULL,16384) &&
          pc_jf_memory_query_region(m,0x300000000ULL,&region,&next)==0,"rejected mirror leaves no reservation");
    pc_jf_memory_destroy(m);check(!uc_close(uc),"close mirror fixture");free(storage);
#endif
    printf("{\"passed\":true,\"checks\":%u,\"scope\":\"Real interpreter shared-buffer address/CPU coherence, ownership, budget and teardown; not GPU or GTA proof\"}\n",checks);
    return 0;
}
