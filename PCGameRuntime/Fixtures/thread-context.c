/* Original Windows x64 suspension/register conformance workload. */
#include <windows.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

enum { SAMPLES = 24 };
#define SENTINEL UINT64_C(0x123456789abcdef0)
typedef struct {
    volatile LONG stop;
    volatile LONG64 progress;
    uint64_t final_register;
    HANDLE ready;
} Worker;

static DWORD WINAPI run_blocked_worker(void *argument) {
    HANDLE ready = argument;
    if (!SetEvent(ready)) return 1;
    Sleep(1000);
    return 0;
}

/* Keep a known nonvolatile guest register live throughout the loop. The
 * controller changes it through SetThreadContext, then checks both the next
 * captured context and the value the worker itself eventually observes. */
__attribute__((noinline)) static DWORD WINAPI run_worker(void *argument) {
    Worker *worker = argument;
    register uint64_t value __asm__("r12") = SENTINEL;
    __asm__ volatile("" : "+r"(value));
    if (!SetEvent(worker->ready)) return 1;
    while (!worker->stop) {
        __asm__ volatile("" : "+r"(value) : : "memory");
        worker->progress++;
    }
    worker->final_register = value;
    return 0;
}

static int fail(const char *stage, DWORD error) {
    fprintf(stderr, "thread-context: %s failed (error=%lu)\n", stage, (unsigned long)error);
    fflush(stderr);
    ExitProcess(1);
    return 1;
}

/* A native Wine wait must expose a Windows image PC, rather than the host
 * kernel address or the executable copy's address. This complements the
 * busy-worker test; it does not claim blocked-thread context writes work. */
static void check_blocked_addresses(void) {
    for (int sample = 0; sample < 4; ++sample) {
        HANDLE ready = CreateEventW(NULL, TRUE, FALSE, NULL);
        if (!ready) fail("blocked ready event", GetLastError());
        HANDLE thread = CreateThread(NULL, 0, run_blocked_worker, ready, 0, NULL);
        if (!thread) fail("blocked thread", GetLastError());
        if (WaitForSingleObject(ready, 10000) != WAIT_OBJECT_0)
            fail("blocked ready", GetLastError());
        Sleep(10);
        if (SuspendThread(thread) != 0) fail("blocked suspend", GetLastError());
        CONTEXT context __attribute__((aligned(16))) = {0};
        context.ContextFlags = CONTEXT_CONTROL | CONTEXT_INTEGER;
        if (!GetThreadContext(thread, &context)) fail("blocked context", GetLastError());
        MEMORY_BASIC_INFORMATION code = {0};
        if (!VirtualQuery((void *)(uintptr_t)context.Rip, &code, sizeof(code)) ||
            code.State != MEM_COMMIT || code.Type != MEM_IMAGE || !code.AllocationBase)
            fail("blocked Windows image", (DWORD)sample);
        IMAGE_DOS_HEADER *dos = code.AllocationBase;
        if (dos->e_magic != IMAGE_DOS_SIGNATURE || dos->e_lfanew < 0 || dos->e_lfanew > 0x1000)
            fail("blocked image header", (DWORD)sample);
        IMAGE_NT_HEADERS64 *nt = (void *)((char *)dos + dos->e_lfanew);
        uint64_t base = (uint64_t)(uintptr_t)code.AllocationBase;
        if (nt->Signature != IMAGE_NT_SIGNATURE || context.Rip < base ||
            context.Rip - base >= nt->OptionalHeader.SizeOfImage) {
            fprintf(stderr, "thread-context: blocked sample=%d RIP=%llx image=%p size=%lx\n",
                    sample, (unsigned long long)context.Rip, code.AllocationBase,
                    (unsigned long)nt->OptionalHeader.SizeOfImage);
            fail("blocked logical instruction pointer", (DWORD)sample);
        }
        if (ResumeThread(thread) != 1) fail("blocked resume", GetLastError());
        if (WaitForSingleObject(thread, 10000) != WAIT_OBJECT_0)
            fail("blocked join", GetLastError());
        DWORD code_result = 1;
        if (!GetExitCodeThread(thread, &code_result) || code_result)
            fail("blocked worker exit", code_result);
        CloseHandle(thread);
        CloseHandle(ready);
    }
}

int main(void) {
    char multiblock[32] = {0}, max_inst[32] = {0};
    GetEnvironmentVariableA("FEX_MULTIBLOCK", multiblock, sizeof(multiblock));
    GetEnvironmentVariableA("FEX_MAXINST", max_inst, sizeof(max_inst));
    fprintf(stderr, "thread-context: guest FEX_MULTIBLOCK=%s FEX_MAXINST=%s\n",
            multiblock[0] ? multiblock : "<unset>", max_inst[0] ? max_inst : "<unset>");
    fflush(stderr);
    Worker worker = {0};
    worker.ready = CreateEventW(NULL, TRUE, FALSE, NULL);
    if (!worker.ready) return fail("event", GetLastError());
    HANDLE thread = CreateThread(NULL, 0, run_worker, &worker, 0, NULL);
    if (!thread) return fail("thread", GetLastError());
    if (WaitForSingleObject(worker.ready, 10000) != WAIT_OBJECT_0)
        return fail("ready", GetLastError());
    HMODULE image = GetModuleHandleW(NULL);
    uint64_t expected = SENTINEL;
    for (int sample = 0; sample < SAMPLES; ++sample) {
        LONG64 before = worker.progress;
        DWORD start = GetTickCount();
        while (worker.progress == before && GetTickCount() - start < 10000) Sleep(1);
        if (worker.progress == before) return fail("resumed progress", (DWORD)sample);
        if (SuspendThread(thread) != 0) return fail("suspend count", GetLastError());
        CONTEXT context __attribute__((aligned(16)));
        memset(&context, 0, sizeof(context));
        context.ContextFlags = CONTEXT_CONTROL | CONTEXT_INTEGER;
        if (!GetThreadContext(thread, &context)) return fail("get context", GetLastError());
        MEMORY_BASIC_INFORMATION code = {0}, stack = {0};
        if (context.R12 != expected) {
            fprintf(stderr, "thread-context: sample=%d RIP=%llx RSP=%llx R12=%llx expected=%llx\n",
                    sample, (unsigned long long)context.Rip, (unsigned long long)context.Rsp,
                    (unsigned long long)context.R12, (unsigned long long)expected);
            return fail("guest register", (DWORD)sample);
        }
        if (!VirtualQuery((void *)(uintptr_t)context.Rip, &code, sizeof(code)) ||
            code.State != MEM_COMMIT || code.Type != MEM_IMAGE || code.AllocationBase != image) {
            fprintf(stderr, "thread-context: sample=%d RIP=%llx RSP=%llx R12=%llx "
                    "image=%p allocation=%p state=%lx type=%lx\n", sample,
                    (unsigned long long)context.Rip, (unsigned long long)context.Rsp,
                    (unsigned long long)context.R12, (void *)image, code.AllocationBase,
                    (unsigned long)code.State, (unsigned long)code.Type);
            return fail("guest instruction pointer", (DWORD)sample);
        }
        if (!VirtualQuery((void *)(uintptr_t)context.Rsp, &stack, sizeof(stack)) || stack.State != MEM_COMMIT)
            return fail("guest stack pointer", (DWORD)sample);
        before = worker.progress;
        Sleep(2);
        if (worker.progress != before) return fail("suspension", (DWORD)sample);
        if (SuspendThread(thread) != 1) return fail("nested suspend count", GetLastError());
        context.R12 = ++expected;
        if (!SetThreadContext(thread, &context)) return fail("set context", GetLastError());
        if (ResumeThread(thread) != 2) return fail("nested resume count", GetLastError());
        Sleep(2);
        if (worker.progress != before) return fail("nested suspension", (DWORD)sample);
        if (ResumeThread(thread) != 1) return fail("resume count", GetLastError());
    }
    InterlockedExchange(&worker.stop, 1);
    if (WaitForSingleObject(thread, 10000) != WAIT_OBJECT_0) return fail("join", GetLastError());
    DWORD exit_code = 1;
    if (!GetExitCodeThread(thread, &exit_code) || exit_code || worker.final_register != expected)
        return fail("worker register after resume", exit_code);
    CloseHandle(thread);
    CloseHandle(worker.ready);
    check_blocked_addresses();
    printf("{\"workload\":\"thread-context\",\"samples\":24,\"guestRegistersVerified\":true,"
           "\"guestAddressesVerified\":true,\"suspendCountsVerified\":true,"
           "\"contextWritesVerified\":true,\"workerValueVerified\":true,"
           "\"blockedSamples\":4,\"blockedGuestAddressesVerified\":true}\n");
    return 0;
}
