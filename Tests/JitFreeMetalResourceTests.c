// SPDX-License-Identifier: GPL-2.0-or-later
// Independent native ABI/ownership ledger. A mock submission is not GPU proof.
#include "JitFreeMetalBridge.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define BASE UINT64_C(0x63000000)
#define ARG (BASE+64)
#define DESC (BASE+512)
#define DATA (BASE+4096)
#define SENTINEL UINT64_C(0x123456789abcdef0)
#define COPY_ERROR 73
#define MEMORY_BYTES (2*1024*1024)
#define MAP_BASE UINT64_C(0x600000000)
typedef struct { uint64_t size,flags,cpu,gpu; } OriginalBuffer;
_Static_assert(sizeof(OriginalBuffer)==32,"independent AMD64 buffer size ABI");
_Static_assert(offsetof(OriginalBuffer,cpu)==16,"independent AMD64 buffer CPU address ABI");
typedef struct { unsigned refs,kind;uint64_t owner,value,event;void *data;size_t size; } Native;
typedef struct {
    unsigned char *bytes;Native objects[64];unsigned next;
    uint64_t deny_read,deny_write,fail_read,fail_write;
    unsigned factories,commits,signals,nil_factory,failed_factory,release_failures;
    unsigned expected_cleanup_failures,collision;
    PCJitFreeMetalBridge *bridge;PCJitFreeMetalGuestMemory memory;
    uint64_t array,devices[2],last_buffer,last_event;
    struct { uint64_t address;void *storage,*shadow;size_t length; } maps[64];
    unsigned copied;
    unsigned maps_created,maps_removed,map_failures,unmap_failures;
} Fixture;
static unsigned checks;
static void check(int ok,const char *why) {
    checks++;if(!ok){fprintf(stderr,"resource failed: %s\n",why);exit(1);}
}
static uint64_t word(const void *p){uint64_t v;memcpy(&v,p,8);return v;}
static uint64_t native(unsigned i){return UINT64_C(0x220000)+256*i;}
static unsigned index_of(uint64_t p) {
    check(p>=native(0) && p<native(64) && !(p&255),"only owned native identities");
    return (unsigned)((p-native(0))/256);
}
static int access(void *ctx,uint64_t a,size_t n,uint32_t permissions) {
    Fixture *f=ctx;
    if((permissions&PC_JF_METAL_READ) && f->deny_read>=a && f->deny_read-a<n)return 0;
    if((permissions&PC_JF_METAL_WRITE) && f->deny_write>=a && f->deny_write-a<n)return 0;
    if(a>=MAP_BASE) {
        for(unsigned i=0;i<64;i++)if(f->maps[i].storage && a>=f->maps[i].address &&
            n<=f->maps[i].length && a-f->maps[i].address<=f->maps[i].length-n)
            return permissions && !(permissions&~3U);
        return 0;
    }
    if(a<BASE || n>MEMORY_BYTES || a-BASE>MEMORY_BYTES-n)return 0;
    if((permissions&PC_JF_METAL_READ) && f->deny_read>=a && f->deny_read-a<n)return 0;
    if((permissions&PC_JF_METAL_WRITE) && f->deny_write>=a && f->deny_write-a<n)return 0;
    return 1;
}
static void *guest_pointer(Fixture *f,uint64_t a) {
    if(a<MAP_BASE)return f->bytes+a-BASE;
    for(unsigned i=0;i<64;i++)if(f->maps[i].storage && a>=f->maps[i].address &&
        a-f->maps[i].address<f->maps[i].length)
        return (unsigned char *)(f->copied?f->maps[i].shadow:f->maps[i].storage)+a-f->maps[i].address;
    return NULL;
}
static int32_t read_memory(void *ctx,uint64_t a,void *out,size_t n) {
    Fixture *f=ctx;if(!access(f,a,n,PC_JF_METAL_READ))return COPY_ERROR;
    if(f->fail_read==a){f->fail_read=0;return COPY_ERROR;}
    memcpy(out,guest_pointer(f,a),n);return 0;
}
static int32_t write_memory(void *ctx,uint64_t a,const void *in,size_t n) {
    Fixture *f=ctx;if(!access(f,a,n,PC_JF_METAL_WRITE))return COPY_ERROR;
    if(f->fail_write==a){f->fail_write=0;return COPY_ERROR;}
    memcpy(guest_pointer(f,a),in,n);return 0;
}
static uint32_t map_shared(void *ctx,void *storage,size_t length,uint64_t *address) {
    Fixture *f=ctx;
    if(f->map_failures){f->map_failures--;return 0xc000009aU;}
    for(unsigned i=0;i<64;i++)if(!f->maps[i].storage) {
        f->maps[i].address=MAP_BASE+(uint64_t)f->maps_created*64*1024*1024;
        f->maps[i].storage=storage;f->maps[i].length=length;
        if(f->copied){f->maps[i].shadow=calloc(1,length);check(f->maps[i].shadow!=NULL,"copied address space owns separate data");}
        *address=f->maps[i].address;f->maps_created++;return 0;
    }
    return 0xc000009aU;
}
static uint32_t unmap_shared(void *ctx,uint64_t address,size_t length) {
    Fixture *f=ctx;
    if(f->unmap_failures){f->unmap_failures--;return 0xc0000001U;}
    for(unsigned i=0;i<64;i++)if(f->maps[i].storage && f->maps[i].address==address && f->maps[i].length==length) {
        int live=0;
        for(unsigned j=0;j<64;j++)if(f->objects[j].data==f->maps[i].storage && f->objects[j].refs)live=1;
        check(live,"storage is still retained while guest mapping is removed");
        free(f->maps[i].shadow);f->maps[i].shadow=NULL;f->maps[i].storage=NULL;f->maps_removed++;return 0;
    }
    return 0xc000000dU;
}
static void release_native(Fixture *f,unsigned i) {
    Native *n=&f->objects[i];check(n->refs>0,"independent native reference never underflows");
    if(!--n->refs){
        if(n->event)release_native(f,index_of(n->event));
        free(n->data);n->data=NULL;n->event=0;
    }
}
static int32_t provider(void *ctx,uint32_t code,void *arguments,size_t bytes) {
    Fixture *f=ctx;uint64_t *a=arguments;
    size_t expected=(code==2 || code==9 || code==17 || code==18) ? 24 :
        (code==3 || code==11 || code==14 || code==15 || code==16) ? 16 : 8;
    check(bytes==expected,"independent native opcode argument ABI");
    if(code==4){f->objects[0].refs++;a[0]=native(0);return 0;}
    unsigned owner=index_of(a[0]);Native *o=&f->objects[owner];
    if(code==3){check(owner==0,"real array owner");a[1]=2;return 0;}
    if(code==2){check(owner==0 && a[1]<2,"bounded real device index");a[2]=native((unsigned)a[1]+1);return 0;}
    if(code<=1){
        if(!code)o->refs++;
        else {if(f->release_failures){f->release_failures--;return (int32_t)0xc0000001U;}release_native(f,owner);}
        return 0;
    }
    if(code==16){check(o->kind==15,"query only real event");a[1]=o->value;return 0;}
    if(code==17){
        unsigned event=index_of(a[1]);check(o->kind==11 && f->objects[event].kind==15,"real command/event objects");
        check(o->owner==f->objects[event].owner,"same genuine native device");
        check(!o->event,"one signal per mock command");
        o->event=a[1];f->objects[event].refs++;o->value=a[2];f->signals++;return 0;
    }
    if(code==12){
        check(o->kind==11,"only real command committed");f->commits++;
        if(o->event)f->objects[index_of(o->event)].value=o->value;
        return 0;
    }
    if(code==14){a[1]=4;return 0;}
    check(code==9 || code==11 || code==15 || code==18,"only reviewed factories");
    f->factories++;if(f->failed_factory)return (int32_t)0xc0000001U;
    unsigned output=code==9 || code==18 ? 2 : 1;
    if(f->nil_factory){a[output]=0;return 0;}
    unsigned i=f->collision ? index_of(f->last_buffer) : f->next++;
    check(i<64,"bounded independent provider allocations");Native *n=&f->objects[i];
    n->refs++;n->kind=code;n->owner=code==11 ? o->owner : a[0];
    if(code==15){n->value=7;f->last_event=native(i);}
    if(code==18){
        OriginalBuffer *b=(OriginalBuffer *)(uintptr_t)a[1];
        check(b->cpu==0 && b->gpu==0,"no guest pointer reaches native buffer allocation");
        check(b->size>0 && b->size<=64*1024*1024,"native buffer remains bounded");
        n->size=(size_t)b->size;
        if(!f->collision){check(!posix_memalign(&n->data,4096,n->size),"real aligned owned mock allocation");memset(n->data,0,n->size);}
        b->cpu=(b->flags&0x30)==0 ? (uint64_t)(uintptr_t)n->data : 0;
        b->gpu=UINT64_C(0xabcdef0000000000)+i*4096;f->last_buffer=native(i);
    }
    a[output]=native(i);return 0;
}
static uint32_t call(Fixture *f,unsigned code,uint64_t first,uint64_t second,uint64_t third,uint64_t *result) {
    uint64_t a[3]={first,second,third};memcpy(f->bytes+ARG-BASE,a,sizeof(a));uint32_t status=0;
    int32_t error=pc_jf_metal_call(f->bridge,PC_JF_METAL_MODULE_TOKEN,code,ARG,pc_jf_metal_argument_bytes(code),&f->memory,&status);
    check(!error || error==COPY_ERROR,"only explicit transport errors");
    if(result)*result=word(f->bytes+ARG-BASE+(code==4 ? 0 : pc_jf_metal_argument_bytes(code)==16 ? 8 : 16));
    return error ? (uint32_t)error : status;
}
static void init_mode(Fixture *f,int enabled,unsigned limit,int mapped) {
    memset(f,0,sizeof(*f));f->next=3;f->bytes=calloc(1,MEMORY_BYTES);check(f->bytes!=NULL,"guest storage allocated");
    f->memory=(PCJitFreeMetalGuestMemory){f,access,read_memory,write_memory};
    PCJitFreeMetalProvider p={f,provider,NULL};f->bridge=pc_jf_metal_create(&p,PC_JF_METAL_MODULE_TOKEN,limit);
    check(f->bridge!=NULL,"bridge allocated");check(pc_jf_metal_enable_command_submission(f->bridge),"command opt-in");
    if(mapped) {
        PCJitFreeMetalSharedMemory m={f,map_shared,unmap_shared};
        check(pc_jf_metal_bind_shared_memory(f->bridge,&m),"persistent guest mapping provider bound");
        check(!pc_jf_metal_bind_shared_memory(f->bridge,&m),"duplicate binding rejected");
        check(!pc_jf_metal_set_buffer_budget(f->bridge,0,4096),"zero budget rejected");
        check(!pc_jf_metal_set_buffer_budget(f->bridge,4097,8192),"unaligned budget rejected");
        check(!pc_jf_metal_set_buffer_budget(f->bridge,128*1024*1024,256*1024*1024),"oversized allocation bound rejected");
        check(pc_jf_metal_set_buffer_budget(f->bridge,64*1024*1024,256*1024*1024),"explicit larger budget");
    }
    if(enabled){
        check(pc_jf_metal_enable_producer_buffers(f->bridge),"producer opt-in");
        check(!pc_jf_metal_enable_producer_buffers(f->bridge),"duplicate producer opt-in rejected");
        check(pc_jf_metal_enable_shared_events(f->bridge),"event opt-in");
        check(!pc_jf_metal_enable_shared_events(f->bridge),"duplicate event opt-in rejected");
    }
    check(!call(f,4,0,0,SENTINEL,&f->array),"owned native device array");
    for(unsigned i=0;i<2 && i+2<=limit;i++)check(!call(f,2,f->array,i,SENTINEL,&f->devices[i]),"genuine device anchor");
}
static void init(Fixture *f,int enabled,unsigned limit) { init_mode(f,enabled,limit,0); }
static void finish(Fixture *f) {
    PCJitFreeMetalStats s;pc_jf_metal_destroy(f->bridge,&s);
    check(!s.native_references && !s.live_handles && !s.buffer_data_bytes &&
          s.cleanup_failures==f->expected_cleanup_failures,"complete tracked ownership and budget cleanup");
    for(unsigned i=0;i<64;i++)check(!f->objects[i].refs && !f->objects[i].data,"independent provider ledger empty");
    check(f->maps_created==f->maps_removed,"all guest mappings detached");
    free(f->bytes);
}
static OriginalBuffer valid(void){return (OriginalBuffer){65536,0x101,DATA,SENTINEL};}
static uint32_t create(Fixture *f,OriginalBuffer b,uint64_t *result) {
    memcpy(f->bytes+DESC-BASE,&b,sizeof(b));return call(f,18,f->devices[0],DESC,SENTINEL,result);
}
static uint64_t command(Fixture *f,unsigned device) {
    uint64_t queue=0,c=0;
    check(!call(f,9,f->devices[device],2,SENTINEL,&queue),"native queue factory");
    check(!call(f,11,queue,SENTINEL,0,&c),"native command factory");return c;
}
static void mapped_buffer_cases(void) {
    Fixture f;uint64_t buffer,result;OriginalBuffer b={65537,0,0,SENTINEL};
    init_mode(&f,1,32,1);
    check(!create(&f,b,&buffer),"shared buffer without source allocates guest storage");
    uint64_t address=word(f.bytes+DESC-BASE+16);unsigned index=index_of(f.last_buffer);
    check(address>=MAP_BASE && address!=buffer && address!=(uint64_t)(uintptr_t)f.objects[index].data,
          "guest address, opaque handle and native pointer are distinct");
    check(f.objects[index].size==81920 && f.maps_created==1,"page rounding charges genuine allocation");
    uint64_t value=UINT64_C(0xabcdef1234567890),observed=0;
    check(!write_memory(&f,address+8,&value,8) && word((char *)f.objects[index].data+8)==value,"guest CPU store directly reaches native buffer");
    value++;
    memcpy((char *)f.objects[index].data+16,&value,8);
    check(!read_memory(&f,address+16,&observed,8) && observed==value,"native completed write visible to guest without mirror upload");
    uint64_t c=command(&f,0);
    check(!call(&f,12,c,0,0,NULL),"mapped buffers do not require producer copies");
    PCJitFreeMetalStats stats;pc_jf_metal_stats(f.bridge,&stats);
    check(!stats.buffer_upload_calls && stats.buffer_data_bytes==81920,"direct mapping has zero copies and full byte accounting");
    check(!pc_jf_metal_set_buffer_budget(f.bridge,4096,4096),"live budgets immutable");
    check(!call(&f,0,buffer,0,0,NULL) && !call(&f,1,buffer,0,0,NULL) && !f.maps_removed,"extra guest retain preserves mapping");
    f.objects[index].refs++; // Independent simulated in-flight GPU resource lease.
    check(!call(&f,1,buffer,0,0,NULL) && !access(&f,address,1,1) && f.objects[index].refs==1 &&
          f.objects[index].data!=NULL,"guest release unmaps while in-flight owner preserves storage");
    release_native(&f,index);finish(&f);
    for(unsigned t=0;t<8;t++) {
        init_mode(&f,1,32,1);
        if(t==0)f.map_failures=1;if(t==1)f.fail_write=DESC+16;if(t==2)f.fail_write=ARG+16;
        if(t==3)f.deny_write=DESC+16;if(t==4)f.failed_factory=1;if(t==5)f.nil_factory=1;
        if(t==6)f.fail_read=DESC;if(t==7)f.release_failures=1; // mapping lease retain is not a release
        uint32_t expected=t==0 ? 0xc000009aU : t==1 || t==2 || t==6 ? COPY_ERROR :
                          t==3 ? 0xc0000005U : t==4 ? 0xc0000001U : 0;
        check(create(&f,b,&result)==expected,"mapped buffer failure propagated");
        if(t!=7)check(word(f.bytes+DESC-BASE+16)==0 && result==(t==5 ? 0 : SENTINEL),"failure never publishes stale guest/native mapping");
        if(t==7) {
            check(call(&f,1,result,0,0,NULL)==0xc0000001U && !f.maps_removed,"failed native release preserves mapping");
            check(!call(&f,1,result,0,0,NULL),"release can retry safely");
        }
        finish(&f);
    }
    init_mode(&f,1,32,1);check(!create(&f,b,&buffer),"unmap failure fixture");
    f.unmap_failures=1;index=index_of(f.last_buffer);
    check(call(&f,1,buffer,0,0,NULL)==0xc0000001U && f.objects[index].refs==1 && !f.maps_removed,
          "failed unmap retains independent native lease");
    check(!pc_jf_metal_detach_shared_memory(f.bridge),"teardown retries failed unmap before address-space destruction");finish(&f);
    init_mode(&f,1,32,1);b.size=32*1024*1024;
    for(unsigned i=0;i<8;i++)check(!create(&f,b,&buffer),"real 32 MiB buffers admitted within explicit total budget");
    check(create(&f,b,&result)==0xc000009aU && f.factories==8,"256 MiB aggregate bound enforced before native allocation");finish(&f);
}
static void explicit_update_cases(void) {
    Fixture f;uint64_t buffer=0;OriginalBuffer b=valid();init(&f,1,32);
    check(!create(&f,b,&buffer),"update fixture buffer");unsigned n=index_of(f.last_buffer);
    memset(f.bytes+DATA-BASE+4096,0x69,64);
    uint64_t a[4]={buffer,128,DATA+4096,64};memcpy(f.bytes+ARG-BASE,a,32);uint32_t status=0;
    check(!pc_jf_metal_call(f.bridge,PC_JF_METAL_MODULE_TOKEN,107,ARG,32,&f.memory,&status) && !status,"explicit update succeeds");
    check(!memcmp((char *)f.objects[n].data+128,f.bytes+DATA-BASE+4096,64),"explicit bytes reach native storage");
    check(!memcmp(f.bytes+DATA-BASE+128,f.bytes+DATA-BASE+4096,64),"explicit update survives producer upload");
    uint64_t c=command(&f,0);check(!call(&f,12,c,0,0,NULL),"updated producer commits");
    check(((unsigned char *)f.objects[n].data)[128]==0x69,"commit preserves explicit contents");
    a[1]=UINT64_MAX;memcpy(f.bytes+ARG-BASE,a,32);
    check(!pc_jf_metal_call(f.bridge,PC_JF_METAL_MODULE_TOKEN,107,ARG,32,&f.memory,&status) && status==0xc000000dU,"overflow offset rejected");
    a[1]=0;a[2]=DATA;a[3]=b.size+1;memcpy(f.bytes+ARG-BASE,a,32);
    check(!pc_jf_metal_call(f.bridge,PC_JF_METAL_MODULE_TOKEN,107,ARG,32,&f.memory,&status) && status==0xc000000dU,"oversize update rejected");
    a[3]=32;memcpy(f.bytes+ARG-BASE,a,32);f.deny_read=DATA;
    check(!pc_jf_metal_call(f.bridge,PC_JF_METAL_MODULE_TOKEN,107,ARG,32,&f.memory,&status) && status==0xc0000005U,"inaccessible source rejected");
    f.deny_read=0;f.fail_read=DATA;
    check(pc_jf_metal_call(f.bridge,PC_JF_METAL_MODULE_TOKEN,107,ARG,32,&f.memory,&status)==COPY_ERROR,"failed source copy propagated");
    check(!call(&f,1,buffer,0,0,NULL),"release explicit buffer");memcpy(f.bytes+ARG-BASE,a,32);
    check(!pc_jf_metal_call(f.bridge,PC_JF_METAL_MODULE_TOKEN,107,ARG,32,&f.memory,&status) && status==0xc0000008U,"stale update capability rejected");
    finish(&f);
}
static void copied_buffer_cases(void) {
    Fixture f;uint64_t buffer=0,other=0;init_mode(&f,1,32,1);f.copied=1;
    check(pc_jf_metal_enable_copied_buffers(f.bridge)==0,"copy mode immutable after calls");
    // A fresh address space binds the mode before any operation.
    finish(&f);memset(&f,0,sizeof(f));f.next=3;f.copied=1;f.bytes=calloc(1,MEMORY_BYTES);
    f.memory=(PCJitFreeMetalGuestMemory){&f,access,read_memory,write_memory};
    PCJitFreeMetalProvider provider_info={&f,provider,NULL};
    f.bridge=pc_jf_metal_create(&provider_info,PC_JF_METAL_MODULE_TOKEN,32);
    PCJitFreeMetalSharedMemory mapping={&f,map_shared,unmap_shared};
    check(pc_jf_metal_bind_shared_memory(f.bridge,&mapping) && pc_jf_metal_enable_copied_buffers(f.bridge),"copied mode explicitly bound");
    check(!pc_jf_metal_enable_copied_buffers(f.bridge),"duplicate copied mode rejected");
    check(pc_jf_metal_enable_producer_buffers(f.bridge) && pc_jf_metal_enable_command_submission(f.bridge),"copied producer setup");
    check(!call(&f,4,0,0,0,&f.array) && !call(&f,2,f.array,0,0,&f.devices[0]),"copied real device anchors");
    OriginalBuffer desc={256,0x100,0,SENTINEL};check(!create(&f,desc,&buffer),"copy-backed shared buffer creates");
    uint64_t address=word(f.bytes+DESC-BASE+16);unsigned native_index=index_of(f.last_buffer);
    PCJitFreeMetalBufferState states[32];size_t count=0;
    check(pc_jf_metal_buffer_states(f.bridge,states,32,&count)==0 && count==1 &&
        states[0].handle==buffer && states[0].mapping==address && !states[0].source && states[0].length==16384 && states[0].references==1,"inventory matches owned rounded buffer without native pointer");
    check(pc_jf_metal_buffer_states(f.bridge,NULL,0,&count)==0xc000009aU && count==1,"short inventory never publishes partial owners");
    uint64_t value=123,observed=0;
    check(!write_memory(&f,address,&value,8) && word(f.objects[native_index].data)==0,"CPU shadow does not alias native Metal data");
    uint64_t command_handle=command(&f,0);
    check(!call(&f,12,command_handle,0,0,NULL) && word(f.objects[native_index].data)==123,"commit synchronizes shadow into native data");
    value=456;memcpy(f.bytes+DATA-BASE,&value,8);
    uint64_t update[4]={buffer,8,DATA,8};memcpy(f.bytes+ARG-BASE,update,32);uint32_t status=0;
    check(!pc_jf_metal_call(f.bridge,PC_JF_METAL_MODULE_TOKEN,107,ARG,32,&f.memory,&status) && !status,"explicit copied update accepted");
    check(!read_memory(&f,address+8,&observed,8) && observed==456 && word((char *)f.objects[native_index].data+8)==456,"update keeps shadow and native allocation coherent");
    f.deny_write=address+8;value=789;memcpy(f.bytes+DATA-BASE,&value,8);
    check(!pc_jf_metal_call(f.bridge,PC_JF_METAL_MODULE_TOKEN,107,ARG,32,&f.memory,&status) && status==0xc0000005U && word((char *)f.objects[native_index].data+8)==456,"denied shadow output has no native update side effect");f.deny_write=0;
    check(!create(&f,desc,&other),"second owned copied buffer");uint64_t other_address=word(f.bytes+DESC-BASE+16);
    value=999;check(!write_memory(&f,address,&value,8),"new unsynchronized first shadow value");
    f.deny_read=other_address;command_handle=command(&f,0);
    check(call(&f,12,command_handle,0,0,NULL)==0xc0000005U && word(f.objects[native_index].data)==123,"complete upload closure preflight prevents partial writes");f.deny_read=0;
    check(!call(&f,12,command_handle,0,0,NULL) && word(f.objects[native_index].data)==999,"same uncommitted command can retry after preflight failure");
    check(!call(&f,0,buffer,0,0,NULL) && !call(&f,1,buffer,0,0,NULL) && f.maps_removed==0,"retain and non-final release keep copied storage");
    check(!call(&f,1,buffer,0,0,NULL) && f.maps_removed==1,"final release retires native mapping while storage is retained");
    check(!pc_jf_metal_buffer_states(f.bridge,states,32,&count) && count==1 && states[0].handle==other,"authoritative retirement removes only final owner");
    finish(&f);
}
int main(void) {
    copied_buffer_cases();
    explicit_update_cases();
    mapped_buffer_cases();
    Fixture f;uint64_t buffer=0,event=0,result=0;OriginalBuffer b=valid();
    init(&f,0,32);check(create(&f,b,&buffer)==0xc0000002U && buffer==SENTINEL,"default has no buffer fiction");
    check(call(&f,15,f.devices[0],SENTINEL,0,&event)==0xc0000002U,"events default disabled");finish(&f);
    init(&f,1,32);memset(f.bytes+DATA-BASE,0x5a,(size_t)b.size);
    check(!create(&f,b,&buffer) && buffer!=f.last_buffer && buffer!=SENTINEL,"real buffer gets opaque guest handle");
    unsigned native_buffer=index_of(f.last_buffer);
    check(word(f.bytes+DESC-BASE+16)==DATA && word(f.bytes+DESC-BASE+24)==UINT64_C(0xabcdef0000000000)+native_buffer*4096,"guest memory preserved and genuine GPU address published");
    check(!memcmp(f.objects[native_buffer].data,f.bytes+DATA-BASE,(size_t)b.size),"original producer bytes uploaded");
    uint64_t c=command(&f,0);memset(f.bytes+DATA-BASE,0xa5,(size_t)b.size);
    f.deny_read=DATA+4095;
    check(call(&f,12,c,0,0,NULL)==0xc0000005U && !f.commits,"stale guest storage stops native commit");
    f.deny_read=0;f.fail_read=DATA;
    check(call(&f,12,c,0,0,NULL)==COPY_ERROR && !f.commits,"upload transport error stops native commit");
    check(!call(&f,12,c,0,0,NULL) && f.commits==1,"correct upload permits exactly one genuine commit");
    check(!memcmp(f.objects[native_buffer].data,f.bytes+DATA-BASE,(size_t)b.size),"post-factory ring writes reach native storage");
    check(call(&f,12,c,0,0,NULL)==0xc000000dU && f.commits==1,"duplicate commit never enters provider");
    check(!call(&f,15,f.devices[0],SENTINEL,0,&event) && event!=f.last_event,"real event gets opaque handle");
    check(!call(&f,16,event,SENTINEL,0,&result) && result==7,"native current event value preserved");
    uint64_t wrong=command(&f,1),right=command(&f,0),signal=UINT64_C(0xfedcba9876543210);
    check(call(&f,17,wrong,event,signal,NULL)==0xc0000008U && !f.signals,"cross-device signal rejected");
    check(call(&f,17,c,event,signal,NULL)==0xc000000dU && !f.signals,"signal after commit rejected");
    check(!call(&f,17,right,event,signal,NULL) && f.signals==1,"genuine command encodes exact 64-bit signal");
    check(!call(&f,16,event,SENTINEL,0,&result) && result==7,"encoding does not fabricate completion");
    check(!call(&f,12,right,0,0,NULL),"provider processes signal on its genuine commit");
    check(!call(&f,16,event,SENTINEL,0,&result) && result==signal,"native post-commit value forwarded exactly");
    check(!call(&f,1,event,0,0,NULL),"event guest lease released with native command retaining it");
    check(call(&f,16,event,SENTINEL,0,&result)==0xc0000008U,"released guest event never revived");
    check(!pc_jf_metal_enable_shared_events(f.bridge) && !pc_jf_metal_enable_producer_buffers(f.bridge),"late feature mutation rejected");finish(&f);
    for(unsigned t=0;t<12;t++) {
        init(&f,1,32);OriginalBuffer bad=b;
        if(t==0)bad.size=0;if(t==1)bad.size=1024*1024+1;
        if(t==2)bad.flags=0x10;if(t==3)bad.flags=0x300;if(t==4)bad.flags=0x400;
        if(t==5)bad.cpu=0;if(t==6)bad.flags=0x20;if(t==7)bad.cpu=UINT64_MAX-8;
        if(t==8)bad.cpu=DESC;if(t==9)bad.cpu=ARG;if(t==10)f.deny_read=DATA;if(t==11)f.deny_write=DESC+24;
        uint32_t expected=t<2 ? 0xc000009aU : t<7 ? 0xc0000002U : t==7 || t>=10 ? 0xc0000005U : 0xc000000dU;
        check(create(&f,bad,&result)==expected && result==SENTINEL && !f.factories,"invalid descriptor/capability never enters native factory");finish(&f);
    }
    for(unsigned t=0;t<8;t++) {
        init(&f,1,32);
        if(t==0)f.fail_write=DESC+24;if(t==1 || t==2)f.fail_write=ARG+16;
        if(t==2){f.release_failures=1;f.expected_cleanup_failures=1;}
        if(t==3)f.fail_read=DATA;if(t==4)f.failed_factory=1;if(t==5)f.nil_factory=1;
        if(t==6)f.deny_write=ARG+16;if(t==7)f.deny_read=DESC;
        uint32_t expected=t<4 ? COPY_ERROR : t==4 ? 0xc0000001U : t==5 ? 0 : 0xc0000005U;
        check(create(&f,b,&result)==expected,"factory/read/publication failure preserves explicit status");
        check(result==(t==5 ? 0 : SENTINEL),"failure never publishes usable handle");
        check(word(f.bytes+DESC-BASE+16)==DATA,"native contents never leaks even on failure");
        if(t!=5)check(word(f.bytes+DESC-BASE+24)==SENTINEL,"failure preserves descriptor GPU output");finish(&f);
    }
    init(&f,1,32);b=valid();b.flags=0x220;b.cpu=0;
    check(!create(&f,b,&buffer) && word(f.bytes+DESC-BASE+16)==0,"real private buffer has no CPU pointer");finish(&f);
    init(&f,1,32);b=valid();check(!create(&f,b,&buffer),"first mutable identity created");f.collision=1;
    check(create(&f,b,&result)==0xc0000001U && result==SENTINEL,"mutable identity collision rolls back native lease");finish(&f);
    init(&f,1,3);check(create(&f,b,&result)==0xc000009aU && !f.factories,"object budget checked before native factory");finish(&f);
    init(&f,1,32);b.size=1024*1024;
    for(unsigned i=0;i<16;i++)check(!create(&f,b,&buffer),"live byte budget admitted within bound");
    check(create(&f,b,&buffer)==0xc000009aU && f.factories==16,"aggregate buffer storage bounded before native call");finish(&f);
    for(unsigned t=0;t<7;t++) {
        init(&f,1,32);
        if(t==0)f.deny_write=ARG+8;if(t==1)f.fail_write=ARG+8;
        if(t==2){f.fail_write=ARG+8;f.release_failures=1;f.expected_cleanup_failures=1;}
        if(t==3)f.failed_factory=1;if(t==4)f.nil_factory=1;
        uint64_t owner=t==5 ? f.array : t==6 ? UINT64_MAX : f.devices[0];
        uint32_t expected=t==0 ? 0xc0000005U : t<3 ? COPY_ERROR : t==3 ? 0xc0000001U : t==4 ? 0 : 0xc0000008U;
        check(call(&f,15,owner,SENTINEL,0,&event)==expected && event==(t==4 ? 0 : SENTINEL),"event permission/factory/nil/ownership boundaries");finish(&f);
    }
    check(!pc_jf_metal_enable_producer_buffers(NULL) && !pc_jf_metal_enable_shared_events(NULL),"null opt-in rejected");
    printf("{\"passed\":true,\"checks\":%u,\"scope\":\"Independent Metal buffer/event ABI, producer coherency and ownership; mock is not GPU/GTA proof\",\"gtaVTested\":false}\n",checks);
    return 0;
}
