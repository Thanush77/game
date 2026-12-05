/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Owned PE for the STATIC unlocked BTR dword [RCX+0x18],15 candidate.
 * Build/run only after the actual reached requirement and emitted subset qualify.
 * BTR_VALUE with bit 15 clear/set covers both old-bit CF outcomes.
 * BTR_READONLY=1 selects a read-only operand; BTR_ADDRESS selects a guest
 * address such as zero or the truncated stack tail. Those cases must stop
 * before ExitProcess, including when the selected bit is already clear.
 * No original GTA execution or newly supported encoding follows from this file.
 */
#include <stdint.h>
__declspec(dllimport) __attribute__((noreturn)) void ExitProcess(unsigned);
#ifndef BTR_VALUE
#define BTR_VALUE UINT32_C(0x5a3402c7)
#endif
#ifndef BTR_ADDRESS
#if defined(BTR_READONLY) && BTR_READONLY
static const volatile uint32_t value=BTR_VALUE;
#else
static volatile uint32_t value=BTR_VALUE;
#endif
#endif

__attribute__((noreturn)) void BitResetMain(void) {
    unsigned char carry;
#ifdef BTR_ADDRESS
    uintptr_t address=(uintptr_t)BTR_ADDRESS;
#else
    uintptr_t address=(uintptr_t)&value;
#endif
    __asm__ volatile("btrl $15,24(%%rcx);setc %0"
        : "=&q"(carry) : "c"(address-24) : "cc","memory");
#if defined(BTR_ADDRESS) || (defined(BTR_READONLY) && BTR_READONLY)
    (void)carry;
    ExitProcess(1);
#else
    ExitProcess(carry==(((uint32_t)BTR_VALUE>>15)&1U)
        && value==((uint32_t)BTR_VALUE&~UINT32_C(0x8000)) ? 0:1);
#endif
}
