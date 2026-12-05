// Ordinary W^X probe. No RWX pages, private API, entitlement injection or signing changes.
// Runs as a separate Mac process so an OS execution denial cannot kill the app.
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
#include <libkern/OSCacheControl.h>

int main(void) {
    size_t page = (size_t)sysconf(_SC_PAGESIZE);
    void *memory = mmap(NULL, page, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
    if (memory == MAP_FAILED) {
        printf("{\"scope\":\"MAC TEST\",\"stage\":\"mmap-RW\",\"errno\":%d,\"executed\":false}\n", errno);
        return 1;
    }
#if defined(__aarch64__)
    const unsigned char code[] = {0x40, 0x05, 0x80, 0x52, 0xc0, 0x03, 0x5f, 0xd6}; // mov w0,42; ret
    const char *architecture = "ARM64";
#elif defined(__x86_64__)
    const unsigned char code[] = {0xb8, 0x2a, 0x00, 0x00, 0x00, 0xc3}; // mov eax,42; ret
    const char *architecture = "x86-64";
#else
#error Unsupported probe architecture
#endif
    memcpy(memory, code, sizeof(code));
    sys_icache_invalidate(memory, sizeof(code));
    if (mprotect(memory, page, PROT_READ | PROT_EXEC) != 0) {
        printf("{\"scope\":\"MAC TEST\",\"stage\":\"mprotect-RX\",\"errno\":%d,\"executed\":false}\n", errno);
        munmap(memory, page); return 2;
    }
    fprintf(stderr, "RW allocation and RX protection succeeded; entering generated code.\n"); fflush(stderr);
    int result = ((int (*)(void))memory)();
    printf("{\"scope\":\"MAC TEST\",\"architecture\":\"%s\",\"api\":\"mmap RW; mprotect RX\",\"errno\":0,\"executed\":true,\"result\":%d,\"iPhoneTested\":false}\n", architecture, result);
    munmap(memory, page);
    return result == 42 ? 0 : 3;
}
