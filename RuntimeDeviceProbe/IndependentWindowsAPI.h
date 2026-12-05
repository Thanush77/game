// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_INDEPENDENT_WINDOWS_API_H
#define PC_INDEPENDENT_WINDOWS_API_H

#include "PCIndependentWindows.h"

#ifdef __cplusplus
extern "C" {
#endif

enum PCIWGuestAccess { PCIW_ACCESS_READ = 1, PCIW_ACCESS_WRITE = 2,
                       PCIW_ACCESS_EXECUTE = 4 };
typedef struct {
    void *context;
    int (*read)(void *, uint64_t, void *, size_t);
    int (*write)(void *, uint64_t, const void *, size_t);
    int (*access)(void *, uint64_t, size_t, uint32_t);
} PCIWGuestMemory;

struct PCIWAPIReply;
typedef struct {
    uint64_t image_base;
    // Private writable guest scratch, not image or application stack memory.
    // At least 1024 bytes, 8-byte aligned. Remains mapped until API destruction.
    uint64_t scratch_base;
    size_t scratch_size;
    // Optional TEB.LastErrorValue address; zero keeps the value in this state.
    uint64_t last_error_address;
    // Zero selects the default 1000 ms per Sleep call. The outer runner also
    // enforces its total wall-clock and instruction budgets while yielded.
    uint32_t max_sleep_ms;
    PCIWGuestMemory memory;
    PCIWProvider provider;
    // Invoked outside guest execution by the serialized thread runner. The
    // standalone API layer fails explicitly when this provider is absent.
    void *kernel_context;
    int (*kernel_call)(void *, uint32_t, const uint64_t[12], struct PCIWAPIReply *);
} PCIWAPIConfig;

typedef struct PCIWAPI PCIWAPI;
enum PCIWAPIAction {
    PCIW_API_RETURN = 0, PCIW_API_CALLBACK = 1, PCIW_API_YIELD = 2,
    PCIW_API_EXIT = 3, PCIW_API_ERROR = 4, PCIW_API_THREAD_EXIT = 5,
    PCIW_API_WAIT = 6
};
typedef struct PCIWAPIReply {
    uint32_t action;
    int32_t status;
    uint64_t value;
    uint64_t callback;
    uint64_t callback_args[4];
    uint32_t sleep_ms, exit_code;
    uint64_t fault_address;
} PCIWAPIReply;
typedef struct {
    uint64_t calls, frames, callbacks;
    uint32_t last_error, last_api;
} PCIWAPIStats;

PCIWAPI *pc_independent_api_create(const PCIWAPIConfig *);
void pc_independent_api_destroy(PCIWAPI *);
// -1 means unknown ID. The engine must obtain arguments 5..12 from the Win64
// stack after validating each slot; narrow Win32 arguments use their low bits.
int pc_independent_api_arity(uint32_t function);
uint32_t pc_independent_api_resolve(const char *dll, const char *name);
// Returns 1 for a handled call, including an ordinary Win32 failure; 0 means
// stop execution and inspect reply.status. No guest code is run by this layer.
int pc_independent_api_dispatch(PCIWAPI *, uint32_t function,
                                const uint64_t args[12], PCIWAPIReply *);
// The engine invokes callback using a fresh Win64 shadow area and resumes the
// outer emulation loop. On its sentinel return, pass RAX here. Nested paused
// imports use a LIFO stack, capped at eight (including window creation).
int pc_independent_api_resume_callback(PCIWAPI *, uint64_t result,
                                       PCIWAPIReply *);
void pc_independent_api_stats(const PCIWAPI *, PCIWAPIStats *);
// Select the actual current thread's TEB.LastErrorValue. Validated guest data.
int pc_independent_api_select_thread(PCIWAPI *, uint64_t last_error_address);

// Deliberately bounded subset: one popup window, one class, one console sink,
// real host keyboard input, and full-surface top-down 32-bit DIB presentation.
// Unsupported options fail; this is not a complete USER32/GDI implementation.
// Guest structs are decoded as little-endian Win64 bytes, never host casts.

#ifdef __cplusplus
}
#endif
#endif
