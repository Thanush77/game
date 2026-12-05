// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_JIT_FREE_NATIVE_DIGEST_H
#define PC_JIT_FREE_NATIVE_DIGEST_H
#include "JitFreeMetalBridge.h"
#include <stddef.h>
#include <stdint.h>

// winemetal Unix call 141, WMTSha1Digest: appended after
// MTLHeap_newBufferAtOffset (140), because the slot number is the ABI. DXMT keys
// every shader on SHA-1 of its DXBC bytecode (d3d11_pipeline_cache.cpp
// CreateShader). Interpreted, that x64 hash was 3.5% of all guest instructions
// in the phone GTA profile. The digest is FIPS 180-4 SHA-1, the same value as
// DXMT's src/util/sha1, so shader cache keys do not change.
//
// Arguments: three little-endian uint64 values: input address, input bytes,
// and the address of the 20-byte output.
#define PC_JF_DIGEST_SHA1_CODE 141u
#define PC_JF_DIGEST_SHA1_ARGUMENT_BYTES 24u
// Bounds one synchronous native call. Larger inputs get STATUS_INSUFFICIENT_RESOURCES
// before any input byte is read, and the guest hashes them itself.
#define PC_JF_DIGEST_INPUT_LIMIT (16u*1024u*1024u)

typedef struct { uint64_t calls, bytes, failures; } PCJitFreeDigestStats;

// 24 for code 141, 0 for every other code.
size_t pc_jf_digest_argument_bytes(uint32_t code);
// Returns 0 with an NTSTATUS in *status, or a nonzero interpreter error from a
// guest-memory callback. Ranges are checked before any copy, and the output is
// written only once, after the whole input has been read. Every failure leaves
// guest memory unchanged. stats may be NULL.
int32_t pc_jf_digest_call(uint32_t code, uint64_t guest_arguments,
                          const PCJitFreeMetalGuestMemory *, uint32_t *status,
                          PCJitFreeDigestStats *stats);
// One-shot native SHA-1 of host memory.
void pc_jf_sha1(const void *data, size_t bytes, uint8_t digest[20]);
#endif
