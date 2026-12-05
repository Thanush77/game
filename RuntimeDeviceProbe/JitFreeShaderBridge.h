// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_JIT_FREE_SHADER_BRIDGE_H
#define PC_JIT_FREE_SHADER_BRIDGE_H
#include "JitFreeMetalBridge.h"
typedef struct PCJitFreeShaderBridge PCJitFreeShaderBridge;
#ifndef PC_JF_SHADER_OBJECT_LIMIT
#define PC_JF_SHADER_OBJECT_LIMIT 1024
#endif
#if PC_JF_SHADER_OBJECT_LIMIT<1024 || PC_JF_SHADER_OBJECT_LIMIT>16384
#error Shader object table requires a bounded 1024..16384 capacity
#endif
typedef struct {
    uint32_t capacity,live_objects,peak_objects,object_capacity_failures;
    uint64_t live_bytes,peak_bytes;
} PCJitFreeShaderStats;
void pc_jf_shader_stats(const PCJitFreeShaderBridge *,PCJitFreeShaderStats *);
typedef struct { uint32_t constants,arguments; } PCJitFreeShaderArgumentCounts;
// Trusted native read-only parser metadata, not a guest operation or reflection
// mutator. Only a current bridge's actual SHADER owner published by successful
// initialize74 is accepted. Wrong-kind, peer, stale, null and unpublished
// rollback owners fail without changing *counts. Failed cleanup of a published
// owner preserves its counts for retry. No native pointer or native call escapes;
// callers serialize this query with bridge calls/cleanup and pass native storage.
uint32_t pc_jf_shader_argument_counts(const PCJitFreeShaderBridge *,uint64_t,
    PCJitFreeShaderArgumentCounts *counts);
// Separate C++ objects: these must NEVER use NSObject retain/release.
// Native provider uses the pinned 64-bit airconv_thunks.h ABI. Its nonzero
// status transfers no outputs; normal shader compiler failures use params.ret.
PCJitFreeShaderBridge *pc_jf_shader_create(const PCJitFreeMetalProvider *,
    const PCJitFreeMetalSharedMemory *);
size_t pc_jf_shader_argument_bytes(uint32_t);
int32_t pc_jf_shader_call(PCJitFreeShaderBridge *,uint32_t,uint64_t,
    const PCJitFreeMetalGuestMemory *,uint32_t *);
// Unmaps data before releasing native bitcode and snapshots. Failed cleanup
// preserves the owner for retry. No executable memory is allocated.
uint32_t pc_jf_shader_destroy(PCJitFreeShaderBridge **);
PCJitFreeMetalProvider pc_jf_shader_ios_provider(void);
#endif
