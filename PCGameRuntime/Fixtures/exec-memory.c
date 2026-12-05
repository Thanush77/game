/* Original Windows executable-memory conformance workload. */
#include <windows.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

enum { REWRITES = 64, PAGE_BYTES = 4096 };
/* Deliberately starts in a writable, non-executable image section. */
__attribute__((section(".pcgmem"), aligned(PAGE_BYTES)))
static unsigned char image_code[PAGE_BYTES] = {1};

typedef int (*GeneratedFunction)(void);
typedef struct {
    unsigned char *code;
    HANDLE ready;
    HANDLE completed;
    int observed;
    DWORD error;
} Worker;

static DWORD WINAPI run_worker(void *argument) {
    Worker *worker = argument;
    for (int i = 0; i < REWRITES; ++i) {
        DWORD wait = WaitForSingleObject(worker->ready, 10000);
        if (wait != WAIT_OBJECT_0) {
            worker->error = wait;
            SetEvent(worker->completed);
            return 1;
        }
        worker->observed = ((GeneratedFunction)(uintptr_t)worker->code)();
        if (!SetEvent(worker->completed)) return 2;
    }
    return 0;
}

static int fail(const char *kind, const char *stage, DWORD error) {
    fprintf(stderr, "exec-memory: %s %s failed (error=%lu)\n", kind, stage, (unsigned long)error);
    fflush(stderr);
    ExitProcess(1);
    return 1;
}

/* mode 0: RW/RX; 1: RWX atomic word; 2: RWX byte; 3: RWX atomic byte. */
static int exercise(const char *kind, unsigned char *code, int mode) {
    int rwx = mode != 0;
    int protection_mismatches = 0;
    Worker worker = {code, NULL, NULL, 0, 0};
    worker.ready = CreateEventW(NULL, FALSE, FALSE, NULL);
    worker.completed = CreateEventW(NULL, FALSE, FALSE, NULL);
    if (!worker.ready || !worker.completed) return fail(kind, "events", GetLastError());
    HANDLE thread = CreateThread(NULL, 0, run_worker, &worker, 0, NULL);
    if (!thread) return fail(kind, "thread", GetLastError());

    if (rwx) {
        DWORD previous = 0;
        if (!VirtualProtect(code, PAGE_BYTES, PAGE_EXECUTE_READWRITE, &previous))
            return fail(kind, "protect RWX", GetLastError());
    }

    for (int i = 0; i < REWRITES; ++i) {
        DWORD previous = 0;
        int expected = 42 + i;
        if (!rwx && !VirtualProtect(code, PAGE_BYTES, PAGE_READWRITE, &previous))
            return fail(kind, "protect RW", GetLastError());
        /* Three NOPs align mov's immediate so an atomic write can replace
         * actual instruction bytes after both threads have executed them. */
        if (!i) {
            code[0] = code[1] = code[2] = 0x90;
            code[3] = 0xb8;
            code[8] = 0xc3;
            memset(code + 4, 0, sizeof(int));
        }
        if (mode == 2) *(volatile unsigned char *)(code + 4) = (unsigned char)expected;
        else if (mode == 3) __atomic_exchange_n(code + 4, (unsigned char)expected, __ATOMIC_SEQ_CST);
        else if (rwx) InterlockedExchange((volatile LONG *)(code + 4), expected);
        else memcpy(code + 4, &expected, sizeof(expected));
        if (!rwx && !VirtualProtect(code, PAGE_BYTES, PAGE_EXECUTE_READ, &previous))
            return fail(kind, "protect RX", GetLastError());
        if (!FlushInstructionCache(GetCurrentProcess(), code, 9))
            return fail(kind, "instruction flush", GetLastError());
        MEMORY_BASIC_INFORMATION memory = {0};
        SIZE_T queried = VirtualQuery(code, &memory, sizeof(memory));
        if (queried != sizeof(memory) || memory.State != MEM_COMMIT)
            return fail(kind, "query committed memory", GetLastError());
        DWORD expected_protection = rwx ? PAGE_EXECUTE_READWRITE : PAGE_EXECUTE_READ;
        if (memory.Protect != expected_protection) {
            if (!protection_mismatches)
                fprintf(stderr, "exec-memory: %s protection mismatch at rewrite %d: "
                        "actual=0x%lx expected=0x%lx allocation=0x%lx type=0x%lx\n",
                        kind, i, (unsigned long)memory.Protect,
                        (unsigned long)expected_protection,
                        (unsigned long)memory.AllocationProtect, (unsigned long)memory.Type);
            ++protection_mismatches;
            /* Preserve a failed protection verdict, but continue verifying
             * whether writes and translated execution actually work. */
        }
        int written = 0;
        memcpy(&written, code + 4, sizeof(written));
        if (written != expected) return fail(kind, "written bytes", (DWORD)i);
        if (((GeneratedFunction)(uintptr_t)code)() != expected)
            return fail(kind, "main-thread value", (DWORD)i);
        if (!SetEvent(worker.ready)) return fail(kind, "signal worker", GetLastError());
        DWORD wait = WaitForSingleObject(worker.completed, 10000);
        if (wait != WAIT_OBJECT_0 || worker.error || worker.observed != expected)
            return fail(kind, "worker value", wait == WAIT_OBJECT_0 ? (DWORD)i : wait);
    }
    if (WaitForSingleObject(thread, 10000) != WAIT_OBJECT_0)
        return fail(kind, "join", GetLastError());
    DWORD exit_code = 1;
    if (!GetExitCodeThread(thread, &exit_code) || exit_code != 0)
        return fail(kind, "worker exit", exit_code);
    CloseHandle(thread);
    CloseHandle(worker.ready);
    CloseHandle(worker.completed);
    fprintf(stderr, "exec-memory: %s %d rewrites verified on two threads; "
            "protection mismatches=%d\n", kind, REWRITES, protection_mismatches);
    fflush(stderr);
    return protection_mismatches != 0;
}

int main(void) {
    unsigned char *heap_code = VirtualAlloc(NULL, PAGE_BYTES, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
    if (!heap_code) return fail("heap", "allocate", GetLastError());
    int protection_failed = exercise("heap", heap_code, 0);
    protection_failed |= exercise("heap-rwx-atomic", heap_code, 1);
    protection_failed |= exercise("heap-rwx-byte", heap_code, 2);
    protection_failed |= exercise("heap-rwx-atomic-byte", heap_code, 3);
    if (!VirtualFree(heap_code, 0, MEM_RELEASE)) return fail("heap", "release", GetLastError());
    protection_failed |= exercise("image-data", image_code, 0);
    protection_failed |= exercise("image-rwx-atomic", image_code, 1);
    protection_failed |= exercise("image-rwx-byte", image_code, 2);
    protection_failed |= exercise("image-rwx-atomic-byte", image_code, 3);
    printf("{\"workload\":\"exec-memory\",\"heapRewrites\":64,\"imageRewrites\":64,\"heapRWXAtomicRewrites\":64,\"imageRWXAtomicRewrites\":64,\"heapRWXByteRewrites\":64,\"imageRWXByteRewrites\":64,\"heapRWXAtomicByteRewrites\":64,\"imageRWXAtomicByteRewrites\":64,\"workerCalls\":512,\"valuesVerified\":true,\"writtenBytesVerified\":true,\"protectionVerified\":%s}\n",
           protection_failed ? "false" : "true");
    fflush(stdout);
    return protection_failed;
}
