// SPDX-License-Identifier: GPL-2.0-or-later
// Metal renderTargetWidth/Height constrain a pass to <=all attached extents.
// Source: Apple's SDK MTLRenderPass.h renderTargetWidth/Height discussion.
// Independent native ledger/sink; no original title or GPU is executed.
#define main render_fixture_reference_main
#include "JitFreeMetalRenderTests.c"
#undef main

#define EXTENT_SENTINEL UINT64_C(0x1d4f6a8bcae90357)
typedef struct {
    Fixture base;PCJitFreeMetalRenderPassInfo original,expected_native;
    unsigned attempts,scissors;
    uint32_t expected_width,expected_height;
} ExtentFixture;
typedef struct {
    const char *name;
    uint32_t width0,height0,samples0,mips0,level0;
    uint32_t width1,height1,samples1;
    uint32_t depth_width,depth_height,depth_samples;
    uint32_t stencil_width,stencil_height;
    uint32_t resolve_color,resolve_width,resolve_height;
    uint32_t requested_width,requested_height;
    uint32_t expected_width,expected_height,expected_status;
} ExtentCase;

static int32_t extent_provider(void *context,uint32_t code,void *args,size_t bytes) {
    ExtentFixture *f=context;
    if(code==32) {
        T(bytes==24);uint64_t *a=args;T(a[0]==10);
        const PCJitFreeMetalRenderPassInfo *p=(void *)(uintptr_t)a[1];
        T(p && p!=(void *)(f->base.bytes+1024));
        T(!memcmp(p,&f->expected_native,sizeof(*p)));
        f->attempts++;a[2]=f->base.next++;T(a[2]<64);
        f->base.refs[a[2]]++;f->base.passes++;return 0;
    }
    if(code==38) {
        T(bytes==16);uint64_t *a=args;T(a[0]>=20 && a[0]<64 && f->base.refs[a[0]]);
        const struct wmtcmd_render_setscissorrect *s=(void *)(uintptr_t)a[1];
        T(s && s!=(void *)(f->base.bytes+2048));T(s->type==WMTRenderCommandSetScissorRect && !s->next.ptr);
        T(s->scissor_rect.x==0 && s->scissor_rect.y==0 && s->scissor_rect.width==f->expected_width && s->scissor_rect.height==f->expected_height);
        f->scissors++;return 0;
    }
    return provider(&f->base,code,args,bytes);
}
static void extent_texture(Object *o,uint32_t width,uint32_t height,uint32_t samples,uint32_t mips,uint32_t format) {
    o->texture_info=(PCJitFreeMetalTextureInfo){.pixel_format=format,.width=width,.height=height,
        .depth=1,.array_length=1,.layout=(5U<<24)|(samples<<16)|(mips<<8)|(samples==1 ? 2U : 4U),.options=32};
}
static uint32_t extent_pass(PCJitFreeMetalBridge *b,ExtentFixture *f,Object *command,uint64_t *out) {
    uint64_t frame[3]={command->handle,1024,EXTENT_SENTINEL};memcpy(f->base.bytes+256,frame,sizeof(frame));
    PCJitFreeMetalGuestMemory memory={&f->base,access_mem,read_mem,write_mem};uint32_t status=0;
    T(!pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,32,256,24,&memory,&status));
    memcpy(out,f->base.bytes+272,8);T(!memcmp(f->base.bytes+256,frame,16));
    T(!memcmp(f->base.bytes+1024,&f->original,sizeof(f->original)));return status;
}
static uint32_t run_extent_case(const ExtentCase *test,int observational) {
    ExtentFixture *f=calloc(1,sizeof(*f));T(f);f->base.next=20;
    f->expected_width=test->expected_width;f->expected_height=test->expected_height;
    PCJitFreeMetalProvider native={f,extent_provider,NULL};
    PCJitFreeMetalBridge *b=pc_jf_metal_create(&native,PC_JF_METAL_MODULE_TOKEN,64);T(b);
    T(pc_jf_metal_enable_clear_rendering(b));
    Object *command=resource(b,&f->base,COMMAND_BUFFER,10);
    Object *colors[2]={resource(b,&f->base,TEXTURE,11),resource(b,&f->base,TEXTURE,12)};
    Object *depth=resource(b,&f->base,TEXTURE,13),*stencil=resource(b,&f->base,TEXTURE,14);
    Object *resolve=resource(b,&f->base,TEXTURE,15);
    extent_texture(colors[0],test->width0,test->height0,test->samples0,test->mips0,70);
    if(test->width1)extent_texture(colors[1],test->width1,test->height1,test->samples1,1,70);
    if(test->depth_width)extent_texture(depth,test->depth_width,test->depth_height,test->depth_samples,1,252);
    if(test->stencil_width)extent_texture(stencil,test->stencil_width,test->stencil_height,test->samples0,1,253);
    if(test->resolve_width)extent_texture(resolve,test->resolve_width,test->resolve_height,1,1,70);
    f->original.colors[0].texture=colors[0]->handle;
    f->original.colors[0].level=(uint16_t)test->level0;
    f->original.colors[0].load_action=WMTLoadActionClear;
    f->original.colors[0].store_action=WMTStoreActionStore;
    if(test->width1) {
        f->original.colors[1].texture=colors[1]->handle;
        f->original.colors[1].load_action=WMTLoadActionClear;
        f->original.colors[1].store_action=WMTStoreActionStore;
    }
    if(test->depth_width) {
        f->original.depth.texture=depth->handle;f->original.depth.load_action=WMTLoadActionClear;
        f->original.depth.store_action=WMTStoreActionStore;f->original.depth.clear_depth=1;
    }
    if(test->stencil_width) {
        f->original.stencil.texture=stencil->handle;f->original.stencil.load_action=WMTLoadActionClear;
        f->original.stencil.store_action=WMTStoreActionStore;
    }
    if(test->resolve_width) {
        T(test->resolve_color<2);f->original.colors[test->resolve_color].resolve_texture=resolve->handle;
        f->original.colors[test->resolve_color].store_action=WMTStoreActionMultisampleResolve;
    }
    f->original.render_target_width=test->requested_width;
    f->original.render_target_height=test->requested_height;
    f->expected_native=f->original;
    f->expected_native.colors[0].texture=11;
    if(test->width1)f->expected_native.colors[1].texture=12;
    if(test->depth_width)f->expected_native.depth.texture=13;
    if(test->stencil_width)f->expected_native.stencil.texture=14;
    if(test->resolve_width)f->expected_native.colors[test->resolve_color].resolve_texture=15;
    node(&f->base,1024,&f->original,sizeof(f->original));
    uint64_t encoder=0;uint32_t observed=extent_pass(b,f,command,&encoder);
    if(!observational)T(observed==test->expected_status);
    if(observed) {
        T(encoder==EXTENT_SENTINEL && !f->attempts && !f->base.passes);
        T(!command->render_state && !command->internal_references);
    } else {
        T(encoder && encoder!=EXTENT_SENTINEL && f->attempts==1 && f->base.passes==1);
        struct wmtcmd_render_setscissorrect scissor={.type=WMTRenderCommandSetScissorRect,
            .scissor_rect={0,0,test->expected_width,test->expected_height}};
        node(&f->base,2048,&scissor,sizeof(scissor));
        T(!call(b,&f->base,38,encoder,2048,NULL) && f->scissors==1);
        scissor.scissor_rect.width=(uint64_t)test->expected_width+1;
        node(&f->base,2048,&scissor,sizeof(scissor));
        T(call(b,&f->base,38,encoder,2048,NULL)==INVALID_PARAMETER && f->scissors==1);
        scissor.scissor_rect.width=test->expected_width;scissor.scissor_rect.height=(uint64_t)test->expected_height+1;
        node(&f->base,2048,&scissor,sizeof(scissor));
        T(call(b,&f->base,38,encoder,2048,NULL)==INVALID_PARAMETER && f->scissors==1);
        T(!call(b,&f->base,33,encoder,0,NULL));T(!call(b,&f->base,1,encoder,0,NULL));
        T(f->base.ends==1 && command->render_state==2 && !command->internal_references);
    }
    PCJitFreeMetalStats stats;pc_jf_metal_destroy(b,&stats);
    T(!stats.native_references && !stats.live_handles && !stats.cleanup_failures);
    for(unsigned i=0;i<64;i++)T(!f->base.refs[i]);free(f);return observed;
}

#define BASE_EXTENT .width0=800,.height0=600,.samples0=1,.mips0=1
int main(int argc,char **argv) {
    int observational=argc==2 && !strcmp(argv[1],"--observe-only");
    if(argc!=1 && !observational) { fputs("usage: render-extent-checks [--observe-only]\n",stderr);return 2; }
    const ExtentCase cases[]={
        {.name="implicit-target",BASE_EXTENT,.expected_width=800,.expected_height=600},
        {.name="smaller-explicit-target",BASE_EXTENT,.requested_width=320,.requested_height=240,.expected_width=320,.expected_height=240},
        {.name="equal-explicit-target",BASE_EXTENT,.requested_width=800,.requested_height=600,.expected_width=800,.expected_height=600},
        {.name="oversized-width",BASE_EXTENT,.requested_width=801,.expected_status=INVALID_PARAMETER},
        {.name="oversized-height",BASE_EXTENT,.requested_height=601,.expected_status=INVALID_PARAMETER},
        {.name="one-explicit-width",BASE_EXTENT,.requested_width=320,.expected_width=320,.expected_height=600},
        {.name="one-explicit-height",BASE_EXTENT,.requested_height=240,.expected_width=800,.expected_height=240},
        {.name="different-color-extents",BASE_EXTENT,.width1=640,.height1=720,.samples1=1,.expected_width=640,.expected_height=600},
        {.name="different-depth-extent",BASE_EXTENT,.depth_width=320,.depth_height=480,.depth_samples=1,.expected_width=320,.expected_height=480},
        {.name="colors-and-depth-minimum",BASE_EXTENT,.width1=640,.height1=720,.samples1=1,
            .depth_width=320,.depth_height=480,.depth_samples=1,.expected_width=320,.expected_height=480},
        {.name="different-stencil-extent",BASE_EXTENT,.stencil_width=640,.stencil_height=360,.expected_width=640,.expected_height=360},
        {.name="smaller-explicit-different-attachments",BASE_EXTENT,.width1=640,.height1=720,.samples1=1,
            .depth_width=320,.depth_height=480,.depth_samples=1,.requested_width=200,.requested_height=200,.expected_width=200,.expected_height=200},
        {.name="explicit-exceeds-smallest-attachment",BASE_EXTENT,.depth_width=320,.depth_height=480,.depth_samples=1,
            .requested_width=321,.expected_status=INVALID_PARAMETER},
        {.name="color-sample-mismatch",BASE_EXTENT,.width1=800,.height1=600,.samples1=4,.expected_status=INVALID_PARAMETER},
        {.name="depth-sample-mismatch",BASE_EXTENT,.depth_width=800,.depth_height=600,.depth_samples=4,.expected_status=INVALID_PARAMETER},
        {.name="resolve-large-first-color-small-second",.width0=800,.height0=600,.samples0=4,.mips0=1,
            .width1=640,.height1=480,.samples1=4,.resolve_width=800,.resolve_height=600,.expected_width=640,.expected_height=480},
        {.name="resolve-large-second-color-small-first",.width0=640,.height0=480,.samples0=4,.mips0=1,
            .width1=800,.height1=600,.samples1=4,.resolve_color=1,.resolve_width=800,.resolve_height=600,.expected_width=640,.expected_height=480},
        {.name="resolve-matches-pass-minimum-not-own-source",.width0=640,.height0=480,.samples0=4,.mips0=1,
            .width1=800,.height1=600,.samples1=4,.resolve_color=1,.resolve_width=640,.resolve_height=480,.expected_status=INVALID_PARAMETER},
        {.name="explicit-target-with-own-color-resolve",.width0=800,.height0=600,.samples0=4,.mips0=1,
            .width1=640,.height1=480,.samples1=4,.resolve_width=800,.resolve_height=600,
            .requested_width=320,.requested_height=240,.expected_width=320,.expected_height=240},
        {.name="resolve-does-not-expand-pass-minimum",.width0=800,.height0=600,.samples0=4,.mips0=1,
            .width1=640,.height1=480,.samples1=4,.resolve_width=800,.resolve_height=600,
            .requested_width=641,.expected_status=INVALID_PARAMETER},
        {.name="selected-mip-extent",.width0=800,.height0=600,.samples0=1,.mips0=2,.level0=1,
            .width1=640,.height1=480,.samples1=1,.requested_width=300,.requested_height=200,.expected_width=300,.expected_height=200},
        {.name="selected-mip-overflow",.width0=800,.height0=600,.samples0=1,.mips0=2,.level0=2,.expected_status=INVALID_PARAMETER},
    };
    uint32_t observed[sizeof(cases)/sizeof(cases[0])];unsigned differences=0;
    for(size_t i=0;i<sizeof(cases)/sizeof(cases[0]);i++) {
        observed[i]=run_extent_case(&cases[i],observational);
        if(observed[i]!=cases[i].expected_status)differences++;
    }
    printf("{\"scope\":\"Public render-pass target minima, local resolve extents and encoded scissor bounds with independent native sink\","
           "\"correctedContractAsserted\":%s,\"legacyBehaviorAssertedCorrect\":false,\"checks\":%u,"
           "\"caseCount\":%zu,\"observedContractDifferences\":%u,\"cases\":[",
        observational ? "false" : "true",checks,sizeof(cases)/sizeof(cases[0]),differences);
    for(size_t i=0;i<sizeof(cases)/sizeof(cases[0]);i++)
        printf("%s{\"name\":\"%s\",\"status\":%u,\"expected\":%u}",i ? "," : "",cases[i].name,observed[i],cases[i].expected_status);
    puts("],\"originalGameExecuted\":false,\"GPUFrameTested\":false,\"phoneUsed\":false,\"fpsQualified\":false,\"phoneBudgetQualified\":false}");
    return 0;
}
