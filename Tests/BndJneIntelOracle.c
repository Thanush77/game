/* Read-only Intel comparison: original encoding, both directions, no MPX. */
#include <assert.h>
#include <cpuid.h>
#include <stdint.h>
#include <stdio.h>
int main(void) {
    unsigned a,b,c,d;assert(__get_cpuid(1,&a,&b,&c,&d));
    assert((c&0x0c000000)==0x0c000000);
    __asm__ volatile("xgetbv" : "=a"(a),"=d"(d) : "c"(0));assert(!(a&0x18));
    unsigned cases=0;const unsigned bits[]={1,4,16,64,128,2048};
    for(unsigned f=0;f<64;f++) {
        uint64_t flags=0x202,after,result;
        for(unsigned n=0;n<6;n++)if(f&(1U<<n))flags|=bits[n];
        __asm__ volatile("pushq %[before]\n\tpopfq\n\t.byte 0xf2,0x75,0x12\n0:\t"
            "movq $0,%[result]\n\tjmp 2f\n\t.fill 18-(.-0b),1,0x90\n"
            "1:\tmovq $1,%[result]\n2:\tpushfq\n\tpopq %[after]"
            : [result] "=&r"(result),[after] "=&r"(after) : [before] "r"(flags) : "cc","memory");
        assert(result==!(flags&64) && !((after^flags)&0x8d5));cases++;

    }
    printf("{\"intelCases\":%u,\"hostMpxOsStateInactive\":true,\"usedAsGuestConfiguration\":false}\n",cases);
}
