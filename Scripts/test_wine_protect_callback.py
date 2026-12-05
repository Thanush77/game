#!/usr/bin/env python3
"""Exercise Wine's actual ARM64EC protection wrapper with callback state."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
text = (ROOT / 'ThirdParty/downloads/madeira/wine/dlls/ntdll/signal_arm64ec.c').read_text()
guards = text[text.index('static inline BOOL enter_syscall_callback(void)'):
              text.index('/**********************************************************************\n *           create_cross_process_work_list')]
wrapper = text[text.index('NTSTATUS SYSCALL_API NtProtectVirtualMemory('):
               text.index('NTSTATUS SYSCALL_API NtQuerySystemInformation(')]
image_map = text[text.index('void arm64ec_notify_image_map( void *base )'):
                 text.index('/* ml709b: UNUSED, deliberately.')]
harness = r'''
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdarg.h>
typedef int BOOL;
typedef int32_t NTSTATUS;
typedef uint32_t ULONG;
typedef uintptr_t ULONG_PTR;
typedef uintptr_t HANDLE;
typedef void *PVOID;
typedef size_t SIZE_T;
typedef struct { unsigned char InSyscallCallback; } CHPE_V2_CPU_AREA_INFO;
#define SYSCALL_API
#define TRUE 1
#define FALSE 0
#define PAGE_READWRITE 4
#define PAGE_EXECUTE 0x10
#define PAGE_EXECUTE_READ 0x20
#define PAGE_EXECUTE_READWRITE 0x40
#define PAGE_EXECUTE_WRITECOPY 0x80
#define CrossProcessPreVirtualProtect 1
#define CrossProcessPostVirtualProtect 2
static CHPE_V2_CPU_AREA_INFO cpu_area;
static CHPE_V2_CPU_AREA_INFO *current_area = &cpu_area;
static unsigned notifications, raw_calls, cross_notifications;
static NTSTATUS raw_status;
static int recurse;
static int tracker_held;
static unsigned image_notifications;
static CHPE_V2_CPU_AREA_INFO *get_arm64ec_cpu_area(void) { return current_area; }
static BOOL RtlIsCurrentProcess(HANDLE process) { return process == 1; }
static void *RtlGetCurrentPeb(void) { return NULL; }
static BOOL ios_in_big_image(ULONG_PTR address) { (void)address; return FALSE; }
static BOOL ios_bulk_protect_suppressed(const char *via, void *addr, SIZE_T size, ULONG prot) {
    (void)via; (void)addr; (void)size; (void)prot; return FALSE;
}
static void diagnostic(const char *format, ...) { (void)format; }
#define ERR diagnostic
static void send_cross_process_notification(HANDLE process, int kind, ...) {
    assert(process == 2); (void)kind; cross_notifications++;
}
static NTSTATUS syscall_NtProtectVirtualMemory(HANDLE process, PVOID *addr, SIZE_T *size,
                                               ULONG prot, ULONG *old) {
    (void)process; (void)addr; (void)size; (void)prot;
    raw_calls++; *old = PAGE_READWRITE; return raw_status;
}
NTSTATUS NtProtectVirtualMemory(HANDLE, PVOID *, SIZE_T *, ULONG, ULONG *);
static void notification(void *address, SIZE_T size, ULONG prot, BOOL post, NTSTATUS status) {
    (void)prot; (void)post; (void)status;
    if (current_area) assert(current_area->InSyscallCallback == 1);
    assert(!tracker_held); /* Re-entry would acquire the same tracker lock. */
    notifications++;
    if (recurse) {
        ULONG old;
        unsigned before = notifications;
        NtProtectVirtualMemory(1, &address, &size, PAGE_READWRITE, &old);
        assert(notifications == before);
        assert(cpu_area.InSyscallCallback == 1);
    }
}
static void (*pNotifyMemoryProtect)(void *, SIZE_T, ULONG, BOOL, NTSTATUS) = notification;
static void image_notification(void *address) {
    SIZE_T size = 4096; ULONG old;
    unsigned before = notifications;
    image_notifications++;
    tracker_held = 1;
    NtProtectVirtualMemory(1, &address, &size, PAGE_READWRITE, &old);
    tracker_held = 0;
    assert(notifications == before);
}
static void (*pNotifyImageMap)(void *) = image_notification;
'''
cases = r'''
static void request(HANDLE process, ULONG prot) {
    PVOID address = (void *)(uintptr_t)0x10000;
    SIZE_T bytes = 4096;
    ULONG old = 0;
    assert(NtProtectVirtualMemory(process, &address, &bytes, prot, &old) == raw_status);
    if (current_area) assert(cpu_area.InSyscallCallback == 0);
}
int main(void) {
    /* Back-to-back executable changes must notify even without any wait or
     * unrelated syscall between them. Cross the 64-entry diagnostic cap. */
    for (unsigned i = 0; i < 70; ++i) {
        unsigned before = notifications;
        request(1, i & 1 ? PAGE_EXECUTE_READWRITE : PAGE_EXECUTE_READ);
        assert(notifications == before + 2);
    }
    request(1, PAGE_READWRITE);
    assert(notifications == 142);
    raw_status = (NTSTATUS)0xc000000du;
    request(1, PAGE_EXECUTE_READ);
    assert(notifications == 144);
    raw_status = 0;
    request(2, PAGE_EXECUTE_READ);
    assert(cross_notifications == 2 && notifications == 144);
    pNotifyMemoryProtect = NULL;
    request(1, PAGE_EXECUTE_READ);
    pNotifyMemoryProtect = notification;
    current_area = NULL;
    request(1, PAGE_EXECUTE_READ);
    current_area = &cpu_area;
    recurse = 1;
    request(1, PAGE_EXECUTE_READ);
    recurse = 0;
    cpu_area.InSyscallCallback = 1;
    PVOID address = (void *)(uintptr_t)0x10000;
    SIZE_T bytes = 4096; ULONG old;
    unsigned before = notifications;
    assert(NtProtectVirtualMemory(1, &address, &bytes, PAGE_EXECUTE_READ, &old) == 0);
    assert(cpu_area.InSyscallCallback == 1 && notifications == before);
    assert(raw_calls == 79);
    cpu_area.InSyscallCallback = 0;
    arm64ec_notify_image_map(address);
    assert(cpu_area.InSyscallCallback == 0 && image_notifications == 1);
    cpu_area.InSyscallCallback = 1;
    arm64ec_notify_image_map(address);
    assert(cpu_area.InSyscallCallback == 1 && image_notifications == 2);
    arm64ec_notify_image_map(NULL);
    assert(cpu_area.InSyscallCallback == 1 && image_notifications == 2);
    pNotifyImageMap = NULL;
    arm64ec_notify_image_map(address);
    assert(cpu_area.InSyscallCallback == 1 && image_notifications == 2);
    assert(raw_calls == 81);
    puts("ARM64EC callback regression passed: consecutive protects, errors, recursion, image-map lock re-entry, preserved callback state");
}
'''
with tempfile.TemporaryDirectory(prefix='wine-protect-callback-') as tmp:
    source, executable = Path(tmp) / 'test.c', Path(tmp) / 'test'
    source.write_text(harness + guards + wrapper + image_map + cases)
    subprocess.run(['xcrun', 'clang', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', str(source), '-o', str(executable)], check=True)
    subprocess.run([str(executable)], check=True)
