// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_JIT_FREE_CPU_TOPOLOGY_H
#define PC_JIT_FREE_CPU_TOPOLOGY_H
#include <stddef.h>
#include <stdint.h>

// The processor topology a guest is told about: a virtual-machine contract.
// Every answer (counts, affinity masks, SystemLogicalProcessorInformation and
// its Ex form) is derived from one validated description, so they can never
// disagree. Host values are an optional input; nothing here describes x86
// identity or instruction-set support. One processor group (at most 64).
#define PC_JF_CPU_MAX_PROCESSORS 64
#define PC_JF_CPU_MAX_CACHES 32

// Windows LOGICAL_PROCESSOR_RELATIONSHIP and PROCESSOR_CACHE_TYPE values.
enum {
    PC_JF_CPU_RELATION_CORE = 0, PC_JF_CPU_RELATION_NUMA_NODE = 1, PC_JF_CPU_RELATION_CACHE = 2,
    PC_JF_CPU_RELATION_PACKAGE = 3, PC_JF_CPU_RELATION_GROUP = 4, PC_JF_CPU_RELATION_ALL = 0xffff
};
enum { PC_JF_CPU_CACHE_UNIFIED = 0, PC_JF_CPU_CACHE_INSTRUCTION = 1, PC_JF_CPU_CACHE_DATA = 2, PC_JF_CPU_CACHE_TRACE = 3 };

typedef struct {
    uint64_t mask;          // logical processors served by this instance: whole cores only
    uint32_t size_bytes;    // CACHE_DESCRIPTOR.Size is a DWORD
    uint16_t line_bytes;
    uint8_t level;          // 1..3
    uint8_t associativity;  // 0xff = fully associative
    uint32_t type;          // PC_JF_CPU_CACHE_*
} PCJitFreeCpuCache;

typedef struct {
    uint32_t processors;                                   // logical processors 0..n-1, 1..64
    uint32_t core_count, package_count, cache_count;
    uint64_t core_masks[PC_JF_CPU_MAX_PROCESSORS];         // disjoint, cover every processor
    uint8_t core_efficiency[PC_JF_CPU_MAX_PROCESSORS];     // EfficiencyClass: higher = faster core
    uint64_t package_masks[PC_JF_CPU_MAX_PROCESSORS];      // disjoint unions of whole cores
    PCJitFreeCpuCache caches[PC_JF_CPU_MAX_CACHES];        // emitted in this order per core
} PCJitFreeCpuTopology;

// Mask of processors 0..n-1, without shift overflow at 64. 0 for n outside 1..64.
uint64_t pc_jf_cpu_all_mask(uint32_t processors);
// 0 when the description is internally coherent, else STATUS_INVALID_PARAMETER.
uint32_t pc_jf_cpu_topology_validate(const PCJitFreeCpuTopology *);

// Explicit profiles. single: one processor, core and package, no caches
// (today's behaviour). uniform: n processors, equal threads per core, equal
// cores per package, no caches; add caches explicitly when they are known.
uint32_t pc_jf_cpu_topology_single(PCJitFreeCpuTopology *);
uint32_t pc_jf_cpu_topology_uniform(PCJitFreeCpuTopology *, uint32_t processors,
    uint32_t threads_per_core, uint32_t packages);
// Appends one cache instance; the whole description must still validate.
uint32_t pc_jf_cpu_topology_add_cache(PCJitFreeCpuTopology *, uint8_t level, uint32_t type,
    uint32_t size_bytes, uint16_t line_bytes, uint8_t associativity, uint64_t mask);
// Host description from the public sysctls pinned Wine reads on Apple
// platforms (hw.activecpu, hw.packages, hw.nperflevels/hw.perflevelN.*,
// hw.cachelinesize). Performance levels become core groups, fastest first.
// A cache whose sharing is unknown is omitted; a layout that does not divide
// into whole cores is refused (STATUS_NOT_SUPPORTED) rather than guessed.
uint32_t pc_jf_cpu_topology_host(PCJitFreeCpuTopology *);

// ProcessAffinityMask (class 21) query: process and system masks.
uint32_t pc_jf_cpu_affinity(const PCJitFreeCpuTopology *, uint64_t *process_mask, uint64_t *system_mask);
// Affinity change: requested must be non-zero and within limit (0 = every
// processor), e.g. a process mask for a thread or the system mask for a process.
uint32_t pc_jf_cpu_affinity_subset(const PCJitFreeCpuTopology *, uint64_t limit, uint64_t requested);

// SystemLogicalProcessorInformation (class 73), 32-byte AMD64 entries:
// packages, cores and caches in first-use order, then one NUMA node. As in
// pinned Wine, *required is always set; nothing is written unless all fits;
// a NULL buffer that would be written is STATUS_ACCESS_VIOLATION.
uint32_t pc_jf_cpu_logical_information(const PCJitFreeCpuTopology *, void *output,
    uint32_t length, uint32_t *required);
// SystemLogicalProcessorInformationEx (class 107) for one relationship or
// PC_JF_CPU_RELATION_ALL, with the Group record last. As in pinned Wine,
// whole entries are copied while they fit, the result is
// STATUS_INFO_LENGTH_MISMATCH when the total does not, and a relationship
// with no entries returns success and zero bytes.
uint32_t pc_jf_cpu_logical_information_ex(const PCJitFreeCpuTopology *, uint32_t relationship,
    void *output, uint32_t length, uint32_t *required);
#endif
