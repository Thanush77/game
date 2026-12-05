// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_JIT_FREE_GUEST_MEMORY_H
#define PC_JIT_FREE_GUEST_MEMORY_H
#include "JitFreeWineBridge.h"
#include <unicorn/unicorn.h>

typedef struct PCJitFreeGuestMemory PCJitFreeGuestMemory;
enum {
    PC_JF_SHARED_MAP_SLOTS=1, PC_JF_SHARED_MAP_BYTES=2,
    PC_JF_SHARED_MAP_ADDRESS_QUERY=3, PC_JF_SHARED_MAP_ADDRESS_SPACE=4,
    PC_JF_SHARED_MAP_METADATA=5, PC_JF_SHARED_MAP_ENGINE=6, PC_JF_SHARED_MAP_BACKING=7
};
#define PC_JF_PRIVATE_MEMORY_DEFAULT_BYTES (64ULL*1024*1024)
#ifdef PC_JSNOW_NATIVE_MEMORY_PROFILE
// Native-only candidate: the old WebContent-era reservation cap rejected a
// real GPU shared mapping at 1536 MiB. This is virtual reservation accounting,
// independently bounded by the CPU mapping cap and live OS memory pressure.
#define PC_JF_PRIVATE_MEMORY_MAX_BYTES (3072ULL*1024*1024)
#elif defined(PC_JF_LARGE_GAME_PRIVATE_BUDGET)
// Separate larger-game diagnostic only. Actual maps remain independently
// bounded by the interpreter; no executable host memory is allocated.
#define PC_JF_PRIVATE_MEMORY_MAX_BYTES (1536ULL*1024*1024)
#elif defined(PC_JF_EXTENDED_PRIVATE_BUDGET)
// Separate diagnostic opt-in. The default runtime limit remains unchanged;
// the Blink aggregate mapping cap still limits actual guest address space.
#define PC_JF_PRIVATE_MEMORY_MAX_BYTES (768ULL*1024*1024)
#else
#define PC_JF_PRIVATE_MEMORY_MAX_BYTES (512ULL*1024*1024)
#endif
// Host-only region metadata, not the pointer-bearing Windows ABI structure.
// The syscall owner serializes these fixed-width fields into the caller VM.
typedef struct {
    uint64_t base, allocation_base, region_size;
    uint32_t allocation_protect, state, protect, type;
} PCJitFreeMemoryRegion;
// Windows PRIVATE reservations and host-owned shared data views. Guest EXEC is interpreted data; no
// host mprotect, executable Mach allocation, debugger or network is used.
// Guard/write-watch/large-page/enclave flags are explicitly unsupported.
PCJitFreeGuestMemory *pc_jf_memory_create(uc_engine *, uint64_t teb,
                                        size_t maximum_bytes, PCJitFreeResult *);
// Host bootstrap only: adopt an independently mapped, fully committed PRIVATE
// reservation without changing its bytes or permissions. Base is 64-KiB aligned,
// length is page aligned, and every mapped page must have exactly protection.
// Success transfers reservation accounting/access/release to this memory owner;
// failure leaves the existing map untouched. Engine close owns backing storage.
uc_err pc_jf_memory_adopt(PCJitFreeGuestMemory *, uint64_t base, size_t length,
                         uint32_t protection);
// Host-owned data storage, mapped READ|WRITE at a distinct guest address.
// Pointer and length must be 4-KiB aligned. Owner retains storage until unmap;
// guest VirtualFree/Protect/commit cannot mutate this borrowed reservation.
// Charged to the same process reservation budget; queried as MEM_MAPPED.
uc_err pc_jf_memory_map_shared(PCJitFreeGuestMemory *, void *storage, size_t length,
                              uint64_t *guest_address);
uc_err pc_jf_memory_unmap_shared(PCJitFreeGuestMemory *, uint64_t guest_address,
                                size_t length);
uc_err pc_jf_memory_select_thread(PCJitFreeGuestMemory *, uint64_t teb);
// Detach shared views before destroy; their native owner outlives each map.
void pc_jf_memory_destroy(PCJitFreeGuestMemory *);
int pc_jf_memory_access(const PCJitFreeGuestMemory *, uint64_t, size_t, uint32_t);
// Read-only PRIVATE ownership query. Return 1 for an owned page, 0 when this
// owner has no reservation there, -1 for invalid input. The address is rounded
// down to a guest 4-KiB page; the forward run stops at protection/state or
// reservation boundaries. next_base is the earliest reservation beginning
// strictly above that rounded page, or the guest address-space end. A valid
// miss zeroes region; invalid input leaves both outputs unchanged. No guest
// memory, map/accounting state or LastError is read or written by this query.
int pc_jf_memory_query_region(const PCJitFreeGuestMemory *, uint64_t address,
                             PCJitFreeMemoryRegion *region, uint64_t *next_base);
uc_err pc_jf_memory_call(PCJitFreeGuestMemory *, uint32_t function,
                         const uint64_t arguments[4], uint64_t *returned);
enum { PC_JF_NT_ALLOCATE = 1, PC_JF_NT_PROTECT = 2, PC_JF_NT_FREE = 3 };
// Reviewed NT APIs for the current guest process and PRIVATE reservations.
// In/out pointers refer to guest memory, and NT calls preserve LastError.
uc_err pc_jf_memory_nt_call(PCJitFreeGuestMemory *, uint32_t function,
                            const uint64_t arguments[6], uint32_t *nt_status);
#endif
