// SPDX-License-Identifier: GPL-2.0-or-later
// Independent ownership ledger and AMD64 ABI; no host mock is GPU evidence.
#include "JitFreeMetalBridge.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define BASE UINT64_C(0x66000000)
#define ARG (BASE+64)
#define DESC (BASE+512)
#define HWND UINT64_C(0x55400080)
#define BAD UINT64_C(0xdeadbeefdeadbeef)
enum { COPY_ERROR=37 };
typedef struct { uint64_t device; double scale,width,height; unsigned char opaque,sync,framebuffer,pad; unsigned format; } OriginalProps;
typedef struct {
    unsigned char memory[2048];unsigned refs[64],next,creates,detaches,property_calls;
    uint64_t deny,fail_write;int create_failure,detach_failure;
    OriginalProps props[64];PCJitFreeMetalBridge *bridge;PCJitFreeMetalGuestMemory guest;
    uint64_t array,device;
} Fixture;
static unsigned checks;
static void check(int c,const char *s) { checks++;if(!c){fprintf(stderr,"FAIL %s\n",s);exit(1);} }
static uint64_t native(unsigned i) { return UINT64_C(0x220000)+i*256; }
static unsigned index_of(uint64_t p) { check(p>=native(0) && p<native(64) && !(p&255),"trusted native identity");return (unsigned)((p-native(0))/256); }
static int access_memory(void *ctx,uint64_t a,size_t n,uint32_t permission) {
    Fixture *f=ctx;(void)permission;
    return a>=BASE && n<=sizeof(f->memory) && a-BASE<=sizeof(f->memory)-n &&
        !(f->deny>=a && f->deny-a<n);
}
static int32_t read_memory(void *ctx,uint64_t a,void *out,size_t n) {
    Fixture *f=ctx;if(!access_memory(ctx,a,n,1))return COPY_ERROR;memcpy(out,f->memory+(a-BASE),n);return 0;
}
static int32_t write_memory(void *ctx,uint64_t a,const void *in,size_t n) {
    Fixture *f=ctx;if(!access_memory(ctx,a,n,2))return COPY_ERROR;
    if(f->fail_write==a) { f->fail_write=0;return COPY_ERROR; }
    memcpy(f->memory+(a-BASE),in,n);return 0;
}
static int32_t native_call(void *ctx,uint32_t code,void *arguments,size_t bytes) {
    Fixture *f=ctx;uint64_t *a=arguments;
    check(bytes==(code==2 ? 24U : code==3 ? 16U : 8U),"independent native ABI");
    if(code==4) { f->refs[0]++;a[0]=native(0);return 0; }
    unsigned i=index_of(a[0]);
    if(code==0) { f->refs[i]++;return 0; }
    if(code==1) { check(f->refs[i]>0,"native reference balance");f->refs[i]--;return 0; }
    if(code==3) { check(i==0,"array count owner");a[1]=1;return 0; }
    check(code==2 && i==0 && !a[1],"array item owner");a[2]=native(1);return 0;
}
static int query(void *ctx,uint64_t hwnd,uint32_t *w,uint32_t *h) {
    (void)ctx;if(hwnd!=HWND)return 0;*w=1280;*h=720;return 1;
}
static int32_t create(void *ctx,uint64_t d,uint32_t w,uint32_t h,uint64_t *view,uint64_t *layer) {
    Fixture *f=ctx;check(d==native(1) && f->refs[1]>0,"native device lifetime");
    check(w==1280 && h==720,"owned USER dimensions");f->creates++;
    if(f->create_failure)return (int32_t)0xc0000001U;
    unsigned i=f->next;f->next+=2;check(f->next<=64,"mock allocation capacity");
    f->refs[i]++;f->refs[i+1]++;*view=native(i);*layer=native(i+1);
    f->props[i+1]=(OriginalProps){d,3,w,h,1,1,0,0,80};return 0;
}
static int32_t detach(void *ctx,uint64_t view) {
    Fixture *f=ctx;check(f->refs[index_of(view)]>0,"detach live native view");
    if(f->detach_failure){f->detach_failure--;return (int32_t)0xc0000001U;}
    f->detaches++;return 0;
}
static int32_t properties(void *ctx,uint64_t layer,int write,PCJitFreeMetalLayerProps *p) {
    Fixture *f=ctx;unsigned i=index_of(layer);check(f->refs[i]>0,"live native layer");
    check(sizeof(OriginalProps)==40 && sizeof(*p)==40,"independent descriptor ABI");
    if(write){check(p->device==native(1),"only native checked device forwarded");memcpy(&f->props[i],p,40);}
    else memcpy(p,&f->props[i],40);
    f->property_calls++;return 0;
}
static uint32_t call(Fixture *f,unsigned code,uint64_t x,uint64_t y,uint64_t result[2]) {
    uint64_t a[4]={x,y,BAD,BAD};memcpy(f->memory+(ARG-BASE),a,sizeof(a));uint32_t status;
    int32_t error=pc_jf_metal_call(f->bridge,PC_JF_METAL_MODULE_TOKEN,code,ARG,pc_jf_metal_argument_bytes(code),&f->guest,&status);
    check(error==0 || error==COPY_ERROR,"explicit guest transport result");
    if(result) { size_t offset=code==4 ? 0 : code==72 || code==2 || code==9 ? 16 : 8;memcpy(result,f->memory+(ARG-BASE)+offset,16); }
    return error ? (uint32_t)error : status;
}
static void init(Fixture *f,unsigned capacity,int enabled) {
    memset(f,0,sizeof(*f));f->next=2;
    PCJitFreeMetalProvider provider={f,native_call,NULL};
    f->guest=(PCJitFreeMetalGuestMemory){f,access_memory,read_memory,write_memory};
    f->bridge=pc_jf_metal_create(&provider,PC_JF_METAL_MODULE_TOKEN,capacity);check(f->bridge!=NULL,"create bridge");
    PCJitFreeMetalSurfaceProvider surfaces={f,create,detach,properties};
    if(enabled) {
        check(pc_jf_metal_enable_window_surfaces(f->bridge,&surfaces),"surface opt in");
        check(!pc_jf_metal_enable_window_surfaces(f->bridge,&surfaces),"repeat opt in rejected");
    }
    check(pc_jf_metal_bind_windows(f->bridge,f,query),"bind process windows");
    uint64_t output[2];check(!call(f,4,0,0,output),"copy devices");f->array=output[0];
    check(!call(f,2,f->array,0,output),"get device");f->device=output[0];
}
static void finish(Fixture *f) {
    PCJitFreeMetalStats stats;pc_jf_metal_destroy(f->bridge,&stats);
    check(!stats.native_references && !stats.live_handles && !stats.cleanup_failures,"bridge cleanup complete");
    for(unsigned i=0;i<64;i++)check(!f->refs[i],"independent ledger zero");
}
static uint32_t display_setting(Fixture *f,uint64_t layer) {
    // Independent pinned AMD64 thunk layout: 4 uint64 fields, 2 floats.
    struct { uint64_t layer,version,colorspace,metadata;float edr,potential; } a;
    check(sizeof(a)==40,"original display-setting ABI size");
    memset(&a,0xa5,sizeof(a));a.layer=layer;a.metadata=BAD;
    memcpy(f->memory+(ARG-BASE),&a,sizeof(a));uint32_t status=0;
    int32_t error=pc_jf_metal_call(f->bridge,PC_JF_METAL_MODULE_TOKEN,101,ARG,sizeof(a),&f->guest,&status);
    if(error || status) {
        check(!memcmp(f->memory+(ARG-BASE),&a,sizeof(a)),"failed query leaves output unchanged");
        return error ? (uint32_t)error : status;
    }
    memcpy(&a,f->memory+(ARG-BASE),sizeof(a));
    check(a.layer==layer && a.metadata==BAD,"query preserves input pointers without dereferencing metadata");
    check(a.version==0 && a.colorspace==0 && a.edr==1.0f && a.potential==1.0f,"stable SDR display settings");
    return 0;
}
static void test_display_settings(void) {
    Fixture f;uint64_t handles[2];init(&f,64,1);
    check(!call(&f,72,HWND,f.device,handles),"display-query window creation");
    for(unsigned frame=0;frame<128;frame++)check(!display_setting(&f,handles[1]),"repeat query has deterministic outputs");
    check(display_setting(&f,BAD)==0xc0000008U,"foreign display layer rejected");
    check(display_setting(&f,f.device)==0xc0000008U,"wrong display handle kind rejected");
    f.deny=ARG+39;check(display_setting(&f,handles[1])==0xc0000005U,"display output range checked");f.deny=0;
    f.fail_write=ARG+8;check(display_setting(&f,handles[1])==COPY_ERROR,"display publication error propagated");
    uint32_t status=0;
    check(!pc_jf_metal_call(f.bridge,PC_JF_METAL_MODULE_TOKEN,101,UINT64_MAX-20,40,&f.guest,&status) && status==0xc0000005U,"display address overflow rejected");
    check(!pc_jf_metal_call(f.bridge,PC_JF_METAL_MODULE_TOKEN,101,ARG,39,&f.guest,&status) && status==0xc000000dU,"display wrong frame size rejected");
    check(!call(&f,73,handles[0],0,NULL),"display window detach");
    check(display_setting(&f,handles[1])==0xc0000008U,"stale display layer rejected");
    finish(&f);
}
int main(void) {
    test_display_settings();
    for(unsigned scenario=0;scenario<16;scenario++) {
        Fixture f;uint64_t handles[2];init(&f,scenario==1 ? 3 : 64,scenario!=0);
        if(scenario==0 || scenario==1) {
            check(call(&f,72,HWND,f.device,handles)==(scenario==0 ? 0xc0000002U : 0xc000009aU),"opt in and capacity fail closed");
            check(!f.creates && handles[0]==BAD && handles[1]==BAD,"no partial surface");finish(&f);continue;
        }
        if(scenario==2) {
            check(call(&f,72,HWND+1,f.device,handles)==0xc0000008U,"foreign HWND rejected");
            check(call(&f,72,HWND,BAD,handles)==0xc0000008U,"foreign device rejected");
            check(!f.creates,"foreign handles never enter UIKit");finish(&f);continue;
        }
        if(scenario==3)f.deny=ARG+31;
        if(scenario==4)f.fail_write=ARG+16;
        if(scenario==5)f.create_failure=1;
        uint32_t status=call(&f,72,HWND,f.device,handles);
        if(scenario>=3 && scenario<=5) {
            check(status==(scenario==3 ? 0xc0000005U : scenario==4 ? COPY_ERROR : 0xc0000001U),"surface failure propagation");
            check(handles[0]==BAD && handles[1]==BAD,"failed output unchanged");
            check(f.detaches==(scenario==4 ? 1U : 0U),"failed publication detaches view");finish(&f);continue;
        }
        check(!status && handles[0]!=native(2) && handles[1]!=native(3),"opaque surface handles");
        check(call(&f,1,handles[1],0,NULL)==0xc0000008U,"borrowed layer cannot release guest ref");
        check(call(&f,0,handles[0],0,NULL)==0xc0000008U,"view requires special lifetime");
        check(!call(&f,71,handles[1],DESC,NULL),"get real layer props");
        OriginalProps props;memcpy(&props,f.memory+(DESC-BASE),40);
        check(props.device==f.device && props.width==1280 && props.height==720 && props.scale==3,"guest layer descriptor snapshot");
        if(scenario==6) { finish(&f);check(f.detaches==1,"terminal cleanup detaches once");continue; }
        if(scenario==7) {
            check(!call(&f,0,handles[1],0,NULL),"guest retain borrowed layer");
            check(!call(&f,1,f.array,0,NULL),"device source can retire first");
            check(!call(&f,73,handles[0],0,NULL),"view detach with retained layer");
            check(!call(&f,71,handles[1],DESC,NULL),"retained layer keeps device valid");
            check(!call(&f,1,handles[1],0,NULL),"last layer ref release");
            check(call(&f,71,handles[1],DESC,NULL)==0xc0000008U,"stale layer rejected");finish(&f);continue;
        }
        if(scenario==8) { f.detach_failure=1;check(call(&f,73,handles[0],0,NULL)==0xc0000001U,"detach error propagates"); }
        if(scenario>=9) {
            props.width=1920;props.height=1080;
            if(scenario==10)props.width=NAN;
            if(scenario==11)props.height=4097;
            if(scenario==12)props.opaque=2;
            if(scenario==13)props.device=BAD;
            if(scenario==14)props.format=0;
            if(scenario==15)f.deny=DESC+39;
            memcpy(f.memory+(DESC-BASE),&props,40);unsigned before=f.property_calls;
            status=call(&f,70,handles[1],DESC,NULL);
            check(status==(scenario==9 ? 0 : scenario==13 ? 0xc0000008U : scenario==15 ? 0xc0000005U : 0xc000000dU),"layer properties validation");
            check(f.property_calls==before+(scenario==9),"invalid descriptors never reach native layer");f.deny=0;
        }
        check(!call(&f,73,handles[0],0,NULL),"view explicit release");
        check(call(&f,73,handles[0],0,NULL)==0xc0000008U,"stale view rejected");
        check(call(&f,71,handles[1],DESC,NULL)==0xc0000008U,"view anchor layer retired");
        finish(&f);check(f.detaches==1,"detach exactly once");
    }
    printf("{\"passed\":true,\"checks\":%u,\"scope\":\"checked window surface ownership and ABI; no GPU or GTA qualification\"}\n",checks);
    return 0;
}
