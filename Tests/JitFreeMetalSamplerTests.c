// SPDX-License-Identifier: GPL-2.0-or-later
// Independent packed ABI and guest/native ownership tests. Mock != real GPU.
#include "JitFreeMetalBridge.h"
#include <math.h>
#include <float.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define BASE UINT64_C(0x63000000)
#define ARG (BASE+64)
#define DESC (BASE+512)
#define SENTINEL UINT64_C(0x123456789abcdef0)
#define COPY_ERROR 73
typedef struct {
    unsigned char filter[8];float low,high;unsigned anisotropy;
    unsigned char normalized,average,argument,padding;uint64_t gpu;
} Info;
_Static_assert(sizeof(Info)==32 && offsetof(Info,gpu)==24 && offsetof(Info,low)==8,"independent sampler ABI");
typedef struct {
    unsigned char bytes[2048];uint64_t denied_read,denied_write,fail_write;
    unsigned refs[4],factory_calls,nil_factory,failed_factory,release_failures;
    unsigned expected_cleanup_failures;
    uint64_t expected_device;Info expected;PCJitFreeMetalBridge *bridge;
    PCJitFreeMetalGuestMemory memory;uint64_t array,devices[2];
} Fixture;
static unsigned checks;
static void check(int ok,const char *why) {checks++;if(!ok){fprintf(stderr,"sampler failed: %s\n",why);exit(1);}}
static uint64_t word(const void *p) {uint64_t v;memcpy(&v,p,8);return v;}
static int access(void *ctx,uint64_t a,size_t n,uint32_t permissions) {
    Fixture *f=ctx;
    if(a<BASE || n>sizeof(f->bytes) || a-BASE>sizeof(f->bytes)-n)return 0;
    if((permissions&PC_JF_METAL_READ) && f->denied_read>=a && f->denied_read-a<n)return 0;
    if((permissions&PC_JF_METAL_WRITE) && f->denied_write>=a && f->denied_write-a<n)return 0;
    return 1;
}
static int32_t read_memory(void *ctx,uint64_t a,void *out,size_t n) {
    Fixture *f=ctx;if(!access(f,a,n,PC_JF_METAL_READ))return COPY_ERROR;
    memcpy(out,f->bytes+(a-BASE),n);return 0;
}
static int32_t write_memory(void *ctx,uint64_t a,const void *input,size_t n) {
    Fixture *f=ctx;if(!access(f,a,n,PC_JF_METAL_WRITE))return COPY_ERROR;
    if(f->fail_write==a){f->fail_write=0;return COPY_ERROR;}
    memcpy(f->bytes+(a-BASE),input,n);return 0;
}
static uint64_t native(unsigned i){return UINT64_C(0x110000)+256*i;}
static int32_t provider(void *ctx,uint32_t code,void *arguments,size_t bytes) {
    Fixture *f=ctx;uint64_t *a=arguments;
    check(code<=4 || code==19,"only reviewed factories cross native boundary");
    check(bytes==(code==2 || code==19 ? 24 : code==3 ? 16 : 8),"exact native argument ABI");
    if(code==4){f->refs[0]++;a[0]=native(0);return 0;}
    if(code==3){check(a[0]==native(0),"native array owner");a[1]=2;return 0;}
    if(code==2){check(a[0]==native(0) && a[1]<2,"bounded device lookup");a[2]=native((unsigned)a[1]+1);return 0;}
    if(code<=1) {
        unsigned i;for(i=0;i<4 && a[0]!=native(i);i++){}
        check(i<4,"only owned native identities referenced");
        if(!code)f->refs[i]++;
        else {if(f->release_failures){f->release_failures--;return (int32_t)0xc0000001U;}
            check(f->refs[i]>0,"no reference underflow");f->refs[i]--;}
        return 0;
    }
    f->factory_calls++;check(a[0]==f->expected_device,"device belongs to factory caller");
    uintptr_t p=(uintptr_t)a[1],guest=(uintptr_t)f->bytes;
    check(p && !(p>=BASE && p<BASE+sizeof(f->bytes)) && !(p>=guest && p<guest+sizeof(f->bytes)),"native snapshot has no guest pointer");
    Info *info=(Info *)p;Info expected=f->expected;expected.gpu=0;expected.padding=0;
    check(!memcmp(info,&expected,sizeof(expected)),"original independently packed descriptor preserved");
    if(f->failed_factory)return (int32_t)0xc0000001U;
    a[2]=f->nil_factory ? 0 : native(3);if(a[2])f->refs[3]++;
    info->gpu=a[2] && info->argument ? UINT64_C(0x55667788) : 0;return 0;
}
static uint32_t call(Fixture *f,unsigned code,uint64_t first,uint64_t second,uint64_t *output) {
    uint64_t a[3]={first,second,SENTINEL};memcpy(f->bytes+(ARG-BASE),a,sizeof(a));uint32_t status=0;
    int32_t error=pc_jf_metal_call(f->bridge,PC_JF_METAL_MODULE_TOKEN,code,ARG,pc_jf_metal_argument_bytes(code),&f->memory,&status);
    check(error==0 || error==COPY_ERROR,"only explicit transport failure");
    if(output)*output=word(f->bytes+(ARG-BASE)+(code==4 ? 0 : code==3 ? 8 : 16));
    return error ? (uint32_t)error : status;
}
static void init(Fixture *f,int enabled,unsigned limit) {
    memset(f,0,sizeof(*f));f->expected_device=native(1);
    f->memory=(PCJitFreeMetalGuestMemory){f,access,read_memory,write_memory};
    PCJitFreeMetalProvider p={f,provider,NULL};f->bridge=pc_jf_metal_create(&p,PC_JF_METAL_MODULE_TOKEN,limit);
    check(f->bridge!=NULL,"bounded bridge created");
    if(enabled){check(pc_jf_metal_enable_sampler_states(f->bridge)==1,"explicit opt-in");check(!pc_jf_metal_enable_sampler_states(f->bridge),"no duplicate opt-in");}
    check(!call(f,4,0,0,&f->array),"real owned array obtained");
    for(unsigned i=0;i<2 && i+2<=limit;i++)check(!call(f,2,f->array,i,&f->devices[i]),"real anchored device obtained");
}
static void finish(Fixture *f) {
    PCJitFreeMetalStats s;pc_jf_metal_destroy(f->bridge,&s);
    if(s.native_references || s.live_handles || s.cleanup_failures!=f->expected_cleanup_failures)
        fprintf(stderr,"sampler cleanup: references=%llu live=%u failures=%u expected=%u\n",
            (unsigned long long)s.native_references,s.live_handles,s.cleanup_failures,f->expected_cleanup_failures);
    check(!s.native_references && !s.live_handles && s.cleanup_failures==f->expected_cleanup_failures,"complete tracked cleanup");
    for(unsigned i=0;i<4;i++)check(!f->refs[i],"independent reference ledger empty");
}
static Info valid(void) {Info i={{1,1,2,2,3,0,1,7},0,1000,16,1,0,1,0xaa,SENTINEL};return i;}
static uint32_t create(Fixture *f,Info info,uint64_t device,uint64_t *result) {
    memcpy(f->bytes+(DESC-BASE),&info,sizeof(info));f->expected=info;return call(f,19,device,DESC,result);
}
int main(void) {
    Fixture f;Info i=valid();uint64_t result=0,again=0;
    init(&f,0,16);check(create(&f,i,f.devices[0],&result)==0xc0000002U && !f.factory_calls && result==SENTINEL,"default does not fabricate sampler");finish(&f);
    init(&f,1,16);check(!create(&f,i,f.devices[0],&result) && result!=SENTINEL && result!=native(3) && word(f.bytes+(DESC-BASE)+24)==0x55667788,"real factory outputs opaque handle and GPU id");
    check(!create(&f,i,f.devices[0],&again) && again==result && f.refs[3]==2,"duplicate immutable identity owns separate references");
    f.expected_device=native(2);check(create(&f,i,f.devices[1],&again)==0xc0000008U && again==SENTINEL && f.refs[3]==2,"device identity conflict rolls back new lease");
    check(!call(&f,1,result,0,NULL) && !call(&f,1,result,0,NULL),"each factory lease released independently");
    check(!pc_jf_metal_enable_sampler_states(f.bridge),"late opt-in fails");finish(&f);
    for(unsigned field=0;field<8;field++) {
        Info bad=i;bad.filter[field]=255;init(&f,1,16);
        check(create(&f,bad,f.devices[0],&result)==0xc000000dU && !f.factory_calls && result==SENTINEL,"invalid enum never reaches Metal");finish(&f);
    }
    for(unsigned field=0;field<8;field++) {
        Info bad=i;if(field==0)bad.low=NAN;if(field==1)bad.high=INFINITY;if(field==2)bad.low=-INFINITY;if(field==3)bad.high=-1;
        if(field==4)bad.anisotropy=0;if(field==5)bad.anisotropy=17;if(field==6)bad.normalized=2;if(field==7)bad.argument=2;
        init(&f,1,16);check(create(&f,bad,f.devices[0],&result)==0xc000000dU && !f.factory_calls,"invalid numeric/boolean descriptor bounded");finish(&f);
    }
    init(&f,1,16);Info wide=i;wide.low=-FLT_MAX;wide.high=FLT_MAX;
    check(!create(&f,wide,f.devices[0],&result) && f.factory_calls==1,"finite full-range DXMT LOD clamps are accepted");finish(&f);
    for(unsigned test=0;test<8;test++) {
        init(&f,1,16);memcpy(f.bytes+(DESC-BASE),&i,sizeof(i));f.expected=i;
        if(test==0)f.denied_read=DESC;if(test==1)f.denied_write=DESC+24;if(test==2)f.denied_write=ARG+16;
        uint64_t pointer=test==3 ? 1 : test==4 ? UINT64_MAX-16 : test==5 ? ARG+8 : DESC;
        if(test==6)f.failed_factory=1;if(test==7)f.nil_factory=1;
        uint32_t status=call(&f,19,f.devices[0],pointer,&result);
        check(status==(test<5 ? 0xc0000005U : test==5 ? 0xc000000dU : test==6 ? 0xc0000001U : 0),"pointer, alias, real factory failure and nil behavior");
        check(test<6 ? !f.factory_calls && result==SENTINEL : test==6 ? result==SENTINEL : result==0,"failed call never publishes fabricated state");finish(&f);
    }
    for(unsigned test=0;test<3;test++) {
        init(&f,1,16);f.fail_write=test==0 ? DESC+24 : ARG+16;if(test==2){f.release_failures=1;f.expected_cleanup_failures=1;}
        check(create(&f,i,f.devices[0],&result)==COPY_ERROR && result==SENTINEL && word(f.bytes+(DESC-BASE)+24)==SENTINEL,"publication failure restores GPU field and withholds handle");finish(&f);
    }
    init(&f,1,3);check(create(&f,i,f.devices[0],&result)==0xc000009aU && !f.factory_calls,"capacity checked before native allocation");finish(&f);
    check(!pc_jf_metal_enable_sampler_states(NULL),"null opt-in rejected");
    printf("{\"passed\":true,\"checks\":%u,\"scope\":\"Independent sampler ABI, guest capabilities and ownership; not native GPU/GTA\",\"gtaVTested\":false}\n",checks);
    return 0;
}
