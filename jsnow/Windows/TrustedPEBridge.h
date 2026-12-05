// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include "../../RuntimeDeviceProbe/JitFreePEImage.h"
#include "../CPU/TrustedSession.h"

// Isolated bridge for the repository's two authored Windows PE fixtures.
// Reuses HALLOW's PE reader and clock-provider ABI, not its process manager.
// Do not pass uploads here: CPU data accesses still use unchecked pointers.
typedef struct {
    int status, returned;
    uint64_t returnValue;
    unsigned relocations, imports, counterCalls, systemTimeCalls, rejectedPointers;
    unsigned tlsAttached, tlsDetached;
    uint64_t imageBase;
    double milliseconds;
    // Witnesses produced by the existing authored fixtures, not game state.
    uint64_t counter, frequency, systemTime, tlsValue, tlsTail, tlsConstant;
    uint32_t attachReason, detachReason, detachCount;
} JNWindowsFixtureResult;

// Snapshot is borrowed and remains byte-for-byte unchanged. Every run gets an
// independent mutable image, CPU, stack, TEB and TLS block. No native executable
// mapping, Android VM, JIT setup or auxiliary app is involved.
int jn_windows_fixture_run(const PCJitFreePEImage *snapshot,
                           const PCJitFreeClockProvider *, unsigned budgetMs,
                           JNWindowsFixtureResult *);
