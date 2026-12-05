/* Independent physical Intel RIP-relative dword XADD with EBX. */
#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
#ifndef __x86_64__
#error Intel oracle required
#endif
volatile uint32_t jsnow_xadd_target;
int main(void) {
    puts("{\"architecture\":\"x86_64\",\"cases\":[");
    uint32_t random=0x721a953c;
    for(unsigned i=0;i<512;i++) {
        random=random*1664525U+1013904223U;uint32_t value=random;
        random=random*1664525U+1013904223U;uint32_t source=random;
        if(i<64) {
            const uint32_t edges[]={0,1,15,16,0x7fffffff,0x80000000,0xfffffffe,0xffffffff};
            value=edges[i/8];source=edges[i%8];
        }
        jsnow_xadd_target=value;uint64_t rbx=UINT64_C(0xfedcba9800000000)|source;
        uint64_t initial=0x202|((i*37U)&0x8d5),before,after;
        __asm__ volatile("pushq %[initial];popfq;pushfq;popq %[before];lock xaddl %%ebx,_jsnow_xadd_target(%%rip);pushfq;popq %[after]"
            : "+b"(rbx), "+m"(jsnow_xadd_target), [before]"=&r"(before),[after]"=&r"(after)
            : [initial]"r"(initial) : "memory","cc");
        printf("%s{\"memory\":%" PRIu32 ",\"source\":%" PRIu32 ",\"beforeFlags\":%" PRIu64
               ",\"afterMemory\":%" PRIu32 ",\"afterRbx\":%" PRIu64 ",\"afterFlags\":%" PRIu64 "}",
               i?",\n":"",value,source,before,jsnow_xadd_target,rbx,after);
    }
    puts("],\"caseCount\":512}");return 0;
}
