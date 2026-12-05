// SPDX-License-Identifier: MIT
// Native Apple host services for a bounded, trusted CPU-fixture experiment.
// Missing Windows/Linux operations fail explicitly; none return fake success.
#include "CPUPrototype.h"
#include "TrustedSession.h"
#include <fenv.h>
#include <setjmp.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <pthread.h>
#include "os.h"
#include "debug.h"
#include "box64cpu.h"
#include "x64emu.h"
#include "emu/x64emu_private.h"
#include "box64context.h"
#include "custommem.h"
#include "emit_signals.h"

box64env_t box64env;
box64context_t *my_context;
int box64_is32bits, box64_unittest_mode, box64_wine;
uint8_t box64_rdtsc_shift;
uint32_t default_fs;

typedef struct {
    jmp_buf escape;
    uintptr_t image, imageEnd, gate, stack, stackEnd;
    int status, halted;
    x64emu_t *emu;
    JNTrustedSession *session;
    double deadline;
    unsigned polls, pollLimit;
} HostCall;
struct JNTrustedSession {
    HostCall call;
    box64context_t *context;
    uint8_t *stack, *gates;
    JNTrustedRegion regions[128];
    size_t regionCount;
    uintptr_t gsBase;
    unsigned serviceCount;
    JNTrustedService service;
    void *opaque;
};
static _Thread_local HostCall *active;
static pthread_mutex_t callLock = PTHREAD_MUTEX_INITIALIZER;

static _Noreturn void reject(int status) {
    if (!active) abort();
    active->status = status;
    active->emu->quit = 1;
    longjmp(active->escape, 1);
}
static double now_ms(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (double)t.tv_sec * 1000.0 + (double)t.tv_nsec / 1000000.0;
}
void jn_interpreter_poll(x64emu_t *emu, uintptr_t address) {
    if (!active || !active->session) return;
    if (++active->polls > active->pollLimit || now_ms() >= active->deadline) {
        emu->ip.q[0]=address;
        reject(JN_CPU_BUDGET);
    }
}
void * __libc_calloc(size_t count, size_t size) { return calloc(count, size); }
void __libc_free(void *pointer) { free(pointer); }
int GetTID(void) { uint64_t n = 0; pthread_threadid_np(NULL, &n); return (int)n; }
void PrintfFtrace(int prefix, const char *format, ...) {
    (void)prefix;
    va_list args; va_start(args, format); vfprintf(stderr, format, args); va_end(args);
}
int isinff(float x) { return isinf(x); }
int isnanf(float x) { return isnan(x); }
int LeadingZeros16(uint16_t x) { return x ? __builtin_clz((unsigned)x)-16 : 16; }
void *getAlternate(void *address) { return address; }

uint32_t getProtection_fast(uintptr_t address) {
    // Guest permission metadata only. This does NOT request native PROT_EXEC.
    if (!active) return 0;
    if (active->session) {
        unsigned p = 0;
        JNTrustedSession *s = active->session;
        for (size_t i=0; i<s->regionCount; i++) {
            JNTrustedRegion r = s->regions[i];
            if (address >= (uintptr_t)r.bytes && address-(uintptr_t)r.bytes < r.length)
                p = r.permissions;
        }
        if (address >= (uintptr_t)s->gates && address-(uintptr_t)s->gates < 16*(s->serviceCount+1))
            p = JN_READ | JN_EXEC;
        return ((p&JN_READ) ? PROT_READ : 0) | ((p&JN_WRITE) ? PROT_WRITE : 0) |
               ((p&JN_EXEC) ? PROT_EXEC : 0);
    }
    if ((address >= active->image && address < active->imageEnd) || address == active->gate)
        return PROT_READ | PROT_EXEC;
    if (address >= active->stack && address < active->stackEnd) return PROT_READ | PROT_WRITE;
    return 0;
}
void CheckExec(x64emu_t *emu, uintptr_t address) {
    (void)emu;
    if (!(getProtection_fast(address) & PROT_EXEC)) reject(JN_CPU_INVALID_CODE_ADDRESS);
}
void freeProtection(uintptr_t address, size_t size) {
    (void)address; (void)size; reject(JN_CPU_UNSUPPORTED_SERVICE);
}
void EmuInt3(void *emu, void *nextAddressPointer) {
    (void)emu;
    if (active && active->session) {
        JNTrustedSession *s = active->session;
        uintptr_t next = *(uintptr_t *)nextAddressPointer;
        if (next > (uintptr_t)s->gates && next-(uintptr_t)s->gates <= 16*(s->serviceCount+1) &&
            ((next-(uintptr_t)s->gates-1) & 15) == 0) {
            unsigned service = (unsigned)((next-(uintptr_t)s->gates-1)/16);
            uint64_t sp = active->emu->regs[4].q[0];
            if (!service) {
                if (sp != active->stackEnd-32) reject(JN_CPU_BAD_ABI);
                active->halted = 1; active->emu->quit = 1;
                longjmp(active->escape, 1);
            }
            if ((sp & 15) != 8 || sp < active->stack || sp > active->stackEnd-40)
                reject(JN_CPU_BAD_ABI);
            uint64_t target, value = 0;
            memcpy(&target, (void *)(uintptr_t)sp, 8);
            if (!jn_trusted_session_access(s, target, 1, JN_EXEC)) reject(JN_CPU_BAD_ABI);
            uint64_t arguments[4] = {active->emu->regs[1].q[0], active->emu->regs[2].q[0],
                                    active->emu->regs[8].q[0], active->emu->regs[9].q[0]};
            int status = s->service(s, service, arguments, &value, s->opaque);
            if (status) reject(status);
            active->emu->regs[0].q[0] = value;
            active->emu->regs[4].q[0] = sp+8;
            active->emu->ip.q[0] = target;
            *(uintptr_t *)nextAddressPointer = target;
            return;
        }
    }
    if (!active || *(uintptr_t *)nextAddressPointer != active->gate + 1)
        reject(JN_CPU_INVALID_INSTRUCTION);
    active->halted = 1;
    active->emu->quit = 1;
    longjmp(active->escape, 1);
}
void EmitSignal(x64emu_t *emu, int signal, void *address, int code) {
    (void)emu; (void)signal; (void)address; (void)code;
    reject(JN_CPU_INVALID_INSTRUCTION);
}
void EmitInterruption(x64emu_t *emu, int number, void *address) {
    (void)emu; (void)number; (void)address; reject(JN_CPU_UNSUPPORTED_SERVICE);
}
void EmitDiv0(x64emu_t *emu, void *address, int code) {
    (void)emu; (void)address; (void)code; reject(JN_CPU_INVALID_INSTRUCTION);
}
void EmuX64Syscall(void *emu) { (void)emu; reject(JN_CPU_UNSUPPORTED_SERVICE); }
void EmuX86Syscall(void *emu) { (void)emu; reject(JN_CPU_UNSUPPORTED_SERVICE); }
void *EmuFork(void *emu, int type) {
    (void)emu; (void)type; reject(JN_CPU_UNSUPPORTED_SERVICE);
}
void *GetSegmentBase(void *emu, uint32_t selector) {
    (void)emu; (void)selector; reject(JN_CPU_UNSUPPORTED_SERVICE);
}
void my_cpuid(x64emu_t *emu) { (void)emu; reject(JN_CPU_UNSUPPORTED_SERVICE); }
void EmuRun(x64emu_t *emu, int useDynarec, int noAlternate) {
    (void)noAlternate;
    if (useDynarec) reject(JN_CPU_UNSUPPORTED_SERVICE);
    Run(emu, 0);
}
uint64_t ReadTSC(x64emu_t *emu) { (void)emu; return (uint64_t)(now_ms() * 1000000.0); }
uint32_t helper_getcpu(x64emu_t *emu) { (void)emu; return 0; } // one logical fixture CPU
uint32_t get_random32(void) { uint32_t n; arc4random_buf(&n, sizeof(n)); return n; }
uint64_t get_random64(void) { uint64_t n; arc4random_buf(&n, sizeof(n)); return n; }

int jn_cpu_call_trusted(const uint8_t *image, size_t imageBytes, size_t entry,
                        const uint64_t arguments[4], JNCPUResult *result) {
    if (!result) return JN_CPU_INVALID_ARGUMENT;
    memset(result, 0, sizeof(*result));
    if (!image || !imageBytes || imageBytes > 32*1024*1024 || entry >= imageBytes || !arguments) {
        result->status = JN_CPU_INVALID_ARGUMENT; return result->status;
    }
    if (active) { result->status = JN_CPU_BAD_ABI; return result->status; }
    pthread_mutex_lock(&callLock); // upstream context globals are not thread-local
    fenv_t originalFP; fegetenv(&originalFP);
    double begin = now_ms();
    uint8_t *code = malloc(imageBytes + 32), *stack = calloc(1, 65536), *gate = malloc(16);
    box64context_t *context = calloc(1, sizeof(*context));
    HostCall *call = calloc(1, sizeof(*call));
    if (!code || !stack || !gate || !context || !call) abort();
    memset(code, 0xcc, imageBytes + 32); // safe decoder/diagnostic lookahead for trusted fixtures
    memcpy(code, image, imageBytes); gate[0] = 0xcc;
    pthread_mutex_init(&context->mutex_lock, NULL);
    my_context = context;
    call->image = (uintptr_t)code; call->imageEnd = call->image + imageBytes;
    call->gate = (uintptr_t)gate; call->stack = (uintptr_t)stack;
    call->stackEnd = call->stack + 65536;
    call->emu = NewX64Emu(context, (uintptr_t)code + entry, (uintptr_t)stack, 65536, 0);
    active = call;
    x64emu_t *emu = call->emu;
    emu->regs[4].q[0] = call->stackEnd - 40; // entry RSP % 16 == 8; 32-byte shadow space
    memcpy((void *)(uintptr_t)emu->regs[4].q[0], &call->gate, 8);
    emu->regs[1].q[0] = arguments[0]; emu->regs[2].q[0] = arguments[1];
    emu->regs[8].q[0] = arguments[2]; emu->regs[9].q[0] = arguments[3];
    if (!setjmp(call->escape)) Run(emu, 0);
    result->status = call->status;
    result->reachedReturnGate = call->halted;
    if (!call->status && !call->halted) result->status = JN_CPU_INVALID_INSTRUCTION;
    for (unsigned i=0; i<16; i++) result->registers[i] = emu->regs[i].q[0];
    memcpy(result->xmm, emu->xmm, sizeof(result->xmm));
    UpdateFlags(emu); result->flags = emu->eflags.x64;
    FreeX64Emu(&emu);
    active = NULL; my_context = NULL;
    pthread_mutex_destroy(&context->mutex_lock);
    free(context); free(call); free(gate); free(stack); free(code);
    fesetenv(&originalFP);
    result->milliseconds = now_ms() - begin;
    pthread_mutex_unlock(&callLock);
    return result->status;
}

int jn_trusted_session_access(JNTrustedSession *s, uintptr_t address, size_t length, unsigned p) {
    if (!s || !length || (p&~7u) || address > UINTPTR_MAX-length) return 0;
    uintptr_t gate=(uintptr_t)s->gates;
    if ((p&~(JN_READ|JN_EXEC))==0 && address>=gate && address-gate<16*(s->serviceCount+1) &&
        length<=16*(s->serviceCount+1)-(address-gate)) return 1;
    uintptr_t cursor=address, end=address+length;
    while (cursor<end) {
        uintptr_t next=cursor;
        for (size_t i=0; i<s->regionCount; i++) {
            JNTrustedRegion r=s->regions[i]; uintptr_t base=(uintptr_t)r.bytes;
            if (cursor>=base && cursor-base<r.length && (r.permissions&p)==p) {
                next=base+r.length; break;
            }
        }
        if (next==cursor) return 0;
        cursor=next<end ? next : end;
    }
    return 1;
}
JNTrustedSession *jn_trusted_session_create(const JNTrustedRegion *regions, size_t count,
                                           uintptr_t gsBase, unsigned serviceCount,
                                           JNTrustedService service, void *opaque) {
    if (active || !regions || !count || count>127 || serviceCount>127 || (serviceCount && !service)) return NULL;
    for (size_t i=0; i<count; i++) {
        uintptr_t start=(uintptr_t)regions[i].bytes; size_t length=regions[i].length;
        if (!start || !length || start>UINTPTR_MAX-length || (regions[i].permissions&~7u)) return NULL;
        for (size_t j=0; j<i; j++) {
            uintptr_t prior=(uintptr_t)regions[j].bytes;
            if (start<prior+regions[j].length && prior<start+length) return NULL;
        }
    }
    JNTrustedSession *s=calloc(1,sizeof(*s));
    if (!s) return NULL;
    s->stack=calloc(1,65536); s->gates=malloc(16*(serviceCount+1)); s->context=calloc(1,sizeof(*s->context));
    if (!s->stack || !s->gates || !s->context) { free(s->stack); free(s->gates); free(s->context); free(s); return NULL; }
    memset(s->gates,0xcc,16*(serviceCount+1));
    memcpy(s->regions,regions,count*sizeof(*regions)); s->regionCount=count;
    s->regions[s->regionCount++]=(JNTrustedRegion){s->stack,65536,JN_READ|JN_WRITE};
    s->gsBase=gsBase; s->serviceCount=serviceCount; s->service=service; s->opaque=opaque;
    s->call=(HostCall){.gate=(uintptr_t)s->gates,.stack=(uintptr_t)s->stack,
                      .stackEnd=(uintptr_t)s->stack+65536,.session=s};
    pthread_mutex_init(&s->context->mutex_lock,NULL);
    pthread_mutex_lock(&callLock);
    my_context=s->context;
    s->call.emu=NewX64Emu(s->context,0,(uintptr_t)s->stack,65536,0);
    // Win64 long mode uses GSBASE independently of a GDT selector. Upstream
    // GetSegmentBaseEmu retains segs_offs when the selector is zero.
    s->call.emu->segs[_GS]=0;
    s->call.emu->segs_offs[_GS]=gsBase;
    my_context=NULL;
    pthread_mutex_unlock(&callLock);
    if (gsBase) {
        if (!jn_trusted_session_access(s,gsBase,0x60,JN_READ|JN_WRITE)) {
            jn_trusted_session_destroy(s); return NULL;
        }
        uint64_t top=s->call.stackEnd, bottom=s->call.stack;
        memcpy((void *)(gsBase+8),&top,8); memcpy((void *)(gsBase+16),&bottom,8);
    }
    return s;
}
void jn_trusted_session_destroy(JNTrustedSession *s) {
    if (!s) return;
    // Caller must not destroy a running session, including inside its service.
    if (active) return;
    pthread_mutex_lock(&callLock); my_context=s->context;
    FreeX64Emu(&s->call.emu); my_context=NULL;
    pthread_mutex_unlock(&callLock);
    pthread_mutex_destroy(&s->context->mutex_lock);
    free(s->context); free(s->gates); free(s->stack); free(s);
}
uintptr_t jn_trusted_session_gate(JNTrustedSession *s, unsigned service) {
    return s && service && service<=s->serviceCount ? (uintptr_t)s->gates+16*service : 0;
}
int jn_trusted_session_call(JNTrustedSession *s, uintptr_t entry, const uint64_t args[4],
                            unsigned milliseconds, unsigned pollLimit, JNCPUResult *r) {
    if (!r) return JN_CPU_INVALID_ARGUMENT;
    memset(r,0,sizeof(*r));
    if (active || !s || !args || !milliseconds || milliseconds>2000 || !pollLimit ||
        pollLimit>1000000 || !jn_trusted_session_access(s,entry,1,JN_EXEC)) {
        r->status=JN_CPU_INVALID_ARGUMENT; return r->status;
    }
    pthread_mutex_lock(&callLock);
    fenv_t originalFP; fegetenv(&originalFP);
    double start=now_ms();
    HostCall *c=&s->call; x64emu_t *emu=c->emu;
    c->status=c->halted=0; emu->quit=emu->error=0;
    c->deadline=start+milliseconds; c->polls=0; c->pollLimit=pollLimit;
    active=c; my_context=s->context;
    emu->ip.q[0]=entry; emu->regs[4].q[0]=c->stackEnd-40;
    memcpy((void *)(uintptr_t)emu->regs[4].q[0],&c->gate,8);
    emu->regs[1].q[0]=args[0]; emu->regs[2].q[0]=args[1];
    emu->regs[8].q[0]=args[2]; emu->regs[9].q[0]=args[3];
    if (!setjmp(c->escape)) {
        Run(emu,0);
        reject(JN_CPU_INVALID_INSTRUCTION);
    }
    r->status=c->status; r->reachedReturnGate=c->halted;
    for (unsigned i=0; i<16; i++) r->registers[i]=emu->regs[i].q[0];
    memcpy(r->xmm,emu->xmm,sizeof(r->xmm)); UpdateFlags(emu); r->flags=emu->eflags.x64;
    active=NULL; my_context=NULL; fesetenv(&originalFP);
    r->milliseconds=now_ms()-start;
    pthread_mutex_unlock(&callLock);
    return r->status;
}
