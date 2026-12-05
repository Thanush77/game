// SPDX-License-Identifier: GPL-2.0-or-later
// Independent ABI, memory and ownership tests; mock results do not prove Metal.
#include "JitFreeMetalBridge.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define BASE UINT64_C(0x63000000)
#define ARG (BASE+64)
#define DESC (BASE+512)
#define SENTINEL UINT64_C(0x123456789abcdef0)
#define DENIED UINT32_C(0xc0000005)
#define BAD_ARGUMENT UINT32_C(0xc000000d)
#define BAD_HANDLE UINT32_C(0xc0000008)
#define CAPACITY UINT32_C(0xc000009a)
#define UNSUPPORTED UINT32_C(0xc0000002)
#define FAILED UINT32_C(0xc0000001)
#define COPY_ERROR 73
typedef struct { uint8_t enabled, pass, fail, depth_fail, compare, write_mask, read_mask; } Face;
typedef struct { uint8_t compare, write; Face front, back; } Info;
typedef struct { uint64_t device, descriptor, result; } Arguments;
_Static_assert(sizeof(Info)==16 && offsetof(Info,front)==2 && offsetof(Info,back)==9,"independent descriptor ABI");
_Static_assert(sizeof(Arguments)==24 && offsetof(Arguments,result)==16,"independent argument ABI");
typedef struct {
    unsigned char bytes[2048];
    uint64_t deny_read, deny_write, read_error;
    size_t deny_read_bytes, deny_write_bytes;
    unsigned fail_write, writes;
} Guest;
typedef struct {
    Guest *guest;
    unsigned refs[4], calls[126], fail_release, fail_factory, nil_factory, mutate_guest;
    uint64_t native_result;
    Info expected;
    uint64_t expected_device;
} Mock;
typedef struct {
    Guest guest; Mock mock; PCJitFreeMetalGuestMemory memory;
    PCJitFreeMetalBridge *bridge; uint64_t array, device[2];
    unsigned expected_cleanup_failures;
} Fixture;
static unsigned checks;
static void check(const char *name,int ok) { if(!ok){fprintf(stderr,"FAILED: %s\n",name);exit(1);}checks++; }
static uint64_t getword(const void *p,size_t offset) { uint64_t v;memcpy(&v,(const char *)p+offset,8);return v; }
static void putword(void *p,size_t offset,uint64_t v) { memcpy((char *)p+offset,&v,8); }
static int overlaps(uint64_t a,size_t n,uint64_t b,size_t m) {return m && a<b+m && b<a+n;}
static int access_guest(void *context,uint64_t a,size_t n,uint32_t permissions) {
    Guest *g=context;
    if(a<BASE || n>sizeof(g->bytes) || a-BASE>sizeof(g->bytes)-n)return 0;
    if((permissions&PC_JF_METAL_READ) && overlaps(a,n,g->deny_read,g->deny_read_bytes))return 0;
    if((permissions&PC_JF_METAL_WRITE) && overlaps(a,n,g->deny_write,g->deny_write_bytes))return 0;
    return 1;
}
static int32_t read_guest(void *context,uint64_t a,void *p,size_t n) {
    Guest *g=context;if(!access_guest(g,a,n,PC_JF_METAL_READ) || a==g->read_error)return COPY_ERROR;
    memcpy(p,g->bytes+(size_t)(a-BASE),n);return 0;
}
static int32_t write_guest(void *context,uint64_t a,const void *p,size_t n) {
    Guest *g=context;if(!access_guest(g,a,n,PC_JF_METAL_WRITE))return COPY_ERROR;
    if(a==ARG+16){check("publication is exactly eight bytes",n==8);g->writes++;}
    if(g->fail_write){g->fail_write=0;return COPY_ERROR;}
    memcpy(g->bytes+(size_t)(a-BASE),p,n);return 0;
}
static int native_index(uint64_t v) {for(int i=0;i<4;i++)if(v==UINT64_C(0x110000)+(uint64_t)i*256)return i;return -1;}
static uint64_t native_identity(unsigned i) {return UINT64_C(0x110000)+(uint64_t)i*256;}
static int32_t provide(void *context,uint32_t code,void *p,size_t n) {
    Mock *m=context;check("only reviewed operations reach native provider",code<=4 || code==20);
    check("native exact ABI size",n==(code==2 || code==20 ? 24 : code==3 ? 16 : 8));m->calls[code]++;
    if(code==4){m->refs[0]++;putword(p,0,native_identity(0));return 0;}
    if(code==3){check("native array owner",getword(p,0)==native_identity(0));putword(p,8,2);return 0;}
    if(code==2){check("native item bounded",getword(p,8)<2);putword(p,16,native_identity((unsigned)getword(p,8)+1));return 0;}
    if(code==0 || code==1){
        int i=native_index(getword(p,0));check("only tracked native object referenced",i>=0);
        if(code==0)m->refs[i]++;
        else {if(m->fail_release){m->fail_release--;return (int32_t)FAILED;}
            check("no native reference underflow",m->refs[i]>0);m->refs[i]--;}
        return 0;
    }
    check("native device identity",getword(p,0)==m->expected_device);
    uint64_t address=getword(p,8);
    check("descriptor is native snapshot",address && !(address>=BASE && address<BASE+sizeof(m->guest->bytes)) &&
        !(address>=(uintptr_t)m->guest->bytes && address<(uintptr_t)m->guest->bytes+sizeof(m->guest->bytes)));
    check("descriptor matches independent expected ABI",!memcmp((const void *)(uintptr_t)address,&m->expected,sizeof(Info)));
    if(m->mutate_guest)memset(m->guest->bytes+(DESC-BASE),0xff,sizeof(Info));
    if(m->fail_factory)return (int32_t)FAILED;
    uint64_t result=m->nil_factory ? 0 : m->native_result;
    if(result){int i=native_index(result);check("known factory identity",i>=0);m->refs[i]++;}
    putword(p,16,result);return 0;
}
static uint32_t call(Fixture *f,uint32_t code,uint64_t first,uint64_t second,uint64_t *result) {
    uint64_t packed[3]={first,second,SENTINEL};memcpy(f->guest.bytes+(ARG-BASE),packed,24);
    uint32_t status=0;
    int32_t error=pc_jf_metal_call(f->bridge,PC_JF_METAL_MODULE_TOKEN,code,ARG,
        pc_jf_metal_argument_bytes(code),&f->memory,&status);
    check("serialized bridge transport or explicit copy fault",error==0 || error==COPY_ERROR);
    if(result)*result=getword(f->guest.bytes+(ARG-BASE),code==4 ? 0 : code==3 ? 8 : 16);
    return error ? (uint32_t)error : status;
}
static void initialize(Fixture *f,unsigned enabled,unsigned limit) {
    memset(f,0,sizeof(*f));f->mock.guest=&f->guest;
    f->mock.native_result=native_identity(3);f->mock.expected_device=native_identity(1);
    f->memory=(PCJitFreeMetalGuestMemory){&f->guest,access_guest,read_guest,write_guest};
    PCJitFreeMetalProvider provider={&f->mock,provide,NULL};
    f->bridge=pc_jf_metal_create(&provider,PC_JF_METAL_MODULE_TOKEN,limit);check("create bounded bridge",f->bridge!=NULL);
    if(enabled){check("opt-in succeeds once",pc_jf_metal_enable_depth_stencil_states(f->bridge)==1);
        check("duplicate opt-in rejected",pc_jf_metal_enable_depth_stencil_states(f->bridge)==0);}
    check("native array copied",call(f,4,0,0,&f->array)==0);
    for(unsigned i=0;i<2 && i+2<=limit;i++)check("borrowed device anchored",call(f,2,f->array,i,&f->device[i])==0);
}
static void finish(Fixture *f) {
    PCJitFreeMetalStats stats;pc_jf_metal_destroy(f->bridge,&stats);f->bridge=NULL;
    check("all tracked ownership cleaned",stats.native_references==0 && stats.live_handles==0 &&
        stats.cleanup_failures==f->expected_cleanup_failures);
    for(unsigned i=0;i<4;i++)check("independent native ledger empty",f->mock.refs[i]==0);
}
static uint32_t create(Fixture *f,const Info *info,uint64_t device,uint64_t *result) {
    memcpy(f->guest.bytes+(DESC-BASE),info,sizeof(*info));f->mock.expected=*info;
    if(!info->front.enabled)memset(&f->mock.expected.front,0,sizeof(Face));
    if(!info->back.enabled)memset(&f->mock.expected.back,0,sizeof(Face));
    return call(f,20,device,DESC,result);
}
static Info valid(void) {Info i={.compare=7,.write=1,.front={1,2,1,0,7,255,0},.back={1,0,3,4,6,0,255}};return i;}
static void boundary_tests(void) {
    Fixture f;Info info=valid();uint64_t result;initialize(&f,0,8);
    check("default bridge denies depth factory",create(&f,&info,f.device[0],&result)==UNSUPPORTED && result==SENTINEL && !f.mock.calls[20]);
    check("late opt-in rejected",pc_jf_metal_enable_depth_stencil_states(f.bridge)==0);finish(&f);
    for(unsigned offset=0;offset<sizeof(Info);offset++) {
        if(offset==7 || offset==8 || offset==14 || offset==15)continue; // Unrestricted masks.
        initialize(&f,1,8);Info bad=valid();((unsigned char *)&bad)[offset]=255;
        check("bad enum or boolean rejected before provider",create(&f,&bad,f.device[0],&result)==BAD_ARGUMENT && result==SENTINEL && !f.mock.calls[20]);finish(&f);
    }
    for(unsigned offset=0;offset<sizeof(Info);offset++) {
        initialize(&f,1,8);f.guest.deny_read=DESC+offset;f.guest.deny_read_bytes=1;
        check("every descriptor byte must be readable",create(&f,&info,f.device[0],&result)==DENIED && !f.mock.calls[20]);finish(&f);
    }
    for(unsigned offset=0;offset<24;offset++) {
        initialize(&f,1,8);f.guest.deny_read=ARG+offset;f.guest.deny_read_bytes=1;
        check("every argument byte must be readable",create(&f,&info,f.device[0],&result)==DENIED && !f.mock.calls[20]);finish(&f);
    }
    for(unsigned offset=0;offset<8;offset++) {
        initialize(&f,1,8);f.guest.deny_write=ARG+16+offset;f.guest.deny_write_bytes=1;
        check("full output preflight before native side effects",create(&f,&info,f.device[0],&result)==DENIED && !f.mock.calls[20]);finish(&f);
    }
    initialize(&f,1,8);memcpy(f.guest.bytes+(DESC-BASE),&info,sizeof(info));
    check("null descriptor rejected",call(&f,20,f.device[0],0,&result)==DENIED);
    check("overflow descriptor rejected",call(&f,20,f.device[0],UINT64_MAX-7,&result)==DENIED);
    check("wrong object type rejected",create(&f,&info,f.array,&result)==BAD_HANDLE);
    check("invented handle rejected",create(&f,&info,SENTINEL,&result)==BAD_HANDLE);
    f.guest.read_error=DESC;check("descriptor copy fault propagated",create(&f,&info,f.device[0],&result)==COPY_ERROR && !f.mock.calls[20]);
    f.guest.read_error=ARG;check("argument copy fault propagated",create(&f,&info,f.device[0],&result)==COPY_ERROR && !f.mock.calls[20]);finish(&f);
    initialize(&f,1,2);check("capacity reserved before factory",create(&f,&info,f.device[0],&result)==CAPACITY && !f.mock.calls[20]);finish(&f);
}
static void ownership_tests(void) {
    Fixture f;Info info=valid();uint64_t state,second;initialize(&f,1,8);
    f.mock.fail_factory=1;check("provider failure publishes nothing",create(&f,&info,f.device[0],&state)==FAILED && state==SENTINEL && f.mock.refs[3]==0);
    f.mock.fail_factory=0;f.mock.nil_factory=1;check("genuine nullable factory publishes nil",create(&f,&info,f.device[0],&state)==0 && state==0);
    PCJitFreeMetalStats stats;pc_jf_metal_stats(f.bridge,&stats);check("nil is not a creation",stats.depth_stencil_create_calls==0);
    f.mock.nil_factory=0;check("genuine factory returns opaque state",create(&f,&info,f.device[0],&state)==0 && state!=native_identity(3));
    check("immutable identity preserves independent owned references",create(&f,&info,f.device[0],&second)==0 && state==second && f.mock.refs[3]==2);
    f.mock.expected_device=native_identity(2);check("same immutable state cannot change device",create(&f,&info,f.device[1],&second)==BAD_HANDLE && second==SENTINEL && f.mock.refs[3]==2);
    f.mock.expected_device=native_identity(1);
    check("state lease survives one release",call(&f,1,state,0,NULL)==0 && f.mock.refs[3]==1);
    check("borrowed parent array released",call(&f,1,f.array,0,NULL)==0);
    check("native state retains independent factory ownership",call(&f,1,state,0,NULL)==0 && f.mock.refs[3]==0);
    check("retired opaque handle cannot revive",call(&f,0,state,0,NULL)==BAD_HANDLE);finish(&f);
    initialize(&f,1,8);f.mock.native_result=native_identity(1);
    check("factory type collision releases only new lease",create(&f,&info,f.device[0],&state)==BAD_HANDLE && state==SENTINEL && f.mock.refs[1]==1);finish(&f);
    initialize(&f,1,8);f.guest.fail_write=1;
    check("publication error rolls back new factory reference",create(&f,&info,f.device[0],&state)==COPY_ERROR && state==SENTINEL && f.mock.refs[3]==0);finish(&f);
    initialize(&f,1,8);check("published state for alias rollback",create(&f,&info,f.device[0],&state)==0);
    f.guest.fail_write=1;check("alias publication rollback preserves existing lease",create(&f,&info,f.device[0],&second)==COPY_ERROR && second==SENTINEL && f.mock.refs[3]==1);finish(&f);
    initialize(&f,1,8);f.guest.fail_write=1;f.mock.fail_release=1;f.expected_cleanup_failures=1;
    check("failed native rollback remains quarantined",create(&f,&info,f.device[0],&state)==COPY_ERROR && state==SENTINEL && f.mock.refs[3]==1);
    pc_jf_metal_stats(f.bridge,&stats);check("unpublished state hidden until terminal cleanup",stats.live_handles==3 && stats.native_references==4);finish(&f);
    initialize(&f,1,8);check("state created for reference bound",create(&f,&info,f.device[0],&state)==0);
    for(unsigned i=1;i<64;i++)check("factory aliases own every +1",create(&f,&info,f.device[0],&second)==0 && second==state);
    check("factory alias overflow releases new +1",create(&f,&info,f.device[0],&second)==BAD_HANDLE && f.mock.refs[3]==64);finish(&f);
}
static void descriptor_tests(void) {
    Fixture f;uint64_t result;Info info=valid();initialize(&f,1,8);
    for(unsigned op=0;op<8;op++) {
        info.compare=(uint8_t)op;info.front.pass=(uint8_t)op;info.front.fail=(uint8_t)op;
        info.front.depth_fail=(uint8_t)op;info.front.compare=(uint8_t)op;
        info.back=info.front;info.front.read_mask=(uint8_t)(op*31);info.back.write_mask=(uint8_t)(255-op*31);
        check("all legal compare and stencil operations forwarded",create(&f,&info,f.device[0],&result)==0);
        check("factory reference released",call(&f,1,result,0,NULL)==0);
    }
    memset(&info,255,sizeof(info));info.compare=7;info.write=0;info.front.enabled=info.back.enabled=0;
    f.mock.mutate_guest=1;check("disabled garbage canonicalized and snapshot isolated",create(&f,&info,f.device[0],&result)==0);
    check("isolated state released",call(&f,1,result,0,NULL)==0);f.mock.mutate_guest=0;
    // The complete descriptor overlaps the output. Inputs must be captured
    // before publishing the eight-byte handle; no native pointer may escape.
    info=valid();f.mock.expected=info;
    uint64_t packed[3]={f.device[0],ARG+16,0};memcpy(f.guest.bytes+(ARG-BASE),packed,sizeof(packed));
    memcpy(f.guest.bytes+(ARG+16-BASE),&info,sizeof(info));uint32_t status;
    check("overlap transport succeeds",pc_jf_metal_call(f.bridge,PC_JF_METAL_MODULE_TOKEN,20,ARG,24,&f.memory,&status)==0 && status==0);
    result=getword(f.guest.bytes+(ARG-BASE),16);check("overlap produces opaque result",result!=native_identity(3) && result!=0);
    check("overlap state released",call(&f,1,result,0,NULL)==0);finish(&f);
}
int main(void) {
    check("exact independent factory argument size",pc_jf_metal_argument_bytes(20)==24);
    check("null opt-in rejected",pc_jf_metal_enable_depth_stencil_states(NULL)==0);
    boundary_tests();ownership_tests();descriptor_tests();
    printf("{\"passed\":true,\"checks\":%u,\"scope\":\"Independent depth/stencil ABI and ownership mock\",\"gtaVTested\":false}\n",checks);return 0;
}
