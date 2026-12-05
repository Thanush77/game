// SPDX-License-Identifier: GPL-2.0-or-later
#include "TrustedPEBridge.h"
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define INPUT JN_CPU_INVALID_ARGUMENT
#define DENIED UINT32_C(0xc0000005)
typedef struct {
    PCJitFreePEImage image;
    const PCJitFreeClockProvider *provider;
    JNWindowsFixtureResult *result;
    uint8_t teb[4096];
    uintptr_t vector[1024];
    uint8_t tls[65536];
    size_t tlsBytes;
    uint32_t callbacks[128];
    size_t callbackCount;
    double deadline;
} Bridge;
static uint16_t u16(const void *p) { uint16_t v; memcpy(&v,p,2); return v; }
static uint32_t u32(const void *p) { uint32_t v; memcpy(&v,p,4); return v; }
static uint64_t u64(const void *p) { uint64_t v; memcpy(&v,p,8); return v; }
static void put32(void *p,uint32_t v) { memcpy(p,&v,4); }
static void put64(void *p,uint64_t v) { memcpy(p,&v,8); }
static double nowMs(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC,&t); return t.tv_sec*1000.0+t.tv_nsec/1e6; }
static int accessRVA(Bridge *b,uint64_t rva,size_t n,unsigned p) {
    return pc_jf_pe_access(&b->image.metadata,rva,n,p);
}
static int dir(Bridge *b,unsigned index,uint32_t *rva,uint32_t *size) {
    uint8_t *p=b->image.bytes; size_t n=b->image.metadata.size;
    if (n<64) return 0;
    uint32_t pe=u32(p+0x3c);
    if (pe>n || n-pe<24+112 || memcmp(p+pe,"PE\0\0",4)) return 0;
    uint32_t opt=pe+24;
    if (u32(p+opt+108)<=index) { *rva=*size=0; return 1; }
    if (n-opt<112+(index+1)*8) return 0;
    *rva=u32(p+opt+112+index*8); *size=u32(p+opt+116+index*8);
    return (!*rva && !*size) || (*rva && *size && accessRVA(b,*rva,*size,JN_READ));
}
static int text(Bridge *b,uint32_t rva,const char *expected) {
    size_t n=strlen(expected)+1;
    return accessRVA(b,rva,n,JN_READ) && !memcmp(b->image.bytes+rva,expected,n);
}
static int relocate(Bridge *b) {
    uint32_t rva,size;
    uint64_t base=(uintptr_t)b->image.bytes, old=b->image.metadata.preferred_base;
    if (!dir(b,5,&rva,&size)) return INPUT;
    if (base!=old && (!size || (b->image.metadata.characteristics&1)))
        return JN_CPU_UNSUPPORTED_SERVICE;
    // Validate the whole table before writing a relocation target. Neither
    // overlapping targets nor writes into the table can corrupt later parsing.
    uint32_t targets[4096]; size_t count=0;
    for (uint32_t offset=0; offset<size;) {
        if (size-offset<8) return INPUT;
        uint8_t *block=b->image.bytes+rva+offset;
        uint32_t page=u32(block), length=u32(block+4);
        if ((page&4095) || length<8 || (length&1) || length>size-offset) return INPUT;
        for (uint32_t i=8; i<length; i+=2) {
            unsigned type=u16(block+i)>>12;
            if (!type) continue;
            if (type!=10) return JN_CPU_UNSUPPORTED_SERVICE;
            uint64_t target=(uint64_t)page+(u16(block+i)&4095);
            if (!accessRVA(b,target,8,JN_READ) || count==4096 ||
                (target<(uint64_t)rva+size && rva<target+8)) return INPUT;
            for (size_t j=0; j<count; j++) if (target<(uint64_t)targets[j]+8 && targets[j]<target+8) return INPUT;
            targets[count++]=(uint32_t)target;
        }
        offset+=length;
    }
    for (size_t i=0; i<count; i++) {
        uint8_t *at=b->image.bytes+targets[i];
        uint64_t original=u64(at);
        if (original<old || original-old>=b->image.metadata.size) return INPUT;
        put64(at,base+(original-old));
    }
    b->result->relocations=(unsigned)count;
    return 0;
}
static int bindImports(Bridge *b,JNTrustedSession *s) {
    uint32_t rva,size;
    if (!dir(b,1,&rva,&size) || !size || size<20) return INPUT;
    uint32_t targets[256]; unsigned functions[256]; size_t count=0;
    int terminated=0;
    for (uint32_t off=0; size-off>=20; off+=20) {
        uint8_t *d=b->image.bytes+rva+off;
        if (!(u32(d)|u32(d+4)|u32(d+8)|u32(d+12)|u32(d+16))) { terminated=1; break; }
        if (!text(b,u32(d+12),"ntdll.dll")) return JN_CPU_UNSUPPORTED_SERVICE;
        uint64_t names=u32(d), iat=u32(d+16); int last=0;
        if (!names || !iat || (iat&7)) return INPUT;
        for (unsigned i=0; i<256; i++) {
            uint64_t cell=iat+8*i, nameCell=names+8*i;
            if (!accessRVA(b,nameCell,8,JN_READ) || !accessRVA(b,cell,8,JN_READ|JN_WRITE)) return INPUT;
            uint64_t name=u64(b->image.bytes+nameCell);
            if (!name) { last=1; break; }
            if (name>UINT32_MAX-2) return JN_CPU_UNSUPPORTED_SERVICE;
            if (count==256) return INPUT;
            unsigned function=text(b,(uint32_t)name+2,"NtQueryPerformanceCounter") ? 1 :
                text(b,(uint32_t)name+2,"NtQuerySystemTime") ? 2 : 0;
            if (!function) return JN_CPU_UNSUPPORTED_SERVICE;
            for (size_t j=0; j<count; j++) if (cell==targets[j]) return INPUT;
            targets[count]=(uint32_t)cell; functions[count++]=function;
        }
        if (!last) return INPUT;
    }
    if (!terminated || !count) return INPUT;
    for (size_t i=0; i<count; i++) put64(b->image.bytes+targets[i],jn_trusted_session_gate(s,functions[i]));
    b->result->imports=(unsigned)count;
    return 0;
}
static int initTLS(Bridge *b) {
    uint32_t rva,size;
    if (!dir(b,9,&rva,&size)) return INPUT;
    if (!size) return 0;
    if (size<40) return INPUT;
    uint8_t *d=b->image.bytes+rva; uint64_t base=(uintptr_t)b->image.bytes;
    uint64_t start=u64(d),end=u64(d+8),index=u64(d+16),callbacks=u64(d+24);
    uint32_t zeros=u32(d+32);
    if (start<base || end<start || end-start>sizeof(b->tls) || zeros>sizeof(b->tls)-(end-start) ||
        !accessRVA(b,start-base,(size_t)(end-start),JN_READ) || index<base ||
        !accessRVA(b,index-base,4,JN_WRITE)) return INPUT;
    b->tlsBytes=(size_t)(end-start)+zeros;
    memcpy(b->tls,(void *)(uintptr_t)start,(size_t)(end-start));
    put32((void *)(uintptr_t)index,0); // one owned static TLS module, slot zero
    b->vector[0]=(uintptr_t)b->tls;
    put64(b->teb+0x30,(uintptr_t)b->teb);
    put64(b->teb+0x58,(uintptr_t)b->vector);
    if (!callbacks) return 0;
    if (callbacks<base) return INPUT;
    for (unsigned i=0; i<=128; i++) {
        uint64_t cell=callbacks-base+8*i;
        if (!accessRVA(b,cell,8,JN_READ)) return INPUT;
        uint64_t target=u64(b->image.bytes+cell);
        if (!target) return 0;
        if (i==128 || target<base || !accessRVA(b,target-base,1,JN_EXEC)) return INPUT;
        b->callbacks[b->callbackCount++]=(uint32_t)(target-base);
    }
    return INPUT;
}
static int service(JNTrustedSession *s,unsigned id,const uint64_t args[4],uint64_t *value,void *opaque) {
    Bridge *b=opaque; JNWindowsFixtureResult *r=b->result;
    if (r->counterCalls+r->systemTimeCalls>=4096 || nowMs()>=b->deadline) return JN_CPU_BUDGET;
    if (id!=1 && id!=2) return JN_CPU_UNSUPPORTED_SERVICE;
    if (id==1) r->counterCalls++; else r->systemTimeCalls++;
    int valid=jn_trusted_session_access(s,args[0],8,JN_WRITE) &&
        (id!=1 || !args[1] || jn_trusted_session_access(s,args[1],8,JN_WRITE));
    if (!valid) { r->rejectedPointers++; *value=DENIED; return 0; }
    int64_t first=0,frequency=0;
    uint32_t status=(uint32_t)(id==1 ? b->provider->counter(&first,args[1] ? &frequency : NULL) : b->provider->system_time(&first));
    if (!status) {
        put64((void *)(uintptr_t)args[0],(uint64_t)first);
        if (id==1 && args[1]) put64((void *)(uintptr_t)args[1],(uint64_t)frequency);
    }
    *value=status;
    return 0;
}
static int call(Bridge *b,JNTrustedSession *s,uint32_t rva,uint64_t reason,int callback,uint64_t *value) {
    double remaining=b->deadline-nowMs();
    if (remaining<1) return JN_CPU_BUDGET;
    uint64_t arguments[4]={callback ? (uintptr_t)b->image.bytes : 0,reason,0,0}; JNCPUResult cpu;
    int status=jn_trusted_session_call(s,(uintptr_t)b->image.bytes+rva,arguments,(unsigned)remaining,100000,&cpu);
    if (!status && !cpu.reachedReturnGate) return JN_CPU_BAD_ABI;
    *value=cpu.registers[0];
    return status;
}
int jn_windows_fixture_run(const PCJitFreePEImage *snapshot,const PCJitFreeClockProvider *provider,
                           unsigned budgetMs,JNWindowsFixtureResult *r) {
    if (!r) return INPUT;
    memset(r,0,sizeof(*r)); r->status=INPUT;
    if (!snapshot || !snapshot->bytes || !provider || !provider->counter || !provider->system_time ||
        !budgetMs || budgetMs>2000 || snapshot->metadata.size>32*1024*1024 ||
        snapshot->metadata.size<4096 || snapshot->metadata.section_count>96) return r->status;
    double start=nowMs(); Bridge *b=calloc(1,sizeof(*b)); JNTrustedSession *s=NULL;
    if (!b) { r->status=JN_CPU_NO_MEMORY; return r->status; }
    b->image.metadata=snapshot->metadata; b->provider=provider; b->result=r; b->deadline=start+budgetMs;
    // Keep decoder/diagnostic lookahead within an owned readable allocation.
    b->image.bytes=calloc(1,(size_t)snapshot->metadata.size+32);
    if (!b->image.bytes) { r->status=JN_CPU_NO_MEMORY; goto done; }
    memcpy(b->image.bytes,snapshot->bytes,snapshot->metadata.size);
    r->imageBase=(uintptr_t)b->image.bytes;
    if (!accessRVA(b,b->image.metadata.entry_rva,1,JN_EXEC)) goto done;
    if ((r->status=relocate(b)) || (r->status=initTLS(b))) goto done;
    JNTrustedRegion regions[100]; size_t count=0;
    regions[count++]=(JNTrustedRegion){b->image.bytes,b->image.metadata.headers,JN_READ};
    for (unsigned i=0; i<b->image.metadata.section_count; i++) {
        PCJitFreeSection section=b->image.metadata.sections[i];
        if (section.offset>b->image.metadata.size || section.size>b->image.metadata.size-section.offset) { r->status=INPUT; goto done; }
        regions[count++]=(JNTrustedRegion){b->image.bytes+section.offset,section.size,section.protection};
    }
    regions[count++]=(JNTrustedRegion){b->teb,sizeof(b->teb),JN_READ|JN_WRITE};
    regions[count++]=(JNTrustedRegion){b->vector,sizeof(b->vector),JN_READ|JN_WRITE};
    regions[count++]=(JNTrustedRegion){b->tls,sizeof(b->tls),JN_READ|JN_WRITE};
    s=jn_trusted_session_create(regions,count,(uintptr_t)b->teb,2,service,b);
    if (!s) { r->status=INPUT; goto done; }
    if ((r->status=bindImports(b,s))) goto done;
    uint64_t value=0;
    for (size_t i=0; i<b->callbackCount; i++) {
        if ((r->status=call(b,s,b->callbacks[i],1,1,&value))) goto done;
        r->tlsAttached++;
    }
    if ((r->status=call(b,s,b->image.metadata.entry_rva,0,0,&r->returnValue))) goto done;
    r->returned=1;
    for (size_t i=0; i<b->callbackCount; i++) {
        if ((r->status=call(b,s,b->callbacks[i],0,1,&value))) goto done;
        r->tlsDetached++;
    }
done:
    if (b->image.bytes && b->image.metadata.size>=0x2080) {
        uint8_t *data=b->image.bytes+0x2000;
        r->counter=u64(data); r->frequency=u64(data+8); r->systemTime=u64(data+0x18);
        r->tlsValue=u64(data+0x28); r->tlsTail=u64(data+0x30); r->tlsConstant=u64(data+0x38);
        r->attachReason=u32(data+0x50); r->detachReason=u32(data+0x68); r->detachCount=u32(data+0x6c);
    }
    jn_trusted_session_destroy(s); free(b->image.bytes); free(b);
    r->milliseconds=nowMs()-start;
    return r->status;
}
