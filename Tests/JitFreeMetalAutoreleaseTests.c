// SPDX-License-Identifier: GPL-2.0-or-later
// Independent native ownership ledger. No bridge-private object inspection,
// native NSAutoreleasePool, drawable provider, or GPU success is simulated.
#define main autorelease_surface_boundary_main
#include "JitFreeMetalSurfaceTests.c"
#undef main

#define TEB_A UINT64_C(0x100000101)
#define TEB_B UINT64_C(0x200000101)
enum { STATUS_INVALID_HANDLE=0xc0000008U, STATUS_INVALID_PARAMETER=0xc000000dU,
       STATUS_ACCESS_VIOLATION=0xc0000005U, STATUS_NOT_IMPLEMENTED=0xc0000002U,
       STATUS_RESOURCES=0xc000009aU, STATUS_UNSUCCESSFUL=0xc0000001U };

typedef struct {
    Fixture ledger;
    unsigned calls, native_pool_calls, command_creations, commits;
    uint64_t readonly_address;
    size_t readonly_bytes;
    uint64_t last_command, fail_release_native;
    unsigned fail_release;
} PoolFixture;

static int pool_access(void *context,uint64_t address,size_t bytes,uint32_t permissions) {
    PoolFixture *f=context;
    if(!access_memory(&f->ledger,address,bytes,permissions))return 0;
    if((permissions&PC_JF_METAL_WRITE) && bytes && f->readonly_bytes &&
       address<f->readonly_address+f->readonly_bytes &&
       f->readonly_address<address+bytes)return 0;
    return 1;
}
static int32_t pool_read(void *context,uint64_t address,void *output,size_t bytes) {
    PoolFixture *f=context;
    if(!pool_access(f,address,bytes,PC_JF_METAL_READ))return COPY_ERROR;
    return read_memory(&f->ledger,address,output,bytes);
}
static int32_t pool_write(void *context,uint64_t address,const void *input,size_t bytes) {
    PoolFixture *f=context;
    if(!pool_access(f,address,bytes,PC_JF_METAL_WRITE))return COPY_ERROR;
    return write_memory(&f->ledger,address,input,bytes);
}
static int32_t pool_provider(void *context,uint32_t code,void *arguments,size_t bytes) {
    PoolFixture *f=context;Fixture *b=&f->ledger;uint64_t *a=arguments;
    f->calls++;
    if(code==10) {
        f->native_pool_calls++;
        return (int32_t)STATUS_NOT_IMPLEMENTED;
    }
    if(code==1 && f->fail_release && a[0]==f->fail_release_native) {
        f->fail_release--;
        return (int32_t)STATUS_UNSUCCESSFUL;
    }
    if(code==9 || code==11) {
        check(bytes==(code==9 ? 24U : 16U),"independent queue/command ABI");
        check(b->refs[index_of(a[0])]>0,"factory parent has a native lease");
        if(code==9)check(a[1]>0 && a[1]<=8,"minimal queue capacity remains bounded");
        unsigned i=b->next++;
        check(i<64,"independent native factory capacity");
        b->refs[i]++;
        a[code==9 ? 2 : 1]=native(i);
        if(code==11) { f->last_command=native(i);f->command_creations++; }
        return 0;
    }
    if(code==12) {
        check(bytes==8 && b->refs[index_of(a[0])]>0,"commit has a real native command lease");
        f->commits++;
        return 0;
    }
    return native_call(b,code,arguments,bytes);
}
static PCJitFreeMetalStats pool_stats(PoolFixture *f) {
    PCJitFreeMetalStats s;pc_jf_metal_stats(f->ledger.bridge,&s);return s;
}
static void pool_start(PoolFixture *f,unsigned capacity,int enabled) {
    memset(f,0,sizeof(*f));f->ledger.next=2;
    PCJitFreeMetalProvider p={f,pool_provider,NULL};
    f->ledger.guest=(PCJitFreeMetalGuestMemory){f,pool_access,pool_read,pool_write};
    f->ledger.bridge=pc_jf_metal_create(&p,PC_JF_METAL_MODULE_TOKEN,capacity);
    check(f->ledger.bridge!=NULL,"isolated pool bridge");
    if(enabled) {
        check(pc_jf_metal_enable_autorelease_pools(f->ledger.bridge),"isolated pool capability opt in");
        check(!pc_jf_metal_enable_autorelease_pools(f->ledger.bridge),"pool capability enables once");
    }
    check(pc_jf_metal_enable_command_submission(f->ledger.bridge),"command submission opt in");
    // Deliberately no surface/presentation providers, USER resolver or DXMT
    // queue opt-in: a logical pool must independently own a +0 command buffer.
}
static uint64_t new_pool(PoolFixture *f) {
    check(!call(&f->ledger,10,BAD,0,NULL),"isolated logical pool creation");
    uint64_t handle;memcpy(&handle,f->ledger.memory+(ARG-BASE),8);
    check(handle && handle!=BAD,"logical pool has an opaque live handle");
    return handle;
}
static uint64_t new_queue(PoolFixture *f) {
    Fixture *b=&f->ledger;uint64_t out[2];
    check(!call(b,4,0,0,out),"queue device source array");b->array=out[0];
    check(!call(b,2,b->array,0,out),"queue device lease");b->device=out[0];
    check(!call(b,9,b->device,8,out),"isolated native queue factory");return out[0];
}
static uint64_t new_command(PoolFixture *f,uint64_t queue) {
    uint64_t out[2];check(!call(&f->ledger,11,queue,0,out),"isolated native command factory");
    check(out[0] && out[0]!=f->last_command,"command handle hides native identity");
    return out[0];
}
static void pool_finish(PoolFixture *f,unsigned expected_failures) {
    PCJitFreeMetalStats s;pc_jf_metal_destroy(f->ledger.bridge,&s);f->ledger.bridge=NULL;
    check(!s.native_references && !s.live_handles,"terminal isolated pool cleanup balances ownership");
    check(s.pools_created==s.pools_drained,"terminal cleanup drains every published pool");
    check(s.cleanup_failures==expected_failures,"cleanup preserves actual provider failures");
    check(!f->native_pool_calls,"guest pools never enter a native NSAutoreleasePool factory");
    for(unsigned i=0;i<64;i++)check(!f->ledger.refs[i],"independent ownership ledger ends empty");
}

static void disabled_and_late_opt_in(void) {
    PoolFixture f;pool_start(&f,8,0);pc_jf_metal_set_thread(f.ledger.bridge,TEB_A);
    check(call(&f.ledger,10,BAD,0,NULL)==STATUS_NOT_IMPLEMENTED,"disabled pools fail closed");
    check(!f.calls && !pool_stats(&f).pools_created,"disabled pool never acquires native ownership");
    check(!pc_jf_metal_enable_autorelease_pools(f.ledger.bridge),"pool opt in cannot occur after a guest call");
    check(!pc_jf_metal_enable_autorelease_pools(NULL),"missing bridge cannot enable pools");
    pool_finish(&f,0);
}
static void output_and_thread_boundaries(void) {
    PoolFixture f;pool_start(&f,8,1);Fixture *b=&f.ledger;
    check(call(b,10,BAD,0,NULL)==STATUS_INVALID_PARAMETER,"pool requires an owned guest TEB");
    check(!pool_stats(&f).live_handles && !f.calls,"missing TEB leaves no ownership");
    pc_jf_metal_set_thread(b->bridge,TEB_A);
    f.readonly_address=ARG;f.readonly_bytes=8;
    check(pool_access(&f,ARG,8,PC_JF_METAL_READ) && !pool_access(&f,ARG,8,PC_JF_METAL_WRITE),
          "independent permission fixture denies WRITE but permits READ");
    check(call(b,10,BAD,0,NULL)==STATUS_ACCESS_VIOLATION,"read-only pool output fails before ownership");
    uint64_t unchanged;memcpy(&unchanged,b->memory+(ARG-BASE),8);
    check(unchanged==BAD && !pool_stats(&f).live_handles && !pool_stats(&f).pools_created && !f.calls,
          "read-only output has no partial publication or native call");
    f.readonly_address=0;f.readonly_bytes=0;b->fail_write=ARG;
    check(call(b,10,BAD,0,NULL)==COPY_ERROR,"pool output-copy error propagates");
    memcpy(&unchanged,b->memory+(ARG-BASE),8);
    check(unchanged==BAD && !pool_stats(&f).live_handles && !pool_stats(&f).pools_created,
          "failed pool publication rolls back its ownership slot");
    uint64_t p=new_pool(&f);
    check(!call(b,1,p,0,NULL),"pool succeeds after failed publication");
    pool_finish(&f,0);
}
static void nested_and_cross_teb(void) {
    PoolFixture f;pool_start(&f,8,1);Fixture *b=&f.ledger;
    pc_jf_metal_set_thread(b->bridge,TEB_A);uint64_t outer=new_pool(&f),inner=new_pool(&f);
    check(call(b,1,outer,0,NULL)==STATUS_INVALID_HANDLE,"nested pools require LIFO drain");
    pc_jf_metal_set_thread(b->bridge,TEB_B);
    check(call(b,1,inner,0,NULL)==STATUS_INVALID_HANDLE,"same low TEB bits do not grant cross-thread pool access");
    uint64_t other=new_pool(&f);check(!call(b,1,other,0,NULL),"other TEB owns its independent pool");
    pc_jf_metal_set_thread(b->bridge,TEB_A);
    check(!call(b,1,inner,0,NULL),"inner pool drains on its owning TEB");
    check(call(b,1,inner,0,NULL)==STATUS_INVALID_HANDLE,"drained pool handle is stale");
    uint64_t replacement=new_pool(&f);
    check(replacement!=inner,"pool slot recycling never revives an old handle");
    check(!call(b,1,replacement,0,NULL) && !call(b,1,outer,0,NULL),"outer pool survives inner drain");
    check(!f.calls,"nested and cross-TEB logical pools require no native objects");
    pool_finish(&f,0);
}
static void command_autorelease_and_retain(void) {
    for(unsigned retained=0;retained<2;retained++) {
        PoolFixture f;pool_start(&f,16,1);Fixture *b=&f.ledger;
        pc_jf_metal_set_thread(b->bridge,TEB_A);uint64_t q=new_queue(&f),p=new_pool(&f),c=new_command(&f,q);
        unsigned i=index_of(f.last_command);
        check(b->refs[i]==1,"factory supplies one lease to the logical pool");
        unsigned calls=f.calls;
        check(call(b,1,c,0,NULL)==STATUS_INVALID_HANDLE && f.calls==calls && b->refs[i]==1,
              "unretained +0 command cannot over-release its pool lease");
        if(retained) {
            check(!call(b,0,c,0,NULL) && b->refs[i]==2,"explicit retain adds independent native ownership");
        } else {
            check(!call(b,12,c,0,NULL) && f.commits==1,"pool-owned command remains valid for commit");
        }
        check(!call(b,1,p,0,NULL),"isolated pool drains its command lease");
        if(retained) {
            check(b->refs[i]==1,"retained command survives logical pool drain");
            check(!call(b,12,c,0,NULL) && f.commits==1,"retained command still commits after pool drain");
            check(!call(b,1,c,0,NULL) && !b->refs[i],"subsequent explicit release ends the retained command");
        } else check(!b->refs[i],"unretained command ends exactly at pool drain");
        calls=f.calls;
        check(call(b,12,c,0,NULL)==STATUS_INVALID_HANDLE && f.calls==calls,
              "stale command cannot reenter the native provider");
        pool_finish(&f,0);
    }
}
static void nested_command_ownership(void) {
    PoolFixture f;pool_start(&f,16,1);Fixture *b=&f.ledger;
    pc_jf_metal_set_thread(b->bridge,TEB_A);uint64_t q=new_queue(&f),outer=new_pool(&f);
    uint64_t outer_command=new_command(&f,q);unsigned outer_i=index_of(f.last_command);
    uint64_t inner=new_pool(&f),inner_command=new_command(&f,q);unsigned inner_i=index_of(f.last_command);
    check(call(b,1,outer,0,NULL)==STATUS_INVALID_HANDLE && b->refs[outer_i]==1 && b->refs[inner_i]==1,
          "wrong drain order cannot release either command lease");
    check(!call(b,1,inner,0,NULL) && !b->refs[inner_i] && b->refs[outer_i]==1,
          "inner drain releases only the inner pool command");
    check(call(b,12,inner_command,0,NULL)==STATUS_INVALID_HANDLE,"inner command becomes stale");
    check(!call(b,12,outer_command,0,NULL),"outer command remains usable after inner drain");
    check(!call(b,1,outer,0,NULL) && !b->refs[outer_i],"outer drain ends its remaining lease");
    pool_finish(&f,0);
}
static void thread_exit_and_terminal_cleanup(void) {
    for(unsigned terminal=0;terminal<2;terminal++) {
        PoolFixture f;pool_start(&f,24,1);Fixture *b=&f.ledger;
        pc_jf_metal_set_thread(b->bridge,TEB_A);uint64_t q=new_queue(&f),outer=new_pool(&f);
        uint64_t a=new_command(&f,q);unsigned ai=index_of(f.last_command);uint64_t inner=new_pool(&f);
        uint64_t a2=new_command(&f,q);unsigned a2i=index_of(f.last_command);
        pc_jf_metal_set_thread(b->bridge,TEB_B);uint64_t other=new_pool(&f),c=new_command(&f,q);
        unsigned ci=index_of(f.last_command);
        if(terminal)check(!call(b,0,a2,0,NULL),"terminal cleanup includes an explicit command retain");
        else {
            check(!pc_jf_metal_drain_thread(b->bridge,TEB_A),"guest thread exit drains all its nested pools");
            check(!b->refs[ai] && !b->refs[a2i] && b->refs[ci]==1,"thread exit preserves another TEB's command lease");
            check(call(b,12,a,0,NULL)==STATUS_INVALID_HANDLE && call(b,12,a2,0,NULL)==STATUS_INVALID_HANDLE,
                  "exited TEB command handles are stale");
            check(!call(b,12,c,0,NULL),"live TEB command still commits after unrelated thread exit");
            check(!call(b,1,other,0,NULL),"thread exit does not change the current scheduler TEB");
            pc_jf_metal_set_thread(b->bridge,TEB_A);
            check(call(b,1,outer,0,NULL)==STATUS_INVALID_HANDLE && call(b,1,inner,0,NULL)==STATUS_INVALID_HANDLE,
                  "thread exit invalidates both nested pool handles");
        }
        pool_finish(&f,0);
    }
}
static void independent_peer_pools(void) {
    PoolFixture f;pool_start(&f,24,1);Fixture *b=&f.ledger;
    pc_jf_metal_set_thread(b->bridge,TEB_A);uint64_t queue=new_queue(&f),parent_pool=new_pool(&f);
    uint64_t parent_command=new_command(&f,queue);unsigned parent_i=index_of(f.last_command);
    PCJitFreeMetalBridge *source=b->bridge;
    PCJitFreeMetalStats before=pool_stats(&f),after;
    b->bridge=pc_jf_metal_create_peer(source);check(b->bridge!=NULL,"peer pool bridge created");
    after=pool_stats(&f);
    check(!after.total_calls && !after.live_handles && !after.native_references && !after.pools_created,
          "peer inherits no pools, objects, leases or counters");
    check(!pc_jf_metal_enable_autorelease_pools(b->bridge),"peer inherits the enabled pool capability");
    unsigned calls=f.calls;
    check(call(b,10,BAD,0,NULL)==STATUS_INVALID_PARAMETER && f.calls==calls,
          "peer inherits no current guest TEB identity");
    check(call(b,1,parent_pool,0,NULL)==STATUS_INVALID_HANDLE &&
          call(b,12,parent_command,0,NULL)==STATUS_INVALID_HANDLE && f.calls==calls,
          "peer rejects parent pool and command capabilities before provider");
    pc_jf_metal_set_thread(b->bridge,TEB_B);uint64_t child_queue=new_queue(&f),child_pool=new_pool(&f);
    uint64_t child_command=new_command(&f,child_queue);unsigned child_i=index_of(f.last_command);
    check(child_pool!=parent_pool && child_command!=parent_command,"peer receives independent opaque capabilities");
    check(!call(b,0,child_command,0,NULL),"peer retains its own command");
    pc_jf_metal_destroy(b->bridge,&after);
    check(!after.live_handles && !after.native_references && !after.cleanup_failures &&
          after.pools_created==after.pools_drained && !b->refs[child_i] && b->refs[parent_i]==1,
          "peer teardown ends only peer leases and pools");
    b->bridge=source;pc_jf_metal_stats(source,&after);
    check(!memcmp(&before,&after,sizeof(before)),"peer operations preserve every source statistic");
    check(!call(b,12,parent_command,0,NULL),"parent command survives peer teardown");
    check(!call(b,1,parent_pool,0,NULL),"parent scheduler TEB remains independent");
    pool_finish(&f,0);
}
static void bounded_pool_capacity(void) {
    PoolFixture f;pool_start(&f,4,1);Fixture *b=&f.ledger;uint64_t p[4];
    pc_jf_metal_set_thread(b->bridge,TEB_A);
    for(unsigned i=0;i<4;i++)p[i]=new_pool(&f);
    check(call(b,10,BAD,0,NULL)==STATUS_RESOURCES,"pool table capacity fails closed");
    check(pool_stats(&f).live_handles==4 && pool_stats(&f).pools_created==4 && !f.calls,
          "capacity rejection leaves exactly the original pool ownership");
    for(unsigned i=4;i;i--)check(!call(b,1,p[i-1],0,NULL),"bounded pool stack drains in order");
    uint64_t recycled=new_pool(&f);
    for(unsigned i=0;i<4;i++)check(recycled!=p[i],"reused pool slot has a fresh capability");
    check(!call(b,1,recycled,0,NULL),"capacity recovers after proper drain");pool_finish(&f,0);
}
static void retryable_release_failure(void) {
    PoolFixture f;pool_start(&f,16,1);Fixture *b=&f.ledger;
    pc_jf_metal_set_thread(b->bridge,TEB_A);uint64_t q=new_queue(&f),p=new_pool(&f),c=new_command(&f,q);
    unsigned i=index_of(f.last_command);f.fail_release_native=f.last_command;f.fail_release=1;
    check(call(b,1,p,0,NULL)==STATUS_UNSUCCESSFUL && b->refs[i]==1,
          "actual provider release failure leaves the command lease owned");
    check(pool_stats(&f).pools_drained==0 && pool_stats(&f).cleanup_failures==1,
          "failed drain preserves the pool and reports its native cleanup failure");
    check(!call(b,12,c,0,NULL),"failed drain leaves a usable command lease");
    check(!call(b,1,p,0,NULL) && !b->refs[i],"retry releases the remaining command lease exactly once");
    check(call(b,12,c,0,NULL)==STATUS_INVALID_HANDLE,"successful retry invalidates the released command");
    pool_finish(&f,1);
}
int main(void) {
    disabled_and_late_opt_in();output_and_thread_boundaries();nested_and_cross_teb();
    command_autorelease_and_retain();nested_command_ownership();thread_exit_and_terminal_cleanup();
    independent_peer_pools();bounded_pool_capacity();retryable_release_failure();
    printf("{\"passed\":true,\"checks\":%u,\"scope\":\"Independent isolated guest pool, TEB and native ownership boundaries; not native GPU, GTA or FPS evidence\",\"gtaVTested\":false}\n",checks);
    return 0;
}
