// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_INTERPRETER_CPU_BENCHMARK_H
#define PC_INTERPRETER_CPU_BENCHMARK_H
#include <stddef.h>
#include <stdint.h>
// Host-only original Windows leaf-function comparison. No Windows process,
// graphics, game, iPhone performance or cold GTA startup is qualified here.
typedef struct {
    const uint8_t *image;
    size_t image_bytes;
    uint64_t image_base, entry;
    const uint8_t *input;
    size_t input_bytes;
    uint32_t operation;
    uint64_t expected;
} PCCpuBenchmarkCase;
typedef struct {
    int passed;
    uint64_t result, steps;
    double milliseconds;
    int fault;
} PCCpuBenchmarkResult;
int pc_blink_cpu_benchmark(const PCCpuBenchmarkCase *, PCCpuBenchmarkResult *);
int pc_tci_cpu_benchmark(const PCCpuBenchmarkCase *, PCCpuBenchmarkResult *);
#endif
