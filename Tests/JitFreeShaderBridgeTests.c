// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeShaderBridge.h"
#include "airconv_thunks.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <assert.h>
_Static_assert(sizeof(struct MTL_SHADER_REFLECTION)==72,"pinned reflection size");
_Static_assert(offsetof(struct MTL_SHADER_REFLECTION,UAVSlotMask)==32,"pinned reflection masks");
_Static_assert(sizeof(struct sm50_initialize_params)==48,"init ABI");
_Static_assert(sizeof(struct sm50_compile_params)==48,"compile ABI");
_Static_assert(sizeof(struct sm50_compile_geometry_pipeline_vertex_params)==56,"pair ABI");
_Static_assert(sizeof(struct SM50_SHADER_EMULATE_VERTEX_STREAM_OUTPUT_DATA)==48,"SO ABI");
_Static_assert(offsetof(struct SM50_SHADER_EMULATE_VERTEX_STREAM_OUTPUT_DATA,elements)==40,"SO pointers");
_Static_assert(sizeof(struct SM50_SHADER_IA_INPUT_LAYOUT_DATA)==32,"IA ABI");
_Static_assert(sizeof(struct SM50_SHADER_PSO_PIXEL_SHADER_DATA)==24,"PS ABI");
_Static_assert(sizeof(struct SM50_SHADER_PSO_VERTEX_INTERFACE_DATA)==32,"VS interface ABI");
static unsigned checks;
#define CHECK(x) do { checks++;if(!(x)) { fprintf(stderr,"line %d: %s\n",__LINE__,#x);abort(); } } while(0)
typedef struct { unsigned kind;const void *source; } Native;
typedef struct {
    unsigned char ram[65536];unsigned native_calls,live,maps,unmaps;
    uint64_t deny_write,fail_write;int init_error,fail_unmap;
    void *mapped;size_t mapped_size;
} State;
static int access_mem(void *v,uint64_t a,size_t n,uint32_t p) {
    State *s=v;return a>=0x1000 && a<sizeof(s->ram) && n<=sizeof(s->ram)-a &&
        !((p&2) && s->deny_write && a<=s->deny_write && n>s->deny_write-a);
}
static int32_t read_mem(void *v,uint64_t a,void *d,size_t n) {
    CHECK(access_mem(v,a,n,1));memcpy(d,((State *)v)->ram+a,n);return 0;
}
static int32_t write_mem(void *v,uint64_t a,const void *d,size_t n) {
    State *s=v;CHECK(access_mem(v,a,n,2));
    if(s->fail_write==a) { s->fail_write=0;return 7; }
    memcpy(s->ram+a,d,n);return 0;
}
static uint32_t map(void *v,void *p,size_t n,uint64_t *a) {
    State *s=v;CHECK(!s->mapped);CHECK(((uintptr_t)p&16383)==0 && !(n&16383));
    s->maps++;s->mapped=p;s->mapped_size=n;*a=0x10000000;return 0;
}
static uint32_t unmap(void *v,uint64_t a,size_t n) {
    State *s=v;CHECK(a==0x10000000 && n==s->mapped_size && s->mapped);
    if(s->fail_unmap)return 0xc0000001;
    s->unmaps++;s->mapped=NULL;s->mapped_size=0;return 0;
}
static void *new_native(State *s,unsigned kind,const void *source) {
    Native *n=calloc(1,sizeof(*n));CHECK(n);n->kind=kind;n->source=source;s->live++;return n;
}
static int32_t native(void *v,uint32_t code,void *packed,size_t n) {
    State *s=v;s->native_calls++;CHECK(n==pc_jf_shader_argument_bytes(code));
    uint64_t *a=packed;
    if(code==74) {
        struct sm50_initialize_params *p=packed;CHECK(p->bytecode_size==16);
        CHECK(p->bytecode!=(void *)(s->ram+0x2000));CHECK(!memcmp(p->bytecode,"shader-fixture",14));
        if(s->init_error) { *p->error=new_native(s,3,NULL);p->ret=1;return 0; }
        *p->shader=new_native(s,1,p->bytecode);struct MTL_SHADER_REFLECTION *r=p->reflection;
        r->NumConstantBuffers=1;r->NumArguments=2;r->ArgumentTableQwords=3;p->ret=0;return 0;
    }
    if(code==75 || code==78 || code==80) {
        Native *o=(void *)(uintptr_t)a[0];CHECK(o);CHECK(o->kind==(code==75 ? 1U : code==78 ? 2U : 3U));
        if(code==75)CHECK(!memcmp(o->source,"shader-fixture",14));
        free(o);s->live--;return 0;
    }
    if(code==88) {
        struct sm50_get_arguments_info_params *p=packed;Native *o=p->shader;CHECK(o->kind==1);
        if(p->constant_buffers)memset(p->constant_buffers,0x12,16);
        if(p->arguments)memset(p->arguments,0x34,32);return 0;
    }
    if(code==79) {
        struct sm50_get_error_message_params *p=packed;Native *o=p->error;CHECK(o->kind==3);
        CHECK(p->buffer_size>=1);snprintf(p->buffer,p->buffer_size,"real compiler error");p->ret_size=strlen(p->buffer);return 0;
    }
    if(code==77) {
        static const unsigned char binary[5]={0x42,0x43,0xc0,0xde,42};
        struct sm50_get_compiled_bitcode_params *p=packed;Native *o=p->bitcode;CHECK(o->kind==2);
        p->data_out->Data=(void *)binary;p->data_out->Size=sizeof(binary);return 0;
    }
    if(code==76 || code==81 || code==82 || code==84 || code==85) {
        unsigned k=code==76 ? 0 : 1;Native *o=(void *)(uintptr_t)a[0];CHECK(o->kind==1);
        if(k) { Native *pair=(void *)(uintptr_t)a[1];CHECK(pair->kind==1); }
        CHECK(!strcmp((const char *)(uintptr_t)a[2+k],"main"));
        struct SM50_SHADER_COMPILATION_ARGUMENT_DATA *arg=(void *)(uintptr_t)a[1+k];
        if(arg) { CHECK(arg->type==SM50_SHADER_COMMON);
            struct SM50_SHADER_COMMON_DATA *common=(void *)arg;CHECK(common->metal_version==310);
            if(arg->next) { struct SM50_SHADER_IA_INPUT_LAYOUT_DATA *ia=arg->next;
                CHECK(ia->type==SM50_SHADER_IA_INPUT_LAYOUT && ia->num_elements==1);
                CHECK(ia->elements!=(void *)(s->ram+0x2600));CHECK(ia->elements[0].format==29);CHECK(!ia->next);
            }
        }
        *(void **)(uintptr_t)a[3+k]=new_native(s,2,NULL);a[5+k]=0;return 0;
    }
    CHECK(0);return -1;
}
static uint64_t get64(State *s,unsigned offset) { uint64_t n;memcpy(&n,s->ram+offset,8);return n; }
static void frame(State *s,const uint64_t *a,size_t n) { memcpy(s->ram+0x1000,a,n); }
static uint32_t call(PCJitFreeShaderBridge *b,State *s,uint32_t code) {
    PCJitFreeMetalGuestMemory m={s,access_mem,read_mem,write_mem};uint32_t st=123;
    CHECK(pc_jf_shader_call(b,code,0x1000,&m,&st)==0);return st;
}
static void init_frame(State *s) {
    uint64_t a[6]={0x2000,16,0x3000,0x3100,0x3200,0};
    memcpy(s->ram+0x2000,"shader-fixture\0\0",16);frame(s,a,sizeof(a));
}
int main(void) {
    State *s=calloc(1,sizeof(*s));CHECK(s);
    PCJitFreeMetalProvider p={s,native,NULL};PCJitFreeMetalSharedMemory mm={s,map,unmap};
    PCJitFreeShaderBridge *b=pc_jf_shader_create(&p,&mm),*peer=pc_jf_shader_create(&p,&mm);CHECK(b && peer);
    init_frame(s);CHECK(call(b,s,74)==0);uint64_t shader=get64(s,0x3000);CHECK(shader>>56==0x53);CHECK(s->live==1);
    CHECK(!get64(s,0x3200));memset(s->ram+0x2000,0xaa,16);
    uint64_t a[7]={shader,0x4000,0x4100};frame(s,a,24);CHECK(call(b,s,88)==0);
    CHECK(s->ram[0x4000]==0x12 && s->ram[0x411f]==0x34);
    CHECK(call(peer,s,88)==0xc0000008);a[0]=shader;a[1]=0x4000;a[2]=0x4008;frame(s,a,24);CHECK(call(b,s,88)==0xc0000005);
    struct SM50_SHADER_COMMON_DATA common={.next=(void *)0x2500,.type=SM50_SHADER_COMMON,.metal_version=310};
    struct SM50_SHADER_IA_INPUT_LAYOUT_DATA ia={.type=SM50_SHADER_IA_INPUT_LAYOUT,.num_elements=1,.elements=(void *)0x2600};
    struct SM50_IA_INPUT_ELEMENT element={.format=29};
    memcpy(s->ram+0x2400,&common,sizeof(common));memcpy(s->ram+0x2500,&ia,sizeof(ia));memcpy(s->ram+0x2600,&element,sizeof(element));
    memcpy(s->ram+0x2300,"main",5);
    a[0]=shader;a[1]=0x2400;a[2]=0x2300;a[3]=0x3300;a[4]=0x3400;a[5]=0;frame(s,a,48);CHECK(call(b,s,76)==0);
    uint64_t bitcode=get64(s,0x3300);CHECK(bitcode && bitcode!=shader);CHECK(s->live==2);
    a[0]=bitcode;a[1]=0x4200;frame(s,a,16);CHECK(call(b,s,77)==0);CHECK(s->maps==1);
    CHECK(get64(s,0x4200)==0x10000000 && get64(s,0x4208)==5);CHECK(((unsigned char *)s->mapped)[4]==42);
    CHECK(call(b,s,77)==0 && s->maps==1);
    a[0]=bitcode;frame(s,a,8);s->fail_unmap=1;CHECK(call(b,s,78)==0xc0000001);CHECK(s->live==2);
    s->fail_unmap=0;CHECK(call(b,s,78)==0);CHECK(s->unmaps==1 && s->live==1);CHECK(call(b,s,78)==0xc0000008);
    // Cyclic guest argument chains and overlapping publication are rejected before compilation.
    common.next=(void *)0x2400;memcpy(s->ram+0x2400,&common,sizeof(common));
    a[0]=shader;a[1]=0x2400;a[2]=0x2300;a[3]=0x3300;a[4]=0x3400;a[5]=0;frame(s,a,48);
    unsigned prior=s->native_calls;CHECK(call(b,s,76)==0xc000000d);CHECK(s->native_calls==prior);
    a[1]=0;a[4]=0x3300;frame(s,a,48);CHECK(call(b,s,76)==0xc0000005);
    for(unsigned code=81;code<=85;code++)if(code!=83) {
        a[0]=shader;a[1]=shader;a[2]=0;a[3]=0x2300;a[4]=0x3300;a[5]=0x3400;a[6]=0;frame(s,a,56);
        CHECK(call(b,s,code)==0);uint64_t bc=get64(s,0x3300);frame(s,&bc,8);CHECK(call(b,s,78)==0);
    }
    // Genuine compiler failure/error text carries a separate opaque handle.
    s->init_error=1;init_frame(s);CHECK(call(b,s,74)==0);CHECK(!get64(s,0x3000));CHECK(get64(s,0x1028)==1);
    uint64_t err=get64(s,0x3200);a[0]=err;a[1]=0x4400;a[2]=128;a[3]=0;frame(s,a,32);
    CHECK(call(b,s,79)==0);CHECK(!strcmp((char *)s->ram+0x4400,"real compiler error"));
    a[2]=0;frame(s,a,32);prior=s->native_calls;CHECK(call(b,s,79)==0xc000000d && s->native_calls==prior);
    frame(s,&err,8);CHECK(call(b,s,80)==0);CHECK(call(peer,s,80)==0xc0000008);
    // Permission and write failures cannot leak a native shader or publish a stale handle.
    s->init_error=0;init_frame(s);s->deny_write=0x3000;prior=s->native_calls;
    CHECK(call(b,s,74)==0xc0000005 && s->native_calls==prior);s->deny_write=0;
    init_frame(s);uint64_t before=get64(s,0x3000);s->fail_write=0x3200;
    PCJitFreeMetalGuestMemory memory={s,access_mem,read_mem,write_mem};uint32_t status;
    CHECK(pc_jf_shader_call(b,74,0x1000,&memory,&status)==7);CHECK(get64(s,0x3000)==before);CHECK(s->live==1);
    frame(s,&shader,8);CHECK(call(b,s,75)==0);CHECK(!s->live);
    // The real startup keeps >1023 shader objects alive. Qualify capacity,
    // failed reservations, handle reuse, and byte ownership together.
    uint64_t *handles=calloc(PC_JF_SHADER_OBJECT_LIMIT,sizeof(*handles));CHECK(handles);
    for(unsigned i=0;i<PC_JF_SHADER_OBJECT_LIMIT-1;i++) {
        init_frame(s);CHECK(!call(b,s,74));handles[i]=get64(s,0x3000);CHECK(handles[i]);
        if(i)CHECK(handles[i]!=handles[i-1]);
    }
    PCJitFreeShaderStats stats;pc_jf_shader_stats(b,&stats);
    CHECK(stats.capacity==PC_JF_SHADER_OBJECT_LIMIT && stats.live_objects==PC_JF_SHADER_OBJECT_LIMIT-1 &&
        stats.peak_objects==PC_JF_SHADER_OBJECT_LIMIT && stats.live_bytes==(PC_JF_SHADER_OBJECT_LIMIT-1)*16 && !stats.object_capacity_failures);
    init_frame(s);prior=s->native_calls;before=get64(s,0x3000);
    CHECK(call(b,s,74)==0xc000009a && s->native_calls==prior && get64(s,0x3000)==before);
    pc_jf_shader_stats(b,&stats);CHECK(stats.object_capacity_failures==1 && stats.live_objects==PC_JF_SHADER_OBJECT_LIMIT-1);
    uint64_t stale=handles[0];frame(s,&stale,8);CHECK(!call(b,s,75));
    init_frame(s);CHECK(!call(b,s,74));handles[0]=get64(s,0x3000);CHECK(handles[0]!=stale);
    frame(s,&stale,8);CHECK(call(b,s,75)==0xc0000008);
    for(unsigned i=0;i<PC_JF_SHADER_OBJECT_LIMIT-1;i++) { frame(s,&handles[i],8);CHECK(!call(b,s,75)); }
    free(handles);pc_jf_shader_stats(b,&stats);CHECK(!stats.live_objects && !stats.live_bytes && !s->live);
    CHECK(pc_jf_shader_destroy(&peer)==0);CHECK(pc_jf_shader_destroy(&b)==0);CHECK(!b && !peer);
    printf("{\"passed\":true,\"checks\":%u,\"nativeProvider\":\"instrumented ABI test double\",\"realShaderTranslationTested\":false}\n",checks);free(s);return 0;
}
