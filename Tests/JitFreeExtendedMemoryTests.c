// SPDX-License-Identifier: GPL-2.0-or-later
// Reproduce the observed reservation pressure with authored data allocations.
#include "JitFreeGuestMemory.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <inttypes.h>
static unsigned checks;
static void check(int v,const char *s){checks++;if(!v){fprintf(stderr,"extended memory: %s\n",s);exit(1);}}
static uint64_t call(PCJitFreeGuestMemory *m,uint32_t op,uint64_t base,uint64_t bytes,uint64_t flags,uint64_t protect){
    uint64_t a[4]={base,bytes,flags,protect},result=0;check(pc_jf_memory_call(m,op,a,&result)==UC_ERR_OK,"ordinary allocation API result");return result;
}
int main(void){
    check(PC_JF_PRIVATE_MEMORY_DEFAULT_BYTES==64ULL*1024*1024,"default budget preserved");
#ifdef PC_JF_LARGE_GAME_PRIVATE_BUDGET
    check(PC_JF_PRIVATE_MEMORY_MAX_BYTES==1536ULL*1024*1024,"explicit larger diagnostic build only");
#else
    check(PC_JF_PRIVATE_MEMORY_MAX_BYTES==768ULL*1024*1024,"explicit diagnostic build only");
#endif
    uc_engine *uc=NULL;check(uc_open(UC_ARCH_X86,UC_MODE_64,&uc)==UC_ERR_OK,"create interpreter");
    uint64_t teb=0x72000000;check(uc_mem_map(uc,teb,4096,3)==UC_ERR_OK,"independent TEB mapping");
    PCJitFreeResult r={0};PCJitFreeGuestMemory *m=pc_jf_memory_create(uc,teb,512ULL*1024*1024,&r);check(m!=NULL,"prior diagnostic owner");
    const uint64_t first_bytes=533688320,second_bytes=180359168;
    uint64_t first=call(m,PC_JF_VIRTUAL_ALLOC,0,first_bytes,0x2000,4);check(first!=0,"prior large reservation");
    check(!call(m,PC_JF_VIRTUAL_ALLOC,0,second_bytes,0x3000,4) && r.memory_allocation_failures==1 && r.last_allocation_error==8,"512MiB limit reproduces original failure");
    check(call(m,PC_JF_VIRTUAL_FREE,first,0,0x8000,0)==1,"prior reservation release");pc_jf_memory_destroy(m);memset(&r,0,sizeof(r));
    m=pc_jf_memory_create(uc,teb,PC_JF_PRIVATE_MEMORY_MAX_BYTES,&r);check(m!=NULL,"bounded extended diagnostic owner");
    first=call(m,PC_JF_VIRTUAL_ALLOC,0,first_bytes,0x2000,4);uint64_t second=call(m,PC_JF_VIRTUAL_ALLOC,0,second_bytes,0x3000,4);
    check(first && second && !r.memory_allocation_failures,"same two reservations succeed within explicit768MiB");
    check(r.peak_guest_reserved_bytes==first_bytes+second_bytes,"exact reservation accounting");
    check(call(m,PC_JF_VIRTUAL_ALLOC,second+second_bytes-4096,4096,0x1000,4)==second+second_bytes-4096,"last page commits independently");
    uint64_t value=42,read=0;check(uc_mem_write(uc,second+second_bytes-8,&value,8)==UC_ERR_OK && uc_mem_read(uc,second+second_bytes-8,&read,8)==UC_ERR_OK && read==42,"committed tail read/write");
    check(!pc_jf_memory_access(m,first,1,UC_PROT_READ) && pc_jf_memory_access(m,second,1,UC_PROT_READ),"commit state remains independent of reservation accounting");
    uint64_t over_remaining=PC_JF_PRIVATE_MEMORY_MAX_BYTES-first_bytes-second_bytes+4096;
    check(!call(m,PC_JF_VIRTUAL_ALLOC,0,over_remaining,0x2000,4) && r.memory_allocation_failures==1,"extended cap still enforced");
    check(call(m,PC_JF_VIRTUAL_FREE,first,0,0x8000,0)==1 && call(m,PC_JF_VIRTUAL_FREE,second,0,0x8000,0)==1,"all large reservations independently released");
#ifdef PC_JF_LARGE_GAME_PRIVATE_BUDGET
    uint64_t large[3],size=500ULL*1024*1024;
    for(unsigned i=0;i<3;i++){large[i]=call(m,PC_JF_VIRTUAL_ALLOC,0,size,0x2000,4);check(large[i]!=0,"large reservations share bounded aggregate address budget");}
    check(r.peak_guest_reserved_bytes==1500ULL*1024*1024,"real1.5GiB interpreted reservation accounting");
    check(!call(m,PC_JF_VIRTUAL_ALLOC,0,37ULL*1024*1024,0x2000,4),"large private cap still rejects overflow");
    for(unsigned i=0;i<3;i++)check(call(m,PC_JF_VIRTUAL_FREE,large[i],0,0x8000,0)==1,"large private reservation independently released");
#endif
    pc_jf_memory_destroy(m);check(!r.outstanding_guest_reserved_bytes,"cleanup accounting");check(uc_close(uc)==UC_ERR_OK,"interpreter cleanup");
    printf("{\"scope\":\"Authored reservation reproduction; not GTA startup\",\"passed\":true,\"checks\":%u,\"reservedBytes\":%" PRIu64 "}\n",checks,first_bytes+second_bytes);return 0;
}
