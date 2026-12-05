// SPDX-License-Identifier: GPL-2.0-or-later
// Directly exercise the internal address planner, including unsorted engine
// inventories. Real VM allocation/cleanup is covered by the capacity fixture.
#include "../RuntimeDeviceProbe/JitFreeGuestMemory.c"
#include <assert.h>
#include <stdio.h>
int32_t NtQueryPerformanceCounter(int64_t *v,int64_t *f){*v=1;if(f)*f=10000000;return 0;}
int32_t NtQuerySystemTime(int64_t *v){*v=1;return 0;}
static uint32_t seed=0x17b2c941;
static uint32_t random32(void){seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;}
static uint64_t original(const uc_mem_region *r,uint32_t count,uint64_t requested,size_t length){
    uint64_t candidate=requested?requested:FIRST_ADDRESS;
    for(uint32_t attempt=0;attempt<=count;attempt++){
        if(candidate>=ADDRESS_END || length>ADDRESS_END-candidate)return 0;
        uint64_t bumped=candidate;
        for(uint32_t i=0;i<count;i++)if(candidate<=r[i].end && r[i].begin<candidate+length){
            if(requested || r[i].end>ADDRESS_END-GRANULARITY)return 0;
            uint64_t next=(r[i].end+GRANULARITY)&~(GRANULARITY-1);if(next>bumped)bumped=next;
        }
        if(bumped==candidate)return candidate;candidate=bumped;
    }
    return candidate;
}
int main(void){
    unsigned checks=0;
    for(unsigned trial=0;trial<3000;trial++){
        uc_mem_region r[64],copy[64];uint32_t n=random32()%64;
        for(unsigned i=0;i<n;i++){
            uint64_t start=FIRST_ADDRESS+(random32()%80)*GRANULARITY;
            if(trial%11==0)start=ADDRESS_END-(random32()%80+1)*GRANULARITY;
            r[i]=(uc_mem_region){start,start+(random32()%40+1)*PAGE-1,3};
        }
        uint64_t request=trial%3==0 ? FIRST_ADDRESS+(random32()%100)*GRANULARITY : 0;
        if(trial%13==0)request=ADDRESS_END-(random32()%10)*GRANULARITY;
        size_t length=(random32()%100+1)*PAGE;
        memcpy(copy,r,n*sizeof(*r));
        assert(choose_base_from_regions(copy,n,request,length)==original(r,n,request,length));checks++;
    }
    uc_mem_region near_end={ADDRESS_END-PAGE,UINT64_MAX,3};
    assert(!choose_base_from_regions(&near_end,1,ADDRESS_END-PAGE,PAGE));checks++;
    assert(choose_base_from_regions(NULL,0,0,PAGE)==FIRST_ADDRESS);checks++;
    printf("{\"passed\":true,\"placementChecks\":%u,\"unsortedAndOverlappingInventories\":true,\"firstFitPreserved\":true}\n",checks);
    return 0;
}
