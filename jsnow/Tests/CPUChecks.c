// SPDX-License-Identifier: MIT
// CPU-only verification. No game, Windows process, graphics, or FPS claims.
#include "CPUPrototype.h"
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static unsigned groups, failures;
static FILE *results;
static void record(const char *name, int passed, const JNCPUResult *r) {
    groups++; if (!passed) failures++;
    fprintf(results,"{\"case\":\"%s\",\"passed\":%s,\"cpuMilliseconds\":%.6f,\"status\":%d}\n",
           name, passed ? "true" : "false", r->milliseconds, r->status);
    fflush(results);
}
static int called(const uint8_t *code, size_t n, const uint64_t args[4], JNCPUResult *r) {
    return jn_cpu_call_trusted(code,n,0,args,r)==JN_CPU_OK && r->reachedReturnGate;
}
static uint32_t crc32(const uint8_t *p, size_t n) {
    uint32_t c=~0u;
    for(size_t i=0;i<n;i++) {
        c^=p[i];
        for(unsigned b=0;b<8;b++) c=(c>>1)^(0xedb88320u & (0u-(c&1u)));
    }
    return ~c;
}

static void authored(void) {
    JNCPUResult r; uint64_t args[4]={0}; int ok=1;
    const uint8_t add[]={0x48,0x89,0xc8,0x48,0x01,0xd0,0xc3};
    const uint64_t values[]={0,1,17,0xffffffffu,UINT64_C(0x8000000000000000),UINT64_MAX};
    for(unsigned i=0;i<6;i++) for(unsigned j=0;j<6;j++) {
        args[0]=values[i];args[1]=values[j];
        ok &= called(add,sizeof(add),args,&r) && r.registers[0]==values[i]+values[j];
    }
    record("windows-x64-arguments-and-64-bit-wrap",ok,&r);

    const uint8_t sum[]={0x48,0x31,0xc0,0x48,0x01,0xc8,0x48,0xff,0xc9,0x75,0xf8,0xc3};
    args[0]=10000;
    ok=called(sum,sizeof(sum),args,&r) && r.registers[0]==UINT64_C(50005000);
    record("integer-loop-and-condition-flags",ok,&r);

    const uint8_t carry[]={0x48,0x89,0xc8,0x48,0x01,0xd0,0x0f,0x92,0xc0,0x0f,0xb6,0xc0,0xc3};
    args[0]=UINT64_MAX;args[1]=1;
    ok=called(carry,sizeof(carry),args,&r) && r.registers[0]==1;
    args[0]=4;args[1]=3;
    ok &= called(carry,sizeof(carry),args,&r) && r.registers[0]==0;
    record("carry-materialization",ok,&r);

    float a[8]={1,-2,3.5f,0.25f,8,-16,32,0.5f},b[8]={3,2,-1.5f,0.5f,-4,8,16,0.25f},out[8]={0};
    args[0]=(uintptr_t)a;args[1]=(uintptr_t)b;args[2]=(uintptr_t)out;
    const uint8_t sse[]={0x0f,0x10,0x01,0x0f,0x58,0x02,0x41,0x0f,0x11,0x00,0xc3};
    ok=called(sse,sizeof(sse),args,&r);
    for(unsigned i=0;i<4;i++) ok &= out[i]==a[i]+b[i];
    record("sse-packed-float-load-add-store",ok,&r);

    const uint8_t avx[]={0xc5,0xfc,0x10,0x01,0xc5,0xfc,0x58,0x02,0xc4,0xc1,0x7c,0x11,0x00,0xc5,0xf8,0x77,0xc3};
    memset(out,0,sizeof(out));ok=called(avx,sizeof(avx),args,&r);
    for(unsigned i=0;i<8;i++) ok &= out[i]==a[i]+b[i];
    record("avx-256-bit-load-add-store",ok,&r);

    double da=3.5,db=1.25,dc=0;
    args[0]=(uintptr_t)&da;args[1]=(uintptr_t)&db;args[2]=(uintptr_t)&dc;
    const uint8_t x87[]={0xdd,0x01,0xdc,0x02,0x41,0xdd,0x18,0xc3};
    ok=called(x87,sizeof(x87),args,&r) && dc==4.75;
    record("x87-exact-arithmetic",ok,&r);

    uint64_t cell=UINT64_C(0xfffffffffffffff0);
    args[0]=(uintptr_t)&cell;args[1]=33;
    const uint8_t atomic[]={0x48,0x89,0xd0,0xf0,0x48,0x0f,0xc1,0x01,0xc3};
    ok=called(atomic,sizeof(atomic),args,&r) && r.registers[0]==UINT64_C(0xfffffffffffffff0) && cell==17;
    record("locked-xadd-real-mutex",ok,&r);

    const uint8_t syscall[]={0x0f,0x05,0xc3};
    ok=jn_cpu_call_trusted(syscall,sizeof(syscall),0,args,&r)==JN_CPU_UNSUPPORTED_SERVICE && !r.reachedReturnGate;
    record("unsupported-system-call-fails-explicitly",ok,&r);
    const uint8_t cpuid[]={0x0f,0xa2,0xc3};
    ok=jn_cpu_call_trusted(cpuid,sizeof(cpuid),0,args,&r)==JN_CPU_UNSUPPORTED_SERVICE && !r.reachedReturnGate;
    record("unprovided-cpu-identity-fails-explicitly",ok,&r);
    const uint8_t ud2[]={0x0f,0x0b,0xc3};
    ok=jn_cpu_call_trusted(ud2,sizeof(ud2),0,args,&r)==JN_CPU_INVALID_INSTRUCTION && !r.reachedReturnGate;
    record("illegal-instruction-reports-failure",ok,&r);
    ok=jn_cpu_call_trusted(add,sizeof(add),sizeof(add),args,&r)==JN_CPU_INVALID_ARGUMENT;
    record("invalid-entry-rejected",ok,&r);
}

static int windows_leaf(const char *path, size_t crcEntry, size_t compareEntry) {
    FILE *f=fopen(path,"rb"); if(!f) return 0;
    if(fseek(f,0,SEEK_END)) {fclose(f);return 0;}
    long length=ftell(f);if(length<=0 || length>32*1024*1024) {fclose(f);return 0;}
    rewind(f);uint8_t *image=malloc((size_t)length),*data=malloc(65536),*other=malloc(65536);
    if(!image || !data || !other) abort();
    if(fread(image,1,(size_t)length,f)!=(size_t)length){fclose(f);free(image);free(data);free(other);return 0;}
    fclose(f);
    uint32_t seed=0x13579bdf;
    for(unsigned i=0;i<65536;i++) {seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;data[i]=(uint8_t)seed;}
    memcpy(other,data,65536);
    for(unsigned n=4096;n<=65536;n*=16) {
        uint64_t args[4]={0,(uintptr_t)data,n,0}; JNCPUResult r;
        int ok=jn_cpu_call_trusted(image,(size_t)length,crcEntry,args,&r)==0 &&
               r.reachedReturnGate && (uint32_t)r.registers[0]==crc32(data,n);
        char name[80];snprintf(name,sizeof(name),"original-wine-RtlComputeCrc32-%u-bytes",n);record(name,ok,&r);
        args[0]=(uintptr_t)data;args[1]=(uintptr_t)other;
        ok=jn_cpu_call_trusted(image,(size_t)length,compareEntry,args,&r)==0 && r.reachedReturnGate && r.registers[0]==n;
        snprintf(name,sizeof(name),"original-wine-RtlCompareMemory-%u-bytes",n);record(name,ok,&r);
    }
    free(other);free(data);free(image);return 1;
}

static int suite(const char *image, size_t crcEntry, size_t compareEntry) {
    groups=failures=0;
    authored();
    if(image && !windows_leaf(image,crcEntry,compareEntry)) return 3;
    fprintf(results,"{\"summary\":true,\"groups\":%u,\"failures\":%u,\"jitCompiled\":false,\"gameplayQualified\":false,\"fpsQualified\":false}\n",groups,failures);
    return failures ? 1 : 0;
}

int jn_cpu_verify(const char *image, unsigned crcEntry, unsigned compareEntry, const char *report) {
    if(!image || !report) return 2;
    results=fopen(report,"w");if(!results) return 4;
    int status=suite(image,crcEntry,compareEntry);
    if(fclose(results) && !status) status=5;
    results=NULL;
    return status;
}

#ifndef JN_CPU_EMBEDDED
int main(int argc, char **argv) {
    if(argc!=1 && argc!=4) return 2;
    results=stdout;
    return suite(argc==4 ? argv[1] : NULL,
                 argc==4 ? (size_t)strtoull(argv[2],NULL,0) : 0,
                 argc==4 ? (size_t)strtoull(argv[3],NULL,0) : 0);
}
#endif
