// SPDX-License-Identifier: GPL-2.0-or-later
// Monotonic microseconds since boot, including time asleep (the same meaning
// as Darwin's CLOCK_MONOTONIC). CLOCK_MONOTONIC itself is derived from
// gettimeofday and the boot time on every call (~2% of interpreter time in
// the iPhone profile); mach_continuous_time is a direct counter read.
// Every deadline that is compared across files must use this one clock.
#ifndef PC_JIT_FREE_FAST_CLOCK_H
#define PC_JIT_FREE_FAST_CLOCK_H
#include <mach/mach_time.h>
#include <stdint.h>
#include <stdatomic.h>
static inline uint64_t pc_jf_monotonic_us(void) {
    // Publish both fields together. Concurrent initialization of a plain
    // struct is a C data race even when each thread writes identical values.
    static _Atomic uint64_t ratio;
    uint64_t packed=atomic_load_explicit(&ratio,memory_order_relaxed);
    if(!packed) {
        mach_timebase_info_data_t base;
        if(mach_timebase_info(&base) || !base.denom || !base.numer)return 0;
        packed=((uint64_t)base.numer<<32)|base.denom;
        atomic_store_explicit(&ratio,packed,memory_order_relaxed);
    }
    uint32_t numer=(uint32_t)(packed>>32),denom=(uint32_t)packed;
    uint64_t ticks=mach_continuous_time();
    // Split to avoid overflow of ticks*numer for long uptimes.
    return (ticks/denom*numer+ticks%denom*numer/denom)/1000;
}
#endif
