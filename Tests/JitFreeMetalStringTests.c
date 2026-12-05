// Native ownership and hostile-pointer fixture. This provider is an ABI test
// double; the separate original-export test uses real Metal and Foundation.
#define main string_surface_fixture_main
#include "JitFreeMetalSurfaceTests.c"
#undef main
typedef struct { Fixture base;unsigned names,copies,fail_name,fail_release,bad_bool,factories,nil_factory; } StringFixture;
static int32_t string_native(void *ctx,uint32_t code,void *arguments,size_t bytes) {
    StringFixture *s=ctx;Fixture *f=&s->base;uint64_t *a=arguments;
    if(code==60||code==61) {
        check(bytes==24&&a[0]&&a[0]!=DESC&&a[1]==4,"factory receives copied CString and original encoding");s->factories++;
        check(!strcmp((const char *)(uintptr_t)a[0],"device"),"factory copied complete terminated input");
        if(s->fail_name)return (int32_t)0xc0000001;
        a[2]=0;if(!s->nil_factory){f->refs[2]++;a[2]=native(2);}return 0;
    }
    if(code==27){check(bytes==24&&a[0]==native(2),"length uses checked native string");a[2]=6;return 0;}
    if(code==7) {
        check(bytes==16 && a[0]==native(1),"checked native name ABI/device");s->names++;
        if(s->fail_name)return (int32_t)0xc0000001;
        f->refs[2]++;a[1]=native(2);return 0;
    }
    if(code==8) {
        check(bytes==40 && a[0]==native(2) && a[1] && a[1]!=DESC && a[2]<=4096,"private native conversion scratch");
        check(a[3]==4,"full uint64 encoding is forwarded");s->copies++;
        const char name[]="device";uint32_t converted=s->bad_bool?2:a[2]>=sizeof(name);
        if(converted==1)memcpy((void *)(uintptr_t)a[1],name,sizeof(name));
        memcpy((char *)arguments+32,&converted,4);return 0;
    }
    if(code==1 && a[0]==native(2) && s->fail_release){s->fail_release--;return (int32_t)0xc0000001;}
    return native_call(f,code,arguments,bytes);
}
static void string_init(StringFixture *s,unsigned capacity) {
    memset(s,0,sizeof(*s));Fixture *f=&s->base;
    PCJitFreeMetalProvider p={s,string_native,NULL};f->bridge=pc_jf_metal_create(&p,PC_JF_METAL_MODULE_TOKEN,capacity);
    f->guest=(PCJitFreeMetalGuestMemory){f,access_memory,read_memory,write_memory};
    check(pc_jf_metal_enable_device_properties(f->bridge),"string property opt-in");
    check(pc_jf_metal_enable_autorelease_pools(f->bridge),"string pool ownership opt-in");
    uint64_t out[2];check(!call(f,4,0,0,out),"real owned array protocol");f->array=out[0];
    check(!call(f,2,f->array,0,out),"borrowed device protocol");f->device=out[0];
}
static uint32_t conversion(StringFixture *s,uint64_t handle,uint64_t buffer,uint64_t length,uint32_t *result) {
    Fixture *f=&s->base;uint64_t a[5]={handle,buffer,length,4,UINT64_MAX};memcpy(f->memory+(ARG-BASE),a,40);
    uint32_t status;int32_t e=pc_jf_metal_call(f->bridge,PC_JF_METAL_MODULE_TOKEN,8,ARG,40,&f->guest,&status);
    memcpy(result,f->memory+(ARG-BASE)+32,4);return e?(uint32_t)e:status;
}
static uint32_t factory(StringFixture *s,unsigned code,uint64_t x,uint64_t y,uint64_t *result) {
    Fixture *f=&s->base;uint64_t a[3]={x,y,BAD};memcpy(f->memory+(ARG-BASE),a,sizeof(a));uint32_t status;
    int32_t error=pc_jf_metal_call(f->bridge,PC_JF_METAL_MODULE_TOKEN,code,ARG,pc_jf_metal_argument_bytes(code),&f->guest,&status);
    if(result)memcpy(result,f->memory+(ARG-BASE)+(code==10?0:16),8);
    return error?(uint32_t)error:status;
}
int main(void) {
    StringFixture s;Fixture *f=&s.base;uint64_t out[2],name;uint32_t converted;
    string_init(&s,8);check(pc_jf_metal_argument_bytes(7)==16&&pc_jf_metal_argument_bytes(8)==40,"string original struct sizes");
    check(!call(f,7,f->device,0,out),"borrow native string");name=out[0];
    for(unsigned i=0;i<8;i++)check(!call(f,7,f->device,0,out)&&out[0]==name&&f->refs[2]==1,"repeated borrow has one lease");
    check(call(f,1,name,0,NULL)==0xc0000008,"cannot release an unretained borrowed name");
    memset(f->memory+(DESC-BASE),0xa5,64);
    check(!conversion(&s,name,DESC,64,&converted)&&converted==1,"successful conversion BOOL");
    check(!memcmp(f->memory+(DESC-BASE),"device",7)&&f->memory[DESC-BASE+7]==0xa5,"conversion/tail bytes");
    memset(f->memory+(DESC-BASE),0xa5,64);
    check(!conversion(&s,name,DESC,2,&converted)&&converted==0&&f->memory[DESC-BASE]==0xa5,"short buffer failure preserves actual provider output");
    check(!conversion(&s,name,0,0,&converted)&&converted==0,"zero-length output has no guest destination");
    unsigned before=s.copies;f->deny=DESC+5;
    check(conversion(&s,name,DESC,16,&converted)==0xc0000005&&s.copies==before,"full output preflight");f->deny=0;
    check(conversion(&s,name,ARG,8,&converted)==0xc000000d&&s.copies==before,"aliased output rejected");
    check(conversion(&s,name,DESC,4097,&converted)==0xc000000d&&s.copies==before,"bounded output rejected");
    s.bad_bool=1;check(conversion(&s,name,DESC,32,&converted)==0xc0000001&&converted==UINT32_MAX,"malformed provider BOOL is not published");s.bad_bool=0;
    check(!call(f,0,name,0,NULL),"explicit string retain");check(!call(f,1,f->array,0,NULL),"remove all device anchors");
    check(f->refs[2]==2&&!conversion(&s,name,DESC,32,&converted)&&converted==1,"explicit string retain survives device");
    check(!call(f,1,name,0,NULL)&&f->refs[2]==0,"last string retain and private lease released");
    check(conversion(&s,name,DESC,32,&converted)==0xc0000008,"retired string cannot be reused");finish(f);
    string_init(&s,2);check(call(f,7,f->device,0,out)==0xc000009a&&!s.names,"capacity failure precedes native factory");finish(f);
    string_init(&s,8);s.fail_name=1;check(call(f,7,f->device,0,out)==0xc0000001&&!f->refs[2],"provider error publishes no name");finish(f);
    string_init(&s,8);f->fail_write=ARG+8;check(call(f,7,f->device,0,out)==COPY_ERROR&&!f->refs[2],"failed publication rolls back native lease");finish(f);
    string_init(&s,8);f->fail_write=ARG+8;s.fail_release=1;
    check(call(f,7,f->device,0,out)==COPY_ERROR&&f->refs[2]==1,"failed rollback retains hidden cleanup ownership");
    PCJitFreeMetalStats stats;pc_jf_metal_destroy(f->bridge,&stats);
    check(!stats.native_references&&!stats.live_handles&&!f->refs[2],"terminal cleanup retries failed string release");
    string_init(&s,8);pc_jf_metal_set_thread(f->bridge,0x72000000);
    memcpy(f->memory+(DESC-BASE),"device",7);uint64_t pool,inner,owned,borrowed,bytes;
    check(!factory(&s,10,0,0,&pool),"create real logical guest pool");
    check(!factory(&s,61,DESC,4,&owned)&&owned,"owned string factory");
    check(!factory(&s,60,DESC,4,&borrowed)&&borrowed==owned&&f->refs[2]==2,"borrowed identity can share explicit owned string");
    for(unsigned i=0;i<12;i++)check(!factory(&s,60,DESC,4,&borrowed)&&f->refs[2]==2,"repeated immutable pool lookup balances temporary references");
    pc_jf_metal_set_thread(f->bridge,0x72004000);
    check(factory(&s,60,DESC,4,NULL)==0xc0000002&&f->refs[2]==2,"cross-thread shared pool lease is explicitly unavailable, not a dangling borrow");
    pc_jf_metal_set_thread(f->bridge,0x72000000);
    check(!factory(&s,10,0,0,&inner)&&!factory(&s,60,DESC,4,&borrowed)&&f->refs[2]==2,"nested pool borrows existing ancestor lease");
    check(!call(f,1,inner,0,NULL)&&f->refs[2]==2,"inner pool cannot retire ancestor string lease");
    check(!factory(&s,27,borrowed,4,&bytes)&&bytes==6,"real string byte-length ABI");
    check(!call(f,1,pool,0,NULL)&&f->refs[2]==1,"outer pool drains only borrowed string lease");
    check(!call(f,1,owned,0,NULL)&&!f->refs[2],"last explicit string owner retires identity");
    check(factory(&s,27,borrowed,4,&bytes)==0xc0000008,"retired factory handle fails typed lookup");
    unsigned factories=s.factories;f->deny=ARG+20;
    check(factory(&s,61,DESC,4,NULL)==0xc0000005&&s.factories==factories,"factory output is preflighted before native work");f->deny=0;
    check(factory(&s,61,ARG,4,NULL)==0xc000000d&&s.factories==factories,"factory input cannot alias ABI output");
    check(factory(&s,61,DESC,0xffff,NULL)==0xc000000d&&s.factories==factories,"unsupported CString encoding fails explicitly");
    f->fail_write=ARG+16;
    check(factory(&s,61,DESC,4,NULL)==COPY_ERROR&&!f->refs[2],"unpublished owned string rolls back provider reference");f->fail_write=0;
    s.nil_factory=1;check(!factory(&s,60,DESC,4,&borrowed)&&!borrowed&&!f->refs[2],"nil native string publishes NULL without invented identity");
    finish(f);
    printf("{\"passed\":true,\"checks\":%u,\"gtaVTested\":false,\"provider\":\"instrumented ABI test double\"}\n",checks);return 0;
}
