// SPDX-License-Identifier: GPL-2.0-or-later
// Focused public render-pass regression, using the independent native sink
// and ownership ledger from the existing render fixture. No game/GPU runs.
#define main render_fixture_reference_main
#include "JitFreeMetalRenderTests.c"
#undef main

_Static_assert(WMTStoreActionDontCare==0,"pinned original DontCare action");
_Static_assert(WMTStoreActionStore==1,"pinned original Store action");
_Static_assert(WMTStoreActionMultisampleResolve==2,"pinned original Resolve action");
_Static_assert(WMTStoreActionStoreAndMultisampleResolve==3,"pinned original StoreAndResolve action");
_Static_assert(WMTStoreActionUnknown==4,"pinned original deferred Unknown action");
_Static_assert(WMTStoreActionCustomSampleDepthStore==5,"pinned original depth-only action");

// Root also compiles this same translation unit as Objective-C against the
// installed Apple SDK. This compares the independent upstream and SDK enums;
// it does not assert the correctness of our own duplicated numeric constants.
#ifdef PC_JSNOW_METAL_SDK_CONTRACT
#import <Metal/MTLRenderPass.h>
_Static_assert((unsigned)MTLStoreActionDontCare==(unsigned)WMTStoreActionDontCare,"SDK DontCare ABI");
_Static_assert((unsigned)MTLStoreActionStore==(unsigned)WMTStoreActionStore,"SDK Store ABI");
_Static_assert((unsigned)MTLStoreActionMultisampleResolve==(unsigned)WMTStoreActionMultisampleResolve,"SDK Resolve ABI");
_Static_assert((unsigned)MTLStoreActionStoreAndMultisampleResolve==(unsigned)WMTStoreActionStoreAndMultisampleResolve,"SDK StoreAndResolve ABI");
_Static_assert((unsigned)MTLStoreActionUnknown==(unsigned)WMTStoreActionUnknown,"SDK Unknown ABI");
_Static_assert((unsigned)MTLStoreActionCustomSampleDepthStore==(unsigned)WMTStoreActionCustomSampleDepthStore,"SDK depth-only ABI");
#endif

#define STORE_SENTINEL UINT64_C(0x1d4f6a8bcae90357)
typedef struct {
    Fixture base;PCJitFreeMetalRenderPassInfo original;
    unsigned attempts,native_failure;
    PCJitFreeMetalRenderPassInfo copied_native;
} StoreFixture;
typedef struct {
    const char *name;
    uint32_t action,source_samples,resolve_samples;
    unsigned resolve_present,resolve_wrong_kind,resolve_foreign,resolve_width_mismatch;
    unsigned native_failure,publication_failure;
    uint32_t expected;
} StoreCase;

static int32_t store_provider(void *context,uint32_t code,void *args,size_t bytes) {
    StoreFixture *f=context;
    if(code!=32)return provider(&f->base,code,args,bytes);
    T(bytes==24);uint64_t *a=args;T(a[0]==10);
    PCJitFreeMetalRenderPassInfo *p=(void *)(uintptr_t)a[1];
    T(p && p!=(void *)(f->base.bytes+1024));
    T(p->colors[0].texture==11);
    T(p->colors[0].store_action==f->original.colors[0].store_action);
    T(p->colors[0].load_action==f->original.colors[0].load_action);
    T(p->colors[0].resolve_texture==(f->original.colors[0].resolve_texture ? 12U : 0U));
    T(!p->colors[0].level && !p->colors[0].slice && !p->colors[0].depth_plane);
    T(!p->colors[0].resolve_level && !p->colors[0].resolve_slice && !p->colors[0].resolve_depth_plane);
    T(p->render_target_width==f->original.render_target_width &&
      p->render_target_height==f->original.render_target_height);
    T(!memcmp(&p->colors[0].clear_color,&f->original.colors[0].clear_color,sizeof(p->colors[0].clear_color)));
    for(unsigned i=1;i<8;i++)T(!p->colors[i].texture && !p->colors[i].resolve_texture);
    T(!p->depth.texture && !p->stencil.texture && !p->visibility_buffer);
    f->attempts++;f->copied_native=*p;
    if(f->native_failure)return (int32_t)UINT32_C(0xc0000001);
    a[2]=f->base.next++;T(a[2]<64);f->base.refs[a[2]]++;f->base.passes++;return 0;
}
static uint32_t store_pass(PCJitFreeMetalBridge *b,StoreFixture *f,Object *command,uint64_t *out,int32_t *error) {
    uint64_t frame[3]={command->handle,1024,STORE_SENTINEL};
    memcpy(f->base.bytes+256,frame,sizeof(frame));
    PCJitFreeMetalGuestMemory memory={&f->base,access_mem,read_mem,write_mem};
    uint32_t status=0;
    *error=pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,32,256,24,&memory,&status);
    memcpy(out,f->base.bytes+272,8);
    T(!memcmp(f->base.bytes+1024,&f->original,sizeof(f->original)));
    T(!memcmp(f->base.bytes+256,frame,16));
    return *error ? (uint32_t)*error : status;
}
static uint32_t run_store_case(const StoreCase *test,int observational) {
    StoreFixture *f=calloc(1,sizeof(*f));T(f);f->base.next=20;f->native_failure=test->native_failure;
    PCJitFreeMetalProvider native={f,store_provider,NULL};
    PCJitFreeMetalBridge *b=pc_jf_metal_create(&native,PC_JF_METAL_MODULE_TOKEN,64);T(b);
    T(pc_jf_metal_enable_clear_rendering(b));
    Object *command=resource(b,&f->base,COMMAND_BUFFER,10);
    Object *source=resource(b,&f->base,TEXTURE,11);
    Object *resolve=resource(b,&f->base,test->resolve_wrong_kind ? RENDER_PIPELINE : TEXTURE,12);
    uint32_t source_type=test->source_samples==1 ? 2U : 4U;
    uint32_t resolve_type=test->resolve_samples==1 ? 2U : 4U;
    source->texture_info=(PCJitFreeMetalTextureInfo){.pixel_format=70,.width=800,.height=600,.depth=1,
        .array_length=1,.layout=(5U<<24)|(test->source_samples<<16)|(1U<<8)|source_type,.options=32};
    resolve->texture_info=(PCJitFreeMetalTextureInfo){.pixel_format=70,
        .width=test->resolve_width_mismatch ? 400U : 800U,.height=600,.depth=1,
        .array_length=1,.layout=(5U<<24)|(test->resolve_samples<<16)|(1U<<8)|resolve_type,.options=32};
    if(test->resolve_foreign)resolve->device_identity=99;
    f->original.colors[0].texture=source->handle;
    f->original.colors[0].load_action=WMTLoadActionClear;
    f->original.colors[0].store_action=test->action;
    f->original.colors[0].clear_color[0]=0.125;
    f->original.colors[0].clear_color[1]=0.25;
    f->original.colors[0].clear_color[2]=0.5;
    f->original.colors[0].clear_color[3]=1;
    f->original.colors[0].resolve_texture=test->resolve_present ? resolve->handle : 0;
    f->original.render_target_width=800;f->original.render_target_height=600;
    node(&f->base,1024,&f->original,sizeof(f->original));
    if(test->publication_failure)f->base.fail_write=1;
    uint64_t out=0;int32_t error=0;uint32_t observed=store_pass(b,f,command,&out,&error);
    if(!observational)T(observed==test->expected);
    // Lifetime/output checks apply to both old observations and current runs;
    // the legacy enum decision is recorded without declaring it correct.
    if(observed) {
        T(out==STORE_SENTINEL);
        if(test->publication_failure && observed==7) {
            T(error==7 && f->attempts==1 && f->base.passes==1 && f->base.ends==1);
            T(command->render_state==3 && !command->internal_references);
        } else if(test->native_failure && observed==UINT32_C(0xc0000001)) {
            T(!error && f->attempts==1 && !f->base.passes && !f->base.ends);
            T(command->render_state==3 && !command->internal_references);
        } else T(!f->attempts && !f->base.passes && !command->render_state);
    } else {
        T(!error && out && out!=STORE_SENTINEL && f->attempts==1 && f->base.passes==1);
        T(f->copied_native.colors[0].store_action==test->action);
        T(command->render_state==1 && command->internal_references==1);
        T(!call(b,&f->base,33,out,0,NULL));T(!call(b,&f->base,1,out,0,NULL));
        T(f->base.ends==1 && command->render_state==2 && !command->internal_references);
    }
    if(command->render_state==3) {
        uint64_t retry=0;int32_t retry_error=0;
        T(store_pass(b,f,command,&retry,&retry_error)==INVALID_PARAMETER && !retry_error);
        T(retry==STORE_SENTINEL && f->attempts==1);
    }
    PCJitFreeMetalStats stats;pc_jf_metal_destroy(b,&stats);
    T(!stats.native_references && !stats.live_handles && !stats.cleanup_failures);
    for(unsigned i=0;i<64;i++)T(!f->base.refs[i]);free(f);
    return observed;
}

int main(int argc,char **argv) {
    int observational=argc==2 && !strcmp(argv[1],"--observe-only");
    if(argc!=1 && !observational) { fputs("usage: render-store-checks [--observe-only]\n",stderr);return 2; }
    const StoreCase cases[]={
        {.name="dont-care-single",.action=0,.source_samples=1,.resolve_samples=1},
        {.name="store-single",.action=1,.source_samples=1,.resolve_samples=1},
        {.name="store-multisample",.action=1,.source_samples=4,.resolve_samples=1},
        {.name="resolve",.action=2,.source_samples=4,.resolve_samples=1,.resolve_present=1},
        {.name="store-and-resolve",.action=3,.source_samples=4,.resolve_samples=1,.resolve_present=1},
        {.name="resolve-missing-target",.action=2,.source_samples=4,.resolve_samples=1,.expected=INVALID_PARAMETER},
        {.name="store-and-resolve-missing-target",.action=3,.source_samples=4,.resolve_samples=1,.expected=INVALID_PARAMETER},
        {.name="resolve-single-sample",.action=2,.source_samples=1,.resolve_samples=1,.resolve_present=1,.expected=INVALID_PARAMETER},
        {.name="store-and-resolve-single-sample",.action=3,.source_samples=1,.resolve_samples=1,.resolve_present=1,.expected=INVALID_PARAMETER},
        {.name="unknown-without-target",.action=4,.source_samples=1,.resolve_samples=1,.expected=NOT_IMPLEMENTED},
        {.name="unknown-with-target",.action=4,.source_samples=4,.resolve_samples=1,.resolve_present=1,.expected=NOT_IMPLEMENTED},
        {.name="depth-only-action-on-color",.action=5,.source_samples=4,.resolve_samples=1,.resolve_present=1,.expected=INVALID_PARAMETER},
        {.name="out-of-range-action",.action=UINT32_MAX,.source_samples=4,.resolve_samples=1,.resolve_present=1,.expected=INVALID_PARAMETER},
        {.name="multisample-resolve-target",.action=3,.source_samples=4,.resolve_samples=4,.resolve_present=1,.expected=INVALID_PARAMETER},
        {.name="mismatched-resolve-width",.action=3,.source_samples=4,.resolve_samples=1,.resolve_present=1,.resolve_width_mismatch=1,.expected=INVALID_PARAMETER},
        {.name="resolve-wrong-kind",.action=3,.source_samples=4,.resolve_samples=1,.resolve_present=1,.resolve_wrong_kind=1,.expected=INVALID_PARAMETER},
        {.name="resolve-foreign-device",.action=3,.source_samples=4,.resolve_samples=1,.resolve_present=1,.resolve_foreign=1,.expected=INVALID_PARAMETER},
        {.name="store-with-unused-resolve",.action=1,.source_samples=4,.resolve_samples=1,.resolve_present=1,.expected=INVALID_PARAMETER},
        {.name="native-store-and-resolve-failure",.action=3,.source_samples=4,.resolve_samples=1,.resolve_present=1,.native_failure=1,.expected=UINT32_C(0xc0000001)},
        {.name="store-and-resolve-publication-failure",.action=3,.source_samples=4,.resolve_samples=1,.resolve_present=1,.publication_failure=1,.expected=7},
    };
    uint32_t observed[sizeof(cases)/sizeof(cases[0])];unsigned differences=0;
    for(size_t i=0;i<sizeof(cases)/sizeof(cases[0]);i++) {
        observed[i]=run_store_case(&cases[i],observational);
        if(observed[i]!=cases[i].expected)differences++;
    }
    printf("{\"scope\":\"Pinned WMT/Metal color store actions through actual bridge with independent native ownership sink\","
           "\"correctedContractAsserted\":%s,\"legacyBehaviorAssertedCorrect\":false,\"checks\":%u,"
           "\"caseCount\":%zu,\"observedContractDifferences\":%u,\"cases\":[",
        observational ? "false" : "true",checks,sizeof(cases)/sizeof(cases[0]),differences);
    for(size_t i=0;i<sizeof(cases)/sizeof(cases[0]);i++)
        printf("%s{\"name\":\"%s\",\"status\":%u,\"expected\":%u}",i ? "," : "",cases[i].name,observed[i],cases[i].expected);
    puts("],\"originalGameExecuted\":false,\"GPUFrameTested\":false,\"phoneUsed\":false,\"fpsQualified\":false,\"phoneBudgetQualified\":false}");
    return 0;
}
