// Original bounded x64 arithmetic workload, shared by native and TCI runs.
// No Windows/game code and no host executable-memory allocation.
#include <unicorn/unicorn.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

static const unsigned char code[] = {
    0x89,0xf8,0x89,0xf1,0x85,0xc9,0x74,0x0f,
    0x69,0xc0,0x0d,0x66,0x19,0x00,0x05,0x5f,0xf3,0x6e,0x3c,
    0xff,0xc9,0x75,0xf1,0xc3
};
#if defined(__x86_64__)
__asm__(".text\n.p2align 4\n.globl _pc_original_loop\n_pc_original_loop:\n"
        ".byte 0x89,0xf8,0x89,0xf1,0x85,0xc9,0x74,0x0f\n"
        ".byte 0x69,0xc0,0x0d,0x66,0x19,0x00,0x05,0x5f,0xf3,0x6e,0x3c\n"
        ".byte 0xff,0xc9,0x75,0xf1,0xc3\n");
extern uint32_t pc_original_loop(uint32_t seed, uint32_t iterations);
#endif
static double now_ms(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (double)t.tv_sec * 1000.0 + (double)t.tv_nsec / 1000000.0;
}
int main(void) {
    const uint32_t seeds[] = {0,1,17,0xffffffffU,17,17};
    const uint32_t counts[] = {0,1,31,10000,500000,2000000};
#if defined(__x86_64__)
    if (memcmp((const void *)pc_original_loop,code,sizeof(code))) return 2;
#endif
    printf("{\"engine\":\"Unicorn TCI\",\"cases\":[");
    for (unsigned i=0;i<sizeof(counts)/sizeof(counts[0]);i++) {
        uc_engine *uc=NULL;
        double started=now_ms();
        uc_err error=uc_open(UC_ARCH_X86,UC_MODE_64,&uc);
        if (error) return 3;
        if (uc_mem_map(uc,0x100000,4096,UC_PROT_ALL) ||
            uc_mem_write(uc,0x100000,code,sizeof(code))) return 4;
        uint64_t seed=seeds[i], count=counts[i], value=0;
        if (uc_reg_write(uc,UC_X86_REG_RDI,&seed) ||
            uc_reg_write(uc,UC_X86_REG_RSI,&count)) return 5;
        double ready=now_ms();
        // Stop before RET; no host callbacks/instruction sampling in this loop.
        error=uc_emu_start(uc,0x100000,0x100000+sizeof(code)-1,10000000,0);
        if (error || uc_reg_read(uc,UC_X86_REG_RAX,&value)) return 6;
        double ended=now_ms();
        double warm_ms=0;
        for (unsigned repeat=0;repeat<3;repeat++) {
            uint64_t warm_value=0;
            if (uc_reg_write(uc,UC_X86_REG_RDI,&seed) || uc_reg_write(uc,UC_X86_REG_RSI,&count)) return 5;
            double warm_start=now_ms();
            error=uc_emu_start(uc,0x100000,0x100000+sizeof(code)-1,10000000,0);
            double warm_end=now_ms();
            if (error || uc_reg_read(uc,UC_X86_REG_RAX,&warm_value) || warm_value!=value) return 6;
            warm_ms+=warm_end-warm_start;
        }
        if (uc_close(uc)) return 7;
        printf("%s{\"seed\":%u,\"iterations\":%u,\"value\":%u,"
               "\"setupMs\":%.6f,\"executionMs\":%.6f,\"warmMeanMs\":%.6f,\"warmSamples\":3",
               i?",":"",seeds[i],counts[i],(uint32_t)value,ready-started,ended-ready,warm_ms/3);
#if defined(__x86_64__)
        double native_start=now_ms();
        uint32_t native=pc_original_loop(seeds[i],counts[i]);
        double native_end=now_ms();
        if (native!=(uint32_t)value) return 8;
        printf(",\"nativeValue\":%u,\"nativeMs\":%.6f",native,native_end-native_start);
#endif
        printf("}");
    }
    printf("]}\n");
    return 0;
}
