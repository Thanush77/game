// SPDX-License-Identifier: GPL-2.0-or-later
// Exercises the existing repository-authored PE, not GTA or a Windows desktop.
#include "WindowsFixtureChecks.h"
#include "../Windows/TrustedPEBridge.h"
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

extern int32_t NtQueryPerformanceCounter(int64_t *,int64_t *);
extern int32_t NtQuerySystemTime(int64_t *);
static unsigned groups,failures,counters,times;
static int counterError,reentrant,reentrantStatus;
static FILE *rows;
static int32_t counter(int64_t *out,int64_t *frequency) {
    counters++;
    if (reentrant) {
        const uint8_t ret=0xc3; const uint64_t args[4]={0}; JNCPUResult result;
        reentrantStatus=jn_cpu_call_trusted(&ret,1,0,args,&result);
    }
    if (counterError) return (int32_t)0xc0000001u;
    *out=7000000+counters; if (frequency) *frequency=10000000; return 0;
}
static int32_t systemTime(int64_t *out) { *out=134039664000000000LL+(++times); return 0; }
static void reset(void) { counters=times=0; counterError=reentrant=reentrantStatus=0; }
static void record(const char *name,int ok,const JNWindowsFixtureResult *r) {
    groups++; if (!ok) failures++;
    fprintf(rows,"{\"case\":\"%s\",\"passed\":%s,\"status\":%d,\"milliseconds\":%.6f}\n",
            name,ok ? "true" : "false",r->status,r->milliseconds);
    fflush(rows);
}
static void put16(void *p,uint16_t value) { memcpy(p,&value,2); }
static void put32(void *p,uint32_t value) { memcpy(p,&value,4); }
static void put64(void *p,uint64_t value) { memcpy(p,&value,8); }

static int suite(const char *path) {
    int fd=open(path,O_RDONLY); struct stat st; PCJitFreePEImage *image=NULL;
    if (fd<0) return 2;
    int loaded=!fstat(fd,&st) && !pc_jf_pe_read(fd,(uint64_t)st.st_size,&image);
    close(fd);
    if (!loaded || !image || image->metadata.size!=0x6000) return 3;
    uint8_t original[0x6000]; memcpy(original,image->bytes,sizeof(original));
    PCJitFreeClockProvider provider={counter,systemTime}; JNWindowsFixtureResult r;
#define RESET() do { reset(); memcpy(image->bytes,original,sizeof(original)); } while(0)
#define RUN() jn_windows_fixture_run(image,&provider,100,&r)
    RESET(); RUN();
    record("real-PE-reader-to-jsnow-imports-and-native-clocks",!r.status && r.returned && !r.returnValue &&
        r.imports==2 && r.counterCalls==2 && r.systemTimeCalls==2 && counters==2 && times==2 &&
        r.counter==7000001 && r.frequency==10000000 && r.systemTime==134039664000000001ULL,&r);
    record("DIR64-relocation-to-owned-data-address",!r.status && r.relocations==5 && r.imageBase!=image->metadata.preferred_base,&r);
    record("GS-TEB-TLS-template-and-zero-fill",!r.status && r.tlsValue==42 && r.tlsTail==8 && r.tlsConstant==0x5566778899aabbccULL,&r);
    record("TLS-process-attach-entry-detach-lifecycle",!r.status && r.tlsAttached==1 && r.tlsDetached==1 &&
        r.attachReason==1 && r.detachReason==0 && r.detachCount==1,&r);
    record("borrowed-PE-snapshot-remains-unchanged",!memcmp(original,image->bytes,sizeof(original)),&r);
    int ok=1;
    for (unsigned i=0;i<8;i++) {
        RESET(); RUN(); ok &= !r.status && !r.returnValue && r.tlsValue==42 && r.tlsAttached==1 && r.tlsDetached==1 &&
                              !memcmp(original,image->bytes,sizeof(original));
    }
    record("fresh-owned-CPU-stack-TEB-TLS-on-repeated-runs",ok,&r);
    RESET(); image->bytes[0x30b2]='X'; RUN();
    record("unknown-Windows-import-rejected-before-execution",r.status==JN_CPU_UNSUPPORTED_SERVICE && !counters && !times && !r.returned,&r);
    RESET(); put32(image->bytes+0x4020,UINT32_MAX); RUN();
    record("invalid-TLS-allocation-rejected-before-execution",r.status==JN_CPU_INVALID_ARGUMENT && !counters && !r.returned,&r);
    RESET(); put64(image->bytes+0x4040,image->metadata.preferred_base+0x2000); RUN();
    record("non-executable-TLS-callback-rejected",r.status==JN_CPU_INVALID_ARGUMENT && !counters && !r.returned,&r);
    RESET(); put16(image->bytes+0x5008,0xb000); RUN();
    record("unsupported-relocation-rejected",r.status==JN_CPU_UNSUPPORTED_SERVICE && !counters,&r);
    RESET(); put16(image->bytes+0x500a,0xa000); RUN();
    record("overlapping-relocation-rejected",r.status==JN_CPU_INVALID_ARGUMENT && !counters,&r);
    RESET(); memcpy(image->bytes+0x1000,"\xeb\xfe",2);
    jn_windows_fixture_run(image,&provider,20,&r);
    record("looping-Windows-entry-hits-deadline",r.status==JN_CPU_BUDGET && !r.returned && r.tlsAttached==1,&r);
    RESET(); memcpy(image->bytes+0x1000,"\x0f\x0b",2); RUN();
    record("illegal-Windows-instruction-reports-failure",r.status==JN_CPU_INVALID_INSTRUCTION && !r.returned,&r);
    RESET(); memcpy(image->bytes+0x1000,"\xc2\x08\0",3); RUN();
    record("corrupted-Win64-return-stack-rejected",r.status==JN_CPU_BAD_ABI && !r.returned,&r);
    RESET();
    // Find the existing callback's RIP-relative counter output, then redirect
    // only the authored fixture's argument into a guest read-only code page.
    int found=0;
    for (unsigned i=0x1100;i<0x11f9;i++) if (!memcmp(image->bytes+i,"\x48\x8d\x0d",3)) {
        int32_t disp; memcpy(&disp,image->bytes+i+3,4);
        if ((int64_t)i+7+disp==0x2000) { put32(image->bytes+i+3,0x1000-(i+7)); found=1; break; }
    }
    RUN();
    record("native-service-arguments-respect-guest-write-permission",found && !r.status && r.rejectedPointers==1 && r.counter==0 && counters==1,&r);
    RESET(); counterError=1; RUN();
    record("native-clock-errors-are-not-replaced-with-success",!r.status && r.returned && r.returnValue==1 && r.counter==0 && counters==2,&r);
    RESET(); reentrant=1; RUN();
    record("reentrant-CPU-call-fails-without-deadlock",!r.status && !r.returnValue && reentrantStatus==JN_CPU_BAD_ABI,&r);
    RESET(); PCJitFreeClockProvider real={NtQueryPerformanceCounter,NtQuerySystemTime};
    jn_windows_fixture_run(image,&real,100,&r);
    record("Windows-imports-to-real-Apple-monotonic-and-UTC-clocks",!r.status && r.returned && !r.returnValue &&
        r.counter>0 && r.frequency==1000000000 && r.systemTime>133000000000000000ULL,&r);
    pc_jf_pe_destroy(image);
    fprintf(rows,"{\"summary\":true,\"groups\":%u,\"failures\":%u,\"gameplayQualified\":false,\"fpsQualified\":false}\n",groups,failures);
    return failures ? 1 : 0;
}
int jn_windows_verify(const char *fixture,const char *report) {
    if (!fixture || !report) return 2;
    rows=fopen(report,"w"); if (!rows) return 4;
    groups=failures=0;
    int status=suite(fixture);
    if (fclose(rows) && !status) status=5;
    rows=NULL;
    return status;
}
#ifndef JN_CPU_EMBEDDED
int main(int argc,char **argv) {
    if (argc!=2) return 2;
    rows=stdout; groups=failures=0; return suite(argv[1]);
}
#endif
