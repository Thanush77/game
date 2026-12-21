/* Read XCR0 only; never execute XSETBV or borrow this state for a guest. */
#include <assert.h>
#include <cpuid.h>
#include <stdint.h>
#include <stdio.h>
int main(void) {
    unsigned a,b,c,d;assert(__get_cpuid(1,&a,&b,&c,&d));
    assert((c&((1U<<26)|(1U<<27)))==((1U<<26)|(1U<<27)));
    const uint64_t mask=UINT64_C(0x8d5);uint64_t baseline=0;unsigned cases=0;
    const unsigned bits[]={1,4,16,64,128,2048};
    for(unsigned f=0;f<64;f++)for(unsigned high=0;high<2;high++) {
        uint64_t flags=0x202;
        for(unsigned n=0;n<6;n++)if(f&(1U<<n))flags|=bits[n];
        uint64_t ra=UINT64_C(0xdeadbeef00000000),rd=UINT64_C(0xfeedface00000000);
        uint64_t rc=high ? UINT64_C(0xabcdef0000000000):0,after;
        __asm__ volatile("pushq %[before]\n\tpopfq\n\txgetbv\n\tpushfq\n\tpopq %[after]"
            : "+a"(ra),"+d"(rd),"+c"(rc),[after] "=r"(after)
            : [before] "r"(flags) : "cc","memory");
        assert(!(ra>>32) && !(rd>>32) && ((after^flags)&mask)==0);
        assert(rc==(high ? UINT64_C(0xabcdef0000000000):0));
        uint64_t value=(rd<<32)|ra;if(!cases)baseline=value;assert(value==baseline);cases++;
    }
    printf("{\"intelReadOnlyCases\":%u,\"observedHostXcr0\":\"0x%llx\",\"usedAsGuestConfiguration\":false}\n",cases,(unsigned long long)baseline);
}
