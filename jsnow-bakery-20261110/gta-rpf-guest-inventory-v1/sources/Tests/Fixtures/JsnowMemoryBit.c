#include <stdint.h>
__declspec(dllimport) __attribute__((noreturn)) void ExitProcess(unsigned);
#ifndef BT_VALUE
#define BT_VALUE 2
#endif
#ifndef BT_ADDRESS
static volatile const uint32_t value=BT_VALUE;
#endif
__attribute__((noreturn)) void BitMain(void) {
    unsigned char carry;
#ifdef BT_ADDRESS
    volatile uintptr_t pointer=BT_ADDRESS;
    __asm__ volatile("btl $1,%1;setc %0" : "=q"(carry) : "m"(*(const uint32_t *)pointer) : "cc");
    ExitProcess(1); // Invalid input must stop before this call.
#else
    __asm__ volatile("btl $33,%1;setc %0" : "=q"(carry) : "m"(value) : "cc");
    ExitProcess(carry==((BT_VALUE>>1)&1) && value==BT_VALUE ? 0:1);
#endif
}
