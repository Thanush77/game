// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeWineBridge.h"
#include <unicorn/unicorn.h>
#include <string.h>
#include <time.h>

#define PAGE 4096ULL
#define STACK 0x70000000ULL
#define STACK_SIZE 0x10000ULL
#define GATES 0x71000000ULL
#define RETURN_GATE (GATES + 32)
#define ACCESS_VIOLATION 0xc0000005U
#define TEB 0x72000000ULL
#define TLS_VECTOR 0x72001000ULL
#define TLS_DATA 0x72004000ULL
#define TLS_LIMIT (1024*1024ULL)

typedef struct {
    PCJitFreeResult *result;
    const PCJitFreeClockProvider *provider;
    const PCJitFreeSection *sections;
    size_t section_count, length;
    uint64_t base;
    uint64_t deadline_us, function_return_value;
    int function_returned;
    size_t tls_mapped_bytes;
    int tls_mapped;
} Bridge;

static uint64_t monotonic_us(void) {
    struct timespec time;
    if (clock_gettime(CLOCK_MONOTONIC, &time)) return 0;
    return (uint64_t)time.tv_sec*1000000ULL + (uint64_t)time.tv_nsec/1000;
}

static int checked(uc_engine *uc, Bridge *b, uc_err error) {
    if (error == UC_ERR_OK) return 1;
    if (!b->result->status) {
        b->result->status = PC_JF_ENGINE;
        b->result->engine_error = (int32_t)error;
    }
    if (uc) uc_emu_stop(uc);
    return 0;
}
static int readreg(uc_engine *uc, Bridge *b, int reg, uint64_t *value) {
    return checked(uc, b, uc_reg_read(uc, reg, value));
}
static int writereg(uc_engine *uc, Bridge *b, int reg, uint64_t value) {
    return checked(uc, b, uc_reg_write(uc, reg, &value));
}
static int zero_region(uc_engine *uc, Bridge *b, uint64_t base, size_t length) {
    const uint8_t zero[4096] = {0};
    for (size_t offset=0;offset<length;offset+=sizeof(zero)) {
        size_t size=length-offset < sizeof(zero) ? length-offset : sizeof(zero);
        if (!checked(uc,b,uc_mem_write(uc,base+offset,zero,size))) return 0;
    }
    return 1;
}
static void stop(uc_engine *uc, Bridge *b, int status) {
    if (!b->result->status) b->result->status = status;
    uc_emu_stop(uc);
}
static int in_region(uint64_t address, size_t bytes, uint64_t base, size_t length) {
    return address >= base && bytes <= length && address - base <= length - bytes;
}
static int accessible(const Bridge *b, uint64_t address, size_t bytes, uint32_t permission) {
    if (!(permission & UC_PROT_EXEC)) {
        if (in_region(address, bytes, STACK, STACK_SIZE)) return 1;
        if (b->tls_mapped && (in_region(address,bytes,TEB,PAGE) ||
            in_region(address,bytes,TLS_VECTOR,2*PAGE) ||
            in_region(address,bytes,TLS_DATA,b->tls_mapped_bytes))) return 1;
    }
    for (size_t i = 0; i < b->section_count; ++i) {
        PCJitFreeSection s = b->sections[i];
        if ((s.protection & permission) == permission &&
            in_region(address, bytes, b->base + s.offset, s.size)) return 1;
    }
    return 0;
}
static void on_gate(uc_engine *uc, uint64_t address, uint32_t size, void *context) {
    (void)size;
    Bridge *b = context;
    PCJitFreeResult *r = b->result;
    uint64_t sp = 0, target = 0, first = 0, second = 0;
    if (!readreg(uc, b, UC_X86_REG_RSP, &sp)) return;
    if (address == RETURN_GATE) {
        if (sp != STACK + STACK_SIZE) { stop(uc, b, PC_JF_ABI); return; }
        if (!readreg(uc, b, UC_X86_REG_RAX, &b->function_return_value)) return;
        b->function_returned = 1;
        uc_emu_stop(uc);
        return;
    }
    if ((address != GATES && address != GATES + 16) || (sp & 15) != 8 ||
        !in_region(sp, 40, STACK, STACK_SIZE)) {
        stop(uc, b, PC_JF_ABI); return;
    }
    if (r->counter_calls + r->system_time_calls >= 4096) {
        stop(uc, b, PC_JF_BUDGET); return;
    }
    if (!checked(uc, b, uc_mem_read(uc, sp, &target, 8)) ||
        !readreg(uc, b, UC_X86_REG_RCX, &first)) return;
    if (!accessible(b, target, 1, UC_PROT_EXEC)) { stop(uc, b, PC_JF_ABI); return; }
    int valid = accessible(b, first, 8, UC_PROT_WRITE);
    int64_t value = 0, frequency = 0;
    uint32_t status = ACCESS_VIOLATION;
    if (address == GATES) {
        r->counter_calls++;
        if (!readreg(uc, b, UC_X86_REG_RDX, &second)) return;
        valid = valid && (!second || accessible(b, second, 8, UC_PROT_WRITE));
        if (valid) {
            status = (uint32_t)b->provider->counter(&value, second ? &frequency : NULL);
            if (!status) {
                if (!checked(uc, b, uc_mem_write(uc, first, &value, 8))) return;
                if (second && !checked(uc, b, uc_mem_write(uc, second, &frequency, 8))) return;
            }
        }
    } else {
        r->system_time_calls++;
        if (valid) {
            status = (uint32_t)b->provider->system_time(&value);
            if (!status && !checked(uc, b, uc_mem_write(uc, first, &value, 8))) return;
        }
    }
    if (!valid) r->rejected_pointers++;
    if (!writereg(uc, b, UC_X86_REG_RAX, status) ||
        !writereg(uc, b, UC_X86_REG_RSP, sp + 8)) return;
    writereg(uc, b, UC_X86_REG_RIP, target);
}

static int run_function(uc_engine *uc, Bridge *b, uint64_t address,
                         uint64_t first, uint64_t second) {
    uint64_t now = monotonic_us(), sentinel = RETURN_GATE;
    if (!now || now >= b->deadline_us) { stop(uc, b, PC_JF_BUDGET); return 0; }
    b->function_returned = 0;
    if (!writereg(uc,b,UC_X86_REG_RSP,STACK+STACK_SIZE-8) ||
        !writereg(uc,b,UC_X86_REG_RCX,first) || !writereg(uc,b,UC_X86_REG_RDX,second) ||
        !writereg(uc,b,UC_X86_REG_R8,0) || !writereg(uc,b,UC_X86_REG_R9,0) ||
        !checked(uc,b,uc_mem_write(uc,STACK+STACK_SIZE-8,&sentinel,8))) return 0;
    if (!checked(uc,b,uc_emu_start(uc,address,b->base+b->length,b->deadline_us-now,100000))) return 0;
    if (b->result->status) return 0;
    if (!b->function_returned) { stop(uc,b,PC_JF_BUDGET); return 0; }
    return 1;
}

void pc_jit_free_run_with_tls(uint8_t *image, size_t length, uint64_t base,
                              uint32_t entry, const PCJitFreeImport *imports, size_t import_count,
                              const PCJitFreeSection *sections, size_t section_count,
                              const PCJitFreeTLS *tls, const PCJitFreeClockProvider *provider,
                              PCJitFreeResult *r) {
    if (!r) return;
    memset(r, 0, sizeof(*r));
    r->status = PC_JF_INPUT;
    if (!image || !imports || !sections || !provider || !provider->counter || !provider->system_time ||
        length < PAGE || length > 64*1024*1024 || (length & (PAGE-1)) ||
        base < 0x100000000ULL || (base & (PAGE-1)) || base > UINT64_MAX-length ||
        entry >= length || !section_count || section_count > 96 || !import_count || import_count > 256) return;
    Bridge b = {.result=r, .provider=provider, .sections=sections,
                .section_count=section_count, .length=length, .base=base};
    for (size_t i = 0; i < section_count; ++i) {
        PCJitFreeSection s = sections[i];
        if (s.offset < PAGE || (s.offset & (PAGE-1)) || !s.size || (s.size & (PAGE-1)) ||
            s.offset > length || s.size > length-s.offset || (s.protection & ~7U)) return;
        for (size_t j = 0; j < i; ++j) {
            PCJitFreeSection t = sections[j];
            if (s.offset < (uint64_t)t.offset+t.size && t.offset < (uint64_t)s.offset+s.size) return;
        }
    }
    if (!accessible(&b, base+entry, 1, UC_PROT_EXEC)) return;
    for (size_t i = 0; i < import_count; ++i) {
        PCJitFreeImport im = imports[i];
        if ((im.iat_rva & 7) || im.iat_rva > length-8 || (im.function != PC_JF_COUNTER && im.function != PC_JF_SYSTEM_TIME) ||
            !accessible(&b, base+im.iat_rva, 8, UC_PROT_WRITE)) return;
        for (size_t j = 0; j < i; ++j) if (imports[j].iat_rva == im.iat_rva) return;
    }
    uint64_t tls_bytes = 0;
    if (tls) {
        tls_bytes = (uint64_t)tls->template_bytes + tls->zero_fill_bytes;
        if (tls_bytes > TLS_LIMIT || tls->slot_index >= 1024 ||
            (tls->callback_reason != 1 && tls->callback_reason != 2) ||
            tls->callback_count > 128 || (tls->callback_count && !tls->callback_rvas) ||
            tls->template_rva > length || tls->template_bytes > length-tls->template_rva ||
            (tls->template_bytes && !accessible(&b,base+tls->template_rva,tls->template_bytes,UC_PROT_READ)) ||
            (tls->index_rva && !accessible(&b,base+tls->index_rva,4,UC_PROT_WRITE)) ||
            (tls_bytes && !tls->index_rva)) return;
        for (size_t i=0;i<tls->callback_count;i++) {
            if (tls->callback_rvas[i] >= length ||
                !accessible(&b,base+tls->callback_rvas[i],1,UC_PROT_EXEC)) return;
        }
    }
    r->status = PC_JF_OK;
    uc_engine *uc = NULL;
    uc_hook hook = 0;
    if (!checked(NULL, &b, uc_open(UC_ARCH_X86, UC_MODE_64, &uc))) return;
#define TRY(call) do { if (!checked(uc, &b, (call))) goto done; } while (0)
    // Zero-copy mapping; the caller owns this mutable data until uc_close.
    TRY(uc_mem_map_ptr(uc, base, length, UC_PROT_READ|UC_PROT_WRITE, image));
    TRY(uc_mem_map(uc, STACK, STACK_SIZE, UC_PROT_READ|UC_PROT_WRITE));
    TRY(uc_mem_map(uc, GATES, PAGE, UC_PROT_READ|UC_PROT_EXEC));
    uint8_t ret = 0xc3;
    for (size_t i = 0; i < 3; ++i) TRY(uc_mem_write(uc, GATES+i*16, &ret, 1));
    for (size_t i = 0; i < import_count; ++i) {
        uint64_t gate = GATES + (imports[i].function-1)*16;
        TRY(uc_mem_write(uc, base+imports[i].iat_rva, &gate, 8));
    }
    TRY(uc_mem_protect(uc, base, length, UC_PROT_NONE));
    TRY(uc_mem_protect(uc, base, PAGE, UC_PROT_READ));
    for (size_t i = 0; i < section_count; ++i) {
        PCJitFreeSection s = sections[i];
        TRY(uc_mem_protect(uc, base+s.offset, s.size, s.protection));
    }
    if (tls) {
        // Each engine owns its own guest TEB, TLS vector and block. These
        // allocations are data even when the guest later accesses gs:[58h].
        TRY(uc_mem_map(uc,TEB,PAGE,UC_PROT_READ|UC_PROT_WRITE));
        TRY(uc_mem_map(uc,TLS_VECTOR,2*PAGE,UC_PROT_READ|UC_PROT_WRITE));
        size_t block_size = tls_bytes ? (size_t)((tls_bytes+PAGE-1)&~(PAGE-1)) : PAGE;
        TRY(uc_mem_map(uc,TLS_DATA,block_size,UC_PROT_READ|UC_PROT_WRITE));
        if (!zero_region(uc,&b,TEB,PAGE) || !zero_region(uc,&b,TLS_VECTOR,2*PAGE) ||
            !zero_region(uc,&b,TLS_DATA,block_size)) goto done;
        b.tls_mapped=1; b.tls_mapped_bytes=block_size;
        uint64_t self=TEB, vector=TLS_VECTOR, block=TLS_DATA;
        uint64_t stack_base=STACK+STACK_SIZE, stack_limit=STACK;
        TRY(uc_mem_write(uc,TEB+0x08,&stack_base,8));
        TRY(uc_mem_write(uc,TEB+0x10,&stack_limit,8));
        TRY(uc_mem_write(uc,TEB+0x30,&self,8));
        TRY(uc_mem_write(uc,TEB+0x58,&vector,8));
        TRY(uc_mem_write(uc,TLS_VECTOR+tls->slot_index*8,&block,8));
        if (tls->template_bytes) TRY(uc_mem_write(uc,TLS_DATA,image+tls->template_rva,tls->template_bytes));
        if (tls->index_rva) TRY(uc_mem_write(uc,base+tls->index_rva,&tls->slot_index,4));
        if (!writereg(uc,&b,UC_X86_REG_GS_BASE,TEB)) goto done;
        r->tls_initialized=1; r->tls_bytes=(uint32_t)tls_bytes; r->tls_slot=tls->slot_index;
    }
    // Only imported call gates are hooked, avoiding a callback per guest instruction.
    TRY(uc_hook_add(uc, &hook, UC_HOOK_CODE, (void *)on_gate, &b, GATES, GATES+PAGE-1));
    uint64_t now = monotonic_us();
    if (!now) { r->status=PC_JF_BUDGET; goto done; }
    b.deadline_us=now+2000000ULL;
    if (tls) for (size_t i=0;i<tls->callback_count;i++) {
        if (!run_function(uc,&b,base+tls->callback_rvas[i],base,tls->callback_reason)) goto done;
        r->tls_callbacks_executed++;
    }
    if (run_function(uc,&b,base+entry,0,0)) {
        r->returned=1; r->return_value=b.function_return_value;
        if (tls) for (size_t i=0;i<tls->callback_count;i++) {
            uint64_t reason = tls->callback_reason == 1 ? 0 : 3;
            if (!run_function(uc,&b,base+tls->callback_rvas[i],base,reason)) goto done;
            r->tls_detach_callbacks_executed++;
        }
    }
done:
    if (uc_close(uc) != UC_ERR_OK && !r->status) r->status = PC_JF_CLEANUP;
#undef TRY
}

void pc_jit_free_run(uint8_t *image, size_t length, uint64_t base,
                     uint32_t entry, const PCJitFreeImport *imports, size_t import_count,
                     const PCJitFreeSection *sections, size_t section_count,
                     const PCJitFreeClockProvider *provider, PCJitFreeResult *result) {
    pc_jit_free_run_with_tls(image,length,base,entry,imports,import_count,
                             sections,section_count,NULL,provider,result);
}
