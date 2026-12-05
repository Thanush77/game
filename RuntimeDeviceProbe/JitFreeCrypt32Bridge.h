// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_JIT_FREE_CRYPT32_BRIDGE_H
#define PC_JIT_FREE_CRYPT32_BRIDGE_H
#include "JitFreeMetalBridge.h"
#define PC_JF_CRYPT32_MODULE_TOKEN UINT64_C(0x4352595054000001)
typedef struct PCJitFreeCrypt32Bridge PCJitFreeCrypt32Bridge;
typedef struct {
    void *context;
    int32_t (*call)(void *,uint32_t,void *,size_t);
    // Replay an immutable snapshot of original Wine root certificates. The
    // original Unix enumerator consumes a global list; guest cursors are private.
    int32_t (*root)(void *,uint32_t,void *,uint32_t,uint32_t *);
} PCJitFreeCrypt32Provider;
typedef struct { uint32_t calls,native_calls,rejected_pointers,unsupported_calls,provider_failures,stores; } PCJitFreeCrypt32Stats;
// Serialized calls only. Native store pointers stay private; returned guest
// handles are unique across peers, cannot be replayed after close, and grant
// no access to native addresses. Providers outlive all their bridge peers.
PCJitFreeCrypt32Bridge *pc_jf_crypt32_create(const PCJitFreeCrypt32Provider *);
PCJitFreeCrypt32Bridge *pc_jf_crypt32_create_peer(const PCJitFreeCrypt32Bridge *);
void pc_jf_crypt32_destroy(PCJitFreeCrypt32Bridge *);
void pc_jf_crypt32_stats(const PCJitFreeCrypt32Bridge *,PCJitFreeCrypt32Stats *);
struct PCJitFreeProcess;
int32_t pc_jf_process_crypt32_stats(const struct PCJitFreeProcess *,PCJitFreeCrypt32Stats *);
int32_t pc_jf_crypt32_call(PCJitFreeCrypt32Bridge *,uint64_t,uint32_t,uint64_t,
    const PCJitFreeMetalGuestMemory *,uint32_t *);
PCJitFreeCrypt32Provider pc_jf_crypt32_ios_provider(void);
#endif
