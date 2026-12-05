// Original, fixture-scoped ABI adapter for the GPL-2.0 Unicorn TCI experiment.
// This code is provided under GPL-2.0-or-later; no general Windows API is claimed.
#include "InterpreterProbe.h"
#include <unicorn/unicorn.h>
#include <string.h>

#define STACK 0x70000000ULL
#define TRAPS 0x71000000ULL
#define STACK_SIZE 0x10000ULL

const char *pc_interpreter_output(const PCInterpreterResult *result) {
    return result ? result->output : "";
}

static int check(uc_engine *uc, PCInterpreterResult *r, uc_err err) {
    if (err == UC_ERR_OK) return 1;
    r->status = 2; r->engine_error = (int)err;
    if (uc) uc_emu_stop(uc);
    return 0;
}
static int regread(uc_engine *uc, PCInterpreterResult *r, int reg, uint64_t *value) {
    return check(uc, r, uc_reg_read(uc, reg, value));
}
static int regwrite(uc_engine *uc, PCInterpreterResult *r, int reg, uint64_t value) {
    return check(uc, r, uc_reg_write(uc, reg, &value));
}
static void reject(uc_engine *uc, PCInterpreterResult *r) {
    r->status = 3; uc_emu_stop(uc);
}
static void on_instruction(uc_engine *uc, uint64_t address, uint32_t size, void *context) {
    (void)size;
    PCInterpreterResult *r = context;
    r->instructions++;
    if (address < TRAPS || address >= TRAPS + 4096) return;
    if (address != TRAPS + (uint64_t)r->calls * 16 || r->calls >= 3) {
        reject(uc, r); return;
    }
    uint64_t sp=0, a=0, b=0, c=0, d=0, target=0;
    if (!regread(uc,r,UC_X86_REG_RSP,&sp) || !regread(uc,r,UC_X86_REG_RCX,&a)) return;
    if ((sp & 15) != 8 || sp < STACK || sp > STACK + STACK_SIZE - 48) {
        reject(uc,r); return;
    }
    unsigned call = r->calls++;
    if (call == 0) {
        if ((uint32_t)a != 0xfffffff5U) { reject(uc,r); return; }
        if (!regwrite(uc,r,UC_X86_REG_RAX,1)) return;
    } else if (call == 1) {
        if (!regread(uc,r,UC_X86_REG_RDX,&b) || !regread(uc,r,UC_X86_REG_R8,&c) ||
            !regread(uc,r,UC_X86_REG_R9,&d)) return;
        uint64_t overlapped=0;
        if (!check(uc,r,uc_mem_read(uc,sp+40,&overlapped,8))) return;
        if (a != 1 || c > 4096 || r->output_size + c > 4096 || overlapped) {
            reject(uc,r); return;
        }
        if (!check(uc,r,uc_mem_read(uc,b,r->output+r->output_size,(size_t)c))) return;
        r->output_size += (uint32_t)c;
        uint32_t bytes=(uint32_t)c;
        if (!check(uc,r,uc_mem_write(uc,d,&bytes,4))) return;
        if (!regwrite(uc,r,UC_X86_REG_RAX,1)) return;
    } else {
        r->exit_code=(int)(uint32_t)a;
        uc_emu_stop(uc); return;
    }
    if (!check(uc,r,uc_mem_read(uc,sp,&target,8))) return;
    if (!regwrite(uc,r,UC_X86_REG_RSP,sp+8)) return;
    regwrite(uc,r,UC_X86_REG_RIP,target);
}

void pc_interpret_console(const uint8_t *image, size_t length, uint64_t base,
                          uint32_t entry, const uint32_t *iat,
                          const PCGuestSection *sections, size_t section_count,
                          uint32_t result_rva, uint32_t written_rva,
                          PCInterpreterResult *r) {
    if (!r) return;
    memset(r,0,sizeof(*r)); r->exit_code=-1;
    // Deliberately limited address/size budget; guest memory is ordinary host
    // data in TCI. UC_PROT_EXEC below describes guest permissions only.
    if (!image || !iat || !sections || length < 4096 || length > 64*1024*1024 ||
        (length & 4095) || (base & 4095) || base < 0x100000000ULL ||
        base > UINT64_MAX-length || entry >= length || section_count > 96 ||
        result_rva > length-4 || written_rva > length-4) { r->status=1; return; }
    for (size_t i=0;i<3;i++) if (iat[i] > length-8) { r->status=1; return; }
    for (size_t i=0;i<section_count;i++) {
        PCGuestSection s=sections[i];
        if ((s.offset & 4095) || (s.size & 4095) || !s.size ||
            s.offset > length || s.size > length-s.offset || (s.protection & ~7U)) {
            r->status=1; return;
        }
    }
    uc_engine *uc=NULL; uc_hook hook=0;
    if (!check(NULL,r,uc_open(UC_ARCH_X86,UC_MODE_64,&uc))) return;
#define TRY(expr) do { if (!check(uc,r,(expr))) goto done; } while(0)
    TRY(uc_mem_map(uc,base,length,UC_PROT_READ|UC_PROT_WRITE));
    TRY(uc_mem_write(uc,base,image,length));
    TRY(uc_mem_map(uc,STACK,STACK_SIZE,UC_PROT_READ|UC_PROT_WRITE));
    TRY(uc_mem_map(uc,TRAPS,4096,UC_PROT_READ|UC_PROT_EXEC));
    uint8_t ret=0xc3;
    for (size_t i=0;i<3;i++) {
        uint64_t address=TRAPS+i*16;
        TRY(uc_mem_write(uc,address,&ret,1));
        TRY(uc_mem_write(uc,base+iat[i],&address,8));
    }
    for (size_t i=0;i<section_count;i++) {
        PCGuestSection s=sections[i];
        TRY(uc_mem_protect(uc,base+s.offset,s.size,s.protection));
    }
    TRY(uc_mem_protect(uc,base,4096,UC_PROT_READ));
    if (!regwrite(uc,r,UC_X86_REG_RSP,STACK+STACK_SIZE-8)) goto done;
    TRY(uc_hook_add(uc,&hook,UC_HOOK_CODE,(void *)on_instruction,r,1,0));
    TRY(uc_emu_start(uc,base+entry,base+length,2000000,100000));
    if (r->status) goto done;
    TRY(uc_mem_read(uc,base+result_rva,&r->computed,4));
    TRY(uc_mem_read(uc,base+written_rva,&r->written,4));
    if (r->calls != 3 || r->exit_code < 0) r->status=4;
done:
    // Always free the bounded engine and its guest memory, including errors.
    if (uc_close(uc) != UC_ERR_OK && r->status == 0) r->status=5;
#undef TRY
}
