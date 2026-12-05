// SPDX-License-Identifier: GPL-2.0-or-later
// Independent native ABI/ownership ledger for winemetal operation 87.
// This fixture does not compile shaders, emulate a GPU or prove performance.
#define main compiler_hint_surface_boundary_main
#include "JitFreeMetalSurfaceTests.c"
#undef main

#define HINT_INVALID UINT32_C(0xc000000d)
#define HINT_BAD_HANDLE UINT32_C(0xc0000008)
#define HINT_DENIED UINT32_C(0xc0000005)
#define HINT_UNSUPPORTED UINT32_C(0xc0000002)
#define HINT_FAILED UINT32_C(0xc0000001)
typedef struct {
    Fixture base;
    unsigned native_calls, hint_calls, write_accesses, writes;
    int deny_write, native_failure;
    uint64_t last_device, last_hint;
} HintFixture;
static int hint_access(void *context,uint64_t address,size_t bytes,uint32_t permission) {
    HintFixture *f=context;
    if(permission&PC_JF_METAL_WRITE) {
        f->write_accesses++;
        if(f->deny_write)return 0;
    }
    return access_memory(&f->base,address,bytes,permission);
}
static int32_t hint_read(void *context,uint64_t address,void *output,size_t bytes) {
    HintFixture *f=context;return read_memory(&f->base,address,output,bytes);
}
static int32_t hint_write(void *context,uint64_t address,const void *input,size_t bytes) {
    HintFixture *f=context;f->writes++;
    if(f->deny_write)return COPY_ERROR;
    return write_memory(&f->base,address,input,bytes);
}
static int32_t hint_provider(void *context,uint32_t code,void *arguments,size_t bytes) {
    HintFixture *f=context;f->native_calls++;
    if(code==87) {
        uint64_t *a=arguments;
        check(bytes==16,"independent operation87 DEVICE/bool no-return ABI");
        check(a[0]==native(1) && f->base.refs[1]>0,"hint targets a real leased native device");
        check(a[1]<=1,"hint boolean is checked before provider dispatch");
        f->last_device=a[0];f->last_hint=a[1];f->hint_calls++;
        return f->native_failure ? (int32_t)HINT_FAILED : 0;
    }
    return native_call(&f->base,code,arguments,bytes);
}
static PCJitFreeMetalStats hint_stats(HintFixture *f) {
    PCJitFreeMetalStats s;pc_jf_metal_stats(f->base.bridge,&s);return s;
}
static void hint_start(HintFixture *f,int enabled) {
    memset(f,0,sizeof(*f));f->base.next=2;
    PCJitFreeMetalProvider provider={f,hint_provider,NULL};
    f->base.guest=(PCJitFreeMetalGuestMemory){f,hint_access,hint_read,hint_write};
    f->base.bridge=pc_jf_metal_create(&provider,PC_JF_METAL_MODULE_TOKEN,8);
    check(f->base.bridge!=NULL,"create compiler-hint bridge");
    if(enabled) {
        check(pc_jf_metal_enable_device_properties(f->base.bridge),"enable device properties and compiler hint");
        check(!pc_jf_metal_enable_device_properties(f->base.bridge),"device capability enables only once");
    }
    uint64_t out[2];check(!call(&f->base,4,0,0,out),"compiler hint device source");f->base.array=out[0];
    check(!call(&f->base,2,f->base.array,0,out),"compiler hint borrowed device");f->base.device=out[0];
}
static uint32_t hint_call(HintFixture *f,uint64_t device,uint64_t value) {
    uint64_t original[2]={device,value};memcpy(f->base.memory+(ARG-BASE),original,16);
    uint32_t status=UINT32_MAX;
    int32_t error=pc_jf_metal_call(f->base.bridge,PC_JF_METAL_MODULE_TOKEN,87,ARG,16,&f->base.guest,&status);
    check(!error,"compiler hint has no guest output-copy error");
    check(!memcmp(f->base.memory+(ARG-BASE),original,16),"compiler hint preserves every guest input byte");
    return status;
}
static void hint_finish(HintFixture *f) {
    PCJitFreeMetalStats s;pc_jf_metal_destroy(f->base.bridge,&s);f->base.bridge=NULL;
    check(!s.native_references && !s.live_handles && !s.cleanup_failures,"compiler hint terminal ownership balances");
    for(unsigned i=0;i<64;i++)check(!f->base.refs[i],"independent compiler hint reference ledger empty");
}
static void disabled_gate(void) {
    HintFixture f;hint_start(&f,0);unsigned calls=f.native_calls;
    check(pc_jf_metal_argument_bytes(87)==16,"operation87 has exact original no-return argument size");
    check(hint_call(&f,f.base.device,1)==HINT_UNSUPPORTED && f.native_calls==calls,
          "disabled compiler hint never enters provider");
    check(!hint_stats(&f).compiler_hint_calls,"disabled hint is not recorded as successful");
    check(!pc_jf_metal_enable_device_properties(f.base.bridge),"late device capability opt in fails closed");
    hint_finish(&f);
}
static void readable_only_input_and_full_width_bool(void) {
    HintFixture f;hint_start(&f,1);f.deny_write=1;
    unsigned accesses=f.write_accesses,writes=f.writes;
    for(uint64_t value=0;value<2;value++) {
        check(!hint_call(&f,f.base.device,value),"read-only hint input is accepted without an output slot");
        check(f.last_device==native(1) && f.last_hint==value,"checked hint reaches real provider unchanged");
    }
    check(f.write_accesses==accesses && f.writes==writes,"operation87 never asks for WRITE permission or guest publication");
    check(hint_stats(&f).compiler_hint_calls==2 && f.hint_calls==2,"only real successful hints are counted");
    const uint64_t invalid[]={2,255,UINT32_MAX,UINT64_C(0x100000000),UINT64_C(0x8000000000000000),UINT64_MAX};
    for(unsigned i=0;i<sizeof(invalid)/sizeof(*invalid);i++) {
        unsigned calls=f.native_calls;
        check(hint_call(&f,f.base.device,invalid[i])==HINT_INVALID && f.native_calls==calls,
              "invalid full-width bool never truncates to a valid native hint");
    }
    check(hint_stats(&f).compiler_hint_calls==2,"invalid bools never increment successful hint count");
    f.deny_write=0;hint_finish(&f);
}
static void ownership_ranges_and_failure(void) {
    HintFixture f;hint_start(&f,1);unsigned calls=f.native_calls;
    check(hint_call(&f,f.base.array,1)==HINT_BAD_HANDLE && hint_call(&f,BAD,1)==HINT_BAD_HANDLE && f.native_calls==calls,
          "wrong-kind and foreign hint targets fail before provider");
    uint64_t input[2]={f.base.device,1};memcpy(f.base.memory+(ARG-BASE),input,16);
    uint32_t status;const uint64_t addresses[]={0,BASE-1,BASE+sizeof(f.base.memory)-8,UINT64_MAX-8};
    for(unsigned i=0;i<sizeof(addresses)/sizeof(*addresses);i++) {
        check(!pc_jf_metal_call(f.base.bridge,PC_JF_METAL_MODULE_TOKEN,87,addresses[i],16,&f.base.guest,&status) &&
              status==HINT_DENIED && f.native_calls==calls,"invalid hint input range never enters provider");
    }
    check(!pc_jf_metal_call(f.base.bridge,PC_JF_METAL_MODULE_TOKEN,87,ARG,8,&f.base.guest,&status) &&
          status==HINT_INVALID && f.native_calls==calls,"wrong hint frame size fails before dispatch");
    f.native_failure=1;
    check(hint_call(&f,f.base.device,1)==HINT_FAILED && !hint_stats(&f).compiler_hint_calls,
          "real native provider failure propagates and is not counted as success");
    check(hint_stats(&f).provider_failures==1 && f.hint_calls==1,"native hint failure remains observable");
    f.native_failure=0;
    check(!hint_call(&f,f.base.device,0) && hint_stats(&f).compiler_hint_calls==1,"valid retry is a distinct successful hint");
    check(!call(&f.base,1,f.base.array,0,NULL),"release hint device source");calls=f.native_calls;
    check(hint_call(&f,f.base.device,1)==HINT_BAD_HANDLE && f.native_calls==calls,"stale hint device cannot reach provider");
    hint_finish(&f);
}
static void independent_peer_hint(void) {
    HintFixture f;hint_start(&f,1);check(!hint_call(&f,f.base.device,1),"source compiler hint");
    uint64_t parent_device=f.base.device;PCJitFreeMetalBridge *source=f.base.bridge;
    PCJitFreeMetalStats before=hint_stats(&f),after;
    f.base.bridge=pc_jf_metal_create_peer(source);check(f.base.bridge!=NULL,"independent compiler-hint peer");
    check(!pc_jf_metal_enable_device_properties(f.base.bridge),"peer inherits configured device hint capability");
    check(!hint_stats(&f).compiler_hint_calls && !hint_stats(&f).native_references,"peer inherits no successful hints or owned devices");
    unsigned calls=f.native_calls;
    check(hint_call(&f,parent_device,1)==HINT_BAD_HANDLE && f.native_calls==calls,"peer rejects the source's guest device handle");
    uint64_t out[2];check(!call(&f.base,4,0,0,out),"peer device source");uint64_t array=out[0];
    check(!call(&f.base,2,array,0,out),"peer device");
    check(out[0]!=parent_device && !hint_call(&f,out[0],0) && hint_stats(&f).compiler_hint_calls==1,
          "peer uses its independently owned capability for a genuine hint");
    pc_jf_metal_destroy(f.base.bridge,&after);
    check(!after.native_references && !after.live_handles && !after.cleanup_failures && f.base.refs[1]>0,
          "peer cleanup preserves the source device ownership");
    f.base.bridge=source;pc_jf_metal_stats(source,&after);
    check(!memcmp(&before,&after,sizeof(before)),"peer hints preserve all source statistics");
    check(!hint_call(&f,parent_device,0),"source remains usable after peer teardown");hint_finish(&f);
}
int main(void) {
    disabled_gate();readable_only_input_and_full_width_bool();ownership_ranges_and_failure();independent_peer_hint();
    printf("{\"passed\":true,\"checks\":%u,\"gtaVTested\":false,\"scope\":\"Checked original operation87 no-output device hint ABI and ownership; not shader, GPU or GTA performance evidence\"}\n",checks);
    return 0;
}
