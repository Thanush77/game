// SPDX-License-Identifier: GPL-2.0-or-later
// Deterministic host-only lifetime and marshalling tests. This mock does not
// execute Wine, Objective-C, Metal, a Windows graphics program or GTA.
#include "JitFreeMetalBridge.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define SUCCESS UINT32_C(0)
#define FAILED UINT32_C(0xc0000001)
#define UNSUPPORTED UINT32_C(0xc0000002)
#define INVALID_HANDLE UINT32_C(0xc0000008)
#define INVALID_PARAMETER UINT32_C(0xc000000d)
#define DENIED UINT32_C(0xc0000005)
#define RESOURCES UINT32_C(0xc000009a)
#define GUEST_BASE UINT64_C(0x40000000)
#define ARGUMENTS (GUEST_BASE+64)
#define ARRAY_BASE UINT64_C(0x10000000)
#define DEVICE_BASE UINT64_C(0x20000000)
#define QUEUE_BASE UINT64_C(0x30000000)
#define BUFFER_BASE UINT64_C(0x50000000)
#define TEXTURE_BASE UINT64_C(0x60000000)
#define ENCODER_BASE UINT64_C(0x70000000)
#define TEXTURE_INFO (GUEST_BASE+256)
#define PASS_INFO (GUEST_BASE+512)
#define COPY_ERROR 71

typedef struct {
    uint32_t array_refs[PC_JF_METAL_MAX_HANDLES], device_refs[2], calls[126], failures[126], skip_failures[126];
    uint32_t malformed_boolean;
    uint32_t queue_refs[128], buffer_refs[128], queue_capacity[128], queue_creations[128];
    uint32_t buffer_queue[128], buffer_committed[128];
    uint32_t next_queue, next_buffer, zero_queue, zero_buffer, status_value;
    uint64_t collision_queue, collision_buffer;
    uint32_t copy_array, zero_copy, zero_item;
    uint32_t texture_refs[128],encoder_refs[128],next_texture,next_encoder;
    uint32_t encoder_buffer[128],encoder_texture[128],encoder_ended[128],buffer_texture[128];
    uint8_t texture_clear[128][4],texture_pixels[128][64];
    uint32_t readbacks,readback_failures;
} Mock;
typedef struct {
    uint8_t bytes[2048];
    uint32_t accesses, reads, writes, deny_read, deny_write;
    uint32_t fail_reads, fail_writes;
} Guest;
typedef struct {
    Mock mock;
    Guest guest;
    PCJitFreeMetalGuestMemory memory;
    PCJitFreeMetalBridge *bridge;
} Environment;
static uint32_t tests;
static void check(const char *name, int passed) {
    if (!passed) { fprintf(stderr,"FAILED: %s\n",name); exit(1); }
    tests++;
}
static uint64_t word(const void *bytes, size_t offset) {
    uint64_t value; memcpy(&value,(const uint8_t *)bytes+offset,8); return value;
}
static void put(void *bytes, size_t offset, uint64_t value) {
    memcpy((uint8_t *)bytes+offset,&value,8);
}
static int array_index(uint64_t object) {
    if (object<ARRAY_BASE || object>=ARRAY_BASE+PC_JF_METAL_MAX_HANDLES*256 || (object-ARRAY_BASE)%256) return -1;
    return (int)((object-ARRAY_BASE)/256);
}
static int device_index(uint64_t object) {
    if (object<DEVICE_BASE || object>=DEVICE_BASE+2*256 || (object-DEVICE_BASE)%256) return -1;
    return (int)((object-DEVICE_BASE)/256);
}
static int queue_index(uint64_t object) {
    if (object<QUEUE_BASE || object>=QUEUE_BASE+128*256 || (object-QUEUE_BASE)%256) return -1;
    return (int)((object-QUEUE_BASE)/256);
}
static int buffer_index(uint64_t object) {
    if (object<BUFFER_BASE || object>=BUFFER_BASE+128*256 || (object-BUFFER_BASE)%256) return -1;
    return (int)((object-BUFFER_BASE)/256);
}
static int texture_index(uint64_t object) {
    if(object<TEXTURE_BASE || object>=TEXTURE_BASE+128*256 || (object-TEXTURE_BASE)%256)return -1;
    return (int)((object-TEXTURE_BASE)/256);
}
static int encoder_index(uint64_t object) {
    if(object<ENCODER_BASE || object>=ENCODER_BASE+128*256 || (object-ENCODER_BASE)%256)return -1;
    return (int)((object-ENCODER_BASE)/256);
}
static uint32_t *owned_reference(Mock *mock, uint64_t object) {
    int array=array_index(object), device=device_index(object);
    int queue=queue_index(object), buffer=buffer_index(object);
    int texture=texture_index(object),encoder=encoder_index(object);
    if (array>=0) return &mock->array_refs[array];
    if (device>=0) return &mock->device_refs[device];
    if (queue>=0) return &mock->queue_refs[queue];
    if (buffer>=0) return &mock->buffer_refs[buffer];
    if(texture>=0)return &mock->texture_refs[texture];
    if(encoder>=0)return &mock->encoder_refs[encoder];
    return NULL;
}
static uint64_t references(const Mock *mock) {
    uint64_t count=0;
    for (size_t i=0;i<PC_JF_METAL_MAX_HANDLES;i++) count+=mock->array_refs[i];
    for (size_t i=0;i<2;i++) count+=mock->device_refs[i];
    for (size_t i=0;i<128;i++) count+=mock->queue_refs[i]+mock->buffer_refs[i]+mock->texture_refs[i]+mock->encoder_refs[i];
    return count;
}
static uint32_t native_calls(const Mock *mock) {
    uint32_t count=0; for (size_t i=0;i<126;i++) count+=mock->calls[i]; return count;
}
static int array_alive(const Mock *mock) {
    for (size_t i=0;i<PC_JF_METAL_MAX_HANDLES;i++) if (mock->array_refs[i]) return 1;
    return 0;
}
static int32_t provider(void *context, uint32_t code, void *arguments, size_t bytes) {
    Mock *mock=context;
    assert((code<7 || code==9 || code==11 || code==12 || code==14 || code==21 || code==32 || code==33 ||
            (code>=49 && code<=52) || code==125) &&
           bytes==pc_jf_metal_argument_bytes(code));
    mock->calls[code]++;
    if (mock->skip_failures[code]) mock->skip_failures[code]--;
    else if (mock->failures[code]) { mock->failures[code]--; return (int32_t)FAILED; }
    if (code==4) {
        if (mock->zero_copy) { put(arguments,0,0); return 0; }
        assert(mock->copy_array<PC_JF_METAL_MAX_HANDLES);
        mock->array_refs[mock->copy_array]++;
        put(arguments,0,ARRAY_BASE+mock->copy_array*256); return 0;
    }
    uint64_t object=word(arguments,0);
    int array=array_index(object), device=device_index(object);
    int queue=queue_index(object), buffer=buffer_index(object);
    int texture=texture_index(object),encoder=encoder_index(object);
    // Opaque guest IDs must never reach the trusted native provider.
    assert(array>=0 || device>=0 || queue>=0 || buffer>=0 || texture>=0 || encoder>=0);
    if(code==5 || code==6 || (code>=49 && code<=52) || code==125) {
        assert(device>=0 && mock->device_refs[device]);
        uint64_t value=UINT64_C(0xf123456789abcdef);
        if(code>=49 && code<=52) {
            value=(code==49 ? word(arguments,8)==1008 : code==51 ? word(arguments,8)==4 : code==52);
            if(mock->malformed_boolean)value=2;
        }
        put(arguments,(code==49 || code==51) ? 16 : 8,value);
        return 0;
    }
    if (code==0 || code==1) {
        uint32_t *owned=owned_reference(mock,object);
        assert(owned);
        if (!code) {
            assert(*owned || (device>=0 && array_alive(mock)));
            (*owned)++;
        } else { assert(*owned); (*owned)--; }
        return 0;
    }
    if (code==9) {
        assert(device>=0 && mock->device_refs[device] && word(arguments,8)>=1 &&
               word(arguments,8)<=PC_JF_METAL_DXMT_COMMAND_BUFFERS);
        if (mock->zero_queue) { put(arguments,16,0); return 0; }
        if (mock->collision_queue) {
            uint32_t *owned=owned_reference(mock,mock->collision_queue); assert(owned && *owned);
            (*owned)++; put(arguments,16,mock->collision_queue); return 0;
        }
        assert(mock->next_queue<128);
        uint32_t index=mock->next_queue++;
        mock->queue_refs[index]=1; mock->queue_capacity[index]=(uint32_t)word(arguments,8);
        put(arguments,16,QUEUE_BASE+index*256); return 0;
    }
    if (code==11) {
        assert(queue>=0 && mock->queue_refs[queue]);
        unsigned live=0;
        for(unsigned i=0;i<mock->next_buffer;i++)
            if(mock->buffer_queue[i]==(unsigned)queue && mock->buffer_refs[i])live++;
        assert(live<mock->queue_capacity[queue]);
        if (mock->zero_buffer) { put(arguments,8,0); return 0; }
        mock->queue_creations[queue]++;
        if (mock->collision_buffer) {
            uint32_t *owned=owned_reference(mock,mock->collision_buffer); assert(owned && *owned);
            (*owned)++; put(arguments,8,mock->collision_buffer); return 0;
        }
        assert(mock->next_buffer<128);
        uint32_t index=mock->next_buffer++;
        mock->buffer_refs[index]=1; mock->buffer_queue[index]=(uint32_t)queue;
        put(arguments,8,BUFFER_BASE+index*256); return 0;
    }
    if (code==12 || code==14) {
        assert(buffer>=0 && mock->buffer_refs[buffer]);
        if (code==12) {
            // Repeated dispatch would violate Metal's commit contract.
            assert(!mock->buffer_committed[buffer]); mock->buffer_committed[buffer]=1;
            if(mock->buffer_texture[buffer]) {
                uint32_t t=mock->buffer_texture[buffer]-1;
                for(unsigned i=0;i<mock->next_encoder;i++)if(mock->encoder_buffer[i]==(unsigned)buffer)
                    assert(mock->encoder_ended[i]);
                for(unsigned i=0;i<16;i++)memcpy(mock->texture_pixels[t]+i*4,mock->texture_clear[t],4);
            }
        } else {
            assert(mock->buffer_committed[buffer]); put(arguments,8,mock->status_value);
        }
        return 0;
    }
    if(code==21) {
        assert(device>=0 && mock->device_refs[device]);
        PCJitFreeMetalTextureInfo *info=(void *)(uintptr_t)word(arguments,8);
        assert((uintptr_t)info!=TEXTURE_INFO && info->width==4 && info->height==4 && info->layout==0x04010102);
        assert(mock->next_texture<128);uint32_t t=mock->next_texture++;
        mock->texture_refs[t]=1;info->mach_port=0;info->gpu_resource_id=UINT64_C(0x12345678)+t;
        put(arguments,16,TEXTURE_BASE+t*256);return 0;
    }
    if(code==32) {
        assert(buffer>=0 && mock->buffer_refs[buffer] && !mock->buffer_committed[buffer]);
        PCJitFreeMetalRenderPassInfo *info=(void *)(uintptr_t)word(arguments,8);
        assert((uintptr_t)info!=PASS_INFO);
        int t=texture_index(info->colors[0].texture);
        assert(t>=0 && mock->texture_refs[t] && info->colors[0].load_action==2 && info->colors[0].store_action==1);
        for(unsigned i=1;i<8;i++)assert(!info->colors[i].texture && !info->colors[i].resolve_texture);
        assert(mock->next_encoder<128);uint32_t e=mock->next_encoder++;
        mock->encoder_refs[e]=1;mock->encoder_buffer[e]=(uint32_t)buffer;mock->encoder_texture[e]=(uint32_t)t;
        mock->buffer_texture[buffer]=(uint32_t)t+1;
        for(unsigned i=0;i<4;i++)mock->texture_clear[t][i]=(uint8_t)(info->colors[0].clear_color[i]*255.0+0.5);
        put(arguments,16,ENCODER_BASE+e*256);return 0;
    }
    if(code==33) {
        assert(encoder>=0 && mock->encoder_refs[encoder] && !mock->encoder_ended[encoder]);
        mock->encoder_ended[encoder]=1;return 0;
    }
    assert(array>=0 && mock->array_refs[array]);
    if (code==3) { put(arguments,8,2); return 0; }
    assert(code==2 && word(arguments,8)<2);
    put(arguments,16,mock->zero_item ? 0 : DEVICE_BASE+word(arguments,8)*256);
    return 0;
}
static int32_t read_texture(void *context,uint64_t native_texture,uint32_t width,uint32_t height,void *rgba,size_t bytes) {
    Mock *mock=context;int t=texture_index(native_texture);
    assert(t>=0 && mock->texture_refs[t] && width==4 && height==4 && bytes==64 && mock->status_value==4);
    int completed=0;
    for(unsigned i=0;i<mock->next_buffer;i++)if(mock->buffer_texture[i]==(unsigned)t+1 && mock->buffer_committed[i])completed=1;
    assert(completed);mock->readbacks++;
    if(mock->readback_failures) { mock->readback_failures--;return (int32_t)FAILED; }
    memcpy(rgba,mock->texture_pixels[t],bytes);return 0;
}
static int guest_access(void *context, uint64_t address, size_t bytes, uint32_t permission) {
    Guest *guest=context; guest->accesses++;
    if ((permission&PC_JF_METAL_READ) && guest->deny_read) return 0;
    if ((permission&PC_JF_METAL_WRITE) && guest->deny_write) return 0;
    return address>=GUEST_BASE && bytes<=sizeof(guest->bytes) &&
           address-GUEST_BASE<=sizeof(guest->bytes)-bytes;
}
static int32_t guest_read(void *context, uint64_t address, void *destination, size_t bytes) {
    Guest *guest=context; guest->reads++;
    if (guest->fail_reads) { guest->fail_reads--; return COPY_ERROR; }
    assert(address>=GUEST_BASE && address-GUEST_BASE+bytes<=sizeof(guest->bytes));
    memcpy(destination,guest->bytes+(address-GUEST_BASE),bytes); return 0;
}
static int32_t guest_write(void *context, uint64_t address, const void *source, size_t bytes) {
    Guest *guest=context; guest->writes++;
    if (guest->fail_writes) { guest->fail_writes--; return COPY_ERROR; }
    assert(address>=GUEST_BASE && address-GUEST_BASE+bytes<=sizeof(guest->bytes));
    memcpy(guest->bytes+(address-GUEST_BASE),source,bytes); return 0;
}
static void initialize(Environment *environment, uint32_t limit) {
    memset(environment,0,sizeof(*environment));
    environment->mock.status_value=4;
    const PCJitFreeMetalProvider native={&environment->mock,provider,read_texture};
    environment->memory=(PCJitFreeMetalGuestMemory){&environment->guest,guest_access,guest_read,guest_write};
    environment->bridge=pc_jf_metal_create(&native,PC_JF_METAL_MODULE_TOKEN,limit);
    assert(environment->bridge);
}
static int32_t call(Environment *environment, uint32_t code, uint64_t a, uint64_t b,
                     uint32_t *status) {
    memset(environment->guest.bytes+64,0,24);
    put(environment->guest.bytes,64,a); put(environment->guest.bytes,72,b);
    return pc_jf_metal_call(environment->bridge,PC_JF_METAL_MODULE_TOKEN,code,ARGUMENTS,
                            pc_jf_metal_argument_bytes(code),&environment->memory,status);
}
static uint64_t copy(Environment *environment) {
    uint32_t status; assert(!call(environment,4,0,0,&status) && !status);
    return word(environment->guest.bytes,64);
}
static uint64_t item(Environment *environment, uint64_t array, uint64_t index) {
    uint32_t status; assert(!call(environment,2,array,index,&status) && !status);
    return word(environment->guest.bytes,80);
}
static void enable_commands(Environment *environment) {
    assert(pc_jf_metal_enable_command_submission(environment->bridge)==1);
}
static uint64_t new_queue(Environment *environment, uint64_t device, uint64_t capacity) {
    uint32_t status; assert(!call(environment,9,device,capacity,&status) && !status);
    return word(environment->guest.bytes,80);
}
static uint64_t new_buffer(Environment *environment, uint64_t queue) {
    uint32_t status; assert(!call(environment,11,queue,0,&status) && !status);
    return word(environment->guest.bytes,72);
}
static void commit(Environment *environment, uint64_t buffer) {
    uint32_t status; assert(!call(environment,12,buffer,0,&status) && !status);
}
static void retain(Environment *environment, uint64_t object) {
    uint32_t status; assert(!call(environment,0,object,0,&status) && !status);
}
static void release(Environment *environment, uint64_t object) {
    uint32_t status; assert(!call(environment,1,object,0,&status) && !status);
}
static PCJitFreeMetalStats stats(Environment *environment) {
    PCJitFreeMetalStats result; pc_jf_metal_stats(environment->bridge,&result); return result;
}
static void finish(Environment *environment) {
    PCJitFreeMetalStats final;
    pc_jf_metal_destroy(environment->bridge,&final); environment->bridge=NULL;
    check("normal terminal cleanup releases every mock reference",
          !final.live_handles && !final.native_references && !references(&environment->mock) &&
          final.native_calls==native_calls(&environment->mock));
}
static void invalid_inputs(void) {
    Environment e; initialize(&e,8);
    PCJitFreeMetalProvider bad={0};
    check("reject missing provider",!pc_jf_metal_create(NULL,PC_JF_METAL_MODULE_TOKEN,8));
    check("reject missing provider call",!pc_jf_metal_create(&bad,PC_JF_METAL_MODULE_TOKEN,8));
    bad=(PCJitFreeMetalProvider){&e.mock,provider,NULL};
    check("reject null module token",!pc_jf_metal_create(&bad,0,8));
    check("reject zero capacity",!pc_jf_metal_create(&bad,PC_JF_METAL_MODULE_TOKEN,0));
    check("reject excessive capacity",!pc_jf_metal_create(&bad,PC_JF_METAL_MODULE_TOKEN,PC_JF_METAL_MAX_HANDLES+1));
    check("exact ABI sizes",pc_jf_metal_argument_bytes(0)==8 && pc_jf_metal_argument_bytes(1)==8 &&
          pc_jf_metal_argument_bytes(2)==24 && pc_jf_metal_argument_bytes(3)==16 &&
          pc_jf_metal_argument_bytes(4)==8 && pc_jf_metal_argument_bytes(7)==16 &&
          pc_jf_metal_argument_bytes(8)==40 && !pc_jf_metal_argument_bytes(UINT32_MAX));
    uint32_t status;
    check("reject null NT status",pc_jf_metal_call(e.bridge,PC_JF_METAL_MODULE_TOKEN,4,ARGUMENTS,8,&e.memory,NULL)==-1);
    check("reject missing callbacks",pc_jf_metal_call(e.bridge,PC_JF_METAL_MODULE_TOKEN,4,ARGUMENTS,8,NULL,&status)==-1);
    int32_t error=pc_jf_metal_call(e.bridge,PC_JF_METAL_MODULE_TOKEN+1,4,ARGUMENTS,8,&e.memory,&status);
    check("wrong module token never reaches memory or provider",!error && status==INVALID_HANDLE &&
          !e.guest.accesses && !native_calls(&e.mock));
    error=pc_jf_metal_call(e.bridge,PC_JF_METAL_MODULE_TOKEN,UINT32_MAX,ARGUMENTS,8,&e.memory,&status);
    check("unsupported table index fails before provider",!error && status==UNSUPPORTED && !native_calls(&e.mock));
    error=pc_jf_metal_call(e.bridge,PC_JF_METAL_MODULE_TOKEN,4,ARGUMENTS,16,&e.memory,&status);
    check("wrong packed size fails before copy",!error && status==INVALID_PARAMETER && !e.guest.reads);
    const uint64_t denied_addresses[]={0,UINT64_MAX-3,GUEST_BASE+sizeof(e.guest.bytes)-3,GUEST_BASE-1};
    for (size_t i=0;i<sizeof(denied_addresses)/sizeof(*denied_addresses);i++) {
        error=pc_jf_metal_call(e.bridge,PC_JF_METAL_MODULE_TOKEN,4,denied_addresses[i],8,&e.memory,&status);
        check("invalid guest range rejected before provider",!error && status==DENIED && !native_calls(&e.mock));
    }
    e.guest.deny_read=1; error=call(&e,4,0,0,&status);
    check("unreadable packed structure rejected",!error && status==DENIED && !native_calls(&e.mock));
    e.guest.deny_read=0; e.guest.deny_write=1; error=call(&e,4,0,0,&status);
    check("read-only output rejected before ownership",!error && status==DENIED && !native_calls(&e.mock));
    e.guest.deny_write=0; e.guest.fail_reads=1; error=call(&e,4,0,0,&status);
    check("read callback failure remains engine error",error==COPY_ERROR && !native_calls(&e.mock));
    error=call(&e,0,0,0,&status);
    check("null object rejected before retain",!error && status==INVALID_HANDLE && !native_calls(&e.mock));
    error=call(&e,1,ARRAY_BASE,0,&status);
    check("raw native address cannot act as guest handle",!error && status==INVALID_HANDLE && !native_calls(&e.mock));
    finish(&e);
}
static void identity_and_lifetime(void) {
    Environment e; initialize(&e,8);
    uint64_t array=copy(&e), duplicate=copy(&e), device=item(&e,array,0), again=item(&e,array,0);
    uint64_t different=item(&e,array,1);
    check("copy and array retrieval preserve object identity",array==duplicate && device==again && device!=different);
    check("guest handles contain no mock native addresses",array!=ARRAY_BASE && device!=DEVICE_BASE);
    PCJitFreeMetalStats current=stats(&e);
    check("duplicate retrieval adds no extra borrowed lease",current.live_handles==3 &&
          current.native_references==4 && e.mock.device_refs[0]==1 && e.mock.device_refs[1]==1);
    uint32_t status; uint32_t before=native_calls(&e.mock);
    int32_t error=call(&e,1,device,0,&status);
    check("borrowed release without retain fails",!error && status==INVALID_HANDLE && native_calls(&e.mock)==before);
    error=call(&e,3,device,0,&status);
    check("device cannot masquerade as array",!error && status==INVALID_HANDLE && native_calls(&e.mock)==before);
    error=call(&e,2,array,2,&status);
    check("out-of-range array index never reaches provider",!error && status==INVALID_PARAMETER && native_calls(&e.mock)==before);
    error=call(&e,2,array,UINT64_MAX,&status);
    check("overflowing array index never reaches provider",!error && status==INVALID_PARAMETER && native_calls(&e.mock)==before);
    error=call(&e,3,array,0,&status);
    check("count output uses real provider value",!error && !status && word(e.guest.bytes,72)==2);
    retain(&e,device); release(&e,array);
    current=stats(&e);
    check("one duplicate array reference keeps borrowed children",current.live_handles==3 && current.native_references==4);
    release(&e,array); current=stats(&e);
    check("explicit retain survives last parent release",current.live_handles==1 && current.native_references==2 && e.mock.device_refs[0]==2);
    error=call(&e,0,different,0,&status);
    check("unretained sibling becomes stale after parent dies",!error && status==INVALID_HANDLE);
    retain(&e,device); release(&e,device); release(&e,device);
    current=stats(&e);
    check("final explicit release also drops internal lease",!current.live_handles && !current.native_references);
    error=call(&e,0,device,0,&status);
    check("released device handle cannot revive",!error && status==INVALID_HANDLE);
    uint64_t replacement=copy(&e);
    check("reused storage receives a new opaque ID",replacement!=array);
    finish(&e);
}
static void multiple_parents(void) {
    Environment e; initialize(&e,PC_JF_METAL_MAX_HANDLES);
    // The production registry can exceed the minimal fixture's lifetime-call
    // cap. Keep that independent diagnostic cap in its dedicated test below.
    check("large ownership fixture enables long-lived DXMT queue mode",pc_jf_metal_enable_dxmt_queues(e.bridge));
    uint64_t first=copy(&e), device=item(&e,first,0);
    // Exercise every owner bitmap word, including slots beyond the old128 limit.
    enum { PARENTS=PC_JF_METAL_MAX_HANDLES-2 };
    uint64_t parents[PARENTS]; parents[0]=first;
    for (uint32_t i=1;i<PARENTS;i++) { e.mock.copy_array=i; parents[i]=copy(&e); }
    check("all requested owners remain represented beyond old capacity",stats(&e).live_handles==PARENTS+1 &&
        stats(&e).peak_handles==PARENTS+1 && stats(&e).handle_capacity==PC_JF_METAL_MAX_HANDLES &&
        !stats(&e).handle_capacity_failures && stats(&e).registry_storage_bytes>PC_JF_METAL_MAX_HANDLES);
    uint64_t last_device=item(&e,parents[PARENTS-1],0);
    check("same device shares identity across distinct parent arrays",device==last_device);
    release(&e,parents[0]);
    uint32_t status; int32_t error=call(&e,0,device,0,&status);
    check("second owner bitmap keeps borrowed device usable",!error && !status);
    release(&e,device);
    for (uint32_t i=1;i<PARENTS-1;i++) release(&e,parents[i]);
    release(&e,parents[PARENTS-1]);
    error=call(&e,0,device,0,&status);
    check("device retires only after its final distinct parent",!error && status==INVALID_HANDLE);
    finish(&e);
    Environment one, two; initialize(&one,4); initialize(&two,4);
    uint64_t owned=copy(&one), other=copy(&two);
    check("bridge instances use distinct handle identities",owned!=other);
    error=call(&two,0,owned,0,&status);
    check("foreign bridge handle rejected",!error && status==INVALID_HANDLE && !two.mock.calls[0]);
    finish(&one); finish(&two);
}
static void rollback_and_provider_errors(void) {
    Environment e; initialize(&e,8); uint32_t status;
    e.mock.failures[4]=1;
    int32_t error=call(&e,4,0,0,&status);
    check("copy provider error propagates without guest write",!error && status==FAILED && !e.guest.writes && !references(&e.mock));
    e.mock.failures[3]=1; error=call(&e,4,0,0,&status);
    check("initial count failure rolls copied ownership back",!error && status==FAILED && !references(&e.mock) && !stats(&e).live_handles);
    e.guest.fail_writes=1; error=call(&e,4,0,0,&status);
    check("failed copy output rolls owned array back",error==COPY_ERROR && !references(&e.mock) && !stats(&e).live_handles);
    uint64_t array=copy(&e);
    e.guest.fail_writes=1; error=call(&e,4,0,0,&status);
    check("failed duplicate copy output preserves prior owner",error==COPY_ERROR && e.mock.array_refs[0]==1 && stats(&e).live_handles==1);
    e.guest.fail_writes=1; error=call(&e,2,array,0,&status);
    check("failed device output rolls new internal lease back",error==COPY_ERROR && !e.mock.device_refs[0] && stats(&e).live_handles==1);
    uint64_t device=item(&e,array,0);
    e.guest.fail_writes=1; error=call(&e,2,array,0,&status);
    check("failed duplicate device output preserves existing anchor",error==COPY_ERROR && e.mock.device_refs[0]==1 && stats(&e).live_handles==2);
    e.mock.copy_array=1; uint64_t second=copy(&e);
    e.guest.fail_writes=1; error=call(&e,2,second,0,&status);
    check("new-parent output fault is reported as engine error",error==COPY_ERROR);
    release(&e,array);
    error=call(&e,0,device,0,&status);
    check("failed new-parent output creates no hidden surviving anchor",!error && status==INVALID_HANDLE);
    e.mock.failures[2]=1; error=call(&e,2,second,0,&status);
    check("array-item provider error creates no object handle",!error && status==FAILED && !e.mock.device_refs[0]);
    e.mock.failures[0]=1; error=call(&e,2,second,0,&status);
    check("borrowed lease retain error creates no object handle",!error && status==FAILED && !e.mock.device_refs[0]);
    device=item(&e,second,1);
    e.mock.failures[0]=1; error=call(&e,0,device,0,&status);
    check("guest retain provider failure adds no ownership",!error && status==FAILED && e.mock.device_refs[1]==1);
    retain(&e,device); e.mock.failures[1]=1; error=call(&e,1,device,0,&status);
    check("guest release provider failure preserves retryable reference",!error && status==FAILED && e.mock.device_refs[1]==2);
    release(&e,device);
    e.mock.failures[3]=1; error=call(&e,3,second,0,&status);
    check("count provider error writes no output",!error && status==FAILED && !word(e.guest.bytes,72));
    e.mock.zero_item=1; error=call(&e,2,second,0,&status);
    check("null native array item is a real failure",!error && status==FAILED);
    e.mock.zero_item=0; e.mock.zero_copy=1; error=call(&e,4,0,0,&status);
    check("null native device array is a real failure",!error && status==FAILED);
    finish(&e);
    initialize(&e,4); e.mock.failures[3]=1; e.mock.failures[1]=1;
    error=call(&e,4,0,0,&status);
    check("count failure plus rollback failure retains terminal ownership",!error && status==FAILED &&
          stats(&e).native_references==1 && stats(&e).cleanup_failures==1 && e.mock.array_refs[0]==1);
    finish(&e);
    initialize(&e,4); e.guest.fail_writes=1; e.mock.failures[1]=1;
    error=call(&e,4,0,0,&status);
    check("copy output fault plus rollback failure remains tracked",error==COPY_ERROR &&
          stats(&e).native_references==1 && stats(&e).cleanup_failures==1 && e.mock.array_refs[0]==1);
    finish(&e);
}
static void limits_and_cleanup_failures(void) {
    Environment e; initialize(&e,1); uint64_t array=copy(&e); uint32_t status;
    uint32_t before=native_calls(&e.mock);
    int32_t error=call(&e,2,array,0,&status);
    check("handle capacity rejects before native item lookup",!error && status==RESOURCES && native_calls(&e.mock)==before);
    check("registry exhaustion is independently counted",stats(&e).handle_capacity==1 &&
        stats(&e).peak_handles==1 && stats(&e).handle_capacity_failures==1);
    release(&e,array); finish(&e);
    initialize(&e,4); assert(pc_jf_metal_enable_dxmt_queues(e.bridge));array=copy(&e);
    for (uint32_t i=1;i<PC_JF_METAL_MAX_REFERENCES;i++) retain(&e,array);
    before=native_calls(&e.mock); error=call(&e,0,array,0,&status);
    check("guest retain ownership cap rejects before provider",!error && status==RESOURCES && native_calls(&e.mock)==before);
    check("reference rejection records its independent bound",stats(&e).reference_limit==PC_JF_METAL_MAX_REFERENCES && stats(&e).reference_limit_failures==1);
    e.mock.failures[1]=1; error=call(&e,4,0,0,&status);
    check("failed over-cap duplicate-copy rollback is counted",!error && status==RESOURCES &&
          stats(&e).cleanup_failures==1 && stats(&e).native_references==PC_JF_METAL_MAX_REFERENCES+1 && e.mock.array_refs[0]==PC_JF_METAL_MAX_REFERENCES+1);
    finish(&e); // Terminal cleanup must retry the hidden over-cap reference.
    initialize(&e,4); assert(pc_jf_metal_enable_dxmt_queues(e.bridge));array=copy(&e);
    for (uint32_t i=1;i<PC_JF_METAL_MAX_REFERENCES;i++) retain(&e,array);
    e.mock.failures[1]=1; error=call(&e,4,0,0,&status);
    assert(!error && status==RESOURCES);
    e.mock.skip_failures[1]=PC_JF_METAL_MAX_REFERENCES; e.mock.failures[1]=1;
    for (uint32_t i=1;i<PC_JF_METAL_MAX_REFERENCES;i++) release(&e,array);
    error=call(&e,1,array,0,&status);
    check("final guest array release hides failed pending cleanup",!error && status==FAILED &&
          !stats(&e).live_handles && stats(&e).native_references==1);
    uint64_t newer=copy(&e);
    check("hidden pending array cannot revive retired identity",newer!=array);
    error=call(&e,0,array,0,&status);
    check("stale pending-array handle remains invalid",!error && status==INVALID_HANDLE);
    finish(&e);
    initialize(&e,4); array=copy(&e); uint64_t device=item(&e,array,0);
    e.mock.failures[1]=2; error=call(&e,1,array,0,&status);
    check("failed public release does not falsely retire parent",!error && status==FAILED && stats(&e).live_handles==2);
    error=call(&e,1,array,0,&status);
    check("second failed release remains retryable",!error && status==FAILED);
    release(&e,array); error=call(&e,0,device,0,&status);
    check("successful retry invalidates borrowed child",!error && status==INVALID_HANDLE);
    finish(&e);
    initialize(&e,4); array=copy(&e); device=item(&e,array,0);
    e.mock.skip_failures[1]=1; e.mock.failures[1]=1;
    error=call(&e,1,array,0,&status);
    check("failed borrowed-lease cleanup hides dead guest identity",!error && status==FAILED &&
          !stats(&e).live_handles && stats(&e).native_references==1);
    newer=copy(&e); uint64_t new_device=item(&e,newer,0);
    check("new parent cannot revive a failed-cleanup device handle",new_device!=device);
    error=call(&e,0,device,0,&status);
    check("stale failed-cleanup device handle remains invalid",!error && status==INVALID_HANDLE);
    finish(&e);
    initialize(&e,4); array=copy(&e); device=item(&e,array,0);
    retain(&e,device); e.mock.failures[1]=100;
    PCJitFreeMetalStats final; pc_jf_metal_destroy(e.bridge,&final); e.bridge=NULL;
    check("terminal failed releases are reported without false cleanup success",
          !final.live_handles && final.cleanup_count==3 && final.cleanup_failures==3 &&
          final.native_references==3 && references(&e.mock)==3 &&
          final.native_calls==native_calls(&e.mock));
    initialize(&e,4);
    for (uint32_t i=0;i<PC_JF_METAL_MAX_GUEST_CALLS;i++) {
        error=call(&e,99,0,0,&status); assert(!error && status==UNSUPPORTED);
    }
    error=call(&e,4,0,0,&status);
    check("guest operation budget prevents native calls",!error && status==RESOURCES && !native_calls(&e.mock));
    finish(&e);
}
static void command_opt_in_and_validation(void) {
    Environment e; initialize(&e,12); uint32_t status;
    const uint32_t codes[]={9,11,12,14};
    check("command ABI sizes match reviewed original structs",
          pc_jf_metal_argument_bytes(9)==24 && pc_jf_metal_argument_bytes(11)==16 &&
          pc_jf_metal_argument_bytes(12)==8 && pc_jf_metal_argument_bytes(14)==16 &&
          pc_jf_metal_argument_bytes(10)==8 && !pc_jf_metal_argument_bytes(13));
    check("null bridge cannot enable command submission",!pc_jf_metal_enable_command_submission(NULL));
    for (size_t i=0;i<sizeof(codes)/sizeof(*codes);i++) {
        int32_t error=call(&e,codes[i],0,0,&status);
        check("commands require explicit opt in before guest execution",!error && status==UNSUPPORTED &&
              !e.guest.accesses && !native_calls(&e.mock));
    }
    check("opt in after a rejected guest call remains prohibited",!pc_jf_metal_enable_command_submission(e.bridge));
    finish(&e);
    initialize(&e,12); enable_commands(&e);
    check("second opt in is rejected before any guest calls",!pc_jf_metal_enable_command_submission(e.bridge));
    uint64_t array=copy(&e), device=item(&e,array,0), queue=new_queue(&e,device,2);
    uint64_t buffer=new_buffer(&e,queue);
    const uint64_t wrong_kinds[][2]={
        {9,array},{9,queue},{9,buffer},{11,array},{11,device},{11,buffer},
        {12,array},{12,device},{12,queue},{14,array},{14,device},{14,queue}
    };
    uint32_t before=native_calls(&e.mock);
    for (size_t i=0;i<sizeof(wrong_kinds)/sizeof(*wrong_kinds);i++) {
        int32_t error=call(&e,(uint32_t)wrong_kinds[i][0],wrong_kinds[i][1],1,&status);
        check("wrong command object kind never reaches trusted provider",
              !error && status==INVALID_HANDLE && native_calls(&e.mock)==before);
    }
    for (size_t i=0;i<sizeof(codes)/sizeof(*codes);i++) {
        uint32_t accesses=e.guest.accesses;
        int32_t error=pc_jf_metal_call(e.bridge,PC_JF_METAL_MODULE_TOKEN+1,codes[i],ARGUMENTS,
                                      pc_jf_metal_argument_bytes(codes[i]),&e.memory,&status);
        check("command token mismatch rejects before access or native dispatch",!error &&
              status==INVALID_HANDLE && e.guest.accesses==accesses && native_calls(&e.mock)==before);
        uint32_t reads=e.guest.reads;
        error=pc_jf_metal_call(e.bridge,PC_JF_METAL_MODULE_TOKEN,codes[i],ARGUMENTS,
                              pc_jf_metal_argument_bytes(codes[i])+8,&e.memory,&status);
        check("command wrong packed size rejects before guest read",!error &&
              status==INVALID_PARAMETER && e.guest.reads==reads && native_calls(&e.mock)==before);
        error=pc_jf_metal_call(e.bridge,PC_JF_METAL_MODULE_TOKEN,codes[i],UINT64_MAX-7,
                              pc_jf_metal_argument_bytes(codes[i]),&e.memory,&status);
        check("command overflowing guest range never reaches provider",!error &&
              status==DENIED && native_calls(&e.mock)==before);
        e.guest.deny_read=1; error=call(&e,codes[i],buffer,1,&status); e.guest.deny_read=0;
        check("command unreadable arguments reject before provider",!error &&
              status==DENIED && native_calls(&e.mock)==before);
        e.guest.fail_reads=1; error=call(&e,codes[i],buffer,1,&status);
        check("command guest read failures remain engine errors",error==COPY_ERROR && native_calls(&e.mock)==before);
        if (codes[i]!=12) {
            e.guest.deny_write=1; error=call(&e,codes[i],buffer,1,&status); e.guest.deny_write=0;
            check("command readonly output rejects before provider",!error &&
                  status==DENIED && native_calls(&e.mock)==before);
        }
    }
    int32_t error=call(&e,14,buffer,0,&status);
    check("status before successful commit is rejected",!error && status && native_calls(&e.mock)==before);
    e.guest.deny_write=1; error=call(&e,12,buffer,0,&status); e.guest.deny_write=0;
    check("commit requires readable arguments but has no guest output",!error && !status && e.mock.calls[12]==1);
    before=native_calls(&e.mock); error=call(&e,12,buffer,0,&status);
    check("second commit never reaches native Metal",!error && status && native_calls(&e.mock)==before);
    for (uint32_t value=0;value<=5;value++) {
        e.mock.status_value=value; error=call(&e,14,buffer,UINT64_MAX,&status);
        check("all six real status values including error propagate unchanged",!error && !status &&
              word(e.guest.bytes,72)==value && stats(&e).last_command_buffer_status==value);
    }
    before=stats(&e).status_calls; e.mock.status_value=6;
    error=call(&e,14,buffer,UINT64_MAX,&status);
    check("invalid native status is failure with unchanged guest output",!error && status==FAILED &&
          word(e.guest.bytes,72)==UINT64_MAX && stats(&e).status_calls==before);
    finish(&e);
}
static void enumeration_counts_remain_exact(void) {
    Environment e; initialize(&e,8); uint32_t status;
    uint64_t array=copy(&e);
    assert(!call(&e,3,array,0,&status) && !status);
    uint64_t device=item(&e,array,0), again=item(&e,array,0);
    assert(device==again); retain(&e,device); release(&e,device); release(&e,array);
    PCJitFreeMetalStats current=stats(&e);
    check("enumeration-only workload retains original exact guest and native counts",
          current.total_calls==7 && current.native_calls==10 && current.copy_calls==1 &&
          current.array_count_calls==1 && current.array_item_calls==2 && current.retain_calls==1 &&
          current.release_calls==2 && !current.provider_failures && !current.cleanup_failures &&
          !current.native_references && !current.live_handles);
    check("default enumeration makes no queue or command-buffer operations",
          !current.queue_create_calls && !current.command_buffer_calls && !current.commit_calls &&
          !current.status_calls && !current.queue_budget_failures && !e.mock.calls[9] &&
          !e.mock.calls[11] && !e.mock.calls[12] && !e.mock.calls[14]);
    finish(&e);
}
static void command_ownership(void) {
    Environment e; initialize(&e,12); enable_commands(&e);
    uint64_t array=copy(&e), device=item(&e,array,0), queue=new_queue(&e,device,1);
    uint64_t buffer=new_buffer(&e,queue);
    PCJitFreeMetalStats current=stats(&e);
    check("queue and provider-retained command buffer each transfer one owned reference",
          current.live_handles==4 && current.native_references==4 && references(&e.mock)==4 &&
          e.mock.queue_refs[0]==1 && e.mock.buffer_refs[0]==1 && e.mock.calls[0]==1);
    check("queue and buffer opaque handles never contain native pointers",
          queue!=QUEUE_BASE && buffer!=BUFFER_BASE && queue!=buffer);
    retain(&e,queue); release(&e,queue);
    check("queue retains use original ownership operations",e.mock.queue_refs[0]==1);
    retain(&e,buffer); release(&e,buffer);
    check("buffer retains use original ownership operations",e.mock.buffer_refs[0]==1);
    release(&e,array); release(&e,queue);
    current=stats(&e);
    check("command buffer lease survives guest queue and array destruction",
          current.live_handles==1 && current.native_references==1 && e.mock.buffer_refs[0]==1 &&
          !e.mock.queue_refs[0] && !e.mock.device_refs[0]);
    uint32_t status, before=native_calls(&e.mock);
    int32_t error=call(&e,11,queue,0,&status);
    check("released queue handle stays invalid while buffer survives",!error &&
          status==INVALID_HANDLE && native_calls(&e.mock)==before);
    commit(&e,buffer); error=call(&e,14,buffer,0,&status);
    check("buffer commits and polls after all guest parents disappear",!error && !status && word(e.guest.bytes,72)==4);
    release(&e,buffer); error=call(&e,12,buffer,0,&status);
    check("one guest buffer release disposes transferred provider ownership",!error && status==INVALID_HANDLE &&
          !stats(&e).native_references && !references(&e.mock));
    finish(&e);
    Environment other; initialize(&e,8); initialize(&other,8); enable_commands(&e); enable_commands(&other);
    array=copy(&e); device=item(&e,array,0); queue=new_queue(&e,device,1);
    uint64_t other_array=copy(&other), other_device=item(&other,other_array,0);
    uint64_t other_queue=new_queue(&other,other_device,1);
    before=native_calls(&other.mock); error=call(&other,11,queue,0,&status);
    check("foreign queue capability never resolves in another bridge",queue!=other_queue &&
          !error && status==INVALID_HANDLE && native_calls(&other.mock)==before);
    finish(&e); finish(&other);
}
static void command_provider_errors_and_rollback(void) {
    Environment e; initialize(&e,16); enable_commands(&e); uint32_t status;
    uint64_t array=copy(&e), device=item(&e,array,0);
    uint32_t before=e.guest.writes;
    e.mock.failures[9]=1; int32_t error=call(&e,9,device,1,&status);
    check("queue provider failure transfers no ownership or output",!error && status==FAILED &&
          e.guest.writes==before && !e.mock.queue_refs[0] && !stats(&e).queue_create_calls);
    e.mock.zero_queue=1; error=call(&e,9,device,1,&status); e.mock.zero_queue=0;
    check("null native queue cannot become successful guest handle",!error && status==FAILED &&
          !e.mock.queue_refs[0] && !stats(&e).queue_create_calls);
    e.guest.fail_writes=1; error=call(&e,9,device,1,&status);
    check("queue output fault rolls transferred reference back",error==COPY_ERROR &&
          !e.mock.queue_refs[0] && stats(&e).live_handles==2 && stats(&e).queue_create_calls==1);
    uint64_t queue=new_queue(&e,device,3); before=e.guest.writes;
    e.mock.failures[11]=1; error=call(&e,11,queue,0,&status);
    check("buffer provider failure preserves queue lifetime quota",!error && status==FAILED &&
          e.guest.writes==before && !e.mock.queue_creations[1] && !stats(&e).command_buffer_calls);
    e.mock.zero_buffer=1; error=call(&e,11,queue,0,&status); e.mock.zero_buffer=0;
    check("null native buffer transfers no ownership or lifetime quota",!error && status==FAILED &&
          !e.mock.queue_creations[1] && !stats(&e).command_buffer_calls);
    e.guest.fail_writes=1; error=call(&e,11,queue,0,&status);
    check("buffer output fault releases provider lease but consumes creation quota",error==COPY_ERROR &&
          !e.mock.buffer_refs[0] && e.mock.queue_creations[1]==1 &&
          stats(&e).command_buffer_calls==1 && stats(&e).live_handles==3);
    uint64_t buffer=new_buffer(&e,queue); before=e.mock.calls[12];
    e.mock.failures[12]=1; error=call(&e,12,buffer,0,&status);
    check("failed commit propagates provider failure and consumes commit marker",!error && status==FAILED &&
          e.mock.calls[12]==before+1 && !stats(&e).commit_calls);
    before=native_calls(&e.mock); error=call(&e,12,buffer,0,&status);
    check("failed commit cannot be retried into native Metal",!error && status && native_calls(&e.mock)==before);
    error=call(&e,14,buffer,0,&status);
    check("status cannot conceal failed commit",!error && status && native_calls(&e.mock)==before);
    uint64_t successful=new_buffer(&e,queue); commit(&e,successful);
    before=e.guest.writes; e.mock.failures[14]=1; error=call(&e,14,successful,UINT64_MAX,&status);
    check("status provider failure writes no false completion",!error && status==FAILED &&
          e.guest.writes==before && word(e.guest.bytes,72)==UINT64_MAX && !stats(&e).status_calls);
    e.guest.fail_writes=1; error=call(&e,14,successful,0,&status);
    check("status output fault remains guest engine error after valid native status",error==COPY_ERROR &&
          stats(&e).status_calls==1 && stats(&e).last_command_buffer_status==4);
    e.mock.failures[0]=1; error=call(&e,0,successful,0,&status);
    check("buffer retain failure adds no native ownership",!error && status==FAILED && e.mock.buffer_refs[2]==1);
    e.mock.failures[1]=1; error=call(&e,1,successful,0,&status);
    check("buffer release failure preserves retryable initial ownership",!error && status==FAILED && e.mock.buffer_refs[2]==1);
    release(&e,successful); finish(&e);
    initialize(&e,3); enable_commands(&e); array=copy(&e); device=item(&e,array,0);
    e.guest.fail_writes=1; e.mock.failures[1]=1; error=call(&e,9,device,1,&status);
    check("queue rollback release failure remains tracked for terminal cleanup",error==COPY_ERROR &&
          e.mock.queue_refs[0]==1 && stats(&e).native_references==3 && stats(&e).cleanup_failures==1 &&
          stats(&e).live_handles==2);
    before=native_calls(&e.mock); error=call(&e,0,device+1,0,&status);
    check("unpublished queue identity cannot be guessed after failed rollback",!error &&
          status==INVALID_HANDLE && native_calls(&e.mock)==before);
    error=call(&e,9,device,1,&status);
    check("hidden failed-cleanup queue still consumes native ownership capacity",!error &&
          status==RESOURCES && native_calls(&e.mock)==before);
    finish(&e);
    initialize(&e,4); enable_commands(&e); array=copy(&e); device=item(&e,array,0); queue=new_queue(&e,device,2);
    e.guest.fail_writes=1; e.mock.failures[1]=1; error=call(&e,11,queue,0,&status);
    check("buffer rollback release failure remains tracked for terminal cleanup",error==COPY_ERROR &&
          e.mock.buffer_refs[0]==1 && stats(&e).native_references==4 && stats(&e).cleanup_failures==1 &&
          stats(&e).live_handles==3);
    before=native_calls(&e.mock); error=call(&e,0,queue+1,0,&status);
    check("unpublished buffer identity cannot be guessed after failed rollback",!error &&
          status==INVALID_HANDLE && native_calls(&e.mock)==before);
    error=call(&e,11,queue,0,&status);
    check("hidden failed-cleanup buffer prevents excess native object allocation",!error &&
          status==RESOURCES && native_calls(&e.mock)==before && e.mock.queue_creations[0]==1);
    finish(&e);
}
static void command_identity_collisions(void) {
    Environment e; initialize(&e,16); enable_commands(&e); uint32_t status;
    uint64_t array=copy(&e), device=item(&e,array,0);
    e.mock.collision_queue=ARRAY_BASE; int32_t error=call(&e,9,device,1,&status);
    check("queue result of wrong native kind rolls back transferred extra reference",!error && status==FAILED &&
          e.mock.array_refs[0]==1 && stats(&e).live_handles==2 && stats(&e).native_references==2);
    e.mock.collision_queue=0; uint64_t queue=new_queue(&e,device,4);
    e.mock.collision_queue=QUEUE_BASE; error=call(&e,9,device,1,&status);
    check("existing queue identity cannot be returned as newly created queue",!error && status==FAILED &&
          e.mock.queue_refs[0]==1 && stats(&e).live_handles==3);
    e.mock.collision_queue=0; e.mock.collision_buffer=QUEUE_BASE; error=call(&e,11,queue,0,&status);
    check("buffer result of native queue kind rolls back extra ownership",!error && status==FAILED &&
          e.mock.queue_refs[0]==1 && stats(&e).live_handles==3);
    e.mock.collision_buffer=0; uint64_t buffer=new_buffer(&e,queue); commit(&e,buffer);
    e.mock.collision_buffer=BUFFER_BASE; error=call(&e,11,queue,0,&status);
    check("buffer identity collision cannot reset existing commit state",!error && status==FAILED &&
          e.mock.buffer_refs[0]==1 && stats(&e).live_handles==4);
    uint32_t before=native_calls(&e.mock); error=call(&e,12,buffer,0,&status);
    check("original committed buffer stays committed after result collision",!error && status && native_calls(&e.mock)==before);
    e.mock.failures[1]=1; error=call(&e,11,queue,0,&status);
    check("collision rollback failure preserves hidden native reference",!error && status==FAILED &&
          e.mock.buffer_refs[0]==2 && stats(&e).native_references==5 && stats(&e).cleanup_failures==1);
    finish(&e);
}
static void command_budgets_and_cleanup(void) {
    Environment e; initialize(&e,16); enable_commands(&e); uint32_t status;
    uint64_t array=copy(&e), device=item(&e,array,0);
    const uint64_t capacities[]={0,PC_JF_METAL_MAX_COMMAND_BUFFERS+1,UINT64_MAX};
    uint32_t before=native_calls(&e.mock);
    for (size_t i=0;i<sizeof(capacities)/sizeof(*capacities);i++) {
        int32_t error=call(&e,9,device,capacities[i],&status);
        check("invalid queue capacity rejects before native allocation",!error && status &&
              native_calls(&e.mock)==before && stats(&e).queue_budget_failures==i+1);
    }
    uint64_t queue=new_queue(&e,device,2), buffer=new_buffer(&e,queue);
    release(&e,buffer); buffer=new_buffer(&e,queue); release(&e,buffer);
    before=native_calls(&e.mock); int32_t error=call(&e,11,queue,0,&status);
    check("released buffers never recycle conservative lifetime capacity",!error && status==RESOURCES &&
          native_calls(&e.mock)==before && e.mock.queue_creations[0]==2 && stats(&e).queue_budget_failures==4);
    release(&e,queue); queue=new_queue(&e,device,1); e.guest.fail_writes=1; error=call(&e,11,queue,0,&status);
    assert(error==COPY_ERROR); before=native_calls(&e.mock); error=call(&e,11,queue,0,&status);
    check("rolled-back real buffer also exhausts queue lifetime quota",!error && status==RESOURCES &&
          native_calls(&e.mock)==before && !e.mock.buffer_refs[2]);
    finish(&e);
    initialize(&e,12); enable_commands(&e); array=copy(&e); device=item(&e,array,0);
    queue=new_queue(&e,device,PC_JF_METAL_MAX_COMMAND_BUFFERS);
    for (uint32_t i=0;i<PC_JF_METAL_MAX_COMMAND_BUFFERS;i++) { buffer=new_buffer(&e,queue); release(&e,buffer); }
    before=native_calls(&e.mock); error=call(&e,11,queue,0,&status);
    check("maximum accepted queue capacity has exact creation bound",!error && status==RESOURCES &&
          native_calls(&e.mock)==before && stats(&e).command_buffer_calls==PC_JF_METAL_MAX_COMMAND_BUFFERS);
    finish(&e);
    initialize(&e,12); enable_commands(&e); array=copy(&e); device=item(&e,array,0);
    queue=new_queue(&e,device,1); buffer=new_buffer(&e,queue); commit(&e,buffer);
    e.mock.failures[14]=1; error=call(&e,14,buffer,0,&status); assert(!error && status==FAILED);
    e.guest.fail_writes=1; error=call(&e,14,buffer,0,&status); assert(error==COPY_ERROR);
    for (uint32_t i=2;i<PC_JF_METAL_MAX_STATUS_POLLS;i++) {
        error=call(&e,14,buffer,0,&status); assert(!error && !status);
    }
    before=native_calls(&e.mock); error=call(&e,14,buffer,0,&status);
    check("per-buffer polling bound includes provider and output failures",!error && status==RESOURCES &&
          native_calls(&e.mock)==before && e.mock.calls[14]==PC_JF_METAL_MAX_STATUS_POLLS &&
          stats(&e).status_calls==PC_JF_METAL_MAX_STATUS_POLLS-1 && stats(&e).queue_budget_failures==1);
    finish(&e);
    initialize(&e,2); enable_commands(&e); array=copy(&e); device=item(&e,array,0);
    before=native_calls(&e.mock); error=call(&e,9,device,1,&status);
    check("full bridge refuses queue before native ownership transfer",!error && status==RESOURCES && native_calls(&e.mock)==before);
    finish(&e);
    initialize(&e,3); enable_commands(&e); array=copy(&e); device=item(&e,array,0); queue=new_queue(&e,device,1);
    before=native_calls(&e.mock); error=call(&e,11,queue,0,&status);
    check("full bridge refuses command buffer before native creation",!error && status==RESOURCES && native_calls(&e.mock)==before);
    finish(&e);
    initialize(&e,8); assert(pc_jf_metal_enable_dxmt_queues(e.bridge));array=copy(&e); device=item(&e,array,0);
    queue=new_queue(&e,device,1); buffer=new_buffer(&e,queue);
    for (uint32_t i=1;i<PC_JF_METAL_MAX_REFERENCES;i++) retain(&e,buffer);
    before=native_calls(&e.mock); error=call(&e,0,buffer,0,&status);
    check("owned command buffer observes the guest reference limit",!error && status==RESOURCES &&
          native_calls(&e.mock)==before && e.mock.buffer_refs[0]==PC_JF_METAL_MAX_REFERENCES);
    finish(&e);
    initialize(&e,8); enable_commands(&e); array=copy(&e); device=item(&e,array,0);
    queue=new_queue(&e,device,1); buffer=new_buffer(&e,queue); retain(&e,buffer);
    e.mock.failures[1]=100; PCJitFreeMetalStats final; pc_jf_metal_destroy(e.bridge,&final); e.bridge=NULL;
    check("terminal queue and buffer release failures never claim cleanup success",
          !final.live_handles && final.native_references==5 && final.cleanup_count==5 &&
          final.cleanup_failures==5 && references(&e.mock)==5 && final.native_calls==native_calls(&e.mock));
}
typedef struct { uint64_t array,device,queue,command,texture; } ClearObjects;
static void texture_descriptor(Environment *e) {
    PCJitFreeMetalTextureInfo info={.pixel_format=70,.width=4,.height=4,.depth=1,.array_length=1,.layout=0x04010102};
    memcpy(e->guest.bytes+256,&info,sizeof(info));
}
static void pass_descriptor(Environment *e,uint64_t texture) {
    PCJitFreeMetalRenderPassInfo info={0};
    info.colors[0].texture=texture;info.colors[0].load_action=2;info.colors[0].store_action=1;
    info.colors[0].clear_color[0]=1;info.colors[0].clear_color[3]=1;
    info.default_raster_sample_count=1;info.render_target_width=4;info.render_target_height=4;
    memcpy(e->guest.bytes+512,&info,sizeof(info));
}
static ClearObjects clear_objects(Environment *e) {
    initialize(e,16);assert(pc_jf_metal_enable_clear_rendering(e->bridge));
    ClearObjects o={0};o.array=copy(e);o.device=item(e,o.array,0);
    o.queue=new_queue(e,o.device,2);o.command=new_buffer(e,o.queue);
    texture_descriptor(e);uint32_t status;
    assert(!call(e,21,o.device,TEXTURE_INFO,&status) && !status);
    o.texture=word(e->guest.bytes,80);pass_descriptor(e,o.texture);return o;
}
static uint64_t clear_encoder(Environment *e,const ClearObjects *o) {
    uint32_t status;assert(!call(e,32,o->command,PASS_INFO,&status) && !status);
    return word(e->guest.bytes,80);
}
static void clear_descriptor_boundaries(void) {
    Environment e;initialize(&e,8);uint32_t status;
    check("clear opt-in also enables commands and is one-shot",pc_jf_metal_enable_clear_rendering(e.bridge) &&
        !pc_jf_metal_enable_clear_rendering(e.bridge) && !pc_jf_metal_enable_command_submission(e.bridge));
    check("clear exact descriptor and parameter sizes",sizeof(PCJitFreeMetalTextureInfo)==48 &&
        sizeof(PCJitFreeMetalRenderPassInfo)==664 && pc_jf_metal_argument_bytes(21)==24 &&
        pc_jf_metal_argument_bytes(32)==24 && pc_jf_metal_argument_bytes(33)==8 && pc_jf_metal_argument_bytes(18)==24);
    for(unsigned i=0;i<2;i++) {
        const uint32_t codes[]={18,15};int32_t error=call(&e,codes[i],0,0,&status);
        check("clear opt-in does not grant buffers or events",!error && status==UNSUPPORTED && !native_calls(&e.mock));
    }
    finish(&e);initialize(&e,8);enable_commands(&e);
    for(unsigned i=0;i<3;i++) {
        const uint32_t codes[]={21,32,33};int32_t error=call(&e,codes[i],0,0,&status);
        check("command opt-in does not grant rendering",!error && status==UNSUPPORTED && !native_calls(&e.mock));
    }
    finish(&e);ClearObjects o=clear_objects(&e);uint32_t before=native_calls(&e.mock);
    const uint64_t addresses[]={0,UINT64_MAX-8,GUEST_BASE+sizeof(e.guest.bytes)-32};
    for(unsigned i=0;i<3;i++) {
        int32_t error=call(&e,21,o.device,addresses[i],&status);
        check("nested texture descriptor span rejects before native access",!error && status==DENIED && native_calls(&e.mock)==before);
    }
    int32_t error=call(&e,21,o.device,ARGUMENTS,&status);
    check("descriptor and outer arguments cannot alias",!error && status==INVALID_PARAMETER && native_calls(&e.mock)==before);
    const unsigned offsets[]={0,4,8,12,16,20,24,32,36,40};
    for(unsigned i=0;i<sizeof(offsets)/sizeof(*offsets);i++) {
        texture_descriptor(&e);uint32_t invalid=offsets[i]==4 || offsets[i]==8 ? 257 : 0xffffffffU;
        memcpy(e.guest.bytes+256+offsets[i],&invalid,4);
        error=call(&e,21,o.device,TEXTURE_INFO,&status);
        check("unsupported texture fields cannot reach native Metal",!error && status==INVALID_PARAMETER && native_calls(&e.mock)==before);
    }
    texture_descriptor(&e);error=call(&e,21,o.command,TEXTURE_INFO,&status);
    check("command cannot masquerade as texture device",!error && status==INVALID_HANDLE && native_calls(&e.mock)==before);
    pass_descriptor(&e,TEXTURE_BASE);error=call(&e,32,o.command,PASS_INFO,&status);
    check("raw native attachment rejected before native encoder",!error && status==INVALID_HANDLE && native_calls(&e.mock)==before);
    pass_descriptor(&e,o.queue);error=call(&e,32,o.command,PASS_INFO,&status);
    check("wrong-kind attachment rejected before native encoder",!error && status==INVALID_HANDLE && native_calls(&e.mock)==before);
    const unsigned pass_offsets[]={8,12,56,72,576,608,644,648,656};
    for(unsigned i=0;i<sizeof(pass_offsets)/sizeof(*pass_offsets);i++) {
        pass_descriptor(&e,o.texture);uint32_t invalid=99;
        memcpy(e.guest.bytes+512+pass_offsets[i],&invalid,4);
        error=call(&e,32,o.command,PASS_INFO,&status);
        check("extra attachment resolve or invalid dimensions reject before native encoding",!error && status==INVALID_PARAMETER && native_calls(&e.mock)==before);
    }
    pass_descriptor(&e,o.texture);uint64_t nan=UINT64_C(0x7ff8000000000000);memcpy(e.guest.bytes+512+24,&nan,8);
    error=call(&e,32,o.command,PASS_INFO,&status);
    check("non-finite clear values rejected before native encoding",!error && status==INVALID_PARAMETER && native_calls(&e.mock)==before);
    pass_descriptor(&e,o.texture);uint64_t encoder=clear_encoder(&e,&o);before=native_calls(&e.mock);
    error=call(&e,12,o.command,0,&status);
    check("commit with open encoder never reaches Metal",!error && status==INVALID_PARAMETER && native_calls(&e.mock)==before);
    error=call(&e,1,encoder,0,&status);
    check("open encoder release preserves tracked ownership",!error && status==INVALID_PARAMETER && native_calls(&e.mock)==before);
    error=call(&e,33,o.texture,0,&status);
    check("texture cannot masquerade as encoder",!error && status==INVALID_HANDLE && native_calls(&e.mock)==before);
    assert(!call(&e,33,encoder,0,&status) && !status);before=native_calls(&e.mock);
    error=call(&e,33,encoder,0,&status);
    check("second endEncoding never reaches native Metal",!error && status==INVALID_PARAMETER && native_calls(&e.mock)==before);
    error=call(&e,32,o.command,PASS_INFO,&status);
    check("a clear command buffer cannot create a second encoder",!error && status==INVALID_PARAMETER && native_calls(&e.mock)==before);
    finish(&e);
}
static void clear_completion_and_rollback(void) {
    Environment e;ClearObjects o=clear_objects(&e);uint32_t status;uint8_t rgba[64];PCJitFreeMetalClearSnapshot snapshot;
    uint64_t encoder=clear_encoder(&e,&o);
    check("no snapshot is fabricated before completion",pc_jf_metal_clear_snapshot(e.bridge,o.texture,rgba,sizeof(rgba),&snapshot)==INVALID_HANDLE);
    assert(!call(&e,33,encoder,0,&status) && !status);release(&e,encoder);
    release(&e,o.texture);release(&e,o.array);release(&e,o.queue);
    check("early guest releases preserve command and texture leases",e.mock.texture_refs[0]==1 && e.mock.buffer_refs[0]==1);
    commit(&e,o.command);e.mock.status_value=3;
    assert(!call(&e,14,o.command,0,&status) && !status);
    check("scheduled status does not trigger CPU inspection",!e.mock.readbacks &&
        pc_jf_metal_clear_snapshot(e.bridge,o.texture,rgba,sizeof(rgba),&snapshot)==INVALID_HANDLE);
    e.mock.status_value=4;assert(!call(&e,14,o.command,0,&status) && !status);
    check("completion captures checked native texture before last lease release",e.mock.readbacks==1 &&
        !e.mock.texture_refs[0] && !pc_jf_metal_clear_snapshot(e.bridge,o.texture,rgba,sizeof(rgba),&snapshot) &&
        snapshot.texture_handle==o.texture && snapshot.width==4 && snapshot.height==4 && snapshot.rgba_bytes==64);
    int exact=1;for(unsigned i=0;i<16;i++)if(rgba[i*4]!=255 || rgba[i*4+1] || rgba[i*4+2] || rgba[i*4+3]!=255)exact=0;
    check("snapshot contains mock submitted clear data",exact);
    check("snapshot query rejects foreign opaque identity and wrong copy size",
        pc_jf_metal_clear_snapshot(e.bridge,TEXTURE_BASE,rgba,64,&snapshot)==INVALID_HANDLE &&
        pc_jf_metal_clear_snapshot(e.bridge,o.texture,rgba,63,&snapshot)==INVALID_PARAMETER);
    assert(!call(&e,14,o.command,0,&status) && !status);release(&e,o.command);
    check("completed snapshot survives all guest releases without repeated inspection",e.mock.readbacks==1 &&
        !stats(&e).native_references && !stats(&e).live_handles &&
        !pc_jf_metal_clear_snapshot(e.bridge,o.texture,NULL,0,&snapshot));finish(&e);
    o=clear_objects(&e);texture_descriptor(&e);e.guest.fail_writes=1;
    int32_t error=call(&e,21,o.device,TEXTURE_INFO,&status);
    check("texture output fault rolls native factory ownership back",error==COPY_ERROR && !e.mock.texture_refs[1] &&
        stats(&e).native_references==5);finish(&e);
    o=clear_objects(&e);e.guest.fail_writes=1;error=call(&e,32,o.command,PASS_INFO,&status);
    check("encoder output fault ends native encoder and releases dependency leases",error==COPY_ERROR &&
        !e.mock.encoder_refs[0] && e.mock.encoder_ended[0] && e.mock.texture_refs[0]==1 && e.mock.buffer_refs[0]==1);
    uint32_t before=native_calls(&e.mock);error=call(&e,12,o.command,0,&status);
    check("rolled-back native pass cannot be committed",!error && status==INVALID_PARAMETER && native_calls(&e.mock)==before);finish(&e);
    o=clear_objects(&e);e.mock.failures[32]=1;error=call(&e,32,o.command,PASS_INFO,&status);
    check("encoder provider failure rolls both retained dependencies back",!error && status==FAILED &&
        e.mock.texture_refs[0]==1 && e.mock.buffer_refs[0]==1 && !e.mock.next_encoder && stats(&e).native_references==5);
    before=native_calls(&e.mock);error=call(&e,32,o.command,PASS_INFO,&status);
    check("failed native encoder dispatch cannot be retried",!error && status==INVALID_PARAMETER && native_calls(&e.mock)==before);
    error=call(&e,12,o.command,0,&status);
    check("failed native encoder dispatch cannot commit a partial pass",!error && status==INVALID_PARAMETER && native_calls(&e.mock)==before);finish(&e);
    o=clear_objects(&e);encoder=clear_encoder(&e,&o);assert(!call(&e,33,encoder,0,&status) && !status);commit(&e,o.command);
    e.mock.status_value=5;assert(!call(&e,14,o.command,0,&status) && !status);
    check("native command error never produces a clear snapshot",!e.mock.readbacks &&
        pc_jf_metal_clear_snapshot(e.bridge,o.texture,rgba,64,&snapshot)==INVALID_HANDLE);finish(&e);
    o=clear_objects(&e);encoder=clear_encoder(&e,&o);assert(!call(&e,33,encoder,0,&status) && !status);commit(&e,o.command);
    e.mock.readback_failures=1;assert(!call(&e,14,o.command,0,&status) && !status);
    check("failed native inspection preserves genuine completion and reports missing pixels",word(e.guest.bytes,72)==4 &&
        stats(&e).clear_readback_failures==1 && pc_jf_metal_clear_snapshot(e.bridge,o.texture,rgba,64,&snapshot)==FAILED);
    assert(!call(&e,14,o.command,0,&status) && !status);
    check("failed diagnostic is not retried without bound",e.mock.readbacks==1);finish(&e);
    o=clear_objects(&e);(void)clear_encoder(&e,&o);finish(&e);
    check("terminal cleanup ends an abandoned native encoder",e.mock.encoder_ended[0] && !references(&e.mock));
}
static void device_properties(void) {
    const uint32_t codes[]={5,6,49,50,51,52,125};
    Environment e;initialize(&e,8);uint32_t status;
    check("null bridge cannot enable device properties",!pc_jf_metal_enable_device_properties(NULL));
    for(unsigned i=0;i<7;i++) {
        int32_t error=call(&e,codes[i],DEVICE_BASE,0,&status);
        check("device properties stay closed without opt-in",!error && status==UNSUPPORTED && !native_calls(&e.mock));
    }
    check("late device opt-in cannot revive a used bridge",!pc_jf_metal_enable_device_properties(e.bridge));
    finish(&e);initialize(&e,8);
    check("device opt-in is independent and one-shot",pc_jf_metal_enable_device_properties(e.bridge) &&
        !pc_jf_metal_enable_device_properties(e.bridge));
    uint64_t array=copy(&e),device=item(&e,array,0);
    for(unsigned i=0;i<7;i++) {
        unsigned code=codes[i],offset=(code==49 || code==51) ? 80 : 72;
        uint64_t input=code==49 ? 1008 : code==51 ? 4 : 0;
        int32_t error=call(&e,code,device,input,&status);
        uint64_t expected=code==50 ? 0 : code>=49 && code<=52 ? 1 : UINT64_C(0xf123456789abcdef);
        check("genuine scalar result preserves full ABI width",!error && !status && word(e.guest.bytes,offset)==expected);
        uint32_t before=native_calls(&e.mock);
        error=call(&e,code,array,input,&status);
        check("array cannot masquerade as device",!error && status==INVALID_HANDLE && native_calls(&e.mock)==before);
        error=call(&e,code,DEVICE_BASE,input,&status);
        check("native device pointer cannot act as guest handle",!error && status==INVALID_HANDLE && native_calls(&e.mock)==before);
        e.guest.deny_write=1;error=call(&e,code,device,input,&status);e.guest.deny_write=0;
        check("scalar output is validated before provider",!error && status==DENIED && native_calls(&e.mock)==before);
        e.guest.fail_reads=1;error=call(&e,code,device,input,&status);
        check("scalar read failure remains a guest-copy error",error==COPY_ERROR && native_calls(&e.mock)==before);
        e.mock.failures[code]=1;error=call(&e,code,device,input,&status);
        check("property provider failure leaves output untouched",!error && status==FAILED &&
            word(e.guest.bytes,offset)==(offset==72 ? input : 0));
    }
    uint32_t before=native_calls(&e.mock);
    int32_t error=call(&e,9,device,1,&status);
    check("scalar opt-in does not enable object factories",!error && status==UNSUPPORTED && native_calls(&e.mock)==before);
    error=call(&e,49,device,UINT64_C(0x100000000),&status);
    check("family argument cannot truncate a forged wide value",!error && status==INVALID_PARAMETER && native_calls(&e.mock)==before);
    error=call(&e,51,device,256,&status);
    check("sample-count argument preserves original uint8 domain",!error && status==INVALID_PARAMETER && native_calls(&e.mock)==before);
    error=call(&e,51,device,3,&status);
    check("false capability is returned without fabricating support",!error && !status && !word(e.guest.bytes,80));
    e.mock.malformed_boolean=1;
    for(unsigned code=49;code<=52;code++) {
        error=call(&e,code,device,0,&status);
        check("malformed provider boolean is never published",!error && status==FAILED &&
            !word(e.guest.bytes,(code==49 || code==51) ? 80 : 72));
    }
    e.mock.malformed_boolean=0;e.guest.fail_writes=1;error=call(&e,125,device,0,&status);
    check("scalar copy failure does not acquire native references",error==COPY_ERROR && stats(&e).native_references==2);
    retain(&e,device);release(&e,array);
    error=call(&e,52,device,0,&status);
    check("explicit device lease supports queries after parent release",!error && !status && word(e.guest.bytes,72)==1);
    release(&e,device);before=native_calls(&e.mock);error=call(&e,52,device,0,&status);
    check("stale device query never reaches provider",!error && status==INVALID_HANDLE && native_calls(&e.mock)==before);
    finish(&e);
}
static void dxmt_queue_capacity(void) {
    Environment e;initialize(&e,128);uint32_t status;
    check("null bridge cannot enable DXMT queue capacity",!pc_jf_metal_enable_dxmt_queues(NULL));
    check("DXMT queue opt-in is one-shot before guest execution",pc_jf_metal_enable_dxmt_queues(e.bridge) &&
        !pc_jf_metal_enable_dxmt_queues(e.bridge));
    uint64_t array=copy(&e),device=item(&e,array,0);
    uint32_t before=native_calls(&e.mock);
    int32_t error=call(&e,9,device,33,&status);
    check("DXMT capacity remains bounded at original 32",!error && status==RESOURCES && native_calls(&e.mock)==before);
    uint64_t queue=new_queue(&e,device,32);
    check("original DXMT queue factory receives its real capacity",e.mock.queue_capacity[0]==32);
    for(unsigned i=0;i<65;i++) { uint64_t buffer=new_buffer(&e,queue);release(&e,buffer); }
    check("DXMT queue survives more than two lifetimes of the old cap",e.mock.queue_creations[0]==65 &&
        stats(&e).command_buffer_calls==65);
    finish(&e);initialize(&e,8);(void)copy(&e);
    check("DXMT queue capacity cannot change after guest calls",!pc_jf_metal_enable_dxmt_queues(e.bridge));finish(&e);
}
static void independent_peers(void) {
    Environment e;initialize(&e,8);
    check("missing Metal peer source rejects",!pc_jf_metal_create_peer(NULL));
    check("peer source feature opt-ins",pc_jf_metal_enable_clear_rendering(e.bridge) &&
        pc_jf_metal_enable_device_properties(e.bridge) && pc_jf_metal_enable_library_loading(e.bridge) &&
        pc_jf_metal_enable_compute_pipelines(e.bridge) && pc_jf_metal_enable_depth_stencil_states(e.bridge) &&
        pc_jf_metal_enable_render_pipelines(e.bridge) && pc_jf_metal_enable_dxmt_queues(e.bridge));
    PCJitFreeMetalBridge *source=e.bridge;
    uint64_t parent_array=copy(&e),parent_device=item(&e,parent_array,0);
    PCJitFreeMetalStats before,after;pc_jf_metal_stats(source,&before);
    e.bridge=pc_jf_metal_create_peer(source);check("independent peer created with live source",e.bridge!=NULL);
    pc_jf_metal_stats(e.bridge,&after);
    check("peer begins without inherited calls handles or references",!after.total_calls && !after.live_handles && !after.native_references);
    check("peer preserves feature configuration",!pc_jf_metal_enable_clear_rendering(e.bridge) &&
        !pc_jf_metal_enable_device_properties(e.bridge) && !pc_jf_metal_enable_library_loading(e.bridge) &&
        !pc_jf_metal_enable_compute_pipelines(e.bridge) && !pc_jf_metal_enable_depth_stencil_states(e.bridge) &&
        !pc_jf_metal_enable_render_pipelines(e.bridge) && !pc_jf_metal_enable_dxmt_queues(e.bridge));
    uint32_t status;uint32_t calls=native_calls(&e.mock);
    check("child rejects parent device handle before provider",!call(&e,5,parent_device,0,&status) &&
        status==INVALID_HANDLE && native_calls(&e.mock)==calls);
    uint64_t child_array=copy(&e),child_device=item(&e,child_array,0);
    check("same native identity has independent guest handles",child_array!=parent_array && child_device!=parent_device);
    check("peer device queries actually reach provider",!call(&e,5,child_device,0,&status) && !status);
    pc_jf_metal_stats(source,&after);check("peer operations do not change source counters",!memcmp(&before,&after,sizeof(before)));
    pc_jf_metal_destroy(e.bridge,&after);
    check("peer cleanup leaves source native references live",!after.native_references && !after.live_handles && references(&e.mock)>0);
    e.bridge=source;
    check("source remains usable after peer destruction",!call(&e,5,parent_device,0,&status) && !status);
    pc_jf_metal_destroy(source,&after);e.bridge=NULL;
    check("both peer lifetimes release every real mock reference",!after.native_references && !after.live_handles && !references(&e.mock));
}
int main(void) {
    invalid_inputs(); identity_and_lifetime(); multiple_parents();
    rollback_and_provider_errors(); limits_and_cleanup_failures();
    enumeration_counts_remain_exact(); command_opt_in_and_validation(); command_ownership(); command_provider_errors_and_rollback();
    command_identity_collisions(); command_budgets_and_cleanup();
    clear_descriptor_boundaries();clear_completion_and_rollback();
    device_properties();
    dxmt_queue_capacity();
    independent_peers();
    printf("{\"passed\":true,\"testCases\":%u,\"provider\":\"deterministic host mock only\","
           "\"actualMetalTested\":false,\"windowsGraphicsTested\":false,\"physicalIPhoneTested\":false,\"gtaVTested\":false}\n",tests);
    return 0;
}
