// SPDX-License-Identifier: GPL-2.0-or-later
// Runs the unchanged pinned Wine advisory stub. No native power API is called.
#include <stdint.h>
#include <stdio.h>
typedef uint32_t EXECUTION_STATE, NTSTATUS;
#define WINAPI
#define ES_SYSTEM_REQUIRED 1u
#define ES_DISPLAY_REQUIRED 2u
#define ES_USER_PRESENT 4u
#define ES_CONTINUOUS 0x80000000u
#define STATUS_SUCCESS 0u
#define WARN(...) ((void)0)
#include "original-execution-state.inc"
int main(void)
{
    const uint32_t special[]={0x80000002,1,0,0x80000000,2,0x80000003,0x80000001,
        0x80000000,0,0xffffffff,0x7fffffff,0x80000000,0,3,4,0x40};
    uint32_t random=0x712389ab;
    puts("{\"scope\":\"Unchanged pinned Wine process-local execution-state advisory stub\",\"cases\":[");
    for(unsigned i=0;i<112;i++)
    {
        uint32_t next,previous=0xdeadbeef;
        if(i<sizeof(special)/sizeof(special[0]))next=special[i];
        else {random^=random<<13;random^=random>>17;random^=random<<5;next=random;}
        NTSTATUS status=NtSetThreadExecutionState(next,&previous);
        printf("%s{\"flags\":%u,\"previous\":%u,\"status\":%u}",i?",":"",next,previous,status);
    }
    puts("]}");
    return 0;
}
