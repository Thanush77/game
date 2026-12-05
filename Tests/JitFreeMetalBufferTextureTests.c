// SPDX-License-Identifier: GPL-2.0-or-later
// MTLBuffer_newTexture (unix call 22). The guest frame and descriptor are built
// from the pinned DXMT declarations (winemetal_thunks.h, winemetal.h), not the
// bridge's own structures, so a layout mistake in either shows up here.
#define PC_JF_METAL_GAME_RENDER 1
#define PC_JF_METAL_GAME_TEXTURES 1
#include "../RuntimeDeviceProbe/JitFreeMetalBridge.c"
#include <stddef.h>
#include <stdio.h>
static unsigned checks;
#define T(x) do { checks++;if(!(x)){fprintf(stderr,"buffer texture line %d: %s\n",__LINE__,#x);abort();} }while(0)
// unixcall_mtlbuffer_newtexture: buffer, info (WMTMemoryPointer), offset, bytes_per_row, ret.
typedef struct { uint64_t buffer,info,offset,bytes_per_row,ret; } GuestFrame;
_Static_assert(sizeof(GuestFrame)==40,"unixcall_mtlbuffer_newtexture");
_Static_assert(sizeof(struct WMTTextureInfo)==48,"WMTTextureInfo size");
_Static_assert(offsetof(struct WMTTextureInfo,options)==24,"WMTTextureInfo options");
_Static_assert(offsetof(struct WMTTextureInfo,mach_port)==36,"WMTTextureInfo mach_port");
_Static_assert(offsetof(struct WMTTextureInfo,gpu_resource_id)==40,"WMTTextureInfo gpu_resource_id");
enum { FRAME=256,INFO=1024,DEVICE_NATIVE=2,BUFFER_NATIVE=13,ALIGNMENT=16 };
typedef struct {
    uint8_t bytes[65536];unsigned refs[64],creates,queries;uint64_t next,last_offset,last_row;
    struct WMTTextureInfo last;unsigned fail_create,fail_write;
} Fixture;
static int access_mem(void *v,uint64_t a,size_t n,uint32_t perm) {(void)v;(void)perm;return a>=256 && a<65536 && n<=65536-a;}
static int32_t read_mem(void *v,uint64_t a,void *d,size_t n) {T(access_mem(v,a,n,1));memcpy(d,((Fixture *)v)->bytes+a,n);return 0;}
static int32_t write_mem(void *v,uint64_t a,const void *s,size_t n) {
    Fixture *f=v;T(access_mem(v,a,n,2));if(f->fail_write && a==FRAME+32){f->fail_write=0;return 7;}memcpy(f->bytes+a,s,n);return 0;
}
static int32_t provider(void *v,uint32_t code,void *args,size_t bytes) {
    Fixture *f=v;uint64_t *a=args;T(pc_jf_metal_argument_bytes(code)==bytes);
    if(code==0){T(a[0]<64);f->refs[a[0]]++;return 0;}
    if(code==1){T(a[0]<64 && f->refs[a[0]]);f->refs[a[0]]--;return 0;}
    if(code==24){T(a[0]==DEVICE_NATIVE);T(a[1]<1024);a[2]=ALIGNMENT;f->queries++;return 0;}
    if(code==22) {
        T(bytes==40);T(a[0]==BUFFER_NATIVE && f->refs[BUFFER_NATIVE]>=2);
        // The descriptor is a host snapshot, never the guest copy.
        T(a[1] && (a[1]<(uint64_t)(uintptr_t)f->bytes || a[1]>=(uint64_t)(uintptr_t)(f->bytes+sizeof(f->bytes))));
        memcpy(&f->last,(void *)(uintptr_t)a[1],sizeof(f->last));f->last_offset=a[2];f->last_row=a[3];
        T(!f->last.reserved && !f->last.mach_port && !f->last.gpu_resource_id);
        if(f->fail_create){f->fail_create=0;a[4]=0;return 0;}
        ((struct WMTTextureInfo *)(uintptr_t)a[1])->gpu_resource_id=0xabc0+f->next;
        a[4]=f->next++;T(a[4]<64);f->refs[a[4]]++;f->creates++;return 0;
    }
    T(0);return -1;
}
static Object *resource(PCJitFreeMetalBridge *b,Fixture *f,unsigned kind,unsigned native) {
    Object *o=free_object(b);T(o && initialize_object(b,o,native,kind));o->references=1;o->device_identity=DEVICE_NATIVE;
    f->refs[native]++;b->stats.native_references++;return o;
}
static struct WMTTextureInfo describe(enum WMTPixelFormat format,enum WMTTextureType type,uint32_t width,uint32_t height,unsigned usage) {
    struct WMTTextureInfo t;memset(&t,0,sizeof(t));
    t.pixel_format=format;t.width=width;t.height=height;t.depth=1;t.array_length=1;t.type=type;
    t.mipmap_level_count=1;t.sample_count=1;t.usage=(enum WMTTextureUsage)usage;t.options=(enum WMTResourceOptions)0;
    // Inputs the caller leaves undefined; the bridge must not forward them.
    t.reserved=0x11;t.mach_port=0x55;t.gpu_resource_id=0x99;return t;
}
static uint32_t make(PCJitFreeMetalBridge *b,Fixture *f,uint64_t buffer,const struct WMTTextureInfo *t,uint64_t offset,uint64_t row,uint64_t *handle) {
    GuestFrame frame={buffer,INFO,offset,row,0x77};memcpy(f->bytes+FRAME,&frame,sizeof(frame));memcpy(f->bytes+INFO,t,sizeof(*t));
    PCJitFreeMetalGuestMemory m={f,access_mem,read_mem,write_mem};uint32_t s=0xffffffff;
    int32_t e=pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,22,FRAME,pc_jf_metal_argument_bytes(22),&m,&s);
    if(e)return 0x80000000U|(uint32_t)e;
    memcpy(&frame,f->bytes+FRAME,sizeof(frame));if(handle)*handle=frame.ret;
    if(s)T(frame.ret==0x77);
    return s;
}
static uint32_t release(PCJitFreeMetalBridge *b,Fixture *f,uint64_t handle) {
    memcpy(f->bytes+FRAME,&handle,8);PCJitFreeMetalGuestMemory m={f,access_mem,read_mem,write_mem};uint32_t s=0xffffffff;
    T(!pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,1,FRAME,8,&m,&s));return s;
}
int main(void) {
    T(pc_jf_metal_argument_bytes(22)==sizeof(GuestFrame));
    Fixture *f=calloc(1,sizeof(*f));T(f);f->next=20;PCJitFreeMetalProvider native={f,provider,NULL};
    PCJitFreeMetalBridge *b=pc_jf_metal_create(&native,PC_JF_METAL_MODULE_TOKEN,64);T(b);T(pc_jf_metal_enable_clear_rendering(b));
    Object *buffer=resource(b,f,BUFFER,BUFFER_NATIVE),*pso=resource(b,f,RENDER_PIPELINE,14);
    buffer->buffer_length=65536;buffer->buffer_contents=f;
    uint64_t handle=0;

    // A dynamic RGBA8 2D texture over the whole row pitch: published, aliased
    // and holding its buffer alive.
    struct WMTTextureInfo t=describe(WMTPixelFormatRGBA8Unorm,WMTTextureType2D,64,16,WMTTextureUsageShaderRead);
    T(!make(b,f,buffer->handle,&t,0,256,&handle));T(handle && handle!=0x77 && f->creates==1 && f->queries==1);
    T(f->last.pixel_format==WMTPixelFormatRGBA8Unorm && f->last.width==64 && f->last.height==16 && f->last.type==WMTTextureType2D);
    T(f->last.usage==WMTTextureUsageShaderRead && f->last_offset==0 && f->last_row==256);
    struct WMTTextureInfo out;memcpy(&out,f->bytes+INFO,sizeof(out));
    T(out.gpu_resource_id==0xabc0+20 && out.mach_port==0 && out.width==64);
    Object *texture=by_handle(b,handle);T(texture && texture->kind==TEXTURE && texture->device_identity==DEVICE_NATIVE);
    T(texture->native==20 && texture->width==64 && texture->height==16);
    T(render_resource(b,handle,TEXTURE,DEVICE_NATIVE)==texture);
    T(f->refs[BUFFER_NATIVE]==2 && buffer->internal_references==1);
    // Releasing the texture also ends its hold on the buffer.
    T(!release(b,f,handle));T(!f->refs[20] && f->refs[BUFFER_NATIVE]==1 && !buffer->internal_references);
    T(!by_handle(b,handle));

    // Buffer released by the guest first: the texture keeps it alive until it goes.
    T(!make(b,f,buffer->handle,&t,0,256,&handle));uint64_t buffer_handle=buffer->handle;
    T(!release(b,f,buffer_handle));T(f->refs[BUFFER_NATIVE]==1 && by_handle(b,buffer_handle)==buffer);
    T(make(b,f,buffer_handle,&t,0,256,NULL)==INVALID_HANDLE);   // the guest no longer owns it
    T(!release(b,f,handle));T(!f->refs[BUFFER_NATIVE] && !by_handle(b,buffer_handle));
    buffer=resource(b,f,BUFFER,BUFFER_NATIVE);buffer->buffer_length=65536;buffer->buffer_contents=f;
    for(unsigned i=0;i<64;i++)if(i!=BUFFER_NATIVE && i!=14)T(!f->refs[i]);

    // Exact fit: offset + row*(height-1) + width*4 == length.
    t=describe(WMTPixelFormatRGBA8Unorm,WMTTextureType2D,64,255,WMTTextureUsageShaderRead|WMTTextureUsageRenderTarget);
    T(!make(b,f,buffer->handle,&t,256,256,&handle));T(!release(b,f,handle));
    t.height=256;T(make(b,f,buffer->handle,&t,256,256,NULL)==INVALID_PARAMETER);
    t.height=1;T(make(b,f,buffer->handle,&t,65536-256,256,&handle)==SUCCESS);T(!release(b,f,handle));
    T(make(b,f,buffer->handle,&t,65536-240,256,NULL)==INVALID_PARAMETER);
    T(make(b,f,buffer->handle,&t,UINT64_MAX-15,256,NULL)==INVALID_PARAMETER);
    t.height=2;T(make(b,f,buffer->handle,&t,0,UINT64_MAX&~(uint64_t)15,NULL)==INVALID_PARAMETER);
    unsigned created=f->creates;

    // Placement and descriptor rules.
    t=describe(WMTPixelFormatRGBA8Unorm,WMTTextureType2D,64,16,WMTTextureUsageShaderRead);
    T(make(b,f,buffer->handle,&t,0,252,NULL)==INVALID_PARAMETER);    // row shorter than width*4
    T(make(b,f,buffer->handle,&t,4,256,NULL)==INVALID_PARAMETER);    // offset off the linear alignment
    T(make(b,f,buffer->handle,&t,0,260,NULL)==INVALID_PARAMETER);    // row pitch off the linear alignment
    t.mipmap_level_count=2;T(make(b,f,buffer->handle,&t,0,256,NULL)==INVALID_PARAMETER);
    t.mipmap_level_count=1;t.sample_count=4;T(make(b,f,buffer->handle,&t,0,256,NULL)==INVALID_PARAMETER);
    t.sample_count=1;t.array_length=2;T(make(b,f,buffer->handle,&t,0,256,NULL)==INVALID_PARAMETER);
    t.array_length=1;t.type=WMTTextureType3D;T(make(b,f,buffer->handle,&t,0,256,NULL)==INVALID_PARAMETER);
    t.type=WMTTextureType2D;t.usage=(enum WMTTextureUsage)0x40;T(make(b,f,buffer->handle,&t,0,256,NULL)==INVALID_PARAMETER);
    t.usage=(enum WMTTextureUsage)0;T(!make(b,f,buffer->handle,&t,0,256,&handle));T(!release(b,f,handle));   // staging
    t.usage=(enum WMTTextureUsage)(WMTTextureUsageShaderRead|WMTTextureUsageShaderAtomic);
    T(make(b,f,buffer->handle,&t,0,256,NULL)==INVALID_PARAMETER);    // atomics on RGBA8
    t.usage=WMTTextureUsageShaderRead;t.options=WMTResourceStorageModePrivate;
    T(make(b,f,buffer->handle,&t,0,256,NULL)==INVALID_PARAMETER);    // storage differs from the shared buffer
    t.options=(enum WMTResourceOptions)0;t.width=9000;t.height=1;
    T(make(b,f,buffer->handle,&t,0,36000,NULL)==INVALID_PARAMETER);  // 2D width limit
    t=describe(WMTPixelFormatBC1_RGBA,WMTTextureType2D,64,16,WMTTextureUsageShaderRead);
    T(make(b,f,buffer->handle,&t,0,256,NULL)==INVALID_PARAMETER);    // compressed formats are never linear
    t=describe((enum WMTPixelFormat)999,WMTTextureType2D,64,16,WMTTextureUsageShaderRead);
    T(make(b,f,buffer->handle,&t,0,256,NULL)==INVALID_PARAMETER);
    t=describe(WMTPixelFormatRGBA8Unorm,WMTTextureType2D,64,16,WMTTextureUsageShaderRead);
    T(make(b,f,pso->handle,&t,0,256,NULL)==INVALID_HANDLE);
    T(make(b,f,0x4d00000000000088ULL,&t,0,256,NULL)==INVALID_HANDLE);
    T(f->creates==created+1);   // only the staging texture

    // Typed buffer views: width beyond the 2D limit, aligned start, atomics
    // allowed on R32Uint only.
    t=describe(WMTPixelFormatR8Unorm,WMTTextureTypeTextureBuffer,65536,1,WMTTextureUsageShaderRead);
    T(!make(b,f,buffer->handle,&t,0,65536,&handle));T(!release(b,f,handle));
    t.width=65537;T(make(b,f,buffer->handle,&t,0,65537,NULL)==INVALID_PARAMETER);
    t.width=1024;T(make(b,f,buffer->handle,&t,128,1024,NULL)==INVALID_PARAMETER);
    t.height=2;T(make(b,f,buffer->handle,&t,0,1024,NULL)==INVALID_PARAMETER);
    t=describe(WMTPixelFormatR32Uint,WMTTextureTypeTextureBuffer,1024,1,
        WMTTextureUsageShaderRead|WMTTextureUsageShaderWrite|WMTTextureUsageShaderAtomic);
    T(!make(b,f,buffer->handle,&t,256,4096,&handle));T(f->last.usage==t.usage);T(!release(b,f,handle));

    // Descriptor overlapping the call frame, nil native result, failed publication.
    t=describe(WMTPixelFormatRGBA8Unorm,WMTTextureType2D,64,16,WMTTextureUsageShaderRead);
    {
        GuestFrame frame={buffer->handle,FRAME+8,0,256,0};memcpy(f->bytes+FRAME,&frame,sizeof(frame));
        PCJitFreeMetalGuestMemory m={f,access_mem,read_mem,write_mem};uint32_t s=0;
        T(!pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,22,FRAME,40,&m,&s));T(s==INVALID_PARAMETER);
    }
    created=f->creates;f->fail_create=1;
    T(make(b,f,buffer->handle,&t,0,256,NULL)==UNSUCCESSFUL);T(f->creates==created && f->refs[BUFFER_NATIVE]==1 && !buffer->internal_references);
    f->fail_write=1;T(make(b,f,buffer->handle,&t,0,256,NULL)==(0x80000000U|7));
    T(f->refs[BUFFER_NATIVE]==1 && !buffer->internal_references && !f->refs[f->next-1]);

    // Many live views of one buffer, then teardown with them still alive.
    uint64_t live[8];
    for(unsigned i=0;i<8;i++)T(!make(b,f,buffer->handle,&t,0,256,&live[i]));
    T(buffer->internal_references==8 && f->refs[BUFFER_NATIVE]==9);
    for(unsigned i=0;i<8;i+=2)T(!release(b,f,live[i]));T(buffer->internal_references==4);
    pc_jf_metal_destroy(b,NULL);for(unsigned i=0;i<64;i++)T(!f->refs[i]);free(f);
    printf("{\"passed\":true,\"checks\":%u,\"nativeSink\":\"instrumented ABI test double\",\"GPUFrameTested\":false,\"gtaVTested\":false}\n",checks);return 0;
}
