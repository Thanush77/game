/* SPDX-License-Identifier: GPL-3.0-or-later */
#include <stdint.h>
__declspec(dllimport) __attribute__((noreturn)) void ExitProcess(unsigned);
#ifndef ARITHMETIC_SCENARIO
#define ARITHMETIC_SCENARIO 0
#endif
__attribute__((noreturn)) void ArithmeticMain(void) {
    uint64_t low=UINT64_C(0xcafefeed00003fb0),high=UINT64_C(0x1234567800000000);
    uint32_t divisor=16;
    uint64_t quotient=1019,remainder=0;
#if ARITHMETIC_SCENARIO==1
    low=UINT64_C(0xcafefeedfffffff7);high=UINT64_MAX;divisor=4;
    quotient=UINT32_MAX-1;remainder=UINT32_MAX;
#elif ARITHMETIC_SCENARIO==2
    low=9;divisor=UINT32_MAX-3;quotient=UINT32_MAX-1;remainder=1;
#elif ARITHMETIC_SCENARIO==3
    low=UINT64_C(0xcafefeedfffffff7);high=UINT64_MAX;divisor=UINT32_MAX-3;
    quotient=2;remainder=UINT32_MAX;
#elif ARITHMETIC_SCENARIO==4
    low=0x7fffffff;divisor=1;quotient=0x7fffffff;
#elif ARITHMETIC_SCENARIO==5
    low=0x80000000;high=UINT64_MAX;divisor=UINT32_MAX;
#elif ARITHMETIC_SCENARIO==6
    divisor=0;
#elif ARITHMETIC_SCENARIO==7
    low=0;high=UINT64_C(0x1234567880000000);divisor=UINT32_MAX;
#endif
    __asm__ volatile("idivl %%ecx" : "+a"(low),"+d"(high) : "c"(divisor) : "cc");
    uint64_t source=0x1d1fffe0,index=UINT64_MAX;unsigned char zero;
#if ARITHMETIC_SCENARIO==8
    source=0;
#endif
    __asm__ volatile("bsrq %2,%0; sete %1" : "+r"(index),"=qm"(zero) : "r"(source) : "cc");
#if ARITHMETIC_SCENARIO==8
    ExitProcess(low==quotient && high==remainder && zero==1 ? 0:1);
#else
    ExitProcess(low==quotient && high==remainder && zero==0 && index==28 ? 0:1);
#endif
}
