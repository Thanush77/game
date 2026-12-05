// SPDX-License-Identifier: GPL-2.0-or-later
// Original operation111 ABI through the public checked bridge. The provider
// is independent test data, not the Mac's OS version or a phone measurement.
#include "JitFreeMetalBridge.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define DXMT_NATIVE 1
#include "../ThirdParty/downloads/madeira/research/dxmt/src/winemetal/winemetal_thunks.h"
#undef DXMT_NATIVE

_Static_assert(sizeof(struct unixcall_get_os_version)==24,"original output-only AMD64 frame");
_Static_assert(offsetof(struct unixcall_get_os_version,ret_major)==0,"original major offset");
_Static_assert(offsetof(struct unixcall_get_os_version,ret_minor)==8,"original minor offset");
_Static_assert(offsetof(struct unixcall_get_os_version,ret_patch)==16,"original patch offset");

#define VERSION_BASE UINT64_C(0x52000000)
#define VERSION_ARG (VERSION_BASE+64)
#define VERSION_COPY_ERROR 73
#define VERSION_DENIED UINT32_C(0xc0000005)
#define VERSION_INVALID UINT32_C(0xc000000d)
#define VERSION_UNSUPPORTED UINT32_C(0xc0000002)
#define VERSION_BAD_HANDLE UINT32_C(0xc0000008)
typedef struct {
    unsigned char bytes[256];
    size_t accessible_bytes;
    uint64_t denied_write_byte,major,minor,patch;
    unsigned access_calls,read_accesses,reads,writes,native_calls;
    uint64_t last_write_address;size_t last_write_bytes;
    uint32_t native_status;int32_t copy_error;
    PCJitFreeMetalBridge *bridge;PCJitFreeMetalGuestMemory memory;
} VersionFixture;
typedef struct {
    char name[64];uint32_t status;int32_t error;
    unsigned native_calls,writes,reads;int published;
} VersionObservation;
static VersionObservation observations[128];static unsigned count,checks;
static int observe_only;
static void require(int condition,const char *why) {
    checks++;if(!condition){fprintf(stderr,"OS-version check failed: %s\n",why);exit(1);}
}
static int version_range(VersionFixture *f,uint64_t a,size_t n) {
    return a>=VERSION_BASE && n<=f->accessible_bytes && a-VERSION_BASE<=f->accessible_bytes-n;
}
static int version_access(void *context,uint64_t a,size_t n,uint32_t permission) {
    VersionFixture *f=context;f->access_calls++;
    if(permission&PC_JF_METAL_READ) { f->read_accesses++;return 0; }
    if(permission!=PC_JF_METAL_WRITE || !version_range(f,a,n))return 0;
    if(f->denied_write_byte>=a && f->denied_write_byte-a<n)return 0;
    return 1;
}
static int32_t version_read(void *context,uint64_t a,void *out,size_t n) {
    VersionFixture *f=context;(void)a;(void)out;(void)n;f->reads++;
    return VERSION_COPY_ERROR; // Output-only operation must never call this.
}
static int32_t version_write(void *context,uint64_t a,const void *in,size_t n) {
    VersionFixture *f=context;f->writes++;f->last_write_address=a;f->last_write_bytes=n;
    require(version_range(f,a,n),"complete publication lies in the owned guest range");
    require(n==sizeof(struct unixcall_get_os_version),"publication is one exact original24-byte record");
    if(f->copy_error)return f->copy_error;
    memcpy(f->bytes+(size_t)(a-VERSION_BASE),in,n);return 0;
}
static int32_t version_provider(void *context,uint32_t code,void *arguments,size_t bytes) {
    VersionFixture *f=context;f->native_calls++;
    require(code==111 && bytes==sizeof(struct unixcall_get_os_version),"only original operation111 is dispatched");
    uintptr_t pointer=(uintptr_t)arguments,start=(uintptr_t)f->bytes;
    require(pointer<start || pointer-start>=sizeof(f->bytes),"native provider receives private storage, not a guest output pointer");
    struct unixcall_get_os_version in;memcpy(&in,arguments,sizeof(in));
    require(!in.ret_major && !in.ret_minor && !in.ret_patch,"every private native output starts initialized to zero");
    // Write even on failure: the bridge must not publish partial or poisoned
    // native output when the provider returns its precise failure status.
    struct unixcall_get_os_version result={f->major,f->minor,f->patch};
    memcpy(arguments,&result,sizeof(result));return (int32_t)f->native_status;
}
static void version_start(VersionFixture *f,int enabled) {
    memset(f,0,sizeof(*f));memset(f->bytes,0xa5,sizeof(f->bytes));f->accessible_bytes=sizeof(f->bytes);
    f->major=26;f->minor=1;f->patch=7;
    f->memory=(PCJitFreeMetalGuestMemory){f,version_access,version_read,version_write};
    PCJitFreeMetalProvider provider={f,version_provider,NULL};
    f->bridge=pc_jf_metal_create(&provider,PC_JF_METAL_MODULE_TOKEN,2);
    require(f->bridge!=NULL,"minimal bridge created without native handles");
    if(enabled)require(pc_jf_metal_enable_device_properties(f->bridge),"existing query opt-in enabled before calls");
}
static void version_finish(VersionFixture *f) {
    PCJitFreeMetalStats stats;pc_jf_metal_destroy(f->bridge,&stats);f->bridge=NULL;
    require(!stats.live_handles && !stats.native_references && !stats.cleanup_failures,
            "output-only query leaves no handle, native resource or cleanup debt");
    require(stats.native_calls==f->native_calls,"all provider calls accounted without hidden retain/release operations");
}
static void version_invoke(VersionFixture *f,const char *name,uint64_t token,uint32_t code,uint64_t address,size_t bytes,
    uint32_t expected_status,int32_t expected_error,unsigned expected_native,unsigned expected_writes) {
    unsigned char prior[sizeof(f->bytes)];memcpy(prior,f->bytes,sizeof(prior));
    unsigned native_before=f->native_calls,writes_before=f->writes,reads_before=f->reads;
    uint32_t status=UINT32_C(0x11223344);
    int32_t error=pc_jf_metal_call(f->bridge,token,code,address,bytes,&f->memory,&status);
    unsigned native_delta=f->native_calls-native_before,write_delta=f->writes-writes_before;
    if(!observe_only) {
        require(status==expected_status && error==expected_error,"precise native status or guest-copy error preserved");
        require(native_delta==expected_native && write_delta==expected_writes,"dispatch/publication occur only at their qualified boundaries");
    }
    require(f->reads==reads_before && !f->read_accesses,"guest output is never read or required readable");
    int published=!status && !error;
    if(published) {
        require(native_delta==1 && write_delta==1,"successful output uses exactly one provider call and publication");
        require(f->last_write_address==address && f->last_write_bytes==24,"native result is published at the exact guest destination");
        require(version_range(f,address,24),"successful query has valid guest destination");
        struct unixcall_get_os_version actual,expected={f->major,f->minor,f->patch};
        memcpy(&actual,f->bytes+(size_t)(address-VERSION_BASE),sizeof(actual));
        require(!memcmp(&actual,&expected,sizeof(expected)),"all original64-bit major/minor/patch values preserved exactly");
        for(size_t i=0;i<sizeof(f->bytes);i++)
            if(i<(size_t)(address-VERSION_BASE) || i-(size_t)(address-VERSION_BASE)>=24)
                require(f->bytes[i]==prior[i],"surrounding guest bytes stay unchanged");
    } else require(!memcmp(prior,f->bytes,sizeof(prior)),"failure leaves every guest byte unchanged");
    PCJitFreeMetalStats stats;pc_jf_metal_stats(f->bridge,&stats);
    require(!stats.live_handles && !stats.native_references,"query never creates a resource capability");
    require(count<sizeof(observations)/sizeof(observations[0]),"observation count bounded");
    VersionObservation *o=&observations[count++];
    require(snprintf(o->name,sizeof(o->name),"%s",name)>0,"observation name retained");
    o->status=status;o->error=error;o->native_calls=native_delta;o->writes=write_delta;
    o->reads=f->reads-reads_before;o->published=published;
}
#define QUERY(f,name,status,error,native,writes) \
    version_invoke((f),(name),PC_JF_METAL_MODULE_TOKEN,111,VERSION_ARG,24,(status),(error),(native),(writes))

int main(int argc,char **argv) {
    observe_only=argc==2 && !strcmp(argv[1],"--observe-only");
    if(argc!=1 && !observe_only){fputs("usage: metal-os-version-checks [--observe-only]\n",stderr);return 2;}
    if(!observe_only)require(pc_jf_metal_argument_bytes(111)==sizeof(struct unixcall_get_os_version),"public operation111 uses exact original ABI size");
    VersionFixture f;
    version_start(&f,0);QUERY(&f,"capability-disabled",VERSION_UNSUPPORTED,0,0,0);version_finish(&f);
    version_start(&f,1);QUERY(&f,"poisoned-outputs",0,0,1,1);
    f.major=15;f.minor=2;f.patch=3;QUERY(&f,"repeat-new-native-values",0,0,1,1);version_finish(&f);
    version_start(&f,1);f.major=f.minor=f.patch=0;QUERY(&f,"zero-native-values",0,0,1,1);version_finish(&f);
    version_start(&f,1);f.major=UINT64_C(0x10000001a);f.minor=UINT64_C(0x200000002);f.patch=UINT64_C(0x300000007);
    QUERY(&f,"full-width-native-values",0,0,1,1);version_finish(&f);
    for(unsigned i=0;i<24;i++) {
        char name[64];snprintf(name,sizeof(name),"protected-output-byte-%u",i);
        version_start(&f,1);f.denied_write_byte=VERSION_ARG+i;
        QUERY(&f,name,VERSION_DENIED,0,0,0);version_finish(&f);
    }
    version_start(&f,1);f.accessible_bytes=64+23;QUERY(&f,"short-writable-range",VERSION_DENIED,0,0,0);version_finish(&f);
    version_start(&f,1);version_invoke(&f,"null-output",PC_JF_METAL_MODULE_TOKEN,111,0,24,VERSION_DENIED,0,0,0);version_finish(&f);
    version_start(&f,1);version_invoke(&f,"overflowing-output",PC_JF_METAL_MODULE_TOKEN,111,UINT64_MAX-23,24,VERSION_DENIED,0,0,0);version_finish(&f);
    version_start(&f,1);version_invoke(&f,"unmapped-output",PC_JF_METAL_MODULE_TOKEN,111,VERSION_BASE+256,24,VERSION_DENIED,0,0,0);version_finish(&f);
    version_start(&f,1);version_invoke(&f,"short-declared-frame",PC_JF_METAL_MODULE_TOKEN,111,VERSION_ARG,23,VERSION_INVALID,0,0,0);version_finish(&f);
    version_start(&f,1);version_invoke(&f,"oversized-declared-frame",PC_JF_METAL_MODULE_TOKEN,111,VERSION_ARG,32,VERSION_INVALID,0,0,0);version_finish(&f);
    version_start(&f,1);version_invoke(&f,"foreign-module-token",PC_JF_METAL_MODULE_TOKEN+1,111,VERSION_ARG,24,VERSION_BAD_HANDLE,0,0,0);version_finish(&f);
    for(unsigned i=0;i<2;i++) {
        version_start(&f,1);f.native_status=i ? UINT32_C(0xc00000bb) : UINT32_C(0xc0000001);
        QUERY(&f,i ? "native-specific-failure" : "native-failure-after-private-write",f.native_status,0,1,0);
        PCJitFreeMetalStats stats;pc_jf_metal_stats(f.bridge,&stats);
        if(!observe_only)require(stats.provider_failures==1,"native failure counted without publication");
        version_finish(&f);
    }
    version_start(&f,1);f.copy_error=VERSION_COPY_ERROR;
    QUERY(&f,"publication-transport-error",0,VERSION_COPY_ERROR,1,1);
    f.copy_error=0;QUERY(&f,"retry-after-copy-error",0,0,1,1);version_finish(&f);
    version_start(&f,1);version_invoke(&f,"last-complete-writable-record",PC_JF_METAL_MODULE_TOKEN,111,VERSION_BASE+232,24,0,0,1,1);version_finish(&f);
    version_start(&f,1);version_invoke(&f,"unimplemented-cache-stays-unimplemented",PC_JF_METAL_MODULE_TOKEN,115,VERSION_ARG,24,VERSION_UNSUPPORTED,0,0,0);version_finish(&f);
    // The preexisting opt-in is inherited; no native object or version result
    // from the parent is reused as a shortcut for the new query.
    version_start(&f,1);PCJitFreeMetalBridge *parent=f.bridge;
    f.bridge=pc_jf_metal_create_peer(parent);require(f.bridge!=NULL,"peer created with independent empty state");
    QUERY(&f,"peer-query-uses-native-provider",0,0,1,1);
    PCJitFreeMetalStats parent_stats;pc_jf_metal_destroy(parent,&parent_stats);
    require(!parent_stats.native_calls && !parent_stats.native_references && !parent_stats.live_handles,"parent query state never used");version_finish(&f);
    printf("{\"scope\":\"Original WMT operation111 output ABI, checked guest publication and independent native version provider\","
           "\"correctedContractAsserted\":%s,\"legacyBehaviorAssertedCorrect\":false,\"checks\":%u,\"caseCount\":%u,\"cases\":[",
        observe_only ? "false" : "true",checks,count);
    for(unsigned i=0;i<count;i++) {
        VersionObservation *o=&observations[i];
        printf("%s{\"name\":\"%s\",\"status\":%u,\"error\":%d,\"nativeCalls\":%u,\"writes\":%u,\"reads\":%u,\"published\":%s}",
            i ? "," : "",o->name,o->status,o->error,o->native_calls,o->writes,o->reads,o->published ? "true" : "false");
    }
    puts("],\"actualOSVersionMeasured\":false,\"originalGameExecuted\":false,\"phoneUsed\":false,\"fpsQualified\":false,\"phoneBudgetQualified\":false}");
    return 0;
}
