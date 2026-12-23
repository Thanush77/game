#include <stdint.h>
__declspec(dllimport) __attribute__((noreturn)) void ExitProcess(unsigned);
#ifndef DIV_HIGH
#define DIV_HIGH 0
#endif
#ifndef DIVISOR
#define DIVISOR 1
#endif
__attribute__((noreturn)) void DivideMain(void) {
    uint64_t low=UINT64_MAX-31,high=DIV_HIGH;
    __asm__ volatile("divq %%rcx" : "+a"(low),"+d"(high) : "c"((uint64_t)DIVISOR) : "cc");
    ExitProcess((low==UINT64_MAX-31 && high==0) ? 0:1);
}
