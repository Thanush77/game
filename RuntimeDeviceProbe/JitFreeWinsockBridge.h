// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_JIT_FREE_WINSOCK_BRIDGE_H
#define PC_JIT_FREE_WINSOCK_BRIDGE_H
#include "JitFreeMetalBridge.h"
#define PC_JF_WINSOCK_MODULE_TOKEN UINT64_C(0x57534f434b000001)
typedef struct PCJitFreeWinsockBridge PCJitFreeWinsockBridge;
typedef struct {
    void *context;
    int32_t (*call)(void *,uint32_t,void *,size_t);
} PCJitFreeWinsockProvider;
typedef struct { uint32_t calls,native_calls,unsupported_calls,rejected_pointers,provider_failures; } PCJitFreeWinsockStats;
// Offline-only, bounded original Wine Unix-service adapter. gethostname,
// numeric getaddrinfo and numeric getnameinfo use the genuine native provider.
// DNS/reverse lookup and socket/AFD operations remain explicitly unsupported.
// Native pointers are copied/relocated into checked guest data, never published.
PCJitFreeWinsockBridge *pc_jf_winsock_create(const PCJitFreeWinsockProvider *);
PCJitFreeWinsockBridge *pc_jf_winsock_create_peer(const PCJitFreeWinsockBridge *);
void pc_jf_winsock_destroy(PCJitFreeWinsockBridge *);
void pc_jf_winsock_stats(const PCJitFreeWinsockBridge *,PCJitFreeWinsockStats *);
struct PCJitFreeProcess;
int32_t pc_jf_process_winsock_stats(const struct PCJitFreeProcess *,PCJitFreeWinsockStats *);
int32_t pc_jf_winsock_call(PCJitFreeWinsockBridge *,uint64_t token,uint32_t code,uint64_t arguments,
    const PCJitFreeMetalGuestMemory *,uint32_t *status);
PCJitFreeWinsockProvider pc_jf_winsock_ios_provider(void);
#endif
