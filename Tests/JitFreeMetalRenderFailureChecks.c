// SPDX-License-Identifier: GPL-2.0-or-later
// Public failing/successful render calls with an independent native ledger.
// The runner checks stderr's exact bounded scalar records separately.
#define main render_fixture_reference_main
#include "JitFreeMetalRenderTests.c"
#undef main
#ifndef PC_JSNOW_NATIVE_MAIN
#error This qualifier exercises the actual native investigation diagnostics.
#endif

#define FAILURE_SENTINEL UINT64_C(0x1d4f6a8bcae90357)
typedef struct {
    Fixture base;
    PCJitFreeMetalRenderPassInfo expected;
    unsigned native_passes;
} FailureFixture;

static int32_t failure_provider(void *context,uint32_t code,void *arguments,size_t bytes) {
    FailureFixture *f=context;
    if(code!=32)return provider(&f->base,code,arguments,bytes);
    T(bytes==24);uint64_t *a=arguments;T(a[0]==10);
    const PCJitFreeMetalRenderPassInfo *pass=(void *)(uintptr_t)a[1];
    T(pass && pass!=(void *)(f->base.bytes+1024));
    T(!memcmp(pass,&f->expected,sizeof(*pass)));
    a[2]=f->base.next++;T(a[2]<64);f->base.refs[a[2]]++;
    f->native_passes++;return 0;
}
static uint32_t failure_call(PCJitFreeMetalBridge *b,FailureFixture *f,Object *command,
    const PCJitFreeMetalRenderPassInfo *pass,uint64_t *result) {
    uint64_t arguments[3]={command->handle,1024,FAILURE_SENTINEL};
    node(&f->base,1024,pass,sizeof(*pass));node(&f->base,256,arguments,sizeof(arguments));
    PCJitFreeMetalGuestMemory memory={&f->base,access_mem,read_mem,write_mem};uint32_t status=0;
    T(!pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,32,256,sizeof(arguments),&memory,&status));
    T(!memcmp(f->base.bytes+256,arguments,16));
    T(!memcmp(f->base.bytes+1024,pass,sizeof(*pass)));
    memcpy(result,f->base.bytes+272,8);return status;
}
static void exercise_bridge(void) {
    FailureFixture *f=calloc(1,sizeof(*f));T(f);f->base.next=20;
    PCJitFreeMetalProvider native={f,failure_provider,NULL};
    PCJitFreeMetalBridge *b=pc_jf_metal_create(&native,PC_JF_METAL_MODULE_TOKEN,64);T(b);
    T(pc_jf_metal_enable_clear_rendering(b));
    Object *command=resource(b,&f->base,COMMAND_BUFFER,10);
    Object *texture=resource(b,&f->base,TEXTURE,11);
    texture->texture_info=(PCJitFreeMetalTextureInfo){.pixel_format=70,.width=800,.height=600,
        .depth=1,.array_length=1,.layout=0x05010102,.options=32};
    PCJitFreeMetalRenderPassInfo pass={0};
    pass.colors[0].texture=texture->handle;pass.colors[0].load_action=2;pass.colors[0].store_action=1;
    pass.render_target_width=801;
    uint64_t result=0;
    for(unsigned i=0;i<2;i++) {
        T(failure_call(b,f,command,&pass,&result)==INVALID_PARAMETER);
        T(result==FAILURE_SENTINEL && !f->native_passes && !command->render_state);
    }
    // A distinct rejection stage still logs. Identical repeats stay bounded.
    pass.render_target_width=320;pass.colors[0].load_action=3;
    for(unsigned i=0;i<2;i++) {
        T(failure_call(b,f,command,&pass,&result)==INVALID_PARAMETER);
        T(result==FAILURE_SENTINEL && !f->native_passes && !command->internal_references);
    }
    // Earlier rejection did not alter the guest or stop a later valid pass.
    pass.colors[0].load_action=2;pass.render_target_height=240;
    f->expected=pass;f->expected.colors[0].texture=11;
    T(!failure_call(b,f,command,&pass,&result));
    T(result && result!=FAILURE_SENTINEL && f->native_passes==1);
    uint64_t encoder=result;
    T(failure_call(b,f,command,&pass,&result)==INVALID_PARAMETER);
    T(result==FAILURE_SENTINEL && f->native_passes==1);
    T(!call(b,&f->base,33,encoder,0,NULL));T(!call(b,&f->base,1,encoder,0,NULL));
    PCJitFreeMetalStats stats;pc_jf_metal_destroy(b,&stats);
    T(!stats.native_references && !stats.live_handles && !stats.cleanup_failures);
    for(unsigned i=0;i<64;i++)T(!f->base.refs[i]);free(f);
}
int main(void) {
    exercise_bridge();exercise_bridge();
    printf("{\"scope\":\"Public render rejection, recovery, original scalar diagnostics and independent native ownership\","
        "\"passed\":true,\"checks\":%u,\"bridges\":2,\"expectedFailureRecords\":6,\"publicPassCalls\":12,"
        "\"originalGameExecuted\":false,\"phoneUsed\":false,\"gpuFrameTested\":false,"
        "\"fpsQualified\":false,\"phoneBudgetQualified\":false}\n",checks);
    return 0;
}
