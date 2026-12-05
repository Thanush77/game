// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef PC_WINE_IOS_DEBUGGER_HANDOFF_H
#define PC_WINE_IOS_DEBUGGER_HANDOFF_H
#include <errno.h>
#include <signal.h>
#include <stdatomic.h>
#include <unistd.h>

// Called by the app before Wine starts. The debugger writes only the request;
// the app releases its reservation and stops itself without inferior calls.
// Publish before SIGSTOP so the debugger can inspect a fully stopped process.
static inline int pc_wine_debugger_handoff(volatile int *requested,
                                         volatile int *completed,
                                         volatile int *result,
                                         int (*release_placeholder)(void)) {
    if (*requested != 1) return 0;
    *requested = 0;
    *result = release_placeholder();
    atomic_signal_fence(memory_order_seq_cst);
    *completed = 1;
    atomic_signal_fence(memory_order_seq_cst);
    if (kill(getpid(), SIGSTOP)) {
        *result = -errno;
        *completed = -1;
        return -1;
    }
    return 1;
}
#endif
