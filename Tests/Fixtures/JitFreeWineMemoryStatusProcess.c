/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Ordinary Win64 memory-status workload. Not a game.
 * Exercises GlobalMemoryStatusEx, K32GetProcessMemoryInfo and
 * NtQueryInformationProcess(ProcessVmCounters) (resolved dynamically) the way
 * applications use them, and checks relationships that hold on Windows and on
 * pinned Wine rather than device-specific numbers:
 *   - ullTotalPhys == SystemBasicInformation pages * PageSize, AvailPhys <= TotalPhys,
 *     TotalVirtual == HighestUserAddress - LowestUserAddress + 1, load <= 100
 *   - VM_COUNTERS (0x58) and VM_COUNTERS_EX (0x60): exact return lengths, exact
 *     copy length (sentinel bytes past the structure stay untouched),
 *     PrivateUsage == PagefileUsage, every Peak >= its current value
 *   - reserve moves VirtualSize but not private commit; commit moves private
 *     commit but not VirtualSize; decommit and release undo each step
 *   - too-small length, NULL buffer, bad handle, real handle and a handle
 *     without query rights
 * GlobalMemoryStatusEx caches its result for one second in Wine
 * (kernelbase/memory.c), so allocation deltas use ProcessVmCounters directly.
 * Exported data keeps the last completed stage even if execution faults.
 */
#include "windows.h"

_Static_assert(sizeof(void *) == 8, "The fixture requires the Windows AMD64 data model");

typedef LONG NTSTATUS_T;
#define ST_SUCCESS              ((NTSTATUS_T)0x00000000)
#define ST_ACCESS_VIOLATION     ((NTSTATUS_T)0xC0000005)
#define ST_INVALID_HANDLE       ((NTSTATUS_T)0xC0000008)
#define ST_INFO_LENGTH_MISMATCH ((NTSTATUS_T)0xC0000004)
#define ST_ACCESS_DENIED        ((NTSTATUS_T)0xC0000022)
enum { PROCESS_VM_COUNTERS = 3, SYSTEM_BASIC_INFORMATION_CLASS = 0 };

/* Pinned AMD64 layouts (Wine include/winternl.h, psapi.h). */
typedef struct
{
    SIZE_T PeakVirtualSize, VirtualSize;
    ULONG PageFaultCount;
    SIZE_T PeakWorkingSetSize, WorkingSetSize;
    SIZE_T QuotaPeakPagedPoolUsage, QuotaPagedPoolUsage;
    SIZE_T QuotaPeakNonPagedPoolUsage, QuotaNonPagedPoolUsage;
    SIZE_T PagefileUsage, PeakPagefileUsage, PrivateUsage;
} vm_counters_ex;
_Static_assert(sizeof(vm_counters_ex) == 0x60 && __builtin_offsetof(vm_counters_ex, PeakWorkingSetSize) == 24 &&
               __builtin_offsetof(vm_counters_ex, PrivateUsage) == 0x58, "Pinned VM_COUNTERS_EX layout");
typedef struct
{
    DWORD cb, PageFaultCount;
    SIZE_T PeakWorkingSetSize, WorkingSetSize;
    SIZE_T QuotaPeakPagedPoolUsage, QuotaPagedPoolUsage;
    SIZE_T QuotaPeakNonPagedPoolUsage, QuotaNonPagedPoolUsage;
    SIZE_T PagefileUsage, PeakPagefileUsage;
} process_memory_counters;
_Static_assert(sizeof(process_memory_counters) == 72, "Pinned PROCESS_MEMORY_COUNTERS layout");
typedef struct
{
    ULONG Reserved, TimerResolution, PageSize, NumberOfPhysicalPages;
    ULONG LowestPhysicalPageNumber, HighestPhysicalPageNumber;
    ULONG_PTR AllocationGranularity;
    ULONG_PTR MinimumUserModeAddress, MaximumUserModeAddress;
    ULONG_PTR ActiveProcessorsAffinityMask;
    CHAR NumberOfProcessors;
} system_basic_information;
_Static_assert(sizeof(system_basic_information) == 0x40, "Pinned SYSTEM_BASIC_INFORMATION layout");

typedef NTSTATUS_T (WINAPI *query_process_proc)(HANDLE, ULONG, void *, ULONG, ULONG *);
typedef NTSTATUS_T (WINAPI *query_system_proc)(ULONG, void *, ULONG, ULONG *);
typedef BOOL (WINAPI *memory_info_proc)(HANDLE, process_memory_counters *, DWORD);

enum stage
{
    STAGE_RESOLVE = 1, STAGE_BASIC, STAGE_GLOBAL_BAD_LENGTH, STAGE_GLOBAL, STAGE_COUNTERS,
    STAGE_COUNTERS_EX, STAGE_ERRORS, STAGE_PSAPI, STAGE_RESERVE, STAGE_COMMIT, STAGE_TOUCH,
    STAGE_DECOMMIT, STAGE_RELEASE, STAGE_REAL_HANDLE, STAGE_NO_RIGHTS, STAGE_PEAKS
};
#define CHECK_BIT(stage) (1u << (stage))
#define REQUIRED_CHECKS (((1u << (STAGE_PEAKS + 1)) - 1) & ~1u)

enum { SNAP_BASELINE, SNAP_RESERVED, SNAP_COMMITTED, SNAP_TOUCHED, SNAP_DECOMMITTED, SNAP_RELEASED, SNAP_HANDLE, SNAP_COUNT };

__declspec(dllexport) volatile DWORD MemoryStatusStage, MemoryStatusChecks, MemoryStatusFailedStage;
__declspec(dllexport) volatile DWORD MemoryStatusError, MemoryStatusDetail;
__declspec(dllexport) volatile NTSTATUS_T MemoryStatusNtStatus;
/* Inputs the host may change before entry; the defaults fit a 64 MiB private budget. */
__declspec(dllexport) volatile ULONGLONG MemoryStatusReserveBytes = 16u << 20;
__declspec(dllexport) volatile ULONGLONG MemoryStatusCommitBytes = 4u << 20;
__declspec(dllexport) volatile ULONGLONG MemoryStatusToleranceBytes = 1u << 20;
/* Observations: MEMORYSTATUSEX fields (dwMemoryLoad, then the seven ULONGLONGs). */
__declspec(dllexport) volatile ULONGLONG MemoryStatusGlobal[8];
__declspec(dllexport) volatile ULONGLONG MemoryStatusBasicPageSize, MemoryStatusBasicPhysicalPages;
__declspec(dllexport) volatile ULONGLONG MemoryStatusSnapshots[SNAP_COUNT][12];
/* Return lengths for 0x58, 0x60 and too-small queries; NTSTATUS of error cases. */
__declspec(dllexport) volatile ULONG MemoryStatusReturnLength[3];
__declspec(dllexport) volatile NTSTATUS_T MemoryStatusErrorStatus[5];
__declspec(dllexport) volatile ULONGLONG MemoryStatusPsapi[9];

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

static query_process_proc query_process;
static query_system_proc query_system;
static memory_info_proc memory_info;

static void reached(enum stage stage)
{
    MemoryStatusStage = stage;
    MemoryStatusChecks |= CHECK_BIT(stage);
}

/* Records only the first failure. detail names the exact check inside the stage. */
static void failed(enum stage stage, DWORD detail, NTSTATUS_T status)
{
    if (MemoryStatusFailedStage) return;
    MemoryStatusFailedStage = stage;
    MemoryStatusDetail = detail;
    MemoryStatusNtStatus = status;
    MemoryStatusError = GetLastError();
}

static ULONGLONG distance(ULONGLONG a, ULONGLONG b) { return a > b ? a - b : b - a; }

static BOOL peaks_hold(const vm_counters_ex *c)
{
    return c->PeakVirtualSize >= c->VirtualSize && c->PeakWorkingSetSize >= c->WorkingSetSize &&
           c->PeakPagefileUsage >= c->PagefileUsage;
}

/* Fills *c with an EX query on the current process and records it. */
static NTSTATUS_T snapshot(unsigned int index, vm_counters_ex *c)
{
    ULONGLONG words[12];
    ULONG length = 0;
    NTSTATUS_T status;
    unsigned int i;
    memset(c, 0, sizeof(*c));
    status = query_process(GetCurrentProcess(), PROCESS_VM_COUNTERS, c, sizeof(*c), &length);
    if (status == ST_SUCCESS && length != sizeof(*c)) status = ST_INFO_LENGTH_MISMATCH;
    memcpy(words, c, sizeof(words));
    for (i = 0; i < 12; i++) MemoryStatusSnapshots[index][i] = words[i];
    return status;
}

/* One stage over a snapshot: query, then check peaks plus the given deltas. */
static BOOL step(enum stage stage, unsigned int index, vm_counters_ex *c)
{
    NTSTATUS_T status = snapshot(index, c);
    if (status != ST_SUCCESS) { failed(stage, 1, status); return FALSE; }
    if (!peaks_hold(c)) { failed(stage, 2, status); return FALSE; }
    return TRUE;
}

DWORD WINAPI MemoryStatusMain(void *peb)
{
    const ULONGLONG reserve = MemoryStatusReserveBytes, commit = MemoryStatusCommitBytes;
    const ULONGLONG tolerance = MemoryStatusToleranceBytes;
    HMODULE ntdll = GetModuleHandleW(L"ntdll.dll"), kernel32 = GetModuleHandleW(L"kernel32.dll");
    system_basic_information basic;
    vm_counters_ex base = {0}, reserved = {0}, committed = {0}, touched = {0}, decommitted = {0}, released = {0};
    unsigned char *region = NULL;
    NTSTATUS_T status;
    ULONG length;

    (void)peb;
    if (!commit || commit >= reserve || tolerance >= commit) { failed(STAGE_RESOLVE, 99, 0); goto done; }

    /* 1: entry points, all resolved at run time */
    if (ntdll)
    {
        query_process = (query_process_proc)GetProcAddress(ntdll, "NtQueryInformationProcess");
        query_system = (query_system_proc)GetProcAddress(ntdll, "NtQuerySystemInformation");
    }
    if (kernel32) memory_info = (memory_info_proc)GetProcAddress(kernel32, "K32GetProcessMemoryInfo");
    if (!query_process || !query_system || !memory_info) { failed(STAGE_RESOLVE, 1, 0); goto done; }
    reached(STAGE_RESOLVE);

    /* 2: the reference values GlobalMemoryStatusEx is defined in terms of */
    memset(&basic, 0, sizeof(basic));
    status = query_system(SYSTEM_BASIC_INFORMATION_CLASS, &basic, sizeof(basic), &length);
    MemoryStatusBasicPageSize = basic.PageSize;
    MemoryStatusBasicPhysicalPages = basic.NumberOfPhysicalPages;
    if (status != ST_SUCCESS || basic.PageSize != 4096 || !basic.NumberOfPhysicalPages ||
        basic.MaximumUserModeAddress <= basic.MinimumUserModeAddress)
    { failed(STAGE_BASIC, 1, status); goto done; }
    reached(STAGE_BASIC);

    /* 3: dwLength must be exact */
    {
        MEMORYSTATUSEX bad;
        memset(&bad, 0, sizeof(bad));
        bad.dwLength = sizeof(bad) - 4;
        SetLastError(0);
        if (GlobalMemoryStatusEx(&bad) || GetLastError() != ERROR_INVALID_PARAMETER)
            failed(STAGE_GLOBAL_BAD_LENGTH, 1, 0);
        else reached(STAGE_GLOBAL_BAD_LENGTH);
    }

    /* 4: the call that fails today when ProcessVmCounters is missing */
    {
        MEMORYSTATUSEX ms;
        const ULONGLONG total_virtual = basic.MaximumUserModeAddress - basic.MinimumUserModeAddress + 1;
        memset(&ms, 0, sizeof(ms));
        ms.dwLength = sizeof(ms);
        SetLastError(0);
        if (!GlobalMemoryStatusEx(&ms)) { failed(STAGE_GLOBAL, 1, 0); goto done; }
        MemoryStatusGlobal[0] = ms.dwMemoryLoad;
        MemoryStatusGlobal[1] = ms.ullTotalPhys;
        MemoryStatusGlobal[2] = ms.ullAvailPhys;
        MemoryStatusGlobal[3] = ms.ullTotalPageFile;
        MemoryStatusGlobal[4] = ms.ullAvailPageFile;
        MemoryStatusGlobal[5] = ms.ullTotalVirtual;
        MemoryStatusGlobal[6] = ms.ullAvailVirtual;
        MemoryStatusGlobal[7] = ms.ullAvailExtendedVirtual;
        if (ms.dwLength != sizeof(ms)) failed(STAGE_GLOBAL, 2, 0);
        else if (ms.ullTotalPhys != (ULONGLONG)basic.NumberOfPhysicalPages * basic.PageSize) failed(STAGE_GLOBAL, 3, 0);
        else if (!ms.ullAvailPhys || ms.ullAvailPhys > ms.ullTotalPhys) failed(STAGE_GLOBAL, 4, 0);
        else if (ms.dwMemoryLoad > 100) failed(STAGE_GLOBAL, 5, 0);
        else if (!ms.ullTotalPageFile || ms.ullAvailPageFile > ms.ullTotalPageFile) failed(STAGE_GLOBAL, 6, 0);
        else if (ms.ullTotalVirtual != total_virtual) failed(STAGE_GLOBAL, 7, 0);
        else if (!ms.ullAvailVirtual || ms.ullAvailVirtual > ms.ullTotalVirtual) failed(STAGE_GLOBAL, 8, 0);
        else if (ms.ullAvailExtendedVirtual) failed(STAGE_GLOBAL, 9, 0);
        else reached(STAGE_GLOBAL);
    }

    /* 5: VM_COUNTERS (0x58) copies exactly 0x58 bytes */
    {
        unsigned char buffer[0x70];
        vm_counters_ex *c = (vm_counters_ex *)buffer;
        unsigned int i;
        BOOL untouched = TRUE;
        memset(buffer, 0xa5, sizeof(buffer));
        length = 0;
        status = query_process(GetCurrentProcess(), PROCESS_VM_COUNTERS, buffer, 0x58, &length);
        MemoryStatusReturnLength[0] = length;
        for (i = 0x58; i < sizeof(buffer); i++) if (buffer[i] != 0xa5) untouched = FALSE;
        if (status != ST_SUCCESS) failed(STAGE_COUNTERS, 1, status);
        else if (length != 0x58) failed(STAGE_COUNTERS, 2, status);
        else if (!untouched) failed(STAGE_COUNTERS, 3, status);
        else if (!c->VirtualSize || !c->PagefileUsage || c->PageFaultCount == 0xa5a5a5a5u) failed(STAGE_COUNTERS, 4, status);
        else if (c->PeakVirtualSize < c->VirtualSize || c->PeakWorkingSetSize < c->WorkingSetSize ||
                 c->PeakPagefileUsage < c->PagefileUsage) failed(STAGE_COUNTERS, 5, status);
        else reached(STAGE_COUNTERS);
    }

    /* 6: VM_COUNTERS_EX (0x60) copies exactly 0x60 bytes; PrivateUsage == PagefileUsage */
    {
        unsigned char buffer[0x70];
        vm_counters_ex *c = (vm_counters_ex *)buffer;
        unsigned int i;
        BOOL untouched = TRUE;
        memset(buffer, 0xa5, sizeof(buffer));
        length = 0;
        status = query_process(GetCurrentProcess(), PROCESS_VM_COUNTERS, buffer, 0x60, &length);
        MemoryStatusReturnLength[1] = length;
        for (i = 0x60; i < sizeof(buffer); i++) if (buffer[i] != 0xa5) untouched = FALSE;
        if (status != ST_SUCCESS) failed(STAGE_COUNTERS_EX, 1, status);
        else if (length != 0x60) failed(STAGE_COUNTERS_EX, 2, status);
        else if (!untouched) failed(STAGE_COUNTERS_EX, 3, status);
        else if (c->PrivateUsage != c->PagefileUsage) failed(STAGE_COUNTERS_EX, 4, status);
        else if (!peaks_hold(c)) failed(STAGE_COUNTERS_EX, 5, status);
        else reached(STAGE_COUNTERS_EX);
    }

    /* 7: errors that behave the same on Windows and pinned Wine */
    {
        vm_counters_ex c;
        BOOL ok = TRUE;
        length = 0;
        MemoryStatusErrorStatus[0] = query_process(GetCurrentProcess(), PROCESS_VM_COUNTERS, &c, 0x50, &length);
        MemoryStatusReturnLength[2] = length;
        /* Pinned Wine reports the needed 0x60; Windows does not promise a length here. */
        if (MemoryStatusErrorStatus[0] != ST_INFO_LENGTH_MISMATCH || (length && length != 0x60)) { failed(STAGE_ERRORS, 1, MemoryStatusErrorStatus[0]); ok = FALSE; }
        MemoryStatusErrorStatus[1] = query_process(GetCurrentProcess(), PROCESS_VM_COUNTERS, NULL, 0x60, NULL);
        if (ok && MemoryStatusErrorStatus[1] != ST_ACCESS_VIOLATION) { failed(STAGE_ERRORS, 2, MemoryStatusErrorStatus[1]); ok = FALSE; }
        MemoryStatusErrorStatus[2] = query_process((HANDLE)(ULONG_PTR)0x7ff0, PROCESS_VM_COUNTERS, &c, 0x60, NULL);
        if (ok && MemoryStatusErrorStatus[2] != ST_INVALID_HANDLE) { failed(STAGE_ERRORS, 3, MemoryStatusErrorStatus[2]); ok = FALSE; }
        if (ok) reached(STAGE_ERRORS);
    }

    /* 8: K32GetProcessMemoryInfo agrees with the 0x58 query; short cb is rejected.
     * Only the base structure is checked: Wine and Windows differ on the EX form. */
    {
        process_memory_counters pmc;
        vm_counters_ex c;
        memset(&pmc, 0, sizeof(pmc));
        SetLastError(0);
        if (memory_info(GetCurrentProcess(), &pmc, 40) || GetLastError() != ERROR_INSUFFICIENT_BUFFER)
        { failed(STAGE_PSAPI, 1, 0); goto after_psapi; }
        memset(&pmc, 0, sizeof(pmc));
        if (!memory_info(GetCurrentProcess(), &pmc, sizeof(pmc))) { failed(STAGE_PSAPI, 2, 0); goto after_psapi; }
        status = snapshot(SNAP_BASELINE, &c);
        MemoryStatusPsapi[0] = pmc.cb;
        MemoryStatusPsapi[1] = pmc.PageFaultCount;
        MemoryStatusPsapi[2] = pmc.PeakWorkingSetSize;
        MemoryStatusPsapi[3] = pmc.WorkingSetSize;
        MemoryStatusPsapi[4] = pmc.QuotaPagedPoolUsage;
        MemoryStatusPsapi[5] = pmc.QuotaNonPagedPoolUsage;
        MemoryStatusPsapi[6] = pmc.PagefileUsage;
        MemoryStatusPsapi[7] = pmc.PeakPagefileUsage;
        MemoryStatusPsapi[8] = pmc.QuotaPeakPagedPoolUsage;
        if (status != ST_SUCCESS) failed(STAGE_PSAPI, 3, status);
        else if (pmc.cb != sizeof(pmc)) failed(STAGE_PSAPI, 4, 0);
        else if (distance(pmc.WorkingSetSize, c.WorkingSetSize) > tolerance ||
                 distance(pmc.PagefileUsage, c.PagefileUsage) > tolerance) failed(STAGE_PSAPI, 5, 0);
        else if (pmc.PeakWorkingSetSize < pmc.WorkingSetSize || pmc.PeakPagefileUsage < pmc.PagefileUsage) failed(STAGE_PSAPI, 6, 0);
        else reached(STAGE_PSAPI);
    }
after_psapi:

    /* 9-13: reservation and commit move different counters */
    if (!step(STAGE_RESERVE, SNAP_BASELINE, &base)) goto handles;
    region = VirtualAlloc(NULL, (SIZE_T)reserve, MEM_RESERVE, PAGE_NOACCESS);
    if (!region) { failed(STAGE_RESERVE, 3, 0); goto handles; }
    if (!step(STAGE_RESERVE, SNAP_RESERVED, &reserved)) goto handles;
    if (reserved.VirtualSize < base.VirtualSize + reserve - tolerance) failed(STAGE_RESERVE, 4, 0);
    else if (distance(reserved.PrivateUsage, base.PrivateUsage) > tolerance) failed(STAGE_RESERVE, 5, 0);
    else reached(STAGE_RESERVE);

    if (!VirtualAlloc(region, (SIZE_T)commit, MEM_COMMIT, PAGE_READWRITE)) { failed(STAGE_COMMIT, 3, 0); goto release; }
    if (!step(STAGE_COMMIT, SNAP_COMMITTED, &committed)) goto release;
    if (committed.PrivateUsage < reserved.PrivateUsage + commit - tolerance) failed(STAGE_COMMIT, 4, 0);
    else if (distance(committed.VirtualSize, reserved.VirtualSize) > tolerance) failed(STAGE_COMMIT, 5, 0);
    else reached(STAGE_COMMIT);

    /* Windows charges the working set only for touched pages; touch every page. */
    {
        ULONGLONG offset;
        for (offset = 0; offset < commit; offset += 4096) ((volatile unsigned char *)region)[offset] = (unsigned char)offset;
    }
    if (!step(STAGE_TOUCH, SNAP_TOUCHED, &touched)) goto release;
    if (touched.WorkingSetSize < reserved.WorkingSetSize + commit - tolerance) failed(STAGE_TOUCH, 4, 0);
    else if (touched.PeakWorkingSetSize < touched.WorkingSetSize) failed(STAGE_TOUCH, 5, 0);
    else reached(STAGE_TOUCH);

    if (!VirtualFree(region, (SIZE_T)commit, MEM_DECOMMIT)) { failed(STAGE_DECOMMIT, 3, 0); goto release; }
    if (!step(STAGE_DECOMMIT, SNAP_DECOMMITTED, &decommitted)) goto release;
    if (distance(decommitted.PrivateUsage, reserved.PrivateUsage) > tolerance) failed(STAGE_DECOMMIT, 4, 0);
    else if (decommitted.VirtualSize < base.VirtualSize + reserve - tolerance) failed(STAGE_DECOMMIT, 5, 0);
    else reached(STAGE_DECOMMIT);

release:
    if (region && VirtualFree(region, 0, MEM_RELEASE))
    {
        region = NULL;
        if (step(STAGE_RELEASE, SNAP_RELEASED, &released))
        {
            if (distance(released.VirtualSize, base.VirtualSize) > tolerance) failed(STAGE_RELEASE, 4, 0);
            else if (distance(released.PrivateUsage, base.PrivateUsage) > tolerance) failed(STAGE_RELEASE, 5, 0);
            else reached(STAGE_RELEASE);
        }
    }
    else if (region) failed(STAGE_RELEASE, 3, 0);

    /* 16: peaks were sampled at the high points above, so they must cover them
     * under both lifetime-peak and observed-snapshot-peak semantics. */
    if ((MemoryStatusChecks & CHECK_BIT(STAGE_TOUCH)) && (MemoryStatusChecks & CHECK_BIT(STAGE_RELEASE)))
    {
        if (released.PeakVirtualSize < base.VirtualSize + reserve - tolerance) failed(STAGE_PEAKS, 1, 0);
        else if (released.PeakPagefileUsage < touched.PagefileUsage) failed(STAGE_PEAKS, 2, 0);
        else if (released.PeakWorkingSetSize < touched.WorkingSetSize) failed(STAGE_PEAKS, 3, 0);
        else reached(STAGE_PEAKS);
    }

handles:
    /* 14-15: a real handle with query rights works; one without them is refused */
    {
        HANDLE process = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, GetCurrentProcessId());
        vm_counters_ex own = {0}, other = {0};
        if (!process) failed(STAGE_REAL_HANDLE, 1, 0);
        else
        {
            MemoryStatusErrorStatus[3] = query_process(process, PROCESS_VM_COUNTERS, &other, sizeof(other), NULL);
            status = snapshot(SNAP_HANDLE, &own);
            if (MemoryStatusErrorStatus[3] != ST_SUCCESS) failed(STAGE_REAL_HANDLE, 2, MemoryStatusErrorStatus[3]);
            else if (status != ST_SUCCESS || distance(own.VirtualSize, other.VirtualSize) > tolerance) failed(STAGE_REAL_HANDLE, 3, status);
            else reached(STAGE_REAL_HANDLE);
            CloseHandle(process);
        }
        process = OpenProcess(SYNCHRONIZE, FALSE, GetCurrentProcessId());
        if (!process) failed(STAGE_NO_RIGHTS, 1, 0);
        else
        {
            MemoryStatusErrorStatus[4] = query_process(process, PROCESS_VM_COUNTERS, &other, sizeof(other), NULL);
            if (MemoryStatusErrorStatus[4] != ST_ACCESS_DENIED) failed(STAGE_NO_RIGHTS, 2, MemoryStatusErrorStatus[4]);
            else reached(STAGE_NO_RIGHTS);
            CloseHandle(process);
        }
    }

done:
    if (region) VirtualFree(region, 0, MEM_RELEASE);
    if (MemoryStatusChecks == REQUIRED_CHECKS) MemoryStatusStage = STAGE_PEAKS;
    return MemoryStatusChecks == REQUIRED_CHECKS ? 0 : (MemoryStatusFailedStage ? MemoryStatusFailedStage : 0xff);
}
