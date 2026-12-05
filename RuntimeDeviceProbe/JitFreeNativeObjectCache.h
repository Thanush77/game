// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_JIT_FREE_NATIVE_OBJECT_CACHE_H
#define PC_JIT_FREE_NATIVE_OBJECT_CACHE_H
#include <stddef.h>
#include <stdint.h>

typedef struct PCJitFreeNativeObjectCache PCJitFreeNativeObjectCache;
typedef struct {
    void *context;
    void (*retain)(void *, uint64_t);
    void (*release)(void *, uint64_t);
} PCJitFreeNativeObjectOwnership;
typedef struct {
    uint64_t hits, misses, insertions, evictions, live_entries, retained_objects;
} PCJitFreeNativeObjectCacheStats;

// Only immutable native factory results. Keys contain normalized descriptor
// bytes and native identities; retaining dependencies prevents identity reuse.
// A hit returns a new +1 factory lease. A miss transfers nothing.
PCJitFreeNativeObjectCache *pc_jf_native_cache_create(unsigned capacity, PCJitFreeNativeObjectOwnership);
uint64_t pc_jf_native_cache_get(PCJitFreeNativeObjectCache *, const void *key, size_t bytes);
int pc_jf_native_cache_put(PCJitFreeNativeObjectCache *, const void *key, size_t bytes,
                         uint64_t object, const uint64_t *dependencies, unsigned count);
void pc_jf_native_cache_stats(PCJitFreeNativeObjectCache *, PCJitFreeNativeObjectCacheStats *);
void pc_jf_native_cache_destroy(PCJitFreeNativeObjectCache *);
// Optional iOS provider telemetry. No native object identity is exposed here.
void pc_jf_metal_ios_cache_stats(PCJitFreeNativeObjectCacheStats *functions,
    PCJitFreeNativeObjectCacheStats *pipelines, uint64_t *function_factory_us, uint64_t *pipeline_factory_us);
#endif
