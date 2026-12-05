// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_JIT_FREE_PROCESS_ENVIRONMENT_H
#define PC_JIT_FREE_PROCESS_ENVIRONMENT_H
#include "JitFreeWineBridge.h"
#include <unicorn/unicorn.h>
typedef struct PCJitFreeProcessEnvironment PCJitFreeProcessEnvironment;
typedef int (*PCJitFreeGuestAccess)(void *, uint64_t, size_t, uint32_t);
uc_err pc_jf_environment_create(uc_engine *, const PCJitFreeProcessConfig *,
                               const PCJitFreeModule *, size_t, size_t, uint64_t,
                               PCJitFreeProcessEnvironment **);
uc_err pc_jf_environment_initialize_thread(PCJitFreeProcessEnvironment *, uint64_t teb);
// Called by the serialized session owner before executing any guest code.
int pc_jf_environment_set_identity(PCJitFreeProcessEnvironment *,uint32_t pid,uint32_t parent_pid);
int pc_jf_environment_image_information(const PCJitFreeProcessEnvironment *,uint8_t info[64]);
// Original AMD64 Wine's 24-byte GDI handle entries, plus owned logical-object
// descriptors. Data only: no executable mapping or native pointers.
#define PC_JF_GDI_ENTRY_BYTES 24U
#define PC_JF_GDI_TABLE_BYTES (65536U*PC_JF_GDI_ENTRY_BYTES)
#define PC_JF_GDI_SLOT_BYTES 128U
#define PC_JF_GDI_STOCK_COUNT 24U
#define PC_JF_GDI_OBJECT_LIMIT (PC_JF_GDI_STOCK_COUNT+128U)
uc_err pc_jf_environment_create_gdi_table(PCJitFreeProcessEnvironment *,uint64_t *base);
// Returns the separate initial parameter reservation in normal-loader mode,
// or zero in component mode. Before executing the guest, the caller must adopt
// this map with pc_jf_memory_adopt(..., PAGE_READWRITE). Environment access never
// grants this range, so freeing/protecting it uses only current memory metadata.
int pc_jf_environment_initial_parameters(const PCJitFreeProcessEnvironment *,
                                         uint64_t *base, size_t *length);
void pc_jf_environment_destroy(PCJitFreeProcessEnvironment *);
int pc_jf_environment_access(const PCJitFreeProcessEnvironment *, uint64_t, size_t, uint32_t);
// Native owner metadata for bootstrap PEB/NLS/schema allocations only.
// Initial parameters belong to the PRIVATE-memory owner after adoption.
// Returns 1 owned, 0 absent, -1 invalid; invalid leaves outputs unchanged.
int pc_jf_environment_query_region(const PCJitFreeProcessEnvironment *,uint64_t address,
    uint64_t *allocation_base,uint64_t *allocation_bytes,uint32_t *protection,uint64_t *next_base);
// Metadata belongs to the target environment; all output addresses and their
// embedded UNICODE_STRING pointers belong to the separately checked caller VM.
// The process kernel must validate the real handle and query rights first.
int pc_jf_environment_query_process(const PCJitFreeProcessEnvironment *,uc_engine *,const uint64_t[6],
    PCJitFreeGuestAccess,void *,uint32_t *,uc_err *);
// Returns 0 for an unsupported syscall, 1 when handled. Host/engine errors
// are separate from the actual Windows NTSTATUS stored in status.
// Real loader mode exposes main-image SECTION_IMAGE_INFORMATION from checked
// AMD64 headers plus the caller's raw file size, and the guest's debug port.
int pc_jf_environment_nt_call(PCJitFreeProcessEnvironment *, uint32_t, const uint64_t[6],
                              PCJitFreeGuestAccess, void *, uint32_t *, uc_err *);
#endif
