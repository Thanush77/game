/* SPDX-License-Identifier: LGPL-2.1-or-later
 * iOS ARM64 corrections to the reused Darwin config.h, which was generated on
 * an Intel Mac. Force-included after it.
 */
#ifndef PCG_WINE_IOS_CONFIG_H
#define PCG_WINE_IOS_CONFIG_H

/* ARM64 has split instruction/data caches. Without this, NtFlushInstructionCache
 * is a no-op and FEX executes stale instructions from code it just wrote
 * through the RW alias (observed on iPhone: STATUS_ILLEGAL_INSTRUCTION at a
 * 64-byte-aligned PC in the JIT pool). The iOS SDK exports no __clear_cache,
 * so route it to the public libkern API this fork already uses for image copies. */
#if defined(__aarch64__) && defined(__APPLE__) && !defined(HAVE___CLEAR_CACHE)
#include <stddef.h>
#include <libkern/OSCacheControl.h>
#define HAVE___CLEAR_CACHE 1
static inline void pcg_ios_clear_cache(char *begin, char *end)
{
    if (end > begin) sys_icache_invalidate(begin, (size_t)(end - begin));
}
#define __clear_cache(begin, end) pcg_ios_clear_cache((char *)(begin), (char *)(end))
#endif

#endif
