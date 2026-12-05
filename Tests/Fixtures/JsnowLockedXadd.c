// SPDX-License-Identifier: GPL-3.0-or-later
#include <stdint.h>
__declspec(dllimport) __attribute__((noreturn)) void ExitProcess(unsigned);
#ifndef XADD_ADDRESS
static volatile uint32_t value=7;
#endif
__attribute__((noinline)) static uint32_t add(volatile uint32_t *p,uint32_t n) {
    register uint32_t source __asm__("eax")=n;
    register volatile uint32_t *pointer __asm__("rcx")=p;
    __asm__ volatile("lock xaddl %%eax,(%%rcx)" : "+a"(source),"+m"(*pointer) : "c"(pointer) : "memory","cc");
    return source;
}
__attribute__((noreturn)) void XaddMain(void) {
#ifdef XADD_ADDRESS
    (void)add((volatile uint32_t *)(uintptr_t)XADD_ADDRESS,0xffffffffU);
    ExitProcess(1);
#else
    uint32_t previous=add(&value,0xffffffffU);
    ExitProcess(previous==7&&value==6?0:1);
#endif
}
