// SPDX-License-Identifier: MIT
// Original host implementation of the compiler's cache-invalidation ABI.
// Uses the public Apple API; does not allocate executable memory or alter
// page permissions. Device cache-coherency testing remains necessary.
#include <cstdint>
#include <libkern/OSCacheControl.h>

extern "C" void __clear_cache(void *begin, void *end) {
    const auto first = reinterpret_cast<uintptr_t>(begin);
    const auto last = reinterpret_cast<uintptr_t>(end);
    if (last < first) __builtin_trap();
    sys_icache_invalidate(begin, last - first);
}
