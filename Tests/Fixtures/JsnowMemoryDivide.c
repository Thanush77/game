/* SPDX-License-Identifier: GPL-3.0-or-later */
#include <stdint.h>
__declspec(dllimport) __attribute__((noreturn)) void ExitProcess(unsigned);
#ifndef DIV_HIGH
#define DIV_HIGH 0
#endif
#ifndef DIVISOR
#define DIVISOR 8192
#endif
static const volatile uint64_t divisor=DIVISOR;
__attribute__((noreturn)) void DivideMain(void) {
    uint64_t low=268435456,high=DIV_HIGH;
    __asm__ volatile("divq 488(%%rbx)" : "+a"(low),"+d"(high)
                     : "b"((uint64_t)&divisor-488) : "cc","memory");
    ExitProcess((low==32768 && high==0) ? 0:1);
}
