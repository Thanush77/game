// SPDX-License-Identifier: MIT
// Real x64 indirect calls through four-byte-aligned IAT cells, plus rejection
// of overlapping cells before either import can execute.
#include "PCIndependentWindows.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
int main(void) {
    const uint8_t program[]={0x48,0x83,0xec,0x28,0xff,0x15,0xfa,0x15,0,0,0x48,0x83,0xc4,0x28,0x31,0xc0,0xc3};
    uint8_t *bytes=calloc(1,0x3000);
    if (!bytes) return 1;
    memcpy(bytes+0x1000,program,sizeof(program));
    PCIWSection sections[]={{0x1000,0x1000,5},{0x2000,0x1000,3}};
    PCIWImport imports[]={{0x2604,PCIW_GET_TICK_COUNT64},{0x2608,PCIW_GET_CURRENT_THREAD_ID}};
    PCIWImage image={bytes,0x3000,0x140000000ULL,0x1000,sections,2,imports,1,NULL};
    PCIWOptions options={10000,1000}; PCIWProvider provider={0}; PCIWResult result;
    for (unsigned i=0;i<3;i++) {
        image.base=0x140000000ULL+(uint64_t)i*0x10000000ULL;
        if (pc_independent_windows_run(&image,&provider,&options,&result) || result.exit_code ||
            result.api_calls!=1 || result.native_guest_executable_pages) { free(bytes); return 2; }
        if (memcmp(bytes+0x1000,program,sizeof(program)) || bytes[0x2604]) { free(bytes); return 3; }
    }
    image.import_count=2;
    if (pc_independent_windows_run(&image,&provider,&options,&result)!=PCIW_INPUT || result.api_calls) {
        free(bytes); return 4;
    }
    imports[1].iat_rva=imports[0].iat_rva;
    if (pc_independent_windows_run(&image,&provider,&options,&result)!=PCIW_INPUT || result.api_calls) {
        free(bytes); return 5;
    }
    image.import_count=1;
    uint32_t callbacks[]={0x1000};
    PCIWStaticTLS valid={0x2200,8,24,0x2300,8192,callbacks,1};
    for (unsigned i=0;i<8;i++) {
        PCIWStaticTLS invalid=valid;
        switch(i) {
            case 0: invalid.template_rva=0x2ffc; break;
            case 1: invalid.zero_fill_bytes=1024*1024; break;
            case 2: invalid.index_rva=0x1000; break;
            case 3: invalid.index_rva=0; break;
            case 4: invalid.alignment=7; break;
            case 5: invalid.callback_count=129; break;
            case 6: invalid.callback_rvas=NULL; break;
            case 7: callbacks[0]=0x2200; break;
        }
        image.static_tls=&invalid;
        if (pc_independent_windows_run(&image,&provider,&options,&result)!=PCIW_INPUT || result.api_calls || result.tls_initializations) {
            free(bytes); return 6;
        }
    }
    free(bytes);
    puts("IAT/TLS validation: PASS (3 real unaligned calls; 2 import and 8 malformed TLS rejections).");
    return 0;
}
