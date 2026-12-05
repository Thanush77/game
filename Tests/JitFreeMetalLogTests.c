// SPDX-License-Identifier: GPL-2.0-or-later
// Independent ABI, pointer-fault and reference ledger. No GPU is simulated.
#define PC_JF_METAL_GAME_RENDER 1
#include "../RuntimeDeviceProbe/JitFreeMetalBridge.c"
#include <stdio.h>
static unsigned checks;
#define T(x) do {checks++;if(!(x)){fprintf(stderr,"log line %d: %s\n",__LINE__,#x);abort();}}while(0)
typedef struct {uint8_t memory[4096];unsigned refs[16],calls,queries,enumerations;uint64_t denied;int write_fail,provider_fail,nil,nonempty;} Fixture;
static int access_mem(void *v,uint64_t a,size_t n,uint32_t mode) {
    Fixture *f=v;(void)mode;return a>=256&&a<=4096&&n<=4096-a&&!(f->denied>=a&&f->denied-a<n);
}
static int32_t read_mem(void *v,uint64_t a,void *d,size_t n){if(!access_mem(v,a,n,1))return 9;memcpy(d,((Fixture *)v)->memory+a,n);return 0;}
static int32_t write_mem(void *v,uint64_t a,const void *s,size_t n){Fixture *f=v;if(!access_mem(v,a,n,2))return 9;if(f->write_fail){f->write_fail=0;return 9;}memcpy(f->memory+a,s,n);return 0;}
static int32_t provider(void *v,uint32_t code,void *args,size_t bytes) {
    Fixture *f=v;uint64_t *a=args;f->calls++;T(bytes==pc_jf_metal_argument_bytes(code));
    if(code==0){T(a[0]<16);f->refs[a[0]]++;return 0;}
    if(code==1){T(a[0]<16&&f->refs[a[0]]);f->refs[a[0]]--;return 0;}
    if(code==90){T(a[0]==1&&f->refs[1]);f->queries++;if(f->provider_fail)return (int32_t)UNSUCCESSFUL;if(!f->nil){a[1]=2;f->refs[2]++;}return 0;}
    if(code==91){T(a[0]==2&&f->refs[2]&&!a[3]);f->enumerations++;if(f->provider_fail)return (int32_t)UNSUCCESSFUL;a[4]=f->nonempty&&a[2]?1:0;return 0;}
    T(0);return 1;
}
static uint64_t word(Fixture *f,unsigned offset){uint64_t x;memcpy(&x,f->memory+offset,8);return x;}
static uint32_t invoke(PCJitFreeMetalBridge *b,Fixture *f,unsigned code,const uint64_t *a,int32_t *error) {
    size_t n=pc_jf_metal_argument_bytes(code);memcpy(f->memory+256,a,n);uint32_t status;
    PCJitFreeMetalGuestMemory m={f,access_mem,read_mem,write_mem};
    *error=pc_jf_metal_call(b,PC_JF_METAL_MODULE_TOKEN,code,256,n,&m,&status);return status;
}
static void run_case(unsigned mode) {
    Fixture f={0};PCJitFreeMetalProvider p={&f,provider,NULL};PCJitFreeMetalBridge *b=pc_jf_metal_create(&p,PC_JF_METAL_MODULE_TOKEN,8);T(b);
    T(pc_jf_metal_enable_command_submission(b));T(pc_jf_metal_enable_autorelease_pools(b));
    Object *command=&b->objects[0];T(initialize_object(b,command,1,COMMAND_BUFFER));command->references=1;f.refs[1]=1;b->stats.native_references=1;
    uint64_t args[5]={command->handle,0xfeed,2,1024,0xface};int32_t e;uint32_t s;
    if(mode==0) {
        T(pc_jf_metal_argument_bytes(90)==16&&pc_jf_metal_argument_bytes(91)==40);
        f.nil=1;s=invoke(b,&f,90,args,&e);T(!e&&!s&&!word(&f,264)&&f.queries==1);f.nil=0;
        s=invoke(b,&f,90,args,&e);uint64_t handle=word(&f,264);T(!e&&!s&&handle&&handle!=2&&f.refs[2]==1);
        args[0]=handle;args[1]=0;args[2]=2;args[3]=1024;args[4]=0xface;memset(f.memory+1024,0xa5,16);
        s=invoke(b,&f,91,args,&e);T(!e&&!s&&!word(&f,288)&&f.enumerations==1);for(unsigned i=0;i<16;i++)T(f.memory[1024+i]==0xa5);
        f.nonempty=1;s=invoke(b,&f,91,args,&e);T(!e&&s==NOT_IMPLEMENTED&&word(&f,288)==0xface);
        f.provider_fail=1;s=invoke(b,&f,91,args,&e);T(!e&&s==UNSUCCESSFUL&&word(&f,288)==0xface);f.provider_fail=0;
        for(unsigned bad=0;bad<5;bad++) {
            uint64_t badargs[5];memcpy(badargs,args,40);
            if(bad==0)badargs[0]=command->handle;if(bad==1)badargs[2]=33;if(bad==2)badargs[3]=272;if(bad==3)badargs[1]=UINT64_MAX;if(bad==4)f.denied=1024;
            unsigned calls=f.calls;s=invoke(b,&f,91,badargs,&e);T(!e&&s&&f.calls==calls);f.denied=0;
        }
    } else if(mode==1) {
        f.denied=264;s=invoke(b,&f,90,args,&e);T(!e&&s==ACCESS_VIOLATION&&!f.queries);f.denied=0;
        f.write_fail=1;s=invoke(b,&f,90,args,&e);T(e==9&&!f.refs[2]&&word(&f,264)==0xfeed);
        f.provider_fail=1;s=invoke(b,&f,90,args,&e);T(!e&&s==UNSUCCESSFUL&&!f.refs[2]);
        args[0]=UINT64_MAX;unsigned calls=f.calls;s=invoke(b,&f,90,args,&e);T(!e&&s==INVALID_HANDLE&&f.calls==calls);
    } else {
        pc_jf_metal_set_thread(b,0x1234);uint64_t poolargs[5]={0};s=invoke(b,&f,10,poolargs,&e);T(!e&&!s);uint64_t pool=word(&f,256);
        s=invoke(b,&f,90,args,&e);T(!e&&!s&&f.refs[2]==1);uint64_t log=word(&f,264);
        s=invoke(b,&f,90,args,&e);T(!e&&!s&&word(&f,264)==log&&f.refs[2]==1);
        pc_jf_metal_set_thread(b,0x5678);s=invoke(b,&f,90,args,&e);T(!e&&!s&&word(&f,264)==log&&f.refs[2]==1);
        pc_jf_metal_set_thread(b,0x1234);
        uint64_t release[5]={pool};s=invoke(b,&f,1,release,&e);T(!e&&!s&&f.refs[2]==1&&by_handle(b,log));
        release[0]=command->handle;s=invoke(b,&f,1,release,&e);T(!e&&!s&&!f.refs[2]&&!by_handle(b,log));
    }
    PCJitFreeMetalStats stats;pc_jf_metal_destroy(b,&stats);T(!stats.live_handles&&!stats.native_references&&!stats.cleanup_failures);
    for(unsigned i=0;i<16;i++)T(!f.refs[i]);
}
static void repeated_no_pool(void) {
    Fixture f={0};PCJitFreeMetalProvider p={&f,provider,NULL};PCJitFreeMetalBridge *b=pc_jf_metal_create(&p,PC_JF_METAL_MODULE_TOKEN,8);T(b);
    T(pc_jf_metal_enable_dxmt_queues(b));T(pc_jf_metal_enable_autorelease_pools(b));
    Object *command=&b->objects[0];T(initialize_object(b,command,1,COMMAND_BUFFER));command->references=1;f.refs[1]=1;b->stats.native_references=1;
    int32_t e;uint32_t status;uint64_t a[5]={command->handle},log=0;
    // More iterations than even the8192-slot build's reference limit.
    for(unsigned i=0;i<10000;i++) {
        status=invoke(b,&f,90,a,&e);T(!e&&!status);
        if(!i)log=word(&f,264);
        T(word(&f,264)==log && f.refs[2]==1 && b->stats.native_references==2);
        T(by_handle(b,log)->references==0 && by_handle(b,log)->lease==1);
    }
    uint64_t retained[5]={log};status=invoke(b,&f,0,retained,&e);T(!e&&!status&&f.refs[2]==2);
    uint64_t release[5]={command->handle};status=invoke(b,&f,1,release,&e);T(!e&&!status&&f.refs[2]==2);
    release[0]=log;status=invoke(b,&f,1,release,&e);T(!e&&!status&&!f.refs[2]&&!by_handle(b,log));
    // Storage and native singleton reused by a fresh command gets a fresh
    // guest capability; no retired handle can regain access.
    command=&b->objects[0];T(initialize_object(b,command,1,COMMAND_BUFFER));command->references=1;f.refs[1]=1;b->stats.native_references++;
    a[0]=command->handle;status=invoke(b,&f,90,a,&e);T(!e&&!status&&word(&f,264)!=log);
    retained[0]=log;status=invoke(b,&f,0,retained,&e);T(!e&&status==INVALID_HANDLE);
    PCJitFreeMetalStats stats;pc_jf_metal_destroy(b,&stats);T(!stats.native_references&&!stats.live_handles&&!stats.cleanup_failures);
    for(unsigned i=0;i<16;i++)T(!f.refs[i]);
}
int main(void){for(unsigned i=0;i<3;i++)run_case(i);repeated_no_pool();printf("{\"passed\":true,\"checks\":%u,\"gtaVTested\":false,\"emptyLogEnumerationOnly\":true}\n",checks);return 0;}
