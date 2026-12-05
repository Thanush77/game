// SPDX-License-Identifier: MIT
#pragma once
#include "CPUPrototype.h"

// Direct-address session for repository-authored, trusted PE fixtures only.
// Regions validate entries and native-call arguments. They DO NOT fence the
// interpreter's raw data accesses. This is not a sandbox or an upload loader.
typedef struct JNTrustedSession JNTrustedSession;
typedef struct { void *bytes; size_t length; unsigned permissions; } JNTrustedRegion;
enum { JN_READ = 1, JN_WRITE = 2, JN_EXEC = 4, JN_CPU_BUDGET = -5,
       JN_CPU_BAD_ABI = -6, JN_CPU_NO_MEMORY = -7 };
typedef int (*JNTrustedService)(JNTrustedSession *, unsigned service,
                               const uint64_t arguments[4], uint64_t *value,
                               void *opaque);

// Borrows regions until destroy; owns its CPU, stack and private call gates.
// Different sessions may coexist, but calls serialize upstream global state.
JNTrustedSession *jn_trusted_session_create(const JNTrustedRegion *, size_t count,
                                           uintptr_t gsBase, unsigned serviceCount,
                                           JNTrustedService, void *opaque);
void jn_trusted_session_destroy(JNTrustedSession *);
uintptr_t jn_trusted_session_gate(JNTrustedSession *, unsigned service);
int jn_trusted_session_access(JNTrustedSession *, uintptr_t, size_t, unsigned permissions);
// Reentrant calls fail instead of deadlocking. Native callbacks must return
// promptly. Deadline/poll bounds are checked every4096 outer instructions;
// this is not preemption inside long REP instructions or native callbacks.
int jn_trusted_session_call(JNTrustedSession *, uintptr_t entry,
                            const uint64_t arguments[4], unsigned milliseconds,
                            unsigned pollLimit, JNCPUResult *);
