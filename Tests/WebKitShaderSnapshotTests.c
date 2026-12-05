// SPDX-License-Identifier: GPL-2.0-or-later
// Independent copied-memory/ownership tests; native provider is explicitly
// an instrumented ABI test double, not real SM50 or graphics.
#define main original_shader_common_tests_main
#include "JitFreeShaderBridgeTests.c"
#undef main
#include "WebKitShaderSnapshots.h"
_Static_assert(sizeof(struct MTL_SM50_SHADER_ARGUMENT) == 16, "original scalar record ABI");
_Static_assert(sizeof(PCJitFreeShaderArgumentCounts) == 8, "counts contain two scalars only");
static int fail_shader_destroy;
static int32_t controlled_native(void *context,uint32_t code,void *packed,size_t bytes)
{
    State *s=context;
    if(code==75 && fail_shader_destroy) {
        s->native_calls++;return (int32_t)UINT32_C(0xc0000001);
    }
    return native(context,code,packed,bytes);
}
static void rejected_counts(const PCJitFreeShaderBridge *bridge,uint64_t handle,uint32_t expected)
{
    PCJitFreeShaderArgumentCounts counts={0x11223344u,0x55667788u};
    CHECK(pc_jf_shader_argument_counts(bridge,handle,&counts)==expected);
    CHECK(counts.constants==0x11223344u && counts.arguments==0x55667788u);
}

static PCWKShaderSnapshots *initialize_snapshot(State *s)
{
    const PCWKShaderInput input[] = {
        {0x1000,48,s->ram+0x1000}, {0x2000,16,s->ram+0x2000},
        {0x3000,8,s->ram+0x3000}, {0x3100,72,s->ram+0x3100}, {0x3200,8,s->ram+0x3200}
    };
    const PCWKShaderOutput output[] = {{0x3000,8},{0x3100,72},{0x3200,8},{0x1028,4}};
    return pc_wk_shader_snapshots_create(input,5,output,4);
}
static void copy_reply(State *s,PCWKShaderSnapshots *snapshot,const uint64_t *addresses,size_t count)
{
    for(size_t i=0;i<count;i++) {
        const uint8_t *bytes=NULL;size_t capacity=0,written=0;
        CHECK(pc_wk_shader_snapshots_output(snapshot,i,&bytes,&capacity,&written));
        CHECK(bytes && written<=capacity && addresses[i]<=sizeof(s->ram)-written);
        // Represents the TRUSTED caller's final guest publication; host callback
        // writes never pointed into this RAM. The real adapter encodes a reply.
        memcpy(s->ram+addresses[i],bytes,written);
    }
}
typedef struct {
    PCJitFreeMetalGuestMemory original;
    uint64_t fail,attempted_shader;
    int failed;
} FailTap;
static int tap_access(void *v,uint64_t a,size_t n,uint32_t p)
{
    FailTap *t=v;return t->original.access(t->original.context,a,n,p);
}
static int32_t tap_read(void *v,uint64_t a,void *d,size_t n)
{
    FailTap *t=v;return t->original.read(t->original.context,a,d,n);
}
static int32_t tap_write(void *v,uint64_t a,const void *d,size_t n)
{
    FailTap *t=v;
    if(a==0x3000 && n==8 && !t->attempted_shader)memcpy(&t->attempted_shader,d,8);
    if(!t->failed && a==t->fail) {t->failed=1;return 7;}
    return t->original.write(t->original.context,a,d,n);
}
int main(void)
{
    State *s=calloc(1,sizeof(*s));CHECK(s);
    PCJitFreeMetalProvider provider={s,controlled_native,NULL};
    PCJitFreeMetalSharedMemory mapping={s,map,unmap};
    PCJitFreeShaderBridge *bridge=pc_jf_shader_create(&provider,&mapping);
    PCJitFreeShaderBridge *peer=pc_jf_shader_create(&provider,&mapping);CHECK(bridge && peer);
    const uint64_t initialize_outputs[]={0x3000,0x3100,0x3200,0x1028};
    init_frame(s);memset(s->ram+0x3100,0xee,72);
    PCWKShaderSnapshots *snapshot=initialize_snapshot(s);CHECK(snapshot);
    PCJitFreeMetalGuestMemory memory=pc_wk_shader_snapshots_memory(snapshot);
    CHECK(memory.access(memory.context,0x3100,72,3));
    CHECK(!memory.access(memory.context,0x2000,16,3));
    CHECK(!memory.access(memory.context,0x4500,8,1));
    uint32_t status=123;int32_t error=pc_jf_shader_call(bridge,74,0x1000,&memory,&status);
    CHECK(!error && !status && s->live==1);
    CHECK(!get64(s,0x3000) && s->ram[0x3100]==0xee);
    const uint8_t *bytes=NULL;size_t capacity=0,written=0;
    CHECK(!pc_wk_shader_snapshots_output(snapshot,0,&bytes,&capacity,&written));
    pc_wk_shader_snapshots_finish(snapshot,error,status);
    CHECK(!memory.access(memory.context,0x1000,8,1));
    copy_reply(s,snapshot,initialize_outputs,4);
    const uint64_t shader=get64(s,0x3000);CHECK(shader>>56==0x53);
    CHECK(get64(s,0x1028)==0 && !get64(s,0x3200));
    struct MTL_SHADER_REFLECTION reflection;memcpy(&reflection,s->ram+0x3100,sizeof(reflection));
    CHECK(reflection.NumConstantBuffers==1 && reflection.NumArguments==2);
    const unsigned query_calls=s->native_calls;
    PCJitFreeShaderArgumentCounts counts={0,0};
    CHECK(!pc_jf_shader_argument_counts(bridge,shader,&counts));
    CHECK(counts.constants==reflection.NumConstantBuffers && counts.arguments==reflection.NumArguments);
    // Trusted counts come from the real common owner, not mutable guest
    // reflection copies or a parallel JS registry.
    memset(s->ram+0x3100,0xcc,72);
    CHECK(!pc_jf_shader_argument_counts(bridge,shader,&counts));
    CHECK(counts.constants==1 && counts.arguments==2);
    rejected_counts(peer,shader,UINT32_C(0xc0000008));
    rejected_counts(bridge,0,UINT32_C(0xc0000008));
    rejected_counts(bridge,UINT64_MAX,UINT32_C(0xc0000008));
    rejected_counts(NULL,shader,UINT32_C(0xc000000d));
    CHECK(pc_jf_shader_argument_counts(bridge,shader,NULL)==UINT32_C(0xc000000d));
    CHECK(s->native_calls==query_calls);
    pc_wk_shader_snapshots_destroy(snapshot);
    // Persistent native source is the common bridge's OWN copy, not the guest
    // bytes or ephemeral Snapshot object destroyed above.
    memset(s->ram+0x2000,0xaa,16);

    uint64_t args[6]={shader,0x4000,0x4100,0,0,0};frame(s,args,24);
    const PCWKShaderInput argument_input[]={{0x1000,24,s->ram+0x1000},
        {0x4000,16,s->ram+0x4000},{0x4100,32,s->ram+0x4100}};
    const PCWKShaderOutput argument_output[]={{0x4000,16},{0x4100,32}};
    snapshot=pc_wk_shader_snapshots_create(argument_input,3,argument_output,2);CHECK(snapshot);
    memory=pc_wk_shader_snapshots_memory(snapshot);
    error=pc_jf_shader_call(bridge,88,0x1000,&memory,&status);CHECK(!error && !status);
    CHECK(!s->ram[0x4000] && !s->ram[0x411f]);
    pc_wk_shader_snapshots_finish(snapshot,error,status);
    const uint64_t argument_outputs[]={0x4000,0x4100};copy_reply(s,snapshot,argument_outputs,2);
    CHECK(s->ram[0x4000]==0x12 && s->ram[0x411f]==0x34);
    pc_wk_shader_snapshots_destroy(snapshot);

    // Existing mock compiler is used only to establish a genuine common
    // BITCODE-kind owner. Counts query must still reject it atomically.
    memcpy(s->ram+0x2300,"main",5);
    args[0]=shader;args[1]=0;args[2]=0x2300;args[3]=0x3300;args[4]=0x3400;args[5]=0;
    frame(s,args,48);CHECK(!call(bridge,s,76));
    const uint64_t bitcode=get64(s,0x3300);CHECK(bitcode);
    rejected_counts(bridge,bitcode,UINT32_C(0xc0000008));
    frame(s,&bitcode,8);CHECK(!call(bridge,s,78));
    rejected_counts(bridge,bitcode,UINT32_C(0xc0000008));

    // Inject a failure on the second publication: the common bridge rolls
    // back/reclaims the NEW native shader and the host exposes prior bytes.
    init_frame(s);const uint64_t before=get64(s,0x3000);
    snapshot=initialize_snapshot(s);CHECK(snapshot);
    FailTap tap={.original=pc_wk_shader_snapshots_memory(snapshot),.fail=0x3100};
    PCJitFreeMetalGuestMemory failing={&tap,tap_access,tap_read,tap_write};
    error=pc_jf_shader_call(bridge,74,0x1000,&failing,&status);
    CHECK(error==7 && tap.failed && s->live==1 && get64(s,0x3000)==before);
    pc_wk_shader_snapshots_finish(snapshot,error,status);
    copy_reply(s,snapshot,initialize_outputs,4);CHECK(get64(s,0x3000)==before);
    pc_wk_shader_snapshots_destroy(snapshot);

    // Ordinary parser error is a successful transport with a REAL provider
    // error handle and ret1, never a successful initialized shader.
    s->init_error=1;init_frame(s);snapshot=initialize_snapshot(s);CHECK(snapshot);
    memory=pc_wk_shader_snapshots_memory(snapshot);
    error=pc_jf_shader_call(bridge,74,0x1000,&memory,&status);CHECK(!error && !status);
    pc_wk_shader_snapshots_finish(snapshot,error,status);copy_reply(s,snapshot,initialize_outputs,4);
    CHECK(!get64(s,0x3000) && get64(s,0x1028)==1);uint64_t err=get64(s,0x3200);CHECK(err);
    rejected_counts(bridge,err,UINT32_C(0xc0000008));
    pc_wk_shader_snapshots_destroy(snapshot);
    args[0]=err;args[1]=0x4400;args[2]=64;args[3]=0;frame(s,args,32);
    memset(s->ram+0x4400,0x5a,64);
    const PCWKShaderInput error_input[]={{0x1000,32,s->ram+0x1000},{0x4400,64,s->ram+0x4400}};
    const PCWKShaderOutput error_output[]={{0x4400,64},{0x1018,8}};
    snapshot=pc_wk_shader_snapshots_create(error_input,2,error_output,2);CHECK(snapshot);
    memory=pc_wk_shader_snapshots_memory(snapshot);
    error=pc_jf_shader_call(bridge,79,0x1000,&memory,&status);CHECK(!error && !status && s->ram[0x4400]==0x5a);
    pc_wk_shader_snapshots_finish(snapshot,error,status);
    CHECK(pc_wk_shader_snapshots_output(snapshot,0,&bytes,&capacity,&written));
    CHECK(capacity==64 && written==strlen("real compiler error")+1 && !bytes[written-1]);
    const uint64_t error_outputs[]={0x4400,0x1018};copy_reply(s,snapshot,error_outputs,2);
    CHECK(!strcmp((char *)s->ram+0x4400,"real compiler error") && s->ram[0x443f]==0x5a);
    pc_wk_shader_snapshots_destroy(snapshot);
    frame(s,&err,8);CHECK(!call(bridge,s,80));
    rejected_counts(bridge,err,UINT32_C(0xc0000008));
    frame(s,&shader,8);fail_shader_destroy=1;
    CHECK(call(bridge,s,75)==UINT32_C(0xc0000001) && s->live==1);
    CHECK(!pc_jf_shader_argument_counts(bridge,shader,&counts));
    CHECK(counts.constants==1 && counts.arguments==2);
    fail_shader_destroy=0;CHECK(!call(bridge,s,75));CHECK(!s->live);
    rejected_counts(bridge,shader,UINT32_C(0xc0000008));

    // Missing old output bytes and ambiguous overlapping snapshots are rejected
    // before any native call. Limits are checked before pointer dereference.
    const unsigned prior=s->native_calls;
    const PCWKShaderInput tiny[]={{0x1000,8,s->ram+0x1000}};
    const PCWKShaderOutput missing[]={{0x3000,8}};
    CHECK(!pc_wk_shader_snapshots_create(tiny,1,missing,1));
    const PCWKShaderInput alias[]={{0x1000,8,s->ram+0x1000},{0x1004,8,s->ram+0x1004}};
    CHECK(!pc_wk_shader_snapshots_create(alias,2,NULL,0));
    const PCWKShaderOutput alias_out[]={{0x1000,8},{0x1004,4}};
    CHECK(!pc_wk_shader_snapshots_create(tiny,1,alias_out,2));
    const PCWKShaderInput overflow[]={{UINT64_MAX-3,8,s->ram}};
    CHECK(!pc_wk_shader_snapshots_create(overflow,1,NULL,0));
    const PCWKShaderInput excess[]={{0x1000,16*1024*1024+513,s->ram}};
    CHECK(!pc_wk_shader_snapshots_create(excess,1,NULL,0));CHECK(s->native_calls==prior);
    PCWKShaderInput many[17];
    for(unsigned i=0;i<17;i++)many[i]=(PCWKShaderInput){0x1000+i*16,8,s->ram};
    snapshot=pc_wk_shader_snapshots_create(many,16,NULL,0);CHECK(snapshot);
    pc_wk_shader_snapshots_destroy(snapshot);
    CHECK(!pc_wk_shader_snapshots_create(many,17,NULL,0));
    // A failed publication followed by a failed native rollback release keeps
    // an actual native owner for terminal cleanup, NEVER queryable metadata.
    s->init_error=0;init_frame(s);snapshot=initialize_snapshot(s);CHECK(snapshot);
    FailTap quarantine={.original=pc_wk_shader_snapshots_memory(snapshot),.fail=0x3100};
    PCJitFreeMetalGuestMemory quarantine_memory={&quarantine,tap_access,tap_read,tap_write};
    fail_shader_destroy=1;
    error=pc_jf_shader_call(bridge,74,0x1000,&quarantine_memory,&status);
    CHECK(error==7 && quarantine.failed && quarantine.attempted_shader && s->live==1);
    CHECK(!get64(s,0x3000));
    rejected_counts(bridge,quarantine.attempted_shader,UINT32_C(0xc0000008));
    pc_wk_shader_snapshots_finish(snapshot,error,status);
    copy_reply(s,snapshot,initialize_outputs,4);CHECK(!get64(s,0x3000));
    pc_wk_shader_snapshots_destroy(snapshot);
    CHECK(pc_jf_shader_destroy(&bridge)==UINT32_C(0xc0000001) && bridge && s->live==1);
    rejected_counts(bridge,quarantine.attempted_shader,UINT32_C(0xc0000008));
    fail_shader_destroy=0;
    CHECK(!pc_jf_shader_destroy(&bridge));CHECK(!bridge && !s->mapped && !s->live);
    CHECK(!pc_jf_shader_destroy(&peer));CHECK(!peer);
    printf("{\"passed\":true,\"checks\":%u,\"nativeProvider\":\"instrumented ABI test double\","
           "\"realShaderTranslationTested\":false,\"scope\":\"private copied shader snapshots\"}\n",checks);
    free(s);return 0;
}
