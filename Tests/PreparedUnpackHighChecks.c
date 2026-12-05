/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Generated instruction semantics against Intel, not a GTA execution. */
#include "PreparedPE.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#if defined(__x86_64__)
#include <xmmintrin.h>
#endif
#include "UnpackHighForms.inc"

static uint64_t random_word(uint64_t *s) {
    *s^=*s<<13;*s^=*s>>7;*s^=*s<<17;return *s;
}

int main(void) {
    unsigned cases=0,aliases=0;uint64_t seed=UINT64_C(0xa81bb634173594ac);
    static const uint32_t special[]={0,0x80000000,0x7f800000,0xff800000,
        0x7fc00001,0x7f800001,1,0x007fffff,0x3f800000,0xffffffff};
    for(unsigned dst=0;dst<8;dst++)for(unsigned src=0;src<8;src++)for(unsigned n=0;n<80;n++) {
        JNPreparedCPU cpu={0},expected;
        for(unsigned r=0;r<16;r++) {
            cpu.reg[r]=random_word(&seed);
            for(unsigned lane=0;lane<4;lane++) {
                uint32_t value=n<40?special[(n+lane+r)%10]:(uint32_t)random_word(&seed);
                memcpy(cpu.xmm[r]+4*lane,&value,4);
            }
        }
        cpu.flags=(uint32_t)random_word(&seed);cpu.ip=UINT64_C(0x140001000);
        expected=cpu;
        uint8_t result[16];
        memcpy(result,cpu.xmm[dst]+8,4);memcpy(result+4,cpu.xmm[src]+8,4);
        memcpy(result+8,cpu.xmm[dst]+12,4);memcpy(result+12,cpu.xmm[src]+12,4);
#if defined(__x86_64__)
        unsigned saved=_mm_getcsr(),wanted=0x1f80U|((n&1)?0x8040U:0U);
        _mm_setcsr(wanted);
        uint8_t hardware[16];uint64_t before,after;
        __asm__ volatile("pushfq;popq %0;movdqu %3,%%xmm0;movdqu %4,%%xmm1;"
                         "unpckhps %%xmm1,%%xmm0;movdqu %%xmm0,%2;pushfq;popq %1"
            : "=&r"(before),"=&r"(after),"=m"(hardware)
            : "m"(cpu.xmm[dst]),"m"(cpu.xmm[src]) : "xmm0","xmm1","memory","cc");
        assert(before==after);assert(!memcmp(hardware,result,16));assert(_mm_getcsr()==wanted);
        assert(forms[dst*8+src](&cpu));assert(_mm_getcsr()==wanted);_mm_setcsr(saved);
#else
        assert(forms[dst*8+src](&cpu));
#endif
        memcpy(expected.xmm[dst],result,16);
        assert(!memcmp(&expected,&cpu,sizeof(cpu)));
        cases++;aliases+=dst==src;
    }
    printf("{\"stateCases\":%u,\"aliasCases\":%u,\"intelHardwareOracle\":%s,"
           "\"registersFlagsMemoryAndOtherVectorsUnchanged\":true,\"gameplay\":false}\n",cases,aliases,
#if defined(__x86_64__)
           "true"
#else
           "false"
#endif
    );
}
