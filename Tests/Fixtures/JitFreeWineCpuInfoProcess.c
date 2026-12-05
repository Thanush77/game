/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Ordinary Win64 processor-information workload. Not a game.
 * Checks that every way an application learns the processor count, topology
 * and identity agrees with every other way, on Windows and on pinned Wine:
 *   GetSystemInfo, GetNativeSystemInfo, PEB.NumberOfProcessors,
 *   GetProcessAffinityMask, GetActiveProcessorCount,
 *   GetLogicalProcessorInformation (size probe + fill), CPUID identity vs
 *   SYSTEM_INFO level/revision, and IsProcessorFeaturePresent vs CPUID bits.
 * Counts, model numbers and feature sets are recorded, never compared with
 * device-specific constants; only their mutual consistency is required.
 * Exported data keeps the last completed stage even if execution faults.
 */
#include "windows.h"

_Static_assert(sizeof(void *) == 8, "The fixture requires the Windows AMD64 data model");
_Static_assert(sizeof(SYSTEM_LOGICAL_PROCESSOR_INFORMATION) == 32, "Pinned AMD64 SLPI layout");

enum { LPI_CAPACITY = 64, CPUID_LEAVES = 8 };

enum stage
{
    STAGE_RESOLVE = 1, STAGE_SYSTEM_INFO, STAGE_NATIVE_INFO, STAGE_PEB, STAGE_AFFINITY,
    STAGE_ACTIVE_COUNT, STAGE_LPI_PROBE, STAGE_LPI_FILL, STAGE_IDENTITY, STAGE_FEATURES
};
#define CHECK_BIT(stage) (1u << (stage))
#define REQUIRED_CHECKS (((1u << (STAGE_FEATURES + 1)) - 1) & ~1u)

typedef BOOL (WINAPI *lpi_proc)(SYSTEM_LOGICAL_PROCESSOR_INFORMATION *, DWORD *);
typedef DWORD (WINAPI *active_count_proc)(WORD);
typedef void (WINAPI *native_info_proc)(SYSTEM_INFO *);
typedef BOOL (WINAPI *wow64_proc)(HANDLE, USHORT *, USHORT *);

__declspec(dllexport) volatile DWORD CpuInfoStage, CpuInfoChecks, CpuInfoFailedStage, CpuInfoDetail, CpuInfoError;
/* SYSTEM_INFO as observed: arch, processorType, level, revision, count, page,
 * granularity, then active mask, min and max application addresses. */
__declspec(dllexport) volatile ULONGLONG CpuInfoSystem[10], CpuInfoNative[10];
__declspec(dllexport) volatile ULONG CpuInfoPebProcessors;
__declspec(dllexport) volatile ULONGLONG CpuInfoProcessMask, CpuInfoSystemMask;
__declspec(dllexport) volatile DWORD CpuInfoActiveCount;
/* Bytes requested by the probe, entries, cores, logical processors, packages,
 * L1/L2/L3 cache descriptors, NUMA nodes. */
__declspec(dllexport) volatile DWORD CpuInfoLogical[9];
/* Raw CPUID: leaves 0, 1, 7.0, 0x80000000, 0x80000001, 0x80000002-4 (EAX..EDX). */
__declspec(dllexport) volatile DWORD CpuInfoCpuid[CPUID_LEAVES][4];
/* Bit n set when IsProcessorFeaturePresent(n) is TRUE, for n < 64. */
__declspec(dllexport) volatile ULONGLONG CpuInfoFeatures;
/* IsWow64Process2 process and native machine when available; observational. */
__declspec(dllexport) volatile DWORD CpuInfoWow64[3];

void *memset(void *dst, int value, SIZE_T count)
{
    volatile unsigned char *bytes = dst;
    while (count--) *bytes++ = (unsigned char)value;
    return dst;
}

void *memcpy(void *dst, const void *src, SIZE_T count)
{
    volatile unsigned char *out = dst;
    const unsigned char *in = src;
    while (count--) *out++ = *in++;
    return dst;
}

static void reached(enum stage stage)
{
    CpuInfoStage = stage;
    CpuInfoChecks |= CHECK_BIT(stage);
}

/* Records only the first failure; detail names the exact check inside the stage. */
static void failed(enum stage stage, DWORD detail)
{
    if (CpuInfoFailedStage) return;
    CpuInfoFailedStage = stage;
    CpuInfoDetail = detail;
    CpuInfoError = GetLastError();
}

static unsigned int popcount(ULONGLONG value)
{
    unsigned int count = 0;
    while (value) { value &= value - 1; count++; }
    return count;
}

static void cpuid(DWORD leaf, DWORD sub, DWORD out[4])
{
    DWORD a, b, c, d;
    __asm__ volatile("cpuid" : "=a"(a), "=b"(b), "=c"(c), "=d"(d) : "a"(leaf), "c"(sub));
    out[0] = a; out[1] = b; out[2] = c; out[3] = d;
}

static void record_system_info(volatile ULONGLONG *out, const SYSTEM_INFO *si)
{
    out[0] = si->wProcessorArchitecture;
    out[1] = si->dwProcessorType;
    out[2] = si->wProcessorLevel;
    out[3] = si->wProcessorRevision;
    out[4] = si->dwNumberOfProcessors;
    out[5] = si->dwPageSize;
    out[6] = si->dwAllocationGranularity;
    out[7] = si->dwActiveProcessorMask;
    out[8] = (ULONG_PTR)si->lpMinimumApplicationAddress;
    out[9] = (ULONG_PTR)si->lpMaximumApplicationAddress;
}

/* Windows numbering of the features checked against CPUID leaf 1. */
static const struct { DWORD feature, reg, bit; } feature_map[] =
{
    {3, 3, 23},   /* PF_MMX_INSTRUCTIONS_AVAILABLE    <- EDX.23 */
    {6, 3, 25},   /* PF_XMMI_INSTRUCTIONS_AVAILABLE   <- EDX.25 SSE */
    {8, 3, 4},    /* PF_RDTSC_INSTRUCTION_AVAILABLE   <- EDX.4 */
    {10, 3, 26},  /* PF_XMMI64_INSTRUCTIONS_AVAILABLE <- EDX.26 SSE2 */
    {13, 2, 0},   /* PF_SSE3_INSTRUCTIONS_AVAILABLE   <- ECX.0 */
    {14, 2, 13},  /* PF_COMPARE_EXCHANGE128           <- ECX.13 */
    {36, 2, 9},   /* PF_SSSE3_INSTRUCTIONS_AVAILABLE  <- ECX.9 */
    {37, 2, 19},  /* PF_SSE4_1_INSTRUCTIONS_AVAILABLE <- ECX.19 */
    {38, 2, 20},  /* PF_SSE4_2_INSTRUCTIONS_AVAILABLE <- ECX.20 */
};

DWORD WINAPI CpuInfoMain(void *peb_argument)
{
    HMODULE kernel32 = GetModuleHandleW(L"kernel32.dll");
    lpi_proc logical_info = NULL;
    active_count_proc active_count = NULL;
    native_info_proc native_info = NULL;
    wow64_proc wow64 = NULL;
    SYSTEM_INFO si, native;
    unsigned int i;

    (void)peb_argument;
    memset(&si, 0, sizeof(si));
    memset(&native, 0, sizeof(native));

    /* 1: entry points; IsWow64Process2 is optional (observational) */
    if (kernel32)
    {
        logical_info = (lpi_proc)GetProcAddress(kernel32, "GetLogicalProcessorInformation");
        active_count = (active_count_proc)GetProcAddress(kernel32, "GetActiveProcessorCount");
        native_info = (native_info_proc)GetProcAddress(kernel32, "GetNativeSystemInfo");
        wow64 = (wow64_proc)GetProcAddress(kernel32, "IsWow64Process2");
    }
    if (!logical_info || !active_count || !native_info) { failed(STAGE_RESOLVE, 1); goto done; }
    reached(STAGE_RESOLVE);

    /* 2: GetSystemInfo is internally consistent */
    GetSystemInfo(&si);
    record_system_info(CpuInfoSystem, &si);
    if (si.wProcessorArchitecture != PROCESSOR_ARCHITECTURE_AMD64) failed(STAGE_SYSTEM_INFO, 1);
    else if (si.dwProcessorType != PROCESSOR_AMD_X8664) failed(STAGE_SYSTEM_INFO, 2);
    else if (si.dwPageSize != 4096 || si.dwAllocationGranularity != 65536) failed(STAGE_SYSTEM_INFO, 3);
    else if (!si.dwNumberOfProcessors) failed(STAGE_SYSTEM_INFO, 4);
    else if (popcount(si.dwActiveProcessorMask) != si.dwNumberOfProcessors) failed(STAGE_SYSTEM_INFO, 5);
    else if (si.lpMinimumApplicationAddress >= si.lpMaximumApplicationAddress) failed(STAGE_SYSTEM_INFO, 6);
    else reached(STAGE_SYSTEM_INFO);

    /* 3: native view; the architecture may legitimately differ under emulation */
    native_info(&native);
    record_system_info(CpuInfoNative, &native);
    if (native.dwNumberOfProcessors != si.dwNumberOfProcessors) failed(STAGE_NATIVE_INFO, 1);
    else if (native.dwActiveProcessorMask != si.dwActiveProcessorMask) failed(STAGE_NATIVE_INFO, 2);
    else if (native.dwPageSize != si.dwPageSize) failed(STAGE_NATIVE_INFO, 3);
    else reached(STAGE_NATIVE_INFO);

    /* 4: PEB.NumberOfProcessors (AMD64 offset 0xB8) via TEB.ProcessEnvironmentBlock (gs:0x60) */
    {
        const unsigned char *peb;
        __asm__ volatile("movq %%gs:0x60, %0" : "=r"(peb));
        CpuInfoPebProcessors = peb ? *(const ULONG *)(peb + 0xb8) : 0;
        if (!peb) failed(STAGE_PEB, 1);
        else if (CpuInfoPebProcessors != si.dwNumberOfProcessors) failed(STAGE_PEB, 2);
        else reached(STAGE_PEB);
    }

    /* 5: GetProcessAffinityMask (ProcessAffinityMask, class 21) */
    {
        DWORD_PTR process_mask = 0, system_mask = 0;
        SetLastError(0);
        if (!GetProcessAffinityMask(GetCurrentProcess(), &process_mask, &system_mask)) failed(STAGE_AFFINITY, 1);
        else
        {
            CpuInfoProcessMask = process_mask;
            CpuInfoSystemMask = system_mask;
            if (!process_mask) failed(STAGE_AFFINITY, 2);
            else if (process_mask & ~system_mask) failed(STAGE_AFFINITY, 3);
            else if (popcount(system_mask) != si.dwNumberOfProcessors) failed(STAGE_AFFINITY, 4);
            else if (system_mask != si.dwActiveProcessorMask) failed(STAGE_AFFINITY, 5);
            else reached(STAGE_AFFINITY);
        }
    }

    /* 6: GetActiveProcessorCount(ALL_PROCESSOR_GROUPS) */
    CpuInfoActiveCount = active_count(0xffff);
    if (CpuInfoActiveCount != si.dwNumberOfProcessors) failed(STAGE_ACTIVE_COUNT, 1);
    else reached(STAGE_ACTIVE_COUNT);

    /* 7-8: GetLogicalProcessorInformation (SystemLogicalProcessorInformation, class 73) */
    {
        SYSTEM_LOGICAL_PROCESSOR_INFORMATION entries[LPI_CAPACITY];
        DWORD bytes = 0, count, cores = 0, logical = 0, packages = 0, caches[3] = {0, 0, 0}, nodes = 0;
        ULONGLONG union_mask = 0;
        BOOL masks_ok = TRUE;
        SetLastError(0);
        if (logical_info(NULL, &bytes) || GetLastError() != ERROR_INSUFFICIENT_BUFFER) { failed(STAGE_LPI_PROBE, 1); goto features; }
        CpuInfoLogical[0] = bytes;
        if (!bytes || bytes % sizeof(entries[0])) { failed(STAGE_LPI_PROBE, 2); goto features; }
        if (bytes > sizeof(entries)) { failed(STAGE_LPI_PROBE, 3); goto features; }
        reached(STAGE_LPI_PROBE);

        memset(entries, 0, sizeof(entries));
        SetLastError(0);
        if (!logical_info(entries, &bytes)) { failed(STAGE_LPI_FILL, 1); goto features; }
        count = bytes / sizeof(entries[0]);
        for (i = 0; i < count; i++)
        {
            switch (entries[i].Relationship)
            {
            case RelationProcessorCore:
                cores++;
                logical += popcount(entries[i].ProcessorMask);
                if (entries[i].ProcessorMask & union_mask) masks_ok = FALSE; /* cores never overlap */
                union_mask |= entries[i].ProcessorMask;
                break;
            case RelationProcessorPackage: packages++; break;
            case RelationNumaNode: nodes++; break;
            case RelationCache:
                if (entries[i].Cache.Level >= 1 && entries[i].Cache.Level <= 3 && entries[i].Cache.Size)
                    caches[entries[i].Cache.Level - 1]++;
                break;
            default: break;
            }
        }
        CpuInfoLogical[1] = count;
        CpuInfoLogical[2] = cores;
        CpuInfoLogical[3] = logical;
        CpuInfoLogical[4] = packages;
        CpuInfoLogical[5] = caches[0];
        CpuInfoLogical[6] = caches[1];
        CpuInfoLogical[7] = caches[2];
        CpuInfoLogical[8] = nodes;
        if (!cores) failed(STAGE_LPI_FILL, 2);
        else if (!packages) failed(STAGE_LPI_FILL, 3);
        else if (!masks_ok) failed(STAGE_LPI_FILL, 4);
        else if (logical != si.dwNumberOfProcessors) failed(STAGE_LPI_FILL, 5);
        else if (union_mask != si.dwActiveProcessorMask) failed(STAGE_LPI_FILL, 6);
        else reached(STAGE_LPI_FILL);
    }

features:
    /* 9: CPUID identity matches what Windows derived from it */
    {
        DWORD r[4], family, model;
        cpuid(0, 0, r);
        for (i = 0; i < 4; i++) CpuInfoCpuid[0][i] = r[i];
        if (r[0] >= 1) { cpuid(1, 0, r); for (i = 0; i < 4; i++) CpuInfoCpuid[1][i] = r[i]; }
        if (CpuInfoCpuid[0][0] >= 7) { cpuid(7, 0, r); for (i = 0; i < 4; i++) CpuInfoCpuid[2][i] = r[i]; }
        cpuid(0x80000000u, 0, r);
        for (i = 0; i < 4; i++) CpuInfoCpuid[3][i] = r[i];
        if (r[0] >= 0x80000001u) { cpuid(0x80000001u, 0, r); for (i = 0; i < 4; i++) CpuInfoCpuid[4][i] = r[i]; }
        if (CpuInfoCpuid[3][0] >= 0x80000004u)
        {
            unsigned int leaf;
            for (leaf = 0; leaf < 3; leaf++)
            {
                cpuid(0x80000002u + leaf, 0, r);
                for (i = 0; i < 4; i++) CpuInfoCpuid[5 + leaf][i] = r[i];
            }
        }
        /* Display family/model as Windows derives wProcessorLevel/Revision. */
        family = (CpuInfoCpuid[1][0] >> 8) & 0xf;
        model = (CpuInfoCpuid[1][0] >> 4) & 0xf;
        if (family == 0xf) family += (CpuInfoCpuid[1][0] >> 20) & 0xff;
        if (family == 0x6 || family >= 0xf) model |= ((CpuInfoCpuid[1][0] >> 16) & 0xf) << 4;
        if (CpuInfoCpuid[0][0] < 1) failed(STAGE_IDENTITY, 1);
        else if (si.wProcessorLevel != family) failed(STAGE_IDENTITY, 2);
        else if (si.wProcessorRevision != ((model << 8) | (CpuInfoCpuid[1][0] & 0xf))) failed(STAGE_IDENTITY, 3);
        else reached(STAGE_IDENTITY);
    }

    /* 10: IsProcessorFeaturePresent agrees with CPUID in both directions */
    {
        DWORD mismatch = 0;
        BOOL consistent = TRUE;
        for (i = 0; i < 64; i++) if (IsProcessorFeaturePresent(i)) CpuInfoFeatures |= 1ull << i;
        for (i = 0; i < sizeof(feature_map) / sizeof(feature_map[0]); i++)
        {
            const BOOL os = (CpuInfoFeatures >> feature_map[i].feature) & 1;
            const BOOL cpu = (CpuInfoCpuid[1][feature_map[i].reg] >> feature_map[i].bit) & 1;
            if (os != cpu && consistent) { mismatch = feature_map[i].feature; consistent = FALSE; }
        }
        /* Detail 100 + n names the first PF_ number that disagrees with CPUID. */
        if (!consistent) failed(STAGE_FEATURES, 100 + mismatch);
        else reached(STAGE_FEATURES);
    }

    /* Observational only: emulation may report a different native machine. */
    if (wow64)
    {
        USHORT process_machine = 0xffff, native_machine = 0xffff;
        CpuInfoWow64[0] = wow64(GetCurrentProcess(), &process_machine, &native_machine);
        CpuInfoWow64[1] = process_machine;
        CpuInfoWow64[2] = native_machine;
    }

done:
    if (CpuInfoChecks == REQUIRED_CHECKS) CpuInfoStage = STAGE_FEATURES;
    return CpuInfoChecks == REQUIRED_CHECKS ? 0 : (CpuInfoFailedStage ? CpuInfoFailedStage : 0xff);
}
