// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeWineBridge.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define IMAGE_BYTES 0x6000
static unsigned tests, native_counter;
static int32_t counter_error;
int32_t NtQueryPerformanceCounter(int64_t *value, int64_t *frequency) {
    native_counter++;
    if (counter_error) return counter_error;
    *value=7000000+native_counter; if (frequency) *frequency=10000000; return 0;
}
int32_t NtQuerySystemTime(int64_t *value) { *value=134039664000000000LL; return 0; }
static void check(const char *name, int passed) {
    if (!passed) { fprintf(stderr,"FAILED: %s\n",name); exit(1); }
    tests++;
}
static uint32_t dword(const uint8_t *bytes, size_t offset) {
    uint32_t value; memcpy(&value,bytes+offset,4); return value;
}
static uint64_t word(const uint8_t *bytes, size_t offset) {
    uint64_t value; memcpy(&value,bytes+offset,8); return value;
}
static void put(uint8_t *bytes, size_t offset, uint64_t value) { memcpy(bytes+offset,&value,8); }
static void load(const char *path, uint8_t *image) {
    uint8_t raw[8192]; FILE *file=fopen(path,"rb"); assert(file);
    size_t length=fread(raw,1,sizeof(raw),file); assert(length>0 && length<sizeof(raw)); fclose(file);
    memset(image,0,IMAGE_BYTES); memcpy(image,raw,0x400);
    uint32_t pe=dword(raw,0x3c); uint16_t count; memcpy(&count,raw+pe+6,2);
    uint16_t optional; memcpy(&optional,raw+pe+20,2);
    for (unsigned i=0;i<count;i++) {
        size_t section=pe+24+optional+i*40;
        uint32_t rva=dword(raw,section+12), size=dword(raw,section+16), offset=dword(raw,section+20);
        assert(rva<=IMAGE_BYTES && size<=IMAGE_BYTES-rva && offset<=length && size<=length-offset);
        memcpy(image+rva,raw+offset,size);
    }
}
int main(int argc, char **argv) {
    assert(argc==5);
    uint8_t original[3][IMAGE_BYTES], image[3][IMAGE_BYTES], tls_original[IMAGE_BYTES];
    for (unsigned i=0;i<3;i++) load(argv[i+1],original[i]);
    load(argv[4],tls_original);
    const PCJitFreeSection valid_sections[]={{0x1000,4096,5},{0x2000,4096,3},{0x3000,4096,3},
                                           {0x4000,4096,1},{0x5000,4096,1}};
    PCJitFreeSection sections[5];
    PCJitFreeImport counter={0x3060,PC_JF_COUNTER};
    PCJitFreeModule m[3]; PCJitFreeResult r;
#define RESET() do { \
    native_counter=0; counter_error=0; memcpy(image,original,sizeof(image)); \
    memcpy(sections,valid_sections,sizeof(sections)); counter=(PCJitFreeImport){0x3060,PC_JF_COUNTER}; \
    m[0]=(PCJitFreeModule){image[0],IMAGE_BYTES,0x160000000ULL,0x1000,1,&counter,1,sections,5,NULL}; \
    m[1]=(PCJitFreeModule){image[1],IMAGE_BYTES,0x150000000ULL,0,1,NULL,0,sections,5,NULL}; \
    m[2]=(PCJitFreeModule){image[2],IMAGE_BYTES,0x140000000ULL,0x1000,0,NULL,0,sections,5,NULL}; \
    put(image[2],0x3060,m[0].base+0x1100); put(image[2],0x3068,m[0].base+0x1100); \
    put(image[2],0x3070,m[0].base+0x2000); \
} while(0)
#define RUN() pc_jit_free_wine_run_modules(m,3,2,&r)
    RESET(); RUN();
    check("DLL calls across three images",r.status==0 && r.returned && !r.return_value && r.mapped_modules==3);
    check("DllMain attaches before EXE and detaches once",r.dll_attach_calls==1 && r.dll_detach_calls==1 &&
        dword(image[0],0x2000)==0 && dword(image[0],0x2004)==1 && dword(image[0],0x2008)==1);
    check("native clock called inside DLL twice",native_counter==2 && r.counter_calls==2 &&
        !r.rejected_pointers && word(image[0],0x2010)==7000002);
    RESET(); sections[2].protection=1; RUN();
    check("loader can bind a read-only IAT before guest protection",!r.status && r.returned && !r.return_value);
    RESET(); m[0].base=m[1].base; RUN();
    check("overlapping image ranges rejected before execution",r.status==PC_JF_INPUT && !native_counter);
    RESET(); m[0].base=UINT64_MAX-4095; RUN();
    check("overflowing module end rejected",r.status==PC_JF_INPUT);
    RESET(); m[0].api_imports=NULL; RUN();
    check("null clock import array rejected",r.status==PC_JF_INPUT);
    RESET(); counter.function=PC_JF_CURRENT_PROCESS+1; RUN();
    check("unreviewed host gate rejected",r.status==PC_JF_INPUT);
    RESET(); counter.iat_rva=IMAGE_BYTES-4; RUN();
    check("truncated IAT cell rejected",r.status==PC_JF_INPUT);
    RESET(); memcpy(image[0]+0x1000,"\x31\xc0\xc3",3); RUN();
    check("FALSE DllMain prevents EXE execution",r.status==PC_JF_INITIALIZATION && r.failed_module==0 && !r.returned && !native_counter);
    RESET(); memcpy(image[0]+0x1000,"\xeb\xfe",2); RUN();
    check("infinite DLL initialization bounded",r.status==PC_JF_BUDGET && !r.returned);
    RESET(); memcpy(image[2]+0x1000,"\x0f\x0b",2); RUN();
    check("guest instruction fault does not become success",r.status==PC_JF_ENGINE && !r.returned && r.failed_module==2);
    RESET(); memcpy(image[2]+0x1000,"\x48\x89\x4c\x24\x08\x31\xc0\xc3",8); RUN();
    check("top-level caller supplies writable Win64 home area",!r.status && r.returned && !r.return_value);
    RESET(); counter_error=(int32_t)0xc0000001U; RUN();
    check("provider failure propagates through guest DLL",!r.status && r.returned && r.return_value==1 && native_counter==1);
    RESET(); m[1].is_dll=0; RUN();
    check("multiple EXEs rejected",r.status==PC_JF_INPUT);
    RESET(); pc_jit_free_wine_run_modules(m,3,3,&r);
    check("out-of-range main rejected",r.status==PC_JF_INPUT);
    RESET(); pc_jit_free_wine_run_modules(m,257,2,&r);
    check("oversized descriptor count rejected without dereference",r.status==PC_JF_INPUT);
    // Separate TLS vectors/blocks for a DLL and the EXE, initialized before callbacks.
    RESET(); memcpy(image[0],tls_original,IMAGE_BYTES); memcpy(image[2],tls_original,IMAGE_BYTES);
    memcpy(image[0]+0x1000,"\xb8\x01\0\0\0\xc3",6);
    uint32_t callbacks[]={0x1100};
    PCJitFreeTLS tls[2]={{0x4100,16,16,0x2040,17,1,callbacks,1},{0x4100,16,16,0x2040,7,1,callbacks,1}};
    PCJitFreeImport clocks[]={{0x3060,PC_JF_COUNTER},{0x3068,PC_JF_SYSTEM_TIME}};
    m[0].api_imports=m[2].api_imports=clocks; m[0].api_import_count=m[2].api_import_count=2;
    PCJitFreeSection tls_sections[5]; memcpy(tls_sections,sections,sizeof(tls_sections)); tls_sections[2].protection=3;
    m[0].sections=m[2].sections=tls_sections; m[0].tls=&tls[0]; m[2].tls=&tls[1];
    RUN();
    check("multiple TLS modules have independent slots and callbacks",!r.status && r.returned && !r.return_value &&
        r.tls_initialized==2 && r.tls_callbacks_executed==2 && r.tls_detach_callbacks_executed==2 &&
        dword(image[0],0x2040)==17 && dword(image[2],0x2040)==7 &&
        dword(image[0],0x2070)==42 && dword(image[2],0x2070)==42 && r.counter_calls==3 && r.system_time_calls==2);
    tls[1].slot_index=17; RUN();
    check("duplicate static TLS slots rejected",r.status==PC_JF_INPUT);
    for (unsigned i=0;i<25;i++) { RESET(); RUN(); assert(!r.status && r.returned && !r.return_value); }
    check("repeat independent engines after failed modules",1);
    printf("{\"passed\":true,\"testCases\":%u,\"repeatedRuns\":25,\"provider\":\"deterministic host only\",\"physicalWineTested\":false,\"gtaVTested\":false}\n",tests);
    return 0;
}
