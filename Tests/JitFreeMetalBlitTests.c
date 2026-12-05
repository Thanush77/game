// SPDX-License-Identifier: GPL-2.0-or-later
#define PC_JF_METAL_GAME_RENDER 1
#define PC_JF_METAL_GAME_TEXTURES 1
#include "../RuntimeDeviceProbe/JitFreeMetalBridge.c"
#include <stdio.h>
static unsigned checks;
#define T(x) do { checks++;if(!(x)){fprintf(stderr,"blit line %d: %s\n",__LINE__,#x);abort();} }while(0)
typedef struct { uint8_t memory[65536];unsigned refs[64],encoders,batches,ends,waits,fail_write;uint64_t next; } Fixture;
static int access_mem(void *v,uint64_t a,size_t n,uint32_t mode) { (void)v;(void)mode;return a>=256 && a<65536 && n<=65536-a; }
static int32_t read_mem(void *v,uint64_t a,void *d,size_t n) { T(access_mem(v,a,n,1));memcpy(d,((Fixture *)v)->memory+a,n);return 0; }
static int32_t write_mem(void *v,uint64_t a,const void *s,size_t n) { Fixture *f=v;T(access_mem(v,a,n,2));if(f->fail_write){f->fail_write=0;return 9;}memcpy(f->memory+a,s,n);return 0; }
static int32_t provider(void *v,uint32_t code,void *args,size_t bytes) {
    Fixture *f=v;uint64_t *a=args;T(pc_jf_metal_argument_bytes(code)==bytes);
    if(code==0){T(a[0]<64);f->refs[a[0]]++;return 0;}
    if(code==1){T(a[0]<64 && f->refs[a[0]]);f->refs[a[0]]--;return 0;}
    if(code==13){T(a[0]==10);f->waits++;return 0;}
    if(code==24){T(a[0]==15 && a[1]==70);a[2]=64;return 0;}
    if(code==102){T(a[0]==10 && a[1]==16 && a[2]==7);return 0;}
    if(code==30){T(a[0]==10);a[1]=f->next++;T(a[1]<64);f->refs[a[1]]++;f->encoders++;return 0;}
    if(code==33){T(a[0]>=20 && a[0]<64 && f->refs[a[0]]);f->ends++;return 0;}
    if(code==36){
        T(a[0]>=20 && f->refs[a[0]]);const struct wmtcmd_base *c=(void *)(uintptr_t)a[1];unsigned count=0;
        while(c) {
            T((uintptr_t)c>65535);T(++count<20);T(!c->reserved[0] && !c->reserved[1] && !c->reserved[2]);
            if(c->type==1){const struct wmtcmd_blit_copy_from_buffer_to_buffer *q=(void *)c;T(q->src==11 && q->dst==12 && q->copy_length==64);}
            else if(c->type==2){const struct wmtcmd_blit_copy_from_buffer_to_texture *q=(void *)c;T(q->src==11 && q->dst==13 && q->bytes_per_row==64);}
            else if(c->type==3){const struct wmtcmd_blit_copy_from_texture_to_buffer *q=(void *)c;T(q->src==13 && q->dst==12 && !q->reserved2);}
            else if(c->type==4){const struct wmtcmd_blit_copy_from_texture_to_texture *q=(void *)c;T(q->src==13 && q->dst==14);}
            else if(c->type==8){const struct wmtcmd_blit_fillbuffer *q=(void *)c;T(q->buffer==12 && q->value==255);}
            else T(c->type==0);
            c=c->next.ptr;
        }f->batches++;return 0;
    }
    T(0);return -1;
}
static Object *resource(PCJitFreeMetalBridge *b,Fixture *f,unsigned kind,unsigned native) {
    Object *o=free_object(b);T(o && initialize_object(b,o,native,kind));o->references=1;o->device_identity=15;
    f->refs[native]++;b->stats.native_references++;return o;
}
static int32_t call(PCJitFreeMetalBridge *b,Fixture *f,unsigned code,uint64_t a,uint64_t p,uint64_t *out,uint32_t *status) {
    uint64_t frame[4]={a,p,0,0};memcpy(f->memory+256,frame,32);PCJitFreeMetalGuestMemory m={f,access_mem,read_mem,write_mem};
    int32_t e=pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,code,256,pc_jf_metal_argument_bytes(code),&m,status);
    if(out)memcpy(out,f->memory+256+(code==30?8:16),8);return e;
}
static uint32_t run(PCJitFreeMetalBridge *b,Fixture *f,unsigned code,uint64_t a,uint64_t p,uint64_t *out) { uint32_t s;T(!call(b,f,code,a,p,out,&s));return s; }
static void node(Fixture *f,unsigned at,const void *p,size_t n){T(at+n<=sizeof(f->memory));memcpy(f->memory+at,p,n);}
int main(void) {
    Fixture *f=calloc(1,sizeof(*f));T(f);f->next=20;PCJitFreeMetalProvider native={f,provider,NULL};
    PCJitFreeMetalBridge *b=pc_jf_metal_create(&native,PC_JF_METAL_MODULE_TOKEN,64);T(b);T(pc_jf_metal_enable_clear_rendering(b));T(pc_jf_metal_enable_device_properties(b));
    T(pc_jf_metal_enable_shared_events(b));
    Object *command=resource(b,f,COMMAND_BUFFER,10),*src=resource(b,f,BUFFER,11),*dst=resource(b,f,BUFFER,12),
        *tex=resource(b,f,TEXTURE,13),*tex2=resource(b,f,TEXTURE,14),*device=resource(b,f,DEVICE,15);
    Object *event=resource(b,f,SHARED_EVENT,16);
    PCJitFreeMetalGuestMemory memory={f,access_mem,read_mem,write_mem};uint32_t event_status;
    uint64_t args[4]={command->handle,event->handle,7,UINT64_MAX};node(f,256,args,sizeof(args));
    T(pc_jf_metal_argument_bytes(102)==24);
    T(!pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,102,256,24,&memory,&event_status) && !event_status);
    T(f->memory[280]==255 && b->stats.wait_event_calls==1);
    args[1]=src->handle;node(f,256,args,sizeof(args));
    T(!pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,102,256,24,&memory,&event_status) && event_status==INVALID_HANDLE);
    args[1]=event->handle;node(f,256,args,sizeof(args));event->device_identity=77;
    T(!pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,102,256,24,&memory,&event_status) && event_status==INVALID_HANDLE);
    event->device_identity=15;command->commit_state=1;
    T(!pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,102,256,24,&memory,&event_status) && event_status==INVALID_PARAMETER);
    command->commit_state=0;
    src->buffer_length=dst->buffer_length=4096;b->stats.buffer_data_bytes=8192;
    tex->texture_info=(PCJitFreeMetalTextureInfo){.pixel_format=70,.width=16,.height=16,.depth=1,.array_length=1,.layout=0x01010102,.options=32};tex2->texture_info=tex->texture_info;
    uint64_t encoder,value;T(!run(b,f,24,device->handle,70,&value) && value==64);T(run(b,f,24,device->handle,0xdead,NULL)==INVALID_PARAMETER);
    T(run(b,f,13,command->handle,0,NULL)==INVALID_PARAMETER);command->commit_state=1;T(!run(b,f,13,command->handle,0,NULL) && f->waits==1);command->commit_state=0;
    T(!run(b,f,30,command->handle,0,&encoder) && encoder);T(run(b,f,30,command->handle,0,NULL)==INVALID_PARAMETER);
    struct wmtcmd_blit_copy_from_buffer_to_buffer copy={.type=1,.next={.ptr=(void *)1152},.src=src->handle,.dst=dst->handle,.copy_length=64};
    struct wmtcmd_blit_copy_from_buffer_to_texture upload={.type=2,.next={.ptr=(void *)1408},.src=src->handle,.bytes_per_row=64,.size={16,16,1},.dst=tex->handle};
    struct wmtcmd_blit_copy_from_texture_to_buffer readback={.type=3,.next={.ptr=(void *)1664},.src=tex->handle,.size={16,16,1},.dst=dst->handle,.bytes_per_row=64,.reserved2=123};
    struct wmtcmd_blit_copy_from_texture_to_texture texcopy={.type=4,.next={.ptr=(void *)1920},.src=tex->handle,.src_size={16,16,1},.dst=tex2->handle};
    struct wmtcmd_blit_fillbuffer fill={.type=8,.buffer=dst->handle,.offset=1024,.length=64,.value=255};
    node(f,1024,&copy,sizeof(copy));node(f,1152,&upload,sizeof(upload));node(f,1408,&readback,sizeof(readback));node(f,1664,&texcopy,sizeof(texcopy));node(f,1920,&fill,sizeof(fill));
    T(!run(b,f,36,encoder,1024,NULL) && f->batches==1);
    // A bad tail must prevent every earlier valid copy from being submitted.
    fill.offset=4090;node(f,1920,&fill,sizeof(fill));T(run(b,f,36,encoder,1024,NULL)==INVALID_PARAMETER && f->batches==1);
    copy.next.ptr=NULL;copy.src_offset=UINT64_MAX-3;node(f,1024,&copy,sizeof(copy));T(run(b,f,36,encoder,1024,NULL)==INVALID_PARAMETER);
    copy.src_offset=0;copy.dst=src->handle;copy.dst_offset=32;node(f,1024,&copy,sizeof(copy));T(run(b,f,36,encoder,1024,NULL)==INVALID_PARAMETER);
    upload.next.ptr=NULL;upload.bytes_per_row=60;node(f,1024,&upload,sizeof(upload));T(run(b,f,36,encoder,1024,NULL)==INVALID_PARAMETER);
    upload.bytes_per_row=64;upload.src_offset=4096;node(f,1024,&upload,sizeof(upload));T(run(b,f,36,encoder,1024,NULL)==INVALID_PARAMETER);
    upload.src_offset=0;upload.origin.x=1;node(f,1024,&upload,sizeof(upload));T(run(b,f,36,encoder,1024,NULL)==INVALID_PARAMETER);
    upload.origin.x=0;upload.level=5;node(f,1024,&upload,sizeof(upload));T(run(b,f,36,encoder,1024,NULL)==INVALID_PARAMETER);
    upload.level=0;tex->device_identity=77;node(f,1024,&upload,sizeof(upload));T(run(b,f,36,encoder,1024,NULL)==INVALID_PARAMETER);tex->device_identity=15;
    readback.next.ptr=NULL;readback.options=1;node(f,1024,&readback,sizeof(readback));T(run(b,f,36,encoder,1024,NULL)==INVALID_PARAMETER);
    struct wmtcmd_blit_nop nop={.type=0,.next={.ptr=(void *)1024}};node(f,1024,&nop,sizeof(nop));T(run(b,f,36,encoder,1024,NULL)==INVALID_PARAMETER);
    nop.next.ptr=(void *)65535;node(f,1024,&nop,sizeof(nop));T(run(b,f,36,encoder,1024,NULL)==ACCESS_VIOLATION);
    nop.next.ptr=NULL;nop.type=65535;node(f,1024,&nop,sizeof(nop));T(run(b,f,36,encoder,1024,NULL)==NOT_IMPLEMENTED);
    T(run(b,f,38,encoder,1024,NULL)==INVALID_HANDLE);T(run(b,f,1,encoder,0,NULL)==INVALID_PARAMETER);
    T(!run(b,f,33,encoder,0,NULL));T(run(b,f,36,encoder,1024,NULL)==INVALID_PARAMETER);T(!run(b,f,1,encoder,0,NULL));
    unsigned ends=f->ends;f->fail_write=1;uint32_t s;T(call(b,f,30,command->handle,0,NULL,&s)==9 && !s);T(f->ends==ends+1);
    pc_jf_metal_destroy(b,NULL);for(unsigned i=0;i<64;i++)T(!f->refs[i]);free(f);
    printf("{\"passed\":true,\"checks\":%u,\"nativeSink\":\"instrumented ABI test double\",\"GPUCopyTested\":false,\"gtaVTested\":false}\n",checks);return 0;
}
