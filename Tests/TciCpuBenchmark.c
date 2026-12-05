// SPDX-License-Identifier: GPL-2.0-or-later
#include "InterpreterCpuBenchmark.h"
#include <unicorn/unicorn.h>
#include <unicorn/x86.h>
#include <string.h>
#include <time.h>

static double now_ms(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1000.0 + t.tv_nsec / 1000000.0;
}
static void reject_syscall(uc_engine *uc, void *opaque) {
    PCCpuBenchmarkResult *r = opaque;
    r->fault = -100;
    uc_emu_stop(uc);
}
static void reject_interrupt(uc_engine *uc, uint32_t interrupt, void *opaque) {
    (void)interrupt;
    reject_syscall(uc, opaque);
}
int pc_tci_cpu_benchmark(const PCCpuBenchmarkCase *c, PCCpuBenchmarkResult *r) {
    if (!c || !r) return 0;
    memset(r, 0, sizeof(*r));
    if (!c->image || !c->image_bytes || c->image_bytes % 4096 ||
        c->image_bytes > 64 * 1024 * 1024 || c->image_base % 4096 ||
        c->entry < c->image_base || c->entry - c->image_base >= c->image_bytes ||
        !c->input || !c->input_bytes || c->input_bytes > 1024 * 1024 ||
        (c->operation != 1 && c->operation != 2)) return 0;
    const uint64_t gate = 0x71000000, stack = 0x70000000;
    uint64_t sp = stack + 65536 - 40;
    uint64_t rcx = c->operation == 1 ? 0 : 0x40000000;
    uint64_t rdx = c->operation == 1 ? 0x40000000 : 0x41000000;
    uint64_t count = c->input_bytes, flags = 0x202, ip = 0;
    size_t data_bytes = (c->input_bytes + 4095) & ~(size_t)4095;
    uc_engine *uc = NULL;
    uc_hook syscall_hook, interrupt_hook;
    double begin = now_ms();
    uc_err err;
#define TRY(call) do { err = (call); if (err != UC_ERR_OK) { r->fault = err; goto done; } } while (0)
    TRY(uc_open(UC_ARCH_X86, UC_MODE_64, &uc));
    TRY(uc_mem_map(uc, c->image_base, c->image_bytes, UC_PROT_READ | UC_PROT_EXEC));
    TRY(uc_mem_write(uc, c->image_base, c->image, c->image_bytes));
    TRY(uc_mem_map(uc, 0x40000000, data_bytes, UC_PROT_READ));
    TRY(uc_mem_write(uc, 0x40000000, c->input, c->input_bytes));
    TRY(uc_mem_map(uc, 0x41000000, data_bytes, UC_PROT_READ));
    TRY(uc_mem_write(uc, 0x41000000, c->input, c->input_bytes));
    TRY(uc_mem_map(uc, stack, 65536, UC_PROT_READ | UC_PROT_WRITE));
    TRY(uc_mem_map(uc, gate, 4096, UC_PROT_READ | UC_PROT_EXEC));
    TRY(uc_mem_write(uc, sp, &gate, sizeof(gate)));
    TRY(uc_reg_write(uc, UC_X86_REG_RSP, &sp));
    TRY(uc_reg_write(uc, UC_X86_REG_RCX, &rcx));
    TRY(uc_reg_write(uc, UC_X86_REG_RDX, &rdx));
    TRY(uc_reg_write(uc, UC_X86_REG_R8, &count));
    TRY(uc_reg_write(uc, UC_X86_REG_EFLAGS, &flags));
    TRY(uc_hook_add(uc, &syscall_hook, UC_HOOK_INSN, (void *)reject_syscall,
                    r, 1, 0, UC_X86_INS_SYSCALL));
    TRY(uc_hook_add(uc, &interrupt_hook, UC_HOOK_INTR, (void *)reject_interrupt, r, 1, 0));
    TRY(uc_emu_start(uc, c->entry, gate, 10000000, 50000000));
    TRY(uc_reg_read(uc, UC_X86_REG_RAX, &r->result));
    TRY(uc_reg_read(uc, UC_X86_REG_RIP, &ip));
    r->passed = !r->fault && ip == gate && r->result == c->expected;
done:
    r->milliseconds = now_ms() - begin;
    // No global instruction hook: adding one changes TCI's execution path.
    r->steps = 0;
    if (uc) uc_close(uc);
    return r->passed;
#undef TRY
}
