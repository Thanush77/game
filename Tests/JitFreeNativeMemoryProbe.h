// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_JIT_FREE_NATIVE_MEMORY_PROBE_H
#define PC_JIT_FREE_NATIVE_MEMORY_PROBE_H
#include "JitFreePEImage.h"
#include <unicorn/unicorn.h>

// Isolated research candidate. Native code is compiled into the host; every
// guest address remains interpreter data. Only the exact original pure-AMD64
// NTDLL below is accepted, before its loader data is modified. No game routine,
// licensing path, generic native pointer or dynamically generated code is used.
#define PC_JF_NATIVE_MEMORY_MAX_BYTES (256U * 1024U)
// Existing indices remain stable for report consumers. The last two entries
// are native, ABI-compatible Wine services, not CPU instruction shortcuts.
#define PC_JF_NATIVE_MEMORY_OPERATIONS 5U
typedef struct PCJitFreeNativeMemory PCJitFreeNativeMemory;
typedef struct {
    uint64_t calls[PC_JF_NATIVE_MEMORY_OPERATIONS];
    uint64_t bytes[PC_JF_NATIVE_MEMORY_OPERATIONS];
    // memcpy, memmove, memset, RtlCompareMemory, RtlCompareMemoryUlong
    uint64_t fallbacks, identity_fallbacks, range_fallbacks, size_fallbacks;
    uint64_t failures;
} PCJitFreeNativeMemoryStats;

PCJitFreeNativeMemory *pc_jf_native_memory_create(const PCJitFreePEImage *, size_t maximum_bytes);
// Copies only already-validated immutable original function identities and
// scratch capacity. Fresh scratch, hooks, counters and engine ownership;
// safe while the source is attached to a different serialized guest engine.
PCJitFreeNativeMemory *pc_jf_native_memory_create_peer(const PCJitFreeNativeMemory *);
// Call before executing this engine, after mapping the same original NTDLL.
// The interpreter must remain single-threaded/cooperatively scheduled while
// hooks run; concurrent guest mapping/protection mutation is unsupported.
uc_err pc_jf_native_memory_attach(PCJitFreeNativeMemory *, uc_engine *, uint64_t mapped_base);
// Engine identity only; safe after a rejected/partial attach. A caller must
// never detach another engine's live helper while cleaning up its own run.
int pc_jf_native_memory_attached_to(const PCJitFreeNativeMemory *, const uc_engine *);
// Must succeed before closing the engine or destroying the helper. Unexpected
// hook-removal failure retains the live helper to avoid a dangling callback.
uc_err pc_jf_native_memory_detach(PCJitFreeNativeMemory *);
void pc_jf_native_memory_stats(const PCJitFreeNativeMemory *, PCJitFreeNativeMemoryStats *);
struct PCJitFreeProcess;
// Available from a native-memory-enabled process bridge; borrowed diagnostics.
int32_t pc_jf_process_native_memory_stats(const struct PCJitFreeProcess *,PCJitFreeNativeMemoryStats *);
void pc_jf_native_memory_destroy(PCJitFreeNativeMemory *);
// Exposed for exact fall-through validation. Must be called at an accepted
// export's entry with the ordinary Win64 state. 1 = native ABI return;
// 0 = no guest changes, interpret original code; -1 = terminal backend failure.
int pc_jf_native_memory_try(PCJitFreeNativeMemory *, uc_engine *, uint64_t entry);

// Fast return sets RAX to the API result, pops one return address and updates
// RIP. All other registers/flags are untouched. Win64 volatile registers/flags
// are not promised to match incidental implementation-specific clobbers.
// Unsupported input/protection/large/modified-code cases do not modify guest
// CPU or memory. Source or destination overlapping the callee's checked stack
// frame, destination overlapping NTDLL code, and every overlapping memcpy
// input (including equal pointers) are left to the original interpreter.
#endif
