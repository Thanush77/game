// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeMetalBridge.h"
#include <assert.h>
#include <float.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static unsigned checks;
#define C(x) do{checks++;if(!(x)){fprintf(stderr,"texture line %d: %s\n",__LINE__,#x);abort();}}while(0)
typedef struct { unsigned char ram[4096];unsigned factories,refs[16],next,view_calls;int fail_write,fail_view_write,nil_view;uint64_t deny_write; } State;
static int access_mem(void *v,uint64_t a,size_t n,uint32_t permission) {
    State *s=v;
    if((permission&PC_JF_METAL_WRITE) && s->deny_write && a<=s->deny_write && n>s->deny_write-a)return 0;
    return a>=256 && a<4096 && n<=4096-a;
}
static int32_t read_mem(void *v,uint64_t a,void *data,size_t n) {C(access_mem(v,a,n,1));memcpy(data,((State *)v)->ram+a,n);return 0;}
static int32_t write_mem(void *v,uint64_t a,const void *data,size_t n) {
    if(((State *)v)->fail_view_write && a==288) { ((State *)v)->fail_view_write=0;return 9; }
    State *s=v;C(access_mem(v,a,n,2));if(s->fail_write && a==272){s->fail_write=0;return 9;}memcpy(s->ram+a,data,n);return 0;
}
static int32_t native(void *v,uint32_t code,void *args,size_t bytes) {
    State *s=v;uint64_t *a=args;C(bytes==pc_jf_metal_argument_bytes(code));
    if(code==4){a[0]=1;s->refs[1]++;return 0;}
    if(code==3){C(a[0]==1);a[1]=1;return 0;}
    if(code==2){C(a[0]==1 && !a[1]);a[2]=2;return 0;}
    if(code==0){C(a[0]<16);s->refs[a[0]]++;return 0;}
    if(code==1){C(a[0]<16 && s->refs[a[0]]);s->refs[a[0]]--;return 0;}
    if(code==23) {
        PCJitFreeMetalTextureViewInfo *view=args;C(view!=(void *)(s->ram+256));
        C(view->texture<16 && s->refs[view->texture] && !view->result && !view->gpu_resource_id);
        if(view->pixel_format==0x200105)C(!view->level_start && view->level_count==1);
        else C(view->pixel_format==131 && view->level_start==1 && view->level_count==3);
        C(view->swizzle[0]==2 && view->swizzle[3]==5);s->view_calls++;
        if(!s->nil_view) { view->result=3+s->next++;C(view->result<16);s->refs[view->result]++;view->gpu_resource_id=456; }
        return 0;
    }
    if(code==19){C(a[0]==2);PCJitFreeMetalSamplerInfo *t=(void *)(uintptr_t)a[1];C(t->lod_min_clamp==-FLT_MAX);C(t->lod_max_clamp==FLT_MAX);a[2]=3+s->next++;C(a[2]<16);s->refs[a[2]]++;t->gpu_resource_id=99;return 0;}
    if(code==21){C(a[0]==2);PCJitFreeMetalTextureInfo *t=(void *)(uintptr_t)a[1];
        C(t!=(void *)(s->ram+512));C(t->mach_port==0 && !t->gpu_resource_id);C(pc_jf_metal_texture_payload_bytes(t));
        a[2]=3+s->next++;C(a[2]<16);s->refs[a[2]]++;t->gpu_resource_id=321;s->factories++;return 0;}
    C(0);return -1;
}
static uint64_t get(State *s,unsigned a){uint64_t r;memcpy(&r,s->ram+a,8);return r;}
static uint32_t call(PCJitFreeMetalBridge *b,State *s,unsigned code,const uint64_t *a) {
    memcpy(s->ram+256,a,pc_jf_metal_argument_bytes(code));PCJitFreeMetalGuestMemory m={s,access_mem,read_mem,write_mem};uint32_t st;
    C(pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,code,256,pc_jf_metal_argument_bytes(code),&m,&st)==0);return st;
}
int main(void){
    PCJitFreeMetalTextureInfo t={.pixel_format=70,.width=1024,.height=512,.depth=1,.array_length=1,.layout=0x01010102,.options=0x20};
    C(pc_jf_metal_texture_payload_bytes(&t)==2097152);
    t.pixel_format=130;t.width=7;t.height=5;t.layout=0x01010302;C(pc_jf_metal_texture_payload_bytes(&t)==48);
    t.pixel_format=152;C(pc_jf_metal_texture_payload_bytes(&t)==96);
    t.pixel_format=70;t.width=4;t.height=4;t.array_length=3;t.layout=0x01010103;C(pc_jf_metal_texture_payload_bytes(&t)==192);
    t.array_length=1;t.layout=0x01010105;C(pc_jf_metal_texture_payload_bytes(&t)==384);
    t.array_length=2;t.layout=0x01010106;C(pc_jf_metal_texture_payload_bytes(&t)==768);
    t.array_length=1;t.depth=4;t.layout=0x01010307;C(pc_jf_metal_texture_payload_bytes(&t)==292);
    t.depth=1;t.layout=0x04040104;C(pc_jf_metal_texture_payload_bytes(&t)==256);
    t.layout=0x04040204;C(!pc_jf_metal_texture_payload_bytes(&t));
    t.layout=0x01010102;t.width=0xffffffff;C(!pc_jf_metal_texture_payload_bytes(&t));
    t.width=8192;t.height=8192;t.pixel_format=125;C(!pc_jf_metal_texture_payload_bytes(&t));
    t.width=128;t.height=128;t.pixel_format=999;C(!pc_jf_metal_texture_payload_bytes(&t));
    t.pixel_format=70;t.mach_port=1;C(!pc_jf_metal_texture_payload_bytes(&t));t.mach_port=0;
    t.options=0x10;C(!pc_jf_metal_texture_payload_bytes(&t));t.options=0x20;
    for(unsigned mip=9;mip<256;mip++){t.layout=0x01010002|(mip<<8);C(!pc_jf_metal_texture_payload_bytes(&t));}
    State *s=calloc(1,sizeof(*s));C(s);PCJitFreeMetalProvider p={s,native,NULL};
    PCJitFreeMetalBridge *b=pc_jf_metal_create(&p,PC_JF_METAL_MODULE_TOKEN,16);C(b);C(pc_jf_metal_enable_clear_rendering(b));C(pc_jf_metal_enable_sampler_states(b));
    uint64_t a[3]={0};C(!call(b,s,4,a));uint64_t array=get(s,256);a[0]=array;C(!call(b,s,3,a));
    a[0]=array;a[1]=0;a[2]=0;C(!call(b,s,2,a));uint64_t device=get(s,272);
    t=(PCJitFreeMetalTextureInfo){.pixel_format=130,.width=1024,.height=512,.depth=1,.array_length=1,.layout=0x11010b02,.options=0x20};
    memcpy(s->ram+512,&t,sizeof(t));a[0]=device;a[1]=512;a[2]=0;C(!call(b,s,21,a));uint64_t texture=get(s,272);
    C(texture && s->factories==1 && get(s,552)==321);
    // Independent pinned winemetal ABI: a handle and a uint64 return value.
    // Test 64-bit output width, type/lifetime checks and guest copy failures.
    C(pc_jf_metal_argument_bytes(40)==16 && pc_jf_metal_argument_bytes(41)==16);
    a[0]=texture;a[1]=UINT64_MAX;C(!call(b,s,40,a) && get(s,264)==1024);
    C(!call(b,s,41,a) && get(s,264)==512);
    a[0]=device;C(call(b,s,40,a)==0xc0000008 && get(s,264)==UINT64_MAX);
    a[0]=texture;s->deny_write=271;
    C(call(b,s,41,a)==0xc0000005 && get(s,264)==UINT64_MAX);s->deny_write=0;
    PCJitFreeMetalGuestMemory query_memory={s,access_mem,read_mem,write_mem};uint32_t query_status;
    C(!pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,40,UINT64_MAX-8,16,&query_memory,&query_status));
    C(query_status==0xc0000005);
    C(!pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,40,256,8,&query_memory,&query_status));
    C(query_status==0xc000000d);
    PCJitFreeMetalTextureViewInfo view={.texture=texture,.pixel_format=131,.texture_type=2,
        .level_start=1,.level_count=3,.slice_count=1,.swizzle={2,3,4,5},.result=UINT64_MAX,.gpu_resource_id=UINT64_MAX};
    C(pc_jf_metal_argument_bytes(23)==48);
    memcpy(s->ram+256,&view,sizeof(view));
    C(!pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,23,256,48,&query_memory,&query_status) && !query_status);
    uint64_t child=get(s,288);C(child && child!=texture && get(s,296)==456 && s->refs[3]==2);
    a[0]=child;C(!call(b,s,40,a) && get(s,264)==512);C(!call(b,s,41,a) && get(s,264)==256);
    C(!call(b,s,1,a) && s->refs[3]==1 && !s->refs[4]);
    // Unsupported/rejected views never call a native factory or alter output.
    unsigned calls=s->view_calls;
    for(unsigned invalid=0;invalid<5;invalid++) {
        PCJitFreeMetalTextureViewInfo bad=view;
        if(!invalid)bad.swizzle[1]=6;
        if(invalid==1)bad.level_start=11;
        if(invalid==2)bad.slice_count=2;
        if(invalid==3)bad.pixel_format=70;
        if(invalid==4)bad.texture=device;
        memcpy(s->ram+256,&bad,sizeof(bad));
        C(!pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,23,256,48,&query_memory,&query_status) && query_status);
        C(get(s,288)==UINT64_MAX && s->view_calls==calls && s->refs[3]==1);
    }
    memcpy(s->ram+256,&view,sizeof(view));s->nil_view=1;
    C(!pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,23,256,48,&query_memory,&query_status) && query_status==0xc0000001);
    C(s->refs[3]==1 && get(s,288)==UINT64_MAX);s->nil_view=0;
    s->fail_view_write=1;
    C(pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,23,256,48,&query_memory,&query_status)==9 && s->refs[3]==1);
    s->deny_write=295;
    C(!pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,23,256,48,&query_memory,&query_status) && query_status==0xc0000005);
    s->deny_write=0;
    a[0]=texture;
    C(!call(b,s,1,a));C(!s->refs[3]);
    C(call(b,s,40,a)==0xc0000008 && get(s,264)==UINT64_MAX);
    a[0]=device;a[1]=512;a[2]=0;memcpy(s->ram+512,&t,sizeof(t));s->fail_write=1;
    PCJitFreeMetalGuestMemory m={s,access_mem,read_mem,write_mem};uint32_t st;memcpy(s->ram+256,a,24);
    C(pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,21,256,24,&m,&st)==9);C(!s->refs[4]);
    t.mach_port=42;t.reserved=0x55400080;t.gpu_resource_id=UINT64_MAX;memcpy(s->ram+512,&t,sizeof(t));C(!call(b,s,21,a));C(s->factories==3);
    uint64_t retained_parent=get(s,272);view.texture=retained_parent;
    memcpy(s->ram+256,&view,sizeof(view));
    C(!pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,23,256,48,&query_memory,&query_status) && !query_status);
    child=get(s,288);a[0]=retained_parent;C(!call(b,s,1,a));
    a[0]=child;C(!call(b,s,40,a) && get(s,264)==512 && !call(b,s,1,a));
    PCJitFreeMetalSamplerInfo sampler={.lod_min_clamp=-FLT_MAX,.lod_max_clamp=FLT_MAX,.max_anisotropy=1,.normalized_coordinates=1};
    memcpy(s->ram+512,&sampler,sizeof(sampler));a[0]=device;a[1]=512;a[2]=0;C(!call(b,s,19,a));
    sampler.lod_min_clamp=NAN;memcpy(s->ram+512,&sampler,sizeof(sampler));C(call(b,s,19,a)==0xc000000d);
    // Actual DXMT request observed on the iPhone: depth/stencil source260,
    // stencil-plane view261 with the documented 0R01 shader swizzle flag.
    t=(PCJitFreeMetalTextureInfo){.pixel_format=260,.width=800,.height=600,.depth=1,.array_length=1,
        .layout=0x15010102,.options=0x20};
    memcpy(s->ram+512,&t,sizeof(t));a[0]=device;a[1]=512;a[2]=0;
    C(!call(b,s,21,a));uint64_t depth=get(s,272);
    view=(PCJitFreeMetalTextureViewInfo){.texture=depth,.pixel_format=0x200105,.texture_type=2,
        .level_count=1,.slice_count=1,.swizzle={2,3,4,5}};
    memcpy(s->ram+256,&view,sizeof(view));
    C(!pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,23,256,48,&query_memory,&query_status) && !query_status);
    child=get(s,288);C(child && get(s,296)==456);
    a[0]=depth;C(!call(b,s,1,a));a[0]=child;
    C(!call(b,s,40,a) && get(s,264)==800 && !call(b,s,1,a));
    pc_jf_metal_destroy(b,NULL);for(unsigned i=0;i<16;i++)C(!s->refs[i]);free(s);
    printf("{\"passed\":true,\"checks\":%u,\"physicalGPU\":false}\n",checks);return 0;
}
