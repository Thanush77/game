// SPDX-License-Identifier: MIT
#pragma once
#include <stddef.h>
#include <stdint.h>

// EXPERIMENTAL: trusted CPU fixtures only. Direct-address guest memory is not
// a validated loader or a sandbox for uploaded executables. Not used by HALLOW.
enum {
    JN_CPU_OK = 0,
    JN_CPU_UNSUPPORTED_SERVICE = -1,
    JN_CPU_INVALID_INSTRUCTION = -2,
    JN_CPU_INVALID_CODE_ADDRESS = -3,
    JN_CPU_INVALID_ARGUMENT = -4
};
typedef struct {
    uint64_t registers[16]; // x86 encoding order: AX,CX,DX,BX,SP,BP,SI,DI,R8...
    uint8_t xmm[16][16];
    uint64_t flags;
    int status;
    int reachedReturnGate;
    double milliseconds;
} JNCPUResult;

// Code is copied to ordinary RW memory and interpreted. Four integer arguments
// follow the Windows x64 ABI. The caller owns all memory reached by arguments.
int jn_cpu_call_trusted(const uint8_t *image, size_t imageBytes, size_t entry,
                        const uint64_t arguments[4], JNCPUResult *result);
