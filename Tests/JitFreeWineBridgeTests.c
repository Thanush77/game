// SPDX-License-Identifier: GPL-2.0-or-later
// Host-only deterministic provider: validates the production call gate and
// its native-provider adapter; does not claim physical Wine/game execution.
#include "JitFreeWineBridge.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define BASE 0x140000000ULL
#define DENIED 0xc0000005U
static unsigned native_counter, native_time;
static int32_t counter_error, time_error;
static unsigned tests;

int32_t NtQueryPerformanceCounter(int64_t *value, int64_t *frequency) {
    native_counter++;
    if (counter_error) return counter_error;
    *value = 7000000 + native_counter;
    if (frequency) *frequency = 10000000;
    return 0;
}
int32_t NtQuerySystemTime(int64_t *value) {
    native_time++;
    if (time_error) return time_error;
    *value = 134039664000000000LL + native_time;
    return 0;
}
static void reset(void) {
    native_counter = native_time = 0;
    counter_error = time_error = 0;
}
static uint64_t word(uint8_t *image, unsigned offset) {
    uint64_t value; memcpy(&value, image+offset, 8); return value;
}
static void displacement(uint8_t *image, unsigned offset, uint32_t target) {
    int32_t disp = (int32_t)target - (int32_t)(offset+4);
    memcpy(image+offset, &disp, 4);
}
static void check(const char *name, int passed) {
    if (!passed) { fprintf(stderr, "FAILED: %s\n", name); exit(1); }
    tests++;
}
int main(int argc, char **argv) {
    assert(argc == 2);
    uint8_t raw[0xa00], original[0x4000] = {0}, image[0x4000];
    FILE *file = fopen(argv[1], "rb");
    assert(file && fread(raw, 1, sizeof(raw), file) == sizeof(raw));
    assert(fgetc(file) == EOF); fclose(file);
    memcpy(original, raw, 0x400);
    for (unsigned i=0; i<3; ++i) memcpy(original+(i+1)*0x1000, raw+0x400+i*0x200, 0x200);
    const PCJitFreeSection valid_sections[] = {{0x1000,0x1000,5},{0x2000,0x1000,3},{0x3000,0x1000,3}};
    const PCJitFreeImport valid_imports[] = {{0x3060,1},{0x3068,2}};
    PCJitFreeSection sections[3]; PCJitFreeImport imports[2]; PCJitFreeResult r;
#define RESET() do { reset(); memcpy(image,original,sizeof(image)); memcpy(sections,valid_sections,sizeof(sections)); memcpy(imports,valid_imports,sizeof(imports)); } while(0)
#define RUN() pc_jit_free_wine_run(image,sizeof(image),BASE,0x1000,imports,2,sections,3,&r)
    RESET(); RUN();
    check("interleaved Win64 calls, optional null frequency and native return", r.status==0 && r.returned && r.return_value==0 && r.counter_calls==2 && r.system_time_calls==2 && !r.rejected_pointers && native_counter==2 && native_time==2);
    check("native output marshalled into guest memory", word(image,0x2000)==7000001 && word(image,0x2008)==10000000 && word(image,0x2010)==7000002 && word(image,0x2018)==134039664000000001LL && word(image,0x2020)==134039664000000002LL);
    RESET(); image[0x1003]=0x20; RUN();
    check("reject misaligned Windows call stack", r.status==PC_JF_ABI && !native_counter);
    RESET(); displacement(image,0x1007,0x1000); RUN();
    check("reject output in executable read-only guest page", r.status==0 && r.returned && r.return_value==DENIED && r.rejected_pointers==1 && !native_counter);
    RESET(); memcpy(image+0x1004,"\x48\xc7\xc1\0\0\0\0",7); RUN();
    check("reject null required output", r.status==0 && r.return_value==DENIED && !native_counter);
    RESET(); memcpy(image+0x1004,"\x48\xc7\xc1\xfc\xff\xff\xff",7); RUN();
    check("reject overflowing guest pointer", r.status==0 && r.return_value==DENIED && !native_counter);
    RESET(); displacement(image,0x100e,0x1000); RUN();
    check("reject read-only frequency output before native call", r.status==0 && r.return_value==DENIED && !native_counter);
    RESET(); displacement(image,0x100e,0x2000); RUN();
    check("preserve alias output order", r.status==0 && r.return_value==0 && word(image,0x2000)==10000000);
    RESET(); counter_error=(int32_t)0xc0000001U; RUN();
    check("propagate native counter failure without copying outputs", r.status==0 && r.return_value==0xc0000001U && !word(image,0x2000) && !native_time);
    RESET(); time_error=(int32_t)0xc0000002U; RUN();
    check("propagate native system-time failure", r.status==0 && r.return_value==0xc0000002U && native_counter==1 && native_time==1 && !word(image,0x2018));
    RESET(); imports[0].function=3; RUN();
    check("reject unsupported API identifier", r.status==PC_JF_INPUT && !native_counter);
    RESET(); imports[1].iat_rva=imports[0].iat_rva; RUN();
    check("reject duplicate import cell", r.status==PC_JF_INPUT);
    RESET(); imports[0].iat_rva=sizeof(image)-4; RUN();
    check("reject import extending outside image", r.status==PC_JF_INPUT);
    RESET(); imports[0].iat_rva=0x3064; RUN();
    check("reject misaligned or partially overlapping import cells", r.status==PC_JF_INPUT);
    RESET(); imports[0].iat_rva=0x1000; RUN();
    check("reject import overwrite of executable-only page", r.status==PC_JF_INPUT);
    RESET(); sections[1].offset=0x1000; RUN();
    check("reject overlapping sections", r.status==PC_JF_INPUT);
    RESET(); sections[0].protection=8; RUN();
    check("reject unknown guest permissions", r.status==PC_JF_INPUT);
    RESET(); sections[0].protection=1; RUN();
    check("reject nonexecutable entry point", r.status==PC_JF_INPUT);
    RESET(); memcpy(image+0x1000,"\xeb\xfe",2); RUN();
    check("bound an infinite guest loop", r.status==PC_JF_BUDGET && !r.returned);
    RESET(); memcpy(image+0x1000,"\x0f\x0b",2); RUN();
    check("report illegal guest instruction", r.status==PC_JF_ENGINE && r.engine_error);
    RESET(); memcpy(image+0x1000,"\xc2\x08\0",3); RUN();
    check("reject corrupted return stack", r.status==PC_JF_ABI);
    // Engines close on all paths; repeat successes after rejection/budget cases.
    for (unsigned i=0;i<100;i++) { RESET(); RUN(); assert(!r.status && r.returned && !r.return_value); }
    check("repeat clean engines after failed guests", 1);
    printf("{\"passed\":true,\"testCases\":%u,\"repeatedRuns\":100,\"provider\":\"deterministic host only\",\"physicalWineTested\":false,\"gtaVTested\":false}\n",tests);
    return 0;
}
