// SPDX-License-Identifier: GPL-2.0-or-later
// Copied-memory foundation qualified by 189 instrumented-provider checks.
// Native host integration, real SM50 parsing and graphics remain pending.
#ifndef PC_WK_SHADER_SNAPSHOTS_H
#define PC_WK_SHADER_SNAPSHOTS_H
#include "JitFreeShaderBridge.h"
typedef struct {
    uint64_t address;
    size_t bytes;
    const uint8_t *data;
} PCWKShaderInput;
typedef struct { uint64_t address; size_t bytes; } PCWKShaderOutput;
typedef struct PCWKShaderSnapshots PCWKShaderSnapshots;
// Exact op-specific shapes, authoritative reflection counts/handle ownership,
// guest RW permissions and host sequence/state MUST be checked by the caller.
// Every output's complete prior value must be present in declared inputs.
PCWKShaderSnapshots *pc_wk_shader_snapshots_create(
    const PCWKShaderInput *, size_t, const PCWKShaderOutput *, size_t);
PCJitFreeMetalGuestMemory pc_wk_shader_snapshots_memory(PCWKShaderSnapshots *);
// Call once after common bridge returns. Failure restores all private prior
// bytes, so no sequential common write leaks into a partially updated reply.
void pc_wk_shader_snapshots_finish(PCWKShaderSnapshots *, int32_t, uint32_t);
// Only valid AFTER finish, until destroy. Borrowed HOST storage for encoding;
// never a native/guest pointer published to Windows. written is actual prefix.
int pc_wk_shader_snapshots_output(const PCWKShaderSnapshots *, size_t,
    const uint8_t **data, size_t *capacity, size_t *written);
void pc_wk_shader_snapshots_destroy(PCWKShaderSnapshots *);
#endif
