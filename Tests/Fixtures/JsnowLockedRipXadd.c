#include <stdint.h>
__declspec(dllimport) __attribute__((noreturn)) void ExitProcess(unsigned);
volatile uint32_t JsnowRipXaddValue=7;
__attribute__((noinline)) uint32_t RipAdd(uint32_t n) {
    register uint32_t source __asm__("ebx")=n;
    __asm__ volatile("lock xaddl %%ebx,JsnowRipXaddValue(%%rip)" : "+b"(source),"+m"(JsnowRipXaddValue) : : "memory","cc");
    return source;
}
__attribute__((noreturn)) void RipXaddMain(void) {
    uint32_t previous=RipAdd(0xffffffffU);
    ExitProcess(previous==7 && JsnowRipXaddValue==6 ? 0:1);
}
