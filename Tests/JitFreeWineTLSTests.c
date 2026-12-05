// SPDX-License-Identifier: GPL-2.0-or-later
// Executes an original x64 TLS fixture through the production TCI bridge.
#include "JitFreeWineBridge.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static unsigned native_counter, native_time, tests;
int32_t NtQueryPerformanceCounter(int64_t *value, int64_t *frequency) {
    *value = 7000000 + ++native_counter;
    if (frequency) *frequency = 10000000;
    return 0;
}
int32_t NtQuerySystemTime(int64_t *value) {
    *value = 134039664000000000LL + ++native_time;
    return 0;
}
static uint64_t word(const uint8_t *image, unsigned offset) {
    uint64_t value; memcpy(&value,image+offset,8); return value;
}
static uint32_t dword(const uint8_t *image, unsigned offset) {
    uint32_t value; memcpy(&value,image+offset,4); return value;
}
static void check(const char *name, int passed) {
    if (!passed) { fprintf(stderr,"FAILED: %s\n",name); exit(1); }
    ++tests;
}
int main(int argc, char **argv) {
    assert(argc==2);
    uint8_t raw[4096], original[0x6000]={0}, image[0x6000];
    FILE *file=fopen(argv[1],"rb");
    assert(file && fread(raw,1,sizeof(raw),file)==sizeof(raw));
    assert(fgetc(file)==EOF); fclose(file);
    memcpy(original,raw,0x400);
    memcpy(original+0x1000,raw+0x400,0x400);
    for (unsigned i=0;i<4;i++) memcpy(original+0x2000+i*0x1000,raw+0x800+i*0x200,0x200);
    const PCJitFreeSection valid_sections[]={{0x1000,0x1000,5},{0x2000,0x1000,3},
        {0x3000,0x1000,3},{0x4000,0x1000,1},{0x5000,0x1000,1}};
    const PCJitFreeImport imports[]={{0x3060,1},{0x3068,2}};
    uint32_t callbacks[]={0x1100};
    const PCJitFreeTLS valid_tls={0x4100,16,16,0x2040,0,1,callbacks,1};
    PCJitFreeSection sections[5]; PCJitFreeTLS tls; PCJitFreeResult r;
    uint64_t base=0x140000000ULL;
#define RESET() do { native_counter=native_time=0; memcpy(image,original,sizeof(image)); memcpy(sections,valid_sections,sizeof(sections)); tls=valid_tls; callbacks[0]=0x1100; } while(0)
#define RUN() pc_jit_free_wine_run_with_tls(image,sizeof(image),base,0x1000,imports,2,sections,5,&tls,&r)
    RESET(); RUN();
    check("attach before entry and detach after entry", !r.status && r.returned && !r.return_value &&
        r.tls_initialized && r.tls_callbacks_executed==1 && r.tls_detach_callbacks_executed==1 &&
        r.tls_bytes==32 && dword(image,0x2050)==1 && dword(image,0x2054)==1 &&
        dword(image,0x2068)==0 && dword(image,0x206c)==1 && dword(image,0x2070)==42);
    check("GS TLS vector, copied template and initial zero fill", word(image,0x2028)==42 &&
        word(image,0x2030)==8 && word(image,0x2038)==0x5566778899aabbccULL &&
        dword(image,0x2058)==1 && word(image,0x4100)==7 && word(image,0x4110)==0);
    check("callback ABI module, reason and reserved", word(image,0x2048)==base && word(image,0x2060)==0);
    check("native clock calls from callback and entry", r.counter_calls==2 && r.system_time_calls==2 &&
        native_counter==2 && native_time==2 && !r.rejected_pointers && word(image,0x2000)==7000001 &&
        word(image,0x2010)==7000002 && word(image,0x2008)==10000000);
    RESET(); tls.slot_index=17; tls.callback_reason=2; base=0x150000000ULL; RUN();
    check("fresh thread TLS slot and thread detach", !r.status && !r.return_value && r.tls_slot==17 &&
        dword(image,0x2040)==17 && dword(image,0x2050)==2 && dword(image,0x2068)==3 &&
        word(image,0x2048)==base && dword(image,0x2070)==42);
    RESET(); tls.template_bytes=0x6000; RUN();
    check("reject template outside image", r.status==PC_JF_INPUT && !native_counter);
    RESET(); sections[1].protection=1; RUN();
    check("reject read only TLS index", r.status==PC_JF_INPUT && !native_counter);
    RESET(); tls.index_rva=0; RUN();
    check("reject missing TLS index", r.status==PC_JF_INPUT);
    RESET(); callbacks[0]=0x2000; RUN();
    check("reject nonexecutable callback", r.status==PC_JF_INPUT && !native_counter);
    RESET(); tls.zero_fill_bytes=0xffffffff; RUN();
    check("reject excessive zero fill without allocation", r.status==PC_JF_INPUT);
    RESET(); tls.slot_index=1024; RUN();
    check("reject TLS vector overflow", r.status==PC_JF_INPUT);
    RESET(); tls.callback_count=129; RUN();
    check("reject excessive callbacks before dereference", r.status==PC_JF_INPUT);
    RESET(); tls.callback_reason=3; RUN();
    check("reject detach as initialization", r.status==PC_JF_INPUT);
    RESET(); pc_jit_free_wine_run(image,sizeof(image),base,0x1000,imports,2,sections,5,&r);
    check("entry fails without TLS rather than silently passing", r.status==PC_JF_ENGINE && !r.returned && !native_counter);
    RESET(); memcpy(image+0x1100,"\xeb\xfe",2); RUN();
    check("bound looping attach callback", r.status==PC_JF_BUDGET && !r.returned);
    for (unsigned i=0;i<20;i++) { RESET(); tls.slot_index=i; RUN(); assert(!r.status && !r.return_value && r.tls_slot==i && word(image,0x4100)==7); }
    check("independent repeated TLS contexts preserve template",1);
    printf("{\"passed\":true,\"testCases\":%u,\"repeatedRuns\":20,\"physicalWineTested\":false,\"gtaVTested\":false}\n",tests);
    return 0;
}
