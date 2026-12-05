// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_JIT_FREE_PE_IMAGE_H
#define PC_JIT_FREE_PE_IMAGE_H
#include "JitFreeWineBridge.h"
typedef struct {
    uint64_t preferred_base, stack_reserve, stack_commit;
    uint32_t size, headers, entry_rva, file_size, checksum, subsystem, loader_flags;
    // SizeOfImage is retained unchanged in the PE bytes. `size` is its bounded
    // page-rounded allocation, as in Wine's virtual_map_image; ranges belonging
    // to the file must still fit inside the original declaration.
    uint32_t declared_size;
    uint16_t machine, characteristics, dll_characteristics;
    uint16_t subsystem_major, subsystem_minor, os_major, os_minor;
    uint32_t section_count, contains_code, image_flags;
    PCJitFreeSection sections[96];
} PCJitFreePEMetadata;
typedef struct { PCJitFreePEMetadata metadata; uint8_t *bytes; } PCJitFreePEImage;
// Strict, bounded AMD64 PE32+ snapshot. No imports, relocations, TLS or DLL
// callbacks are performed: those belong to the Windows loader above NtMapView.
uint32_t pc_jf_pe_read(int fd, uint64_t file_bytes, PCJitFreePEImage **out);
void pc_jf_pe_destroy(PCJitFreePEImage *);
int pc_jf_pe_access(const PCJitFreePEMetadata *, uint64_t offset, size_t bytes, uint32_t permissions);
#endif
