// SPDX-License-Identifier: GPL-3.0-or-later
// Independent Intel execution of the exact reached LOCK XADD r/m32,EAX form.
#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
#ifndef __x86_64__
#error Intel oracle required
#endif
int main(void) {
    puts("{\"architecture\":\"x86_64\",\"cases\":[");
    uint32_t random=0x953ac721;
    for(unsigned i=0;i<512;i++) {
        random=random*1664525U+1013904223U;uint32_t value=random;
        random=random*1664525U+1013904223U;uint32_t source=random;
        if(i<64) {
            const uint32_t edges[]={0,1,15,16,0x7fffffff,0x80000000,0xfffffffe,0xffffffff};
            value=edges[i/8];source=edges[i%8];
        }
        uint32_t memory=value;uint64_t rax=UINT64_C(0xfedcba9800000000)|source;
        uint64_t initial=0x202|((i*37U)&0x8d5),before,after;
        __asm__ volatile("pushq %[initial];popfq;pushfq;popq %[before];lock xaddl %%eax,(%%rdx);pushfq;popq %[after]"
            : "+a"(rax), "+m"(memory), [before]"=&r"(before),[after]"=&r"(after)
            : "d"(&memory),[initial]"r"(initial) : "memory","cc");
        printf("%s{\"memory\":%" PRIu32 ",\"source\":%" PRIu32 ",\"beforeFlags\":%" PRIu64
               ",\"afterMemory\":%" PRIu32 ",\"afterRax\":%" PRIu64 ",\"afterFlags\":%" PRIu64 "}",
               i?",\n":"",value,source,before,memory,rax,after);
    }
    puts("],\"caseCount\":512}");return 0;
}
