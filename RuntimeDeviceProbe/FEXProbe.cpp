// SPDX-License-Identifier: GPL-3.0-or-later
// Original bounded host for the pinned FEX fork; see the dependency ledger.
// Executes only the arithmetic bytes below, never external/game code.
#include <FEXCore/Config/Config.h>
#include <FEXCore/Core/Context.h>
#include <FEXCore/Core/CoreState.h>
#include <FEXCore/Core/HostFeatures.h>
#include <FEXCore/Core/SignalDelegator.h>
#include <FEXCore/Core/X86Enums.h>
#include <FEXCore/Debug/InternalThreadState.h>
#include <FEXCore/HLE/SyscallHandler.h>
#include <FEXCore/Utils/AllocatorHooks.h>
#include <FEXCore/Utils/DualMap.h>
#include <mach/mach.h>
#include <sys/mman.h>
#include <sys/sysctl.h>
#include <unistd.h>
#include <cerrno>
#include <cstring>
#include <cstdlib>

extern "C" {
typedef int (*PCProbeObserver)(void *, const char *, int, int);
extern volatile uintptr_t pc_probe_debugger_rx_address;
extern volatile uintptr_t pc_probe_debugger_rx_bytes;
extern volatile int pc_probe_debugger_rx_ready;
int pc_probe_debugger_attached(void);
}

namespace {
constexpr size_t PoolBytes = 32 * 1024 * 1024;
constexpr size_t PageBytes = 16384;
uintptr_t pool;
size_t used;
bool ran;
bool app_owns_pool;

void *map_hook(void *address, size_t length, int protection, int flags, int fd, off_t offset) {
    if (!(protection & PROT_EXEC)) return ::mmap(address, length, protection, flags, fd, offset);
    if (address || fd != -1 || offset || !(flags & MAP_ANON) || !length || length > PoolBytes) {
        errno = EINVAL; return MAP_FAILED;
    }
    size_t rounded = (length + PageBytes - 1) & ~(PageBytes - 1);
    if (rounded > PoolBytes - used) { errno = ENOMEM; return MAP_FAILED; }
    void *result = reinterpret_cast<void *>(pool + used);
    used += rounded;
    return result;
}

int unmap_hook(void *address, size_t length) {
    uintptr_t start = reinterpret_cast<uintptr_t>(address);
    if (start >= pool && start < pool + PoolBytes) {
        if (length > pool + PoolBytes - start) { errno = EINVAL; return -1; }
        // Arena stays alive until every FEX object is destroyed.
        return 0;
    }
    return ::munmap(address, length);
}

class FixtureSyscalls final : public FEXCore::HLE::SyscallHandler {
    uintptr_t guest;
public:
    explicit FixtureSyscalls(uintptr_t address) : guest(address) { OSABI = FEXCore::HLE::SyscallOSABI::OS_GENERIC; }
    uint64_t HandleSyscall(FEXCore::Core::CpuStateFrame *, FEXCore::HLE::SyscallArguments *) override {
        // This fixture has no syscalls. An unexpected call must never appear
        // successful or access the host on behalf of a guest.
        std::abort();
    }
    FEXCore::HLE::ExecutableRangeInfo QueryGuestExecutableRange(FEXCore::Core::InternalThreadState *, uint64_t address) override {
        if (address >= guest && address < guest + PageBytes) return {guest, PageBytes, false};
        return {};
    }
    std::optional<FEXCore::ExecutableFileSectionInfo> LookupExecutableFileSection(FEXCore::Core::InternalThreadState *, uint64_t) override {
        return std::nullopt; // Original anonymous fixture has no backing file.
    }
};
}

static int run_fex(PCProbeObserver observer, void *opaque, bool detached) {
    if (!observer) return 4;
    if (ran || pc_probe_debugger_attached() != (detached ? 0 : 1) || !pc_probe_debugger_rx_ready ||
        pc_probe_debugger_rx_bytes != PoolBytes || sysconf(_SC_PAGESIZE) != PageBytes ||
        !pc_probe_debugger_rx_address || pc_probe_debugger_rx_address % PageBytes) {
        observer(opaque, "fexDebuggerPreparationRequired", 0, 0); return 1;
    }
    ran = true;
    app_owns_pool = detached;
    pool = pc_probe_debugger_rx_address;
    pc_probe_debugger_rx_ready = 0;
    vm_address_t rw = 0;
    vm_prot_t current = 0, maximum = 0;
    if (!observer(opaque, "fexAliasPending", 0, 0)) return 4;
    kern_return_t kr = vm_remap(mach_task_self(), &rw, PoolBytes, 0, VM_FLAGS_ANYWHERE,
        mach_task_self(), pool, FALSE, &current, &maximum, VM_INHERIT_NONE);
    if (kr) { observer(opaque, "fexAliasFailed", kr, 0); return 1; }
    kr = vm_protect(mach_task_self(), rw, PoolBytes, FALSE, VM_PROT_READ | VM_PROT_WRITE);
    if (kr) { vm_deallocate(mach_task_self(), rw, PoolBytes); observer(opaque, "fexAliasProtectFailed", kr, 0); return 2; }
    void *guest = ::mmap(nullptr, PageBytes, PROT_READ | PROT_WRITE, MAP_ANON | MAP_PRIVATE, -1, 0);
    void *stack = ::mmap(nullptr, PageBytes, PROT_READ | PROT_WRITE, MAP_ANON | MAP_PRIVATE, -1, 0);
    if (guest == MAP_FAILED || stack == MAP_FAILED) {
        if (guest != MAP_FAILED) ::munmap(guest, PageBytes);
        if (stack != MAP_FAILED) ::munmap(stack, PageBytes);
        vm_deallocate(mach_task_self(), rw, PoolBytes);
        observer(opaque, "fexGuestAllocationFailed", errno, 0); return 1;
    }
    // Two independent original x86-64 blocks: mov eax,40/41; add eax,2; hlt.
    const unsigned char bytes[] = {0xb8,40,0,0,0,0x83,0xc0,2,0xf4};
    std::memcpy(guest, bytes, sizeof(bytes));
    std::memcpy(static_cast<unsigned char *>(guest) + 64, bytes, sizeof(bytes));
    static_cast<unsigned char *>(guest)[65] = 41;
    if (::mprotect(guest, PageBytes, PROT_READ) != 0) {
        int error = errno;
        ::munmap(guest, PageBytes); ::munmap(stack, PageBytes);
        vm_deallocate(mach_task_self(), rw, PoolBytes);
        observer(opaque, "fexGuestProtectFailed", error, 0); return 2;
    }
    FEXCore::Allocator::mmap = map_hook;
    FEXCore::Allocator::munmap = unmap_hook;
    FEXCore::DualMap::WriteOffset = static_cast<int64_t>(rw) - static_cast<int64_t>(pool);
    FEXCore::Config::Initialize();
    FEXCore::Config::Load();
    FEXCore::Config::Set(FEXCore::Config::CONFIG_IS64BIT_MODE, "1");
    FEXCore::Config::Set(FEXCore::Config::CONFIG_ENABLECODECACHINGWIP, "0");
    FEXCore::Config::Set(FEXCore::Config::CONFIG_MULTIBLOCK, "0");
    int status = 0;
    if (!observer(opaque, "fexContextPending", 0, 0)) status = 4;
    if (!status) {
        FEXCore::HostFeatures features {};
        size_t cache_line = 0, size = sizeof(cache_line);
        if (sysctlbyname("hw.cachelinesize", &cache_line, &size, nullptr, 0) == 0) {
            features.DCacheLineSize = features.ICacheLineSize = static_cast<uint32_t>(cache_line);
        }
        features.CPUMIDRs.push_back(0); // Unknown CPU, conservative baseline features.
        auto context = FEXCore::Context::Context::CreateNewContext(features);
        FEXCore::SignalDelegator signals;
        FixtureSyscalls syscalls(reinterpret_cast<uintptr_t>(guest));
        context->SetSignalDelegator(&signals);
        context->SetSyscallHandler(&syscalls);
        context->EnableExitOnHLT();
        if (!observer(opaque, "fexInitPending", 0, 0)) status = 4;
        else if (!context->InitCore()) status = 3;
        for (int index = 0; !status && index < 2; ++index) {
            if (!observer(opaque, "fexThreadPending", 0, index)) { status = 4; break; }
            auto thread = context->CreateThread(reinterpret_cast<uintptr_t>(guest) + index * 64,
                reinterpret_cast<uintptr_t>(stack) + PageBytes - 256);
            if (!thread) { status = 3; break; }
            auto &state = thread->CurrentFrame->State;
            constexpr uint16_t cs = FEXCore::Core::CPUState::DEFAULT_USER_CS;
            state.private_gdt[cs].L = 1;
            state.private_gdt[cs].D = 0;
            state.private_gdt[cs].P = 1;
            state.private_gdt[cs].S = 1;
            state.private_gdt[cs].DPL = 3;
            state.private_gdt[cs].Type = 11; // Code, readable, accessed.
            state.segment_arrays[0] = state.private_gdt;
            state.cs_idx = (cs << 3) | 3;
            context->SetFlagsFromCompactedEFLAGS(thread, 0x202);
            constexpr size_t call_bytes = FEXCore::Core::InternalThreadState::CALLRET_STACK_SIZE;
            void *call_reservation = ::mmap(nullptr, call_bytes + 2 * PageBytes, PROT_NONE,
                MAP_ANON | MAP_PRIVATE, -1, 0);
            void *call_base = call_reservation == MAP_FAILED ? nullptr : static_cast<char *>(call_reservation) + PageBytes;
            if (!call_base || ::mprotect(call_base, call_bytes, PROT_READ | PROT_WRITE) != 0) {
                if (call_reservation != MAP_FAILED) ::munmap(call_reservation, call_bytes + 2 * PageBytes);
                context->DestroyThread(thread);
                observer(opaque, "fexCallStackAllocationFailed", errno, 0);
                status = 1; break;
            }
            thread->CallRetStackBase = call_base;
            state.callret_sp_base = reinterpret_cast<uintptr_t>(call_base);
            state.callret_sp = state.callret_sp_base + FEXCore::Core::InternalThreadState::CALLRET_DEFAULT_OFFSET;
            if (!observer(opaque, "fexExecutionPending", 0, 42 + index)) status = 4;
            else {
                int attached = pc_probe_debugger_attached();
                if (detached && attached != 0) {
                    observer(opaque, "fexUnexpectedDebugger", 0, attached);
                    status = 6;
                } else {
                    if (detached && !observer(opaque, "fexDebuggerDetached", 0, attached)) status = 4;
                    if (!status) {
                        context->ExecuteThread(thread);
                        uint64_t actual = thread->CurrentFrame->State.gregs[FEXCore::X86State::REG_RAX];
                        if (!observer(opaque, "fexGuestReturned", 0, static_cast<int>(actual))) status = 4;
                        else if (actual != static_cast<uint64_t>(42 + index)) status = 3;
                    }
                }
            }
            context->DestroyThread(thread);
            ::munmap(call_reservation, call_bytes + 2 * PageBytes);
        }
        // Context destruction must happen before hooks/alias are released.
        context.reset();
    }
    FEXCore::Config::Shutdown();
    FEXCore::Allocator::ClearHooks();
    FEXCore::DualMap::WriteOffset = 0;
    ::munmap(guest, PageBytes); ::munmap(stack, PageBytes);
    kr = vm_deallocate(mach_task_self(), rw, PoolBytes);
    if (kr) { observer(opaque, "fexAliasReleaseFailed", kr, 0); status = 5; }
    else if (!observer(opaque, "fexAliasReleased", 0, static_cast<int>(used))) status = 4;
    return status;
}

extern "C" int pc_probe_fex(PCProbeObserver observer, void *opaque) {
    return run_fex(observer, opaque, false);
}

extern "C" int pc_probe_fex_detached(PCProbeObserver observer, void *opaque) {
    int status = run_fex(observer, opaque, true);
    // FEX has stopped and its objects have been destroyed before RX release.
    if (app_owns_pool) {
        kern_return_t kr = vm_deallocate(mach_task_self(), pool, PoolBytes);
        pc_probe_debugger_rx_address = 0;
        pc_probe_debugger_rx_bytes = 0;
        app_owns_pool = false;
        if (kr) { observer(opaque, "fexRXReleaseFailed", kr, 0); status = 5; }
        else if (!observer(opaque, "fexRXReleased", 0, PoolBytes)) status = 4;
    }
    return status;
}
