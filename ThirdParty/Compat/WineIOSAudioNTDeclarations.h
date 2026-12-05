/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Native ARM64 NTDLL declarations missing from the candidate audio source.
 * These are functions implemented by Wine, not invented Apple API imports.
 * Kept independent of Wine COM headers used by the candidate's ABI mirrors.
 */
#ifndef PCG_WINE_IOS_AUDIO_NT_DECLARATIONS_H
#define PCG_WINE_IOS_AUDIO_NT_DECLARATIONS_H

#include <stdint.h>

#if !defined(__aarch64__) || !defined(WINE_UNIX_LIB)
#error This header describes only the native ARM64 Wine Unix ABI.
#endif

union _LARGE_INTEGER;
extern int32_t NtClose(void *handle);
extern int32_t NtWaitForSingleObject(void *handle, uint8_t alertable,
                                   const union _LARGE_INTEGER *timeout);

#endif
