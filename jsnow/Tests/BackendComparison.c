// SPDX-License-Identifier: GPL-2.0-or-later
// Identical authored x64 bytes and native references. Box64 has direct pointers;
// Blink retains its checked software MMU. This is a candidate ceiling check,
// not a fair end-to-end backend comparison or an FPS/startup benchmark.
#include "BackendComparison.h"
#include "../CPU/TrustedSession.h"
#include "../../Tests/BlinkUnicornAdapter.h"
#include <unicorn/x86.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define CODE UINT64_C(0x140000000)
#define DATA UINT64_C(0x180000000)
#define STACK UINT64_C(0x70000000)
#define GATE UINT64_C(0x71000000)
#define ITERATIONS 500000U
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC,&t); return t.tv_sec*1000.0+t.tv_nsec/1e6; }

int jn_backend_compare(const char *reportPath) {
    if (!reportPath) return 2;
    FILE *out=fopen(reportPath,"w"); if (!out) return 3;
    uint8_t *code=NULL,*data=NULL;
    uc_engine *blink=NULL; JNTrustedSession *session=NULL; int status=1;
    if (posix_memalign((void **)&code,16384,16384) || posix_memalign((void **)&data,16384,16384)) goto done;
    memset(code,0xcc,16384); memset(data,0,16384);
    JNTrustedRegion regions[]={{code,4096,JN_READ|JN_EXEC},{data,4096,JN_READ|JN_WRITE}};
    session=jn_trusted_session_create(regions,2,0,0,NULL,NULL);
    if (!session) goto done;
#define TRY(op) do { uc_err error=(op); if (error!=UC_ERR_OK) { fprintf(stderr,"comparison line%d: %s\n",__LINE__,uc_strerror(error)); goto done; } } while(0)
    TRY(uc_open(UC_ARCH_X86,UC_MODE_64,&blink));
    TRY(uc_blink_require_api_backing_updates(blink));
    TRY(uc_blink_enable_direct_backing(blink));
    TRY(uc_blink_enable_block_dispatch(blink));
    TRY(uc_mem_map(blink,CODE,4096,UC_PROT_READ|UC_PROT_EXEC));
    TRY(uc_mem_map_ptr(blink,DATA,4096,UC_PROT_READ|UC_PROT_WRITE,data));
    TRY(uc_mem_map(blink,STACK,65536,UC_PROT_READ|UC_PROT_WRITE));
    TRY(uc_mem_map(blink,GATE,4096,UC_PROT_READ|UC_PROT_EXEC));
    // RCX holds iterations. 11 instructions per loop; no guest memory access.
    const uint8_t integer[]={
        0x48,0xb8,0x88,0x77,0x66,0x55,0x44,0x33,0x22,0x11,
        0x48,0x89,0xc2,0x48,0xc1,0xe2,0x0d,0x48,0x31,0xd0,
        0x48,0x89,0xc2,0x48,0xc1,0xea,0x07,0x48,0x31,0xd0,
        0x48,0x89,0xc2,0x48,0xc1,0xe2,0x11,0x48,0x31,0xd0,
        0xff,0xc9,0x75,0xde,0xc3};
    // RCX is an owned buffer, RDX is iterations. Integer memory accesses.
    const uint8_t memory[]={
        0x48,0x89,0xcf,0x48,0x89,0xd1,
        0x8b,0x07,0xc1,0xe0,5,0x8b,0x57,4,0xc1,0xea,7,0x31,0xd0,
        0x03,0x47,8,0x89,0x07,0x83,0x47,8,0x19,0x31,0x47,4,
        0xff,0xc9,0x75,0xe3,0xc3};
    // RCX input, RDX iterations, R8 output. Sums stay exactly representable.
    const uint8_t sse[]={0x0f,0x10,0x09,0x66,0x0f,0xef,0xc0,
        0x0f,0x58,0xc1,0x48,0xff,0xca,0x75,0xf8,0x41,0x0f,0x11,0x00,0x31,0xc0,0xc3};
    const uint8_t *programs[]={integer,memory,sse};
    size_t lengths[]={sizeof(integer),sizeof(memory),sizeof(sse)};
    const char *names[]={"register-xorshift","integer-memory","SSE-packed-float"};
    uint64_t expected=UINT64_C(0x1122334455667788);
    uint32_t expected32[3]={0x12345678,0x9abcdef0,0xfeedbeef};
    for (unsigned i=0;i<ITERATIONS;i++) {
        expected^=expected<<13; expected^=expected>>7; expected^=expected<<17;
        expected32[0]=((expected32[0]<<5)^(expected32[1]>>7))+expected32[2];
        expected32[2]+=25; expected32[1]^=expected32[0];
    }
    unsigned failures=0;
    fprintf(out,"{\"scope\":\"CPU candidate ceiling only; Box64 direct pointers, Blink checked MMU; not GTA or FPS\",\"iterations\":%u,\"trials\":[",ITERATIONS);
    int comma=0;
    for (unsigned workload=0;workload<3;workload++) {
        memset(code,0xcc,4096); memcpy(code,programs[workload],lengths[workload]);
        TRY(uc_mem_write(blink,CODE,code,lengths[workload]));
        // Alternate order. First trial is reported as warmup and excluded from
        // medians; no best-only timing selection or emulated-frame counting.
        for (unsigned trial=0;trial<5;trial++) for (unsigned order=0;order<2;order++) {
            unsigned backend=order^(trial&1);
            memset(data,0,4096);
            const uint32_t initial[3]={0x12345678,0x9abcdef0,0xfeedbeef};
            const float floats[4]={1,2,3,4};
            if (workload==1) memcpy(data,initial,sizeof(initial));
            if (workload==2) memcpy(data,floats,sizeof(floats));
            uint64_t args[4]={workload ? (backend ? DATA : (uintptr_t)data) : ITERATIONS,
                              ITERATIONS, backend ? DATA+32 : (uintptr_t)data+32,0};
            uint64_t value=0; double elapsed; int passed=0;
            if (!backend) {
                JNCPUResult result;
                int cpu=jn_trusted_session_call(session,(uintptr_t)code,args,2000,100000,&result);
                elapsed=result.milliseconds; value=result.registers[0];
                passed=!cpu && result.reachedReturnGate;
            } else {
                uint64_t sp=STACK+65536-40,stop=GATE;
                TRY(uc_mem_write(blink,sp,&stop,8)); TRY(uc_reg_write(blink,UC_X86_REG_RSP,&sp));
                TRY(uc_reg_write(blink,UC_X86_REG_RCX,&args[0])); TRY(uc_reg_write(blink,UC_X86_REG_RDX,&args[1]));
                TRY(uc_reg_write(blink,UC_X86_REG_R8,&args[2]));
                double start=now(); uc_err error=uc_emu_start(blink,CODE,GATE,2000000,0); elapsed=now()-start;
                uint64_t ip=0;
                TRY(uc_reg_read(blink,UC_X86_REG_RAX,&value)); TRY(uc_reg_read(blink,UC_X86_REG_RIP,&ip));
                passed=!error && ip==GATE;
            }
            if (workload==0) passed &= value==expected;
            if (workload==1) passed &= !memcmp(data,expected32,sizeof(expected32));
            if (workload==2) for (unsigned i=0;i<4;i++) {
                float actual; memcpy(&actual,data+32+4*i,4); passed &= actual==floats[i]*ITERATIONS;
            }
            if (!passed) failures++;
            fprintf(out,"%s{\"workload\":\"%s\",\"backend\":\"%s\",\"trial\":%u,\"warmup\":%s,\"passed\":%s,\"milliseconds\":%.6f,\"returnValue\":%" PRIu64 "}",
                comma ? "," : "",names[workload],backend ? "blink-checked-mmu" : "box64-direct",trial,
                trial ? "false" : "true",passed ? "true" : "false",elapsed,value);
            comma=1; fflush(out);
        }
    }
    fprintf(out,"],\"failures\":%u,\"passed\":%s,\"gameplayQualified\":false,\"fpsQualified\":false}\n",failures,failures ? "false" : "true");
    status=failures ? 1 : 0;
done:
    if (blink) uc_close(blink);
    jn_trusted_session_destroy(session); free(code); free(data);
    if (fclose(out) && !status) status=4;
    return status;
}
#ifndef JN_CPU_EMBEDDED
int main(int argc,char **argv) { return argc==2 ? jn_backend_compare(argv[1]) : 2; }
#endif
