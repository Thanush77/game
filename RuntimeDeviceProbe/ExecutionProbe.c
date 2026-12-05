#include "ExecutionProbe.h"
#include <errno.h>
#include <libkern/OSCacheControl.h>
#include <stdint.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/sysctl.h>
#include <unistd.h>
#include <TargetConditionals.h>
#include <pthread.h>
#include <mach/mach.h>

volatile uintptr_t pc_probe_debugger_rx_address = 0;
volatile int pc_probe_debugger_rx_ready = 0;
volatile uintptr_t pc_probe_debugger_rx_bytes = 0;
volatile int pc_probe_pool_check_requested = 0;

int pc_probe_debugger_pool_check(PCProbeObserver observer, void *context) {
    if (!observer) return 4;
#if TARGET_OS_IOS && !TARGET_OS_SIMULATOR && defined(__aarch64__)
    const vm_size_t page = (vm_size_t)sysconf(_SC_PAGESIZE);
    const vm_size_t bytes = pc_probe_debugger_rx_bytes;
    const vm_address_t rx = pc_probe_debugger_rx_address;
    if (pc_probe_debugger_attached() != 0 || !pc_probe_pool_check_requested ||
        !pc_probe_debugger_rx_ready || page != 16384 || !rx || rx % page ||
        (bytes != (32ull << 20) && bytes != (128ull << 20) && bytes != (512ull << 20)) ||
        rx > UINTPTR_MAX - bytes) {
        observer(context, "detachedPoolPreparationRequired", 0, 0);
        return 1;
    }
    pc_probe_debugger_rx_ready = 0;
    vm_address_t rw = 0;
    vm_prot_t current = 0, maximum = 0;
    kern_return_t kr = vm_remap(mach_task_self(), &rw, bytes, 0, VM_FLAGS_ANYWHERE,
        mach_task_self(), rx, FALSE, &current, &maximum, VM_INHERIT_NONE);
    if (kr != KERN_SUCCESS) {
        observer(context, "poolAliasFailed", kr, 0);
        return 1;
    }
    int status = 0;
    kr = vm_protect(mach_task_self(), rw, bytes, FALSE, VM_PROT_READ | VM_PROT_WRITE);
    if (kr != KERN_SUCCESS) {
        observer(context, "poolWriteProtectionFailed", kr, 0);
        status = 2;
    } else {
        if (!observer(context, "allPagesExecutionPending", 0, (int)(bytes / page))) status = 4;
        unsigned calls = 0;
        for (vm_size_t offset = 0; !status && offset < bytes; offset += page) {
            // Sparse priming touches the first byte. Also execute near the
            // end of the same page to verify permission covers the whole page.
            const vm_size_t positions[] = {offset, offset + page - 8};
            for (unsigned position = 0; !status && position < 2; ++position) {
                volatile uint32_t *code = (volatile uint32_t *)(rw + positions[position]);
                for (int expected = 42; expected <= 43; ++expected) {
                    code[0] = 0x52800000u | ((uint32_t)expected << 5);
                    code[1] = 0xd65f03c0u;
                    sys_icache_invalidate((void *)(rw + positions[position]), 8);
                    sys_icache_invalidate((void *)(rx + positions[position]), 8);
                    if (*(volatile uint32_t *)(rx + positions[position]) != code[0] ||
                        ((int (*)(void))(rx + positions[position]))() != expected) {
                        observer(context, "poolCodeMismatch", 0, (int)(offset / page));
                        status = 3; break;
                    }
                    ++calls;
                }
            }
            if (!status && (offset + page) % (64ull << 20) == 0 &&
                !observer(context, "poolPagesVerified", 0, (int)((offset + page) / page))) status = 4;
        }
        if (!status && !observer(context, "poolAllCodeReturned", 0, calls)) status = 4;
    }
    kr = vm_deallocate(mach_task_self(), rw, bytes);
    if (kr != KERN_SUCCESS) { observer(context, "poolAliasReleaseFailed", kr, 0); status = 5; }
    // Detached debugger handed ownership over; release both mappings here.
    kr = vm_deallocate(mach_task_self(), rx, bytes);
    if (kr != KERN_SUCCESS) { observer(context, "poolRXReleaseFailed", kr, 0); status = 5; }
    pc_probe_debugger_rx_address = 0;
    pc_probe_debugger_rx_bytes = 0;
    if (!status && !observer(context, "poolReleased", 0, 0)) status = 4;
    return status;
#else
    observer(context, "physicalIPhoneRequired", 0, 0);
    return 3;
#endif
}

int pc_probe_debugger_alias(PCProbeObserver observer, void *context) {
    if (!observer) return 4;
#if TARGET_OS_IOS && !TARGET_OS_SIMULATOR && defined(__aarch64__)
    if (pc_probe_debugger_attached() != 1 || !pc_probe_debugger_rx_ready) {
        observer(context, "debuggerPreparationRequired", 0, 0);
        return 1;
    }
    long page_size = sysconf(_SC_PAGESIZE);
    vm_address_t rx = (vm_address_t)pc_probe_debugger_rx_address, rw = 0;
    pc_probe_debugger_rx_ready = 0;
    if (page_size <= 0 || !rx || rx % (uintptr_t)page_size) {
        observer(context, "invalidDebuggerAllocation", 0, 0);
        return 1;
    }
    vm_prot_t current = 0, maximum = 0;
    if (!observer(context, "aliasAllocationPending", 0, 0)) return 4;
    kern_return_t kr = vm_remap(mach_task_self(), &rw, (vm_size_t)page_size, 0,
        VM_FLAGS_ANYWHERE, mach_task_self(), rx, FALSE, &current, &maximum,
        VM_INHERIT_NONE);
    if (kr != KERN_SUCCESS) {
        observer(context, "aliasAllocationFailed", kr, 0);
        return 1;
    }
    int status = 0;
    kr = vm_protect(mach_task_self(), rw, (vm_size_t)page_size, FALSE,
                    VM_PROT_READ | VM_PROT_WRITE);
    if (kr != KERN_SUCCESS) {
        observer(context, "aliasWriteProtectionFailed", kr, 0);
        status = 2;
    } else {
        volatile uint32_t *code = (volatile uint32_t *)rw;
        for (int expected = 42; expected <= 43; ++expected) {
            if (!observer(context, "aliasWritePending", 0, expected)) { status = 4; break; }
            code[0] = 0x52800000u | ((uint32_t)expected << 5);
            code[1] = 0xd65f03c0u;
            sys_icache_invalidate((void *)rw, 8);
            sys_icache_invalidate((void *)rx, 8);
            if (*(volatile uint32_t *)rx != code[0]) {
                observer(context, "aliasCoherenceFailed", 0, expected);
                status = 3; break;
            }
            if (!observer(context, "aliasExecutionPending", 0, expected)) { status = 4; break; }
            int actual = ((int (*)(void))rx)();
            if (!observer(context, "aliasCodeReturned", 0, actual)) { status = 4; break; }
            if (actual != expected) { status = 3; break; }
        }
    }
    kr = vm_deallocate(mach_task_self(), rw, (vm_size_t)page_size);
    if (kr != KERN_SUCCESS) {
        observer(context, "aliasReleaseFailed", kr, 0);
        status = 5;
    } else if (!observer(context, "aliasReleased", 0, 0)) status = 4;
    // The debugger releases RX after the app has recorded the result.
    return status;
#else
    observer(context, "physicalIPhoneRequired", 0, 0);
    return 3;
#endif
}

const char *pc_probe_architecture(void) {
#if defined(__aarch64__)
    return "arm64";
#elif defined(__x86_64__)
    return "x86_64";
#else
    return "unsupported";
#endif
}

const char *pc_probe_hardware(void) {
    static char model[256];
    size_t size = sizeof(model);
    if (sysctlbyname("hw.machine", model, &size, NULL, 0) != 0) return "unavailable";
    model[sizeof(model) - 1] = '\0';
    return model;
}

int pc_probe_debugger_attached(void) {
    struct kinfo_proc info = {0};
    size_t size = sizeof(info);
    int mib[] = {CTL_KERN, KERN_PROC, KERN_PROC_PID, getpid()};
    if (sysctl(mib, 4, &info, &size, NULL, 0) != 0 || size != sizeof(info)) return -1;
    return (info.kp_proc.p_flag & P_TRACED) != 0;
}

int pc_probe_run(PCProbeObserver observer, void *context) {
    if (!observer) return 4;
    long page_size = sysconf(_SC_PAGESIZE);
    if (page_size <= 0) {
        observer(context, "pageSizeUnavailable", errno, 0);
        return 1;
    }
    size_t page = (size_t)page_size;
    if (!observer(context, "allocationPending", 0, 0)) return 4;
    void *memory = mmap(NULL, page, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
    if (memory == MAP_FAILED) {
        int error = errno;
        observer(context, "allocationFailed", error, 0);
        return 1;
    }

    int status = 0;
    for (int expected = 42; expected <= 43; expected++) {
        if (expected == 43) {
            if (!observer(context, "rewriteProtectionPending", 0, expected)) { status = 4; break; }
            if (mprotect(memory, page, PROT_READ | PROT_WRITE) != 0) {
                int error = errno;
                observer(context, "rewriteProtectionFailed", error, expected);
                status = 2; break;
            }
        }
        // Original, bounded native instructions. Pages are never W+X.
#if defined(__aarch64__)
        uint32_t code[] = {0x52800000u | ((uint32_t)expected << 5), 0xd65f03c0u};
#elif defined(__x86_64__)
        unsigned char code[] = {0xb8, (unsigned char)expected, 0x00, 0x00, 0x00, 0xc3};
#else
        observer(context, "architectureUnsupported", 0, 0);
        status = 3; break;
#endif
#if defined(__aarch64__) || defined(__x86_64__)
        memcpy(memory, code, sizeof(code));
        sys_icache_invalidate(memory, sizeof(code));
        if (!observer(context, "executeProtectionPending", 0, expected)) { status = 4; break; }
        if (mprotect(memory, page, PROT_READ | PROT_EXEC) != 0) {
            int error = errno;
            observer(context, "executeProtectionFailed", error, expected);
            status = 2; break;
        }
        if (!observer(context, "executionPending", 0, expected)) { status = 4; break; }
        int actual = ((int (*)(void))memory)();
        if (!observer(context, "generatedCodeReturned", 0, actual)) { status = 4; break; }
        if (actual != expected) {
            observer(context, "resultMismatch", 0, actual);
            status = 3; break;
        }
#endif
    }
    if (munmap(memory, page) != 0) {
        int error = errno;
        observer(context, "releaseFailed", error, 0);
        status = 5;
    }
    return status;
}

int pc_probe_jit_allocation(PCProbeObserver observer, void *context) {
    if (!observer) return 4;
#if TARGET_OS_IOS && !TARGET_OS_SIMULATOR && defined(__aarch64__)
    if (__builtin_available(iOS 17.4, *)) {
        // Hardware support is not entitlement/authorization evidence.
        int supported = pthread_jit_write_protect_supported_np();
        if (!observer(context, "perThreadProtectionSupported", 0, supported)) return 4;
    } else {
        observer(context, "jitQueryAPIUnavailable", 0, 0);
        return 3;
    }
    long page_size = sysconf(_SC_PAGESIZE);
    if (page_size <= 0) {
        observer(context, "pageSizeUnavailable", errno, 0);
        return 1;
    }
    if (!observer(context, "jitAllocationPending", 0, 0)) return 4;
    // Request the public MAP_JIT allocation contract without changing signing
    // permissions. Record denial. Even if granted, do not write, call a JIT
    // callback, or execute anything: allocation is not execution permission.
    void *memory = mmap(NULL, (size_t)page_size, PROT_READ | PROT_WRITE | PROT_EXEC,
                        MAP_PRIVATE | MAP_ANON | MAP_JIT, -1, 0);
    if (memory == MAP_FAILED) {
        int error = errno;
        observer(context, "jitAllocationFailed", error, 0);
        return 1;
    }
    int saved = observer(context, "jitAllocationSucceeded", 0, 0);
    if (munmap(memory, (size_t)page_size) != 0) {
        int error = errno;
        observer(context, "releaseFailed", error, 0);
        return 5;
    }
    if (!saved || !observer(context, "jitAllocationReleased", 0, 0)) return 4;
    return 0;
#else
    observer(context, "physicalIPhoneRequired", 0, 0);
    return 3;
#endif
}
