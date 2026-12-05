// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeWineBridge.h"
// These are the Wine Unix library's native C exports (WINE_UNIX_LIB ABI),
// not pointers into unsigned Windows PE code. LARGE_INTEGER's storage is int64_t.
extern int32_t NtQueryPerformanceCounter(int64_t *counter, int64_t *frequency);
extern int32_t NtQuerySystemTime(int64_t *time);
PCJitFreeClockProvider pc_jit_free_wine_clock_provider(void) {
    return (PCJitFreeClockProvider){NtQueryPerformanceCounter,NtQuerySystemTime};
}

void pc_jit_free_wine_run_process(const PCJitFreeModule *modules,size_t count,
                                 size_t main_index,const PCJitFreeProcessConfig *config,
                                 PCJitFreeResult *result) {
    const PCJitFreeClockProvider provider={NtQueryPerformanceCounter,NtQuerySystemTime};
    pc_jit_free_run_process(modules,count,main_index,&provider,config,result);
}

void pc_jit_free_wine_run_modules(const PCJitFreeModule *modules, size_t module_count,
                                  size_t main_index, PCJitFreeResult *result) {
    const PCJitFreeClockProvider provider = {NtQueryPerformanceCounter, NtQuerySystemTime};
    pc_jit_free_run_modules(modules,module_count,main_index,&provider,result);
}

void pc_jit_free_wine_run(uint8_t *image, size_t length, uint64_t base,
                          uint32_t entry, const PCJitFreeImport *imports, size_t import_count,
                          const PCJitFreeSection *sections, size_t section_count,
                          PCJitFreeResult *result) {
    const PCJitFreeClockProvider provider = {NtQueryPerformanceCounter, NtQuerySystemTime};
    pc_jit_free_run(image, length, base, entry, imports, import_count,
                    sections, section_count, &provider, result);
}

void pc_jit_free_wine_run_with_tls(uint8_t *image, size_t length, uint64_t base,
                                  uint32_t entry, const PCJitFreeImport *imports, size_t import_count,
                                  const PCJitFreeSection *sections, size_t section_count,
                                  const PCJitFreeTLS *tls, PCJitFreeResult *result) {
    const PCJitFreeClockProvider provider = {NtQueryPerformanceCounter, NtQuerySystemTime};
    pc_jit_free_run_with_tls(image, length, base, entry, imports, import_count,
                             sections, section_count, tls, &provider, result);
}
