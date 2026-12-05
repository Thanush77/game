// SPDX-License-Identifier: GPL-2.0-or-later
// Original upstream Blink, compile-time JIT disabled. This is a Windows CPU
// leaf-function experiment, not a Windows API implementation or game engine.
#include "InterpreterCpuBenchmark.h"
#include <setjmp.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <time.h>
#include "blink/machine.h"
#include "blink/endian.h"
#include "blink/flags.h"
#include "blink/map.h"
#include "blink/rde.h"
#include "blink/signal.h"
#include "blink/tunables.h"
#if !defined(DISABLE_JIT) || defined(HAVE_JIT)
#error This comparison requires a compile-time JIT-free Blink core
#endif
// Upstream supplies this embedding boundary in its CLI main(). Leaf tests
// must surface a fault rather than terminate the host as a Linux process.
_Noreturn void TerminateSignal(struct Machine *m, int signal, int code) {
    (void)signal;
    (void)code;
    // HaltMachine already classified guest faults before this CLI embedding
    // boundary. Calling it again recurses through Linux signal termination.
    if(m->canhalt) siglongjmp(m->onhalt,m->trapno ? m->trapno : kMachineFatalSystemSignal);
    abort();
}
static double now_ms(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1000.0 + t.tv_nsec / 1000000.0;
}
static int map_bytes(struct Machine *m, uint64_t base, const void *data,
                     size_t bytes, int prot) {
    size_t rounded = (bytes + 4095) & ~(size_t)4095;
    if (ReserveVirtual(m->system, (i64)base, (i64)rounded,
        PAGE_U | PAGE_RW | PAGE_XD, -1, 0, false, false) != (i64)base) return 0;
    if (data && CopyToUser(m, (i64)base, (void *)data, bytes)) return 0;
    return ProtectVirtual(m->system, (i64)base, (i64)rounded, prot, false) == 0;
}
int pc_blink_cpu_benchmark(const PCCpuBenchmarkCase *c, PCCpuBenchmarkResult *r) {
    if (!c || !r) return 0;
    memset(r, 0, sizeof(*r));
    if (!c->image || !c->image_bytes || c->image_bytes % 4096 ||
        c->image_bytes > 64 * 1024 * 1024 || c->image_base % 4096 ||
        c->entry < c->image_base || c->entry - c->image_base >= c->image_bytes ||
        !c->input || !c->input_bytes || c->input_bytes > 1024 * 1024 ||
        (c->operation != 1 && c->operation != 2)) return 0;
    double begin = now_ms();
    static int initialized;
    if (!initialized) { InitMap(); FLAG_nolinear = true; initialized = 1; }
    struct System *s = NewSystem(XED_MACHINE_MODE_LONG);
    struct Machine *m = NULL, *previous = g_machine;
    if (!s) { r->fault = -200; goto done; }
    m = NewMachine(s, NULL);
    if (!m) { FreeSystem(s); s = NULL; r->fault = -201; goto done; }
    g_machine = m;
    s->cr0 = CR0_PE | CR0_MP | CR0_ET | CR0_PG;
    s->cr3 = AllocatePageTable(s);
    if (s->cr3 == (u64)-1) { r->fault = -202; goto done; }
    // Paging-backed long mode does not use the optional 16 MiB real-mode RAM.
    const uint64_t gate = 0x71000000, stack = 0x70000000;
    uint64_t sp = stack + 65536 - 40;
    if (!map_bytes(m,c->image_base,c->image,c->image_bytes,PROT_READ|PROT_EXEC) ||
        !map_bytes(m,0x40000000,c->input,c->input_bytes,PROT_READ) ||
        !map_bytes(m,0x41000000,c->input,c->input_bytes,PROT_READ) ||
        !map_bytes(m,stack,NULL,65536,PROT_READ|PROT_WRITE) ||
        !map_bytes(m,gate,NULL,4096,PROT_READ|PROT_EXEC) ||
        CopyToUser(m,(i64)sp,(void *)&gate,sizeof(gate))) {
        r->fault = -203; goto done;
    }
    Write64(m->sp,sp);
    Write64(m->cx,c->operation == 1 ? 0 : 0x40000000);
    Write64(m->dx,c->operation == 1 ? 0x40000000 : 0x41000000);
    Write64(m->r8,c->input_bytes);
    ImportFlags(m,0x202);
    // Check only architectural condition/direction flags. Upstream's export
    // also retains internal/reserved bits, so it is not a Windows context shim.
    const uint64_t flag_mask = CF|PF|AF|ZF|SF|DF|OF|(1U<<FLAGS_TF)|(1U<<FLAGS_IF);
    if ((ExportFlags(m->flags) & flag_mask) != (1U<<FLAGS_IF)) { r->fault = -204; goto done; }
    m->ip = c->entry;
    m->canhalt = true;
    int fault = sigsetjmp(m->onhalt,1);
    if (fault) { r->fault = fault; goto done; }
    while (m->ip != gate) {
        if (r->steps >= 50000000 || (!(r->steps & 16383) && now_ms()-begin > 10000)) {
            r->fault = -205; goto done;
        }
        // Exact upstream JitlessDispatch state transitions, with a rejection
        // before privileged/Linux system calls. Never enter a host syscall.
        LoadInstruction(m,GetPc(m));
        u64 rde=m->xedd->op.rde, opcode=Mopcode(rde);
        if (opcode==0x105 || opcode==0xcd || opcode==0xcc || opcode==0xce ||
            opcode==0xf1 || opcode==0x134 || opcode==0x135) {
            r->fault = -100; goto done;
        }
        m->oplen = Oplength(rde);
        m->ip += m->oplen;
        GetOp((long)opcode)(m,rde,m->xedd->op.disp,m->xedd->op.uimm0);
        if (m->stashaddr) CommitStash(m);
        m->oplen = 0;
        ++r->steps;
    }
    r->result = Read64(m->ax);
    r->passed = r->result == c->expected;
done:
    r->milliseconds = now_ms()-begin;
    if (m) { m->canhalt = false; FreeMachine(m); }
    g_machine = previous;
    return r->passed;
}
