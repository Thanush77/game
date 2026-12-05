// SPDX-License-Identifier: GPL-2.0-or-later
// Independent pinned WMT command structures; native sink asserts no guest
// pointers/capabilities survive. Internal object creation isolates marshalling.
#define PC_JF_METAL_GAME_RENDER 1
#define PC_JF_METAL_GAME_TEXTURES 1
#include "../RuntimeDeviceProbe/JitFreeMetalBridge.c"
#include <stdio.h>
static unsigned checks;
#define T(x) do { checks++;if(!(x)){fprintf(stderr,"render line %d: %s\n",__LINE__,#x);abort();} }while(0)
typedef struct { uint8_t bytes[65536];unsigned refs[64],passes,batches,draws,ends;uint64_t next;unsigned bad_draw,fail_write; } Fixture;
static int access_mem(void *v,uint64_t a,size_t n,uint32_t perm) {(void)v;(void)perm;return a>=256 && a<65536 && n<=65536-a;}
static int32_t read_mem(void *v,uint64_t a,void *d,size_t n) {T(access_mem(v,a,n,1));memcpy(d,((Fixture *)v)->bytes+a,n);return 0;}
static int32_t write_mem(void *v,uint64_t a,const void *s,size_t n) {Fixture *f=v;T(access_mem(v,a,n,2));if(f->fail_write){f->fail_write=0;return 7;}memcpy(f->bytes+a,s,n);return 0;}
static int32_t provider(void *v,uint32_t code,void *args,size_t bytes) {
    Fixture *f=v;uint64_t *a=args;T(pc_jf_metal_argument_bytes(code)==bytes);
    if(code==0){T(a[0]<64);f->refs[a[0]]++;return 0;}
    if(code==1){T(a[0]<64 && f->refs[a[0]]);f->refs[a[0]]--;return 0;}
    if(code==32) {
        PCJitFreeMetalRenderPassInfo *p=(void *)(uintptr_t)a[1];T(a[0]==10);T(p!=(void *)(f->bytes+1024));
        T(p->colors[0].texture==11);T(p->colors[0].load_action<=2);T(!p->colors[1].texture);
        T(p->depth.texture==0 || p->depth.texture==12);a[2]=f->next++;T(a[2]<64);f->refs[a[2]]++;f->passes++;return 0;
    }
    if(code==33){T(a[0]>=20 && a[0]<64 && f->refs[a[0]]);f->ends++;return 0;}
    if(code==38){
        T(a[0]>=20 && f->refs[a[0]]);const struct wmtcmd_base *c=(void *)(uintptr_t)a[1];unsigned count=0;
        while(c) {
            T((uintptr_t)c<256 || (uintptr_t)c>65535);T(++count<=20);
            switch(c->type) {
            case 0:break;
            case 1:T(((const struct wmtcmd_render_useresource *)c)->resource==13);break;
            case 2:T(((const struct wmtcmd_render_setbuffer *)c)->buffer==13);break;
            case 3:T(((const struct wmtcmd_render_setbufferoffset *)c)->offset==32);break;
            case 13:{const struct wmtcmd_render_setviewports *q=(void *)c;T(q->viewport_count==1);
                T((uintptr_t)q->viewports.ptr>65535);const struct WMTViewport *p=q->viewports.ptr;T(p->width==800);break;}
            case 15:T(((const struct wmtcmd_render_setpso *)c)->pso==14);break;
            case 19:f->draws++;break;
            default:T(0);
            }c=c->next.ptr;
        }f->batches++;return f->bad_draw ? (int32_t)0xc0000001U : 0;
    }
    T(0);return -1;
}
static Object *resource(PCJitFreeMetalBridge *b,Fixture *f,unsigned kind,unsigned native) {
    Object *o=free_object(b);T(o && initialize_object(b,o,native,kind));o->references=1;o->device_identity=2;
    f->refs[native]++;b->stats.native_references++;return o;
}
static uint32_t call(PCJitFreeMetalBridge *b,Fixture *f,unsigned code,uint64_t a,uint64_t p,uint64_t *out) {
    uint64_t frame[3]={a,p,0};memcpy(f->bytes+256,frame,24);PCJitFreeMetalGuestMemory m={f,access_mem,read_mem,write_mem};uint32_t s;
    T(pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,code,256,pc_jf_metal_argument_bytes(code),&m,&s)==0);
    if(out)memcpy(out,f->bytes+272,8);return s;
}
static void node(Fixture *f,unsigned at,const void *p,size_t n){T(at+n<=sizeof(f->bytes));memcpy(f->bytes+at,p,n);}
int main(void) {
    Fixture *f=calloc(1,sizeof(*f));T(f);f->next=20;PCJitFreeMetalProvider native={f,provider,NULL};
    PCJitFreeMetalBridge *b=pc_jf_metal_create(&native,PC_JF_METAL_MODULE_TOKEN,64);T(b);T(pc_jf_metal_enable_clear_rendering(b));
    Object *command=resource(b,f,COMMAND_BUFFER,10),*texture=resource(b,f,TEXTURE,11),*depth=resource(b,f,TEXTURE,12),
           *buffer=resource(b,f,BUFFER,13),*pso=resource(b,f,RENDER_PIPELINE,14);
    buffer->buffer_length=4096;b->stats.buffer_data_bytes=4096;
    texture->texture_info=(PCJitFreeMetalTextureInfo){.pixel_format=115,.width=800,.height=600,.depth=1,.array_length=1,.layout=0x05010102,.options=32};
    depth->texture_info=texture->texture_info;depth->texture_info.pixel_format=260;
    PCJitFreeMetalRenderPassInfo pass={0};pass.colors[0].texture=texture->handle;pass.colors[0].load_action=2;pass.colors[0].store_action=1;
    pass.depth.texture=depth->handle;pass.depth.clear_depth=1;pass.depth.load_action=2;pass.depth.store_action=1;
    node(f,1024,&pass,sizeof(pass));uint64_t encoder;T(!call(b,f,32,command->handle,1024,&encoder));T(f->passes==1 && encoder);
    T(call(b,f,32,command->handle,1024,NULL)==INVALID_PARAMETER);T(f->passes==1);
    struct wmtcmd_render_setpso pipeline={.type=WMTRenderCommandSetPSO,.next={.ptr=(void *)2112},.pso=pso->handle};
    struct wmtcmd_render_setbuffer bind={.type=WMTRenderCommandSetVertexBuffer,.next={.ptr=(void *)2224},.buffer=buffer->handle,.offset=16,.index=0};
    struct wmtcmd_render_setviewports viewport={.type=WMTRenderCommandSetViewports,.next={.ptr=(void *)2304},.viewports={.ptr=(void *)3000},.viewport_count=1};
    struct WMTViewport vp={.width=800,.height=600,.zfar=1};
    struct wmtcmd_render_draw draw={.type=WMTRenderCommandDraw,.primitive_type=3,.vertex_count=3,.instance_count=1};
    node(f,2048,&pipeline,sizeof(pipeline));node(f,2112,&bind,sizeof(bind));node(f,2224,&viewport,sizeof(viewport));node(f,2304,&draw,sizeof(draw));node(f,3000,&vp,sizeof(vp));
    T(!call(b,f,38,encoder,2048,NULL));T(f->batches==1 && f->draws==1);
    struct wmtcmd_render_setbufferoffset offset={.type=WMTRenderCommandSetVertexBufferOffset,.offset=32,.index=0};node(f,2048,&offset,sizeof(offset));
    T(!call(b,f,38,encoder,2048,NULL));T(f->batches==2);
    offset.offset=4097;node(f,2048,&offset,sizeof(offset));T(call(b,f,38,encoder,2048,NULL)==INVALID_HANDLE && f->batches==2);
    bind.buffer=pso->handle;bind.next.ptr=NULL;node(f,2048,&bind,sizeof(bind));T(call(b,f,38,encoder,2048,NULL)==INVALID_HANDLE && f->batches==2);
    bind.buffer=buffer->handle;bind.next.ptr=(void *)2048;node(f,2048,&bind,sizeof(bind));T(call(b,f,38,encoder,2048,NULL)==INVALID_PARAMETER && f->batches==2);
    struct wmtcmd_render_nop nop={.type=0,.next={.ptr=(void *)65535}};node(f,2048,&nop,sizeof(nop));T(call(b,f,38,encoder,2048,NULL)==ACCESS_VIOLATION);
    vp.width=NAN;node(f,3000,&vp,sizeof(vp));viewport.next.ptr=NULL;node(f,2048,&viewport,sizeof(viewport));T(call(b,f,38,encoder,2048,NULL)==INVALID_PARAMETER && f->batches==2);
    nop.type=99;nop.next.ptr=NULL;node(f,2048,&nop,sizeof(nop));T(call(b,f,38,encoder,2048,NULL)==NOT_IMPLEMENTED);
    T(!call(b,f,33,encoder,0,NULL));T(call(b,f,38,encoder,2048,NULL)==INVALID_PARAMETER);
    T(!call(b,f,1,encoder,0,NULL));T(f->ends==1);
    // Subsequent passes on the same command buffer are legal, unlike the old clear fixture.
    T(!call(b,f,32,command->handle,1024,&encoder));T(f->passes==2);
    node(f,2048,&draw,sizeof(draw));T(call(b,f,38,encoder,2048,NULL)==INVALID_PARAMETER);T(f->draws==1);
    T(!call(b,f,33,encoder,0,NULL));T(!call(b,f,1,encoder,0,NULL));
    pass.colors[0].level=99;node(f,1024,&pass,sizeof(pass));T(call(b,f,32,command->handle,1024,NULL)==INVALID_PARAMETER);
    pass.colors[0].level=0;pass.depth.texture=buffer->handle;node(f,1024,&pass,sizeof(pass));T(call(b,f,32,command->handle,1024,NULL)==INVALID_PARAMETER);
    pass.depth.texture=0;pass.colors[0].resolve_texture=texture->handle;pass.colors[0].store_action=2;
    node(f,1024,&pass,sizeof(pass));T(call(b,f,32,command->handle,1024,NULL)==INVALID_PARAMETER);T(f->passes==2);
    pc_jf_metal_destroy(b,NULL);for(unsigned i=0;i<64;i++)T(!f->refs[i]);free(f);
    printf("{\"passed\":true,\"checks\":%u,\"nativeSink\":\"instrumented ABI test double\",\"GPUFrameTested\":false,\"gtaVTested\":false}\n",checks);return 0;
}
