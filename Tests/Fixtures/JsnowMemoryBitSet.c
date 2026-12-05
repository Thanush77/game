/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Owned PE for the exact unlocked BTS dword [RBX+0x18],15 encoding.
 * Build/run only after the reached requirement and emitted subset qualify.
 * BTS_VALUE=0 and BTS_VALUE=0x8000 cover clear/set old bits.
 * BTS_READONLY=1 selects a read-only operand; BTS_ADDRESS selects a guest
 * address such as zero or the truncated stack tail. Those cases must stop
 * before ExitProcess, never report success from a read-only BT substitute.
 */
#include <stdint.h>
__declspec(dllimport) __attribute__((noreturn)) void ExitProcess(unsigned);
#ifndef BTS_VALUE
#define BTS_VALUE 0
#endif
#ifndef BTS_ADDRESS
#if defined(BTS_READONLY) && BTS_READONLY
static const volatile uint32_t value=BTS_VALUE;
#else
static volatile uint32_t value=BTS_VALUE;
#endif
#endif

__attribute__((noreturn)) void BitSetMain(void) {
    unsigned char carry;
#ifdef BTS_ADDRESS
    uintptr_t address=(uintptr_t)BTS_ADDRESS;
#else
    uintptr_t address=(uintptr_t)&value;
#endif
    __asm__ volatile("btsl $15,24(%%rbx);setc %0"
        : "=&q"(carry) : "b"(address-24) : "cc","memory");
#if defined(BTS_ADDRESS) || (defined(BTS_READONLY) && BTS_READONLY)
    (void)carry;
    ExitProcess(1);
#else
    ExitProcess(carry==(((uint32_t)BTS_VALUE>>15)&1U)
        && value==((uint32_t)BTS_VALUE|0x8000U) ? 0:1);
#endif
}
