// SPDX-License-Identifier: GPL-2.0-or-later
// Independent boundary and ownership tests for opcode 29. The provider below
// is a mock; passing these checks does not qualify Metal, shaders or gameplay.
#include "JitFreeMetalBridge.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define OK UINT32_C(0)
#define FAILED UINT32_C(0xc0000001)
#define UNSUPPORTED UINT32_C(0xc0000002)
#define BAD_HANDLE UINT32_C(0xc0000008)
#define BAD_ARGUMENT UINT32_C(0xc000000d)
#define DENIED UINT32_C(0xc0000005)
#define NO_CAPACITY UINT32_C(0xc000009a)
#define COPY_ERROR 71
#define BASE UINT64_C(0x65000000)
#define ARG (BASE+64)
#define DATA (BASE+512)
#define NAME (BASE+1024)
#define DESC (BASE+1536)
#define NATIVE_ARRAY UINT64_C(0x110000)
#define NATIVE_DEVICE0 UINT64_C(0x220000)
#define NATIVE_DEVICE1 UINT64_C(0x220100)
#define NATIVE_FUNCTION0 UINT64_C(0x330000)
#define NATIVE_FUNCTION1 UINT64_C(0x330100)
#define NATIVE_ERROR UINT64_C(0x440000)
enum { ARRAY, DEVICE, IMMUTABLE_DATA, LIBRARY, FUNCTION, PIPELINE, ERROR_OBJECT };
enum { ENABLE_LIBRARY=1, ENABLE_COMPUTE=2 };

// Deliberately independent of PCJitFreeMetalComputePipelineInfo. These offsets
// are the original AMD64 pack(8) Unix ABI, not the bridge's internal layout.
typedef struct {
    uint64_t function, archives, serialization_archive;
    uint8_t archive_count, fail_on_miss, padding, threadgroup_multiple;
    uint32_t immutable_buffers;
} ComputeInfo;
typedef struct { uint64_t device, descriptor, error, pipeline; } ComputeArguments;
typedef struct { uint64_t first, second, result; } Three;
typedef struct { uint64_t device, data, error, library; } LibraryArguments;
_Static_assert(sizeof(ComputeInfo)==32,"independent compute descriptor size");
_Static_assert(offsetof(ComputeInfo,function)==0,"compute function offset");
_Static_assert(offsetof(ComputeInfo,archives)==8,"compute archive pointer offset");
_Static_assert(offsetof(ComputeInfo,serialization_archive)==16,"compute serialization offset");
_Static_assert(offsetof(ComputeInfo,archive_count)==24,"compute archive count offset");
_Static_assert(offsetof(ComputeInfo,fail_on_miss)==25,"compute failure flag offset");
_Static_assert(offsetof(ComputeInfo,padding)==26,"compute ignored padding offset");
_Static_assert(offsetof(ComputeInfo,threadgroup_multiple)==27,"compute threadgroup hint offset");
_Static_assert(offsetof(ComputeInfo,immutable_buffers)==28,"compute immutable buffers offset");
_Static_assert(sizeof(ComputeArguments)==32,"independent outer compute size");
_Static_assert(offsetof(ComputeArguments,error)==16,"compute error output offset");
_Static_assert(offsetof(ComputeArguments,pipeline)==24,"compute pipeline output offset");
_Static_assert(sizeof(Three)==24 && sizeof(LibraryArguments)==32,"setup ABI");

typedef struct {
    unsigned char bytes[8192];
    uint64_t denied_read, denied_write, read_error;
    size_t denied_read_bytes, denied_write_bytes, read_error_bytes;
    unsigned fail_write, output_writes;
    size_t last_output_bytes;
} Guest;
typedef struct {
    uint64_t identity, device;
    unsigned kind, refs;
} Native;
typedef struct {
    Native objects[128];
    unsigned count, calls[126], fail_code;
    unsigned return_error, return_nil_pipeline, mutate_descriptor;
    uint64_t override_pipeline, override_error, last_pipeline;
    uint64_t descriptor_address, expected_device, expected_function;
    uint32_t expected_immutable;
    uint8_t expected_multiple;
    Guest *guest;
} Mock;
typedef struct {
    Guest guest;
    Mock mock;
    PCJitFreeMetalGuestMemory memory;
    PCJitFreeMetalBridge *bridge;
    uint64_t array, devices[2];
} Fixture;
typedef struct { uint64_t data, library, function; } Shader;

static unsigned checks;
static void check(const char *message,int condition) {
    if(!condition) { fprintf(stderr,"FAILED: %s\n",message);exit(1); }
    checks++;
}
static uint64_t word(const void *source,size_t offset) {
    uint64_t value;memcpy(&value,(const unsigned char *)source+offset,8);return value;
}
static void setword(void *target,size_t offset,uint64_t value) {
    memcpy((unsigned char *)target+offset,&value,8);
}
static int overlaps(uint64_t address,size_t bytes,uint64_t denied,size_t length) {
    if(!length)return 0;
    return address<denied+length && denied<address+bytes;
}
static int access_guest(void *context,uint64_t address,size_t bytes,uint32_t permissions) {
    Guest *guest=context;
    if(address<BASE || bytes>sizeof(guest->bytes) || address-BASE>sizeof(guest->bytes)-bytes)return 0;
    if((permissions&PC_JF_METAL_READ) && overlaps(address,bytes,guest->denied_read,guest->denied_read_bytes))return 0;
    if((permissions&PC_JF_METAL_WRITE) && overlaps(address,bytes,guest->denied_write,guest->denied_write_bytes))return 0;
    return 1;
}
static int32_t read_guest(void *context,uint64_t address,void *target,size_t bytes) {
    Guest *guest=context;
    if(!access_guest(context,address,bytes,PC_JF_METAL_READ))return COPY_ERROR;
    if(overlaps(address,bytes,guest->read_error,guest->read_error_bytes))return COPY_ERROR;
    memcpy(target,guest->bytes+(size_t)(address-BASE),bytes);return 0;
}
static int32_t write_guest(void *context,uint64_t address,const void *source,size_t bytes) {
    Guest *guest=context;
    if(!access_guest(context,address,bytes,PC_JF_METAL_WRITE))return COPY_ERROR;
    if(address==ARG+16) { guest->output_writes++;guest->last_output_bytes=bytes; }
    if(guest->fail_write) { guest->fail_write=0;return COPY_ERROR; }
    memcpy(guest->bytes+(size_t)(address-BASE),source,bytes);return 0;
}
static Native *find_native(Mock *mock,uint64_t identity) {
    for(unsigned i=0;i<mock->count;i++)if(mock->objects[i].identity==identity)return &mock->objects[i];
    return NULL;
}
static Native *native_object(Mock *mock,uint64_t identity,unsigned kind,uint64_t device) {
    Native *object=find_native(mock,identity);
    if(object) {
        check("native identity preserves type and device",object->kind==kind && object->device==device);
        return object;
    }
    check("bounded independent native object table",mock->count<128);
    object=&mock->objects[mock->count++];
    *object=(Native){.identity=identity,.device=device,.kind=kind};return object;
}
static uint64_t new_native(Mock *mock,unsigned kind,uint64_t device) {
    uint64_t identity=UINT64_C(0x550000)+(uint64_t)mock->count*256;
    Native *object=native_object(mock,identity,kind,device);object->refs++;return identity;
}
static uint64_t total_references(const Mock *mock) {
    uint64_t total=0;for(unsigned i=0;i<mock->count;i++)total+=mock->objects[i].refs;return total;
}
static int native_pointer(const Mock *mock,uint64_t pointer) {
    uintptr_t backing=(uintptr_t)mock->guest->bytes;
    return pointer && !(pointer>=BASE && pointer<BASE+sizeof(mock->guest->bytes)) &&
           !(pointer>=backing && pointer<backing+sizeof(mock->guest->bytes));
}
static int32_t provide(void *context,uint32_t code,void *arguments,size_t bytes) {
    Mock *mock=context;
    check("only reviewed setup and compute operations reach provider",code<=4 || code==25 || code==26 || code==29 || code==114);
    check("provider receives independent exact argument size",bytes==(code==25 || code==29 ? 32 :
          code==2 || code==26 || code==114 ? 24 : code==3 ? 16 : 8));
    mock->calls[code]++;
    if(mock->fail_code && mock->fail_code==code) { mock->fail_code=0;return (int32_t)FAILED; }
    if(code==4) {
        Native *array=native_object(mock,NATIVE_ARRAY,ARRAY,0);array->refs++;
        setword(arguments,0,NATIVE_ARRAY);return 0;
    }
    if(code==114) {
        Three *p=arguments;
        check("setup bytes are a native snapshot",native_pointer(mock,p->first));
        check("setup immutable byte length is bounded",p->second==25);
        p->result=new_native(mock,IMMUTABLE_DATA,0);return 0;
    }
    Native *object=find_native(mock,word(arguments,0));
    check("provider receives a known native receiver",object!=NULL);
    if(code==0) { object->refs++;return 0; }
    check("provider receiver has independent live native ownership",object->refs!=0 || object->kind==DEVICE);
    if(code==1) {
        check("native releases never over-release",object->refs!=0);object->refs--;return 0;
    }
    if(code==3) {
        check("setup array count receiver",object->kind==ARRAY);setword(arguments,8,2);return 0;
    }
    if(code==2) {
        check("setup array item receiver and index",object->kind==ARRAY && word(arguments,8)<2);
        uint64_t identity=word(arguments,8) ? NATIVE_DEVICE1 : NATIVE_DEVICE0;
        (void)native_object(mock,identity,DEVICE,identity);setword(arguments,16,identity);return 0;
    }
    if(code==25) {
        LibraryArguments *p=arguments;Native *data=find_native(mock,p->data);
        check("library uses native device and immutable data",object->kind==DEVICE && data && data->kind==IMMUTABLE_DATA && data->refs);
        p->error=0;p->library=new_native(mock,LIBRARY,object->identity);return 0;
    }
    if(code==26) {
        Three *p=arguments;
        check("function receiver and copied name",object->kind==LIBRARY && native_pointer(mock,p->second) &&
              strcmp((const char *)(uintptr_t)p->second,"clear_buffer_uint")==0);
        uint64_t identity=object->device==NATIVE_DEVICE0 ? NATIVE_FUNCTION0 : NATIVE_FUNCTION1;
        Native *function=native_object(mock,identity,FUNCTION,object->device);function->refs++;
        p->result=identity;return 0;
    }
    ComputeArguments *p=arguments;
    check("compute device rebound to the native identity",object->kind==DEVICE && p->device==mock->expected_device);
    check("compute descriptor is copied away from guest addresses",native_pointer(mock,p->descriptor));
    check("native output fields start at nil",p->error==0 && p->pipeline==0);
    if(mock->mutate_descriptor) {
        // A provider changing guest input must not change its descriptor copy.
        memset(mock->guest->bytes+(size_t)(mock->descriptor_address-BASE),0xee,sizeof(ComputeInfo));
    }
    ComputeInfo info;memcpy(&info,(const void *)(uintptr_t)p->descriptor,sizeof(info));
    Native *function=find_native(mock,info.function);
    check("compute function rebound to an independently live native FUNCTION",function && function->kind==FUNCTION &&
          function->refs && info.function==mock->expected_function && function->device==object->identity);
    check("no archive pointer or guest archive object reaches provider",info.archives==0 && info.serialization_archive==0 &&
          info.archive_count==0 && info.fail_on_miss==0);
    check("ignored uninitialized guest padding is sanitized",info.padding==0);
    check("checked compute flags preserve their exact values",info.threadgroup_multiple==mock->expected_multiple &&
          info.immutable_buffers==mock->expected_immutable);
    p->error=0;p->pipeline=0;
    if(mock->return_error) {
        if(mock->override_error) {
            Native *error=find_native(mock,mock->override_error);check("injected error identity exists",error!=NULL);
            error->refs++;p->error=error->identity;
        } else {
            Native *error=native_object(mock,NATIVE_ERROR,ERROR_OBJECT,0);error->refs++;p->error=error->identity;
        }
    }
    if(!mock->return_nil_pipeline) {
        if(mock->override_pipeline) {
            Native *pipeline=find_native(mock,mock->override_pipeline);check("injected pipeline identity exists",pipeline!=NULL);
            pipeline->refs++;p->pipeline=pipeline->identity;
        } else p->pipeline=new_native(mock,PIPELINE,object->identity);
        mock->last_pipeline=p->pipeline;
    }
    return 0;
}
static void start(Fixture *fixture,unsigned enabled,unsigned capacity) {
    memset(fixture,0,sizeof(*fixture));fixture->mock.guest=&fixture->guest;
    fixture->memory=(PCJitFreeMetalGuestMemory){&fixture->guest,access_guest,read_guest,write_guest};
    PCJitFreeMetalProvider provider={&fixture->mock,provide,NULL};
    fixture->bridge=pc_jf_metal_create(&provider,PC_JF_METAL_MODULE_TOKEN,capacity);
    check("create independent compute bridge",fixture->bridge!=NULL);
    if(enabled&ENABLE_LIBRARY) {
        check("library opt-in accepted before guest calls",pc_jf_metal_enable_library_loading(fixture->bridge)==1);
        check("library opt-in remains one-shot",pc_jf_metal_enable_library_loading(fixture->bridge)==0);
    }
    if(enabled&ENABLE_COMPUTE) {
        check("compute opt-in accepted before guest calls",pc_jf_metal_enable_compute_pipelines(fixture->bridge)==1);
        check("compute opt-in remains one-shot",pc_jf_metal_enable_compute_pipelines(fixture->bridge)==0);
    }
    memcpy(fixture->guest.bytes+(NAME-BASE),"clear_buffer_uint",18);
    memcpy(fixture->guest.bytes+(DATA-BASE),"original immutable bytes",25);
}
static int32_t invoke(Fixture *fixture,uint32_t code,const void *arguments,size_t bytes,uint32_t *status) {
    memcpy(fixture->guest.bytes+(ARG-BASE),arguments,bytes);
    return pc_jf_metal_call(fixture->bridge,PC_JF_METAL_MODULE_TOKEN,code,ARG,bytes,&fixture->memory,status);
}
static void expect(Fixture *fixture,uint32_t code,const void *arguments,size_t bytes,uint32_t wanted) {
    uint32_t status=UINT32_MAX;int32_t error=invoke(fixture,code,arguments,bytes,&status);
    check("guest transport result",error==0);check("guest NTSTATUS",status==wanted);
}
static uint64_t output(Fixture *fixture,size_t offset) { return word(fixture->guest.bytes+(ARG-BASE),offset); }
static void device(Fixture *fixture,unsigned index) {
    if(!fixture->array) {
        uint64_t copy=0;expect(fixture,4,&copy,8,OK);fixture->array=output(fixture,0);
    }
    Three item={fixture->array,index,0};expect(fixture,2,&item,24,OK);fixture->devices[index]=output(fixture,16);
    check("device identity is opaque",fixture->devices[index] && fixture->devices[index]!=(index ? NATIVE_DEVICE1 : NATIVE_DEVICE0));
}
static Shader shader(Fixture *fixture,unsigned device_index) {
    if(!fixture->devices[device_index])device(fixture,device_index);
    Three bytes={DATA,25,0};expect(fixture,114,&bytes,24,OK);uint64_t data=output(fixture,16);
    LibraryArguments arguments={fixture->devices[device_index],data,UINT64_MAX,UINT64_MAX};
    expect(fixture,25,&arguments,32,OK);uint64_t library=output(fixture,24);
    Three entry={library,NAME,0};expect(fixture,26,&entry,24,OK);uint64_t function=output(fixture,16);
    check("setup publishes opaque library and function",library && function && function!=(device_index ? NATIVE_FUNCTION1 : NATIVE_FUNCTION0));
    return (Shader){data,library,function};
}
static void release(Fixture *fixture,uint64_t handle) { expect(fixture,1,&handle,8,OK); }
static ComputeArguments arguments(Fixture *fixture,unsigned device_index,uint64_t descriptor) {
    return (ComputeArguments){fixture->devices[device_index],descriptor,UINT64_C(0xabcdef),UINT64_C(0x123456)};
}
static void descriptor(Fixture *fixture,uint64_t address,ComputeInfo info,unsigned device_index) {
    check("test descriptor fits backing storage",address>=BASE && address-BASE<=sizeof(fixture->guest.bytes)-sizeof(info));
    memcpy(fixture->guest.bytes+(size_t)(address-BASE),&info,sizeof(info));
    fixture->mock.descriptor_address=address;
    fixture->mock.expected_device=device_index ? NATIVE_DEVICE1 : NATIVE_DEVICE0;
    fixture->mock.expected_function=device_index ? NATIVE_FUNCTION1 : NATIVE_FUNCTION0;
    fixture->mock.expected_immutable=info.immutable_buffers;
    fixture->mock.expected_multiple=info.threadgroup_multiple;
}
static uint64_t pipeline(Fixture *fixture,ComputeArguments args) {
    unsigned writes=fixture->guest.output_writes;
    expect(fixture,29,&args,sizeof(args),OK);
    check("compute output pair is one exact 16-byte publication",fixture->guest.output_writes==writes+1 && fixture->guest.last_output_bytes==16);
    uint64_t handle=output(fixture,24);
    check("pipeline is owned and opaque",handle && handle!=fixture->mock.last_pipeline);
    return handle;
}
static void finish_with_failures(Fixture *fixture,uint32_t failures) {
    PCJitFreeMetalStats stats;pc_jf_metal_destroy(fixture->bridge,&stats);fixture->bridge=NULL;
    check("destruction reports all native references released",stats.native_references==0);
    check("destruction preserves actual cleanup failure count",stats.cleanup_failures==failures);
    check("independent provider confirms no remaining native references",total_references(&fixture->mock)==0);
}
static void finish(Fixture *fixture) { finish_with_failures(fixture,0); }
static void unchanged(Fixture *fixture,ComputeArguments args) {
    check("rejected or failed call preserves both outputs",output(fixture,16)==args.error && output(fixture,24)==args.pipeline);
}
static void disabled_and_optins(void) {
    check("opcode29 exact argument size is recognized",pc_jf_metal_argument_bytes(29)==32);
    check("null compute opt-in is rejected",pc_jf_metal_enable_compute_pipelines(NULL)==0);
    Fixture f;start(&f,ENABLE_LIBRARY,16);Shader s=shader(&f,0);
    descriptor(&f,DESC,(ComputeInfo){.function=s.function},0);
    ComputeArguments args=arguments(&f,0,DESC);
    expect(&f,29,&args,32,UNSUPPORTED);unchanged(&f,args);
    check("library loading alone never reaches compute provider",f.mock.calls[29]==0);
    check("compute cannot opt in after guest execution",pc_jf_metal_enable_compute_pipelines(f.bridge)==0);finish(&f);

    start(&f,ENABLE_COMPUTE,16);
    Three data={DATA,25,UINT64_C(0x777)};expect(&f,114,&data,24,UNSUPPORTED);
    LibraryArguments library={0,0,1,2};expect(&f,25,&library,32,UNSUPPORTED);
    Three function={0,NAME,3};expect(&f,26,&function,24,UNSUPPORTED);
    Three queue={0,1,4};expect(&f,9,&queue,24,UNSUPPORTED);
    check("compute opt-in does not enable library or queue factories",f.mock.calls[114]==0 && f.mock.calls[25]==0 &&
          f.mock.calls[26]==0 && f.mock.calls[29]==0);
    check("library cannot opt in after a rejected guest call",pc_jf_metal_enable_library_loading(f.bridge)==0);finish(&f);
}
static void success_snapshot_and_lifecycle(void) {
    Fixture f;start(&f,ENABLE_LIBRARY|ENABLE_COMPUTE,16);Shader s=shader(&f,0);
    ComputeInfo info={.function=s.function,.padding=0xa5,.threadgroup_multiple=1,.immutable_buffers=UINT32_C(0x40000001)};
    descriptor(&f,DESC,info,0);f.mock.mutate_descriptor=1;
    f.guest.denied_write=DESC;f.guest.denied_write_bytes=sizeof(info);
    uint64_t p=pipeline(&f,arguments(&f,0,DESC));
    check("successful compute has a nil native error",output(&f,16)==0);
    check("provider really changed guest descriptor without changing snapshot",f.guest.bytes[DESC-BASE]==0xee);
    f.mock.mutate_descriptor=0;f.guest.denied_write_bytes=0;
    uint64_t native=f.mock.last_pipeline;
    check("factory transfers exactly one native pipeline ownership",find_native(&f.mock,native)->refs==1);
    expect(&f,0,&p,8,OK);check("explicit pipeline retain is independently native",find_native(&f.mock,native)->refs==2);
    release(&f,p);check("one release preserves remaining pipeline ownership",find_native(&f.mock,native)->refs==1);
    release(&f,s.data);release(&f,s.library);release(&f,s.function);release(&f,f.array);
    check("pipeline ownership survives all input parents",find_native(&f.mock,native)->refs==1);
    release(&f,p);expect(&f,0,&p,8,BAD_HANDLE);expect(&f,1,&p,8,BAD_HANDLE);finish(&f);
}
static void accepted_masks_padding_and_overlap(void) {
    Fixture f;start(&f,ENABLE_LIBRARY|ENABLE_COMPUTE,16);Shader s=shader(&f,0);
    for(unsigned bit=0;bit<31;bit++)for(unsigned hint=0;hint<2;hint++) {
        ComputeInfo info={.function=s.function,.padding=(uint8_t)(bit+1),.threadgroup_multiple=(uint8_t)hint,
                          .immutable_buffers=UINT32_C(1)<<bit};
        descriptor(&f,DESC+1,info,0);uint64_t p=pipeline(&f,arguments(&f,0,DESC+1));release(&f,p);
        check("read-only unaligned guest descriptor stays unchanged",!memcmp(f.guest.bytes+(DESC+1-BASE),&info,sizeof(info)));
    }
    ComputeInfo info={.function=s.function,.padding=255,.immutable_buffers=UINT32_C(0x7fffffff)};
    descriptor(&f,BASE+sizeof(f.guest.bytes)-sizeof(info),info,0);
    uint64_t p=pipeline(&f,arguments(&f,0,BASE+sizeof(f.guest.bytes)-sizeof(info)));release(&f,p);

    // The first two descriptor words alias the two output slots. The bridge
    // must consume the full input snapshot before publishing either output.
    info=(ComputeInfo){.function=s.function,.padding=0x5a,.threadgroup_multiple=1,.immutable_buffers=3};
    descriptor(&f,ARG+16,info,0);
    ComputeArguments args=arguments(&f,0,ARG+16);args.error=s.function;args.pipeline=0;
    p=pipeline(&f,args);
    check("overlapping descriptor outputs publish a real pipeline and nil error",output(&f,16)==0 && output(&f,24)==p);
    check("overlapping descriptor trailing flags retain guest bytes",!memcmp(f.guest.bytes+(ARG+32-BASE),
          (const unsigned char *)&info+16,16));
    release(&f,p);finish(&f);
}
static void actual_nil_and_error_outputs(void) {
    Fixture f;start(&f,ENABLE_LIBRARY|ENABLE_COMPUTE,16);Shader s=shader(&f,0);
    descriptor(&f,DESC,(ComputeInfo){.function=s.function},0);ComputeArguments args=arguments(&f,0,DESC);
    uint64_t baseline=total_references(&f.mock);f.mock.return_nil_pipeline=1;
    expect(&f,29,&args,32,OK);
    check("native nil pipeline and nil error stay nil without ownership",output(&f,16)==0 && output(&f,24)==0 && total_references(&f.mock)==baseline);
    f.mock.return_error=1;unsigned writes=f.guest.output_writes;
    expect(&f,29,&args,32,OK);uint64_t error=output(&f,16);
    check("native failure publishes the genuine retained error and nil pipeline",error && error!=NATIVE_ERROR && output(&f,24)==0 &&
          find_native(&f.mock,NATIVE_ERROR)->refs==1);
    check("native error and nil pipeline are published together",f.guest.output_writes==writes+1 && f.guest.last_output_bytes==16);
    descriptor(&f,DESC,(ComputeInfo){.function=error},0);expect(&f,29,&args,32,BAD_HANDLE);release(&f,error);
    descriptor(&f,DESC,(ComputeInfo){.function=s.function},0);f.mock.return_nil_pipeline=0;
    uint64_t p=pipeline(&f,args);error=output(&f,16);
    check("provider error plus pipeline preserve two distinct owned outputs",error && p && error!=p && total_references(&f.mock)==baseline+2);
    release(&f,error);release(&f,p);finish(&f);
}
static void stale_wrong_kind_and_cross_device(void) {
    Fixture f;start(&f,ENABLE_LIBRARY|ENABLE_COMPUTE,24);Shader first=shader(&f,0),second=shader(&f,1);
    ComputeArguments args=arguments(&f,0,DESC);unsigned calls=f.mock.calls[29];
    const uint64_t wrong_functions[]={0,UINT64_MAX,NATIVE_FUNCTION0,f.array,f.devices[0],first.data,first.library};
    for(unsigned i=0;i<sizeof(wrong_functions)/sizeof(wrong_functions[0]);i++) {
        descriptor(&f,DESC,(ComputeInfo){.function=wrong_functions[i]},0);
        expect(&f,29,&args,32,BAD_HANDLE);unchanged(&f,args);
    }
    descriptor(&f,DESC,(ComputeInfo){.function=second.function},0);expect(&f,29,&args,32,BAD_HANDLE);
    args=arguments(&f,1,DESC);descriptor(&f,DESC,(ComputeInfo){.function=first.function},1);
    expect(&f,29,&args,32,BAD_HANDLE);
    args=arguments(&f,0,DESC);descriptor(&f,DESC,(ComputeInfo){.function=first.function},0);
    const uint64_t wrong_devices[]={0,NATIVE_DEVICE0,f.array,first.data,first.library,first.function};
    for(unsigned i=0;i<sizeof(wrong_devices)/sizeof(wrong_devices[0]);i++) {
        ComputeArguments wrong=args;wrong.device=wrong_devices[i];expect(&f,29,&wrong,32,BAD_HANDLE);unchanged(&f,wrong);
    }
    uint64_t stale=first.function;release(&f,first.function);
    descriptor(&f,DESC,(ComputeInfo){.function=stale},0);expect(&f,29,&args,32,BAD_HANDLE);
    Three lookup={first.library,NAME,0};expect(&f,26,&lookup,24,OK);first.function=output(&f,16);
    check("retired function handle is never reused",first.function && first.function!=stale);
    expect(&f,29,&args,32,BAD_HANDLE);
    check("all stale and mismatched handles fail before native compute",f.mock.calls[29]==calls);

    Fixture other;start(&other,ENABLE_LIBRARY|ENABLE_COMPUTE,16);Shader foreign=shader(&other,0);
    descriptor(&f,DESC,(ComputeInfo){.function=foreign.function},0);expect(&f,29,&args,32,BAD_HANDLE);
    check("another bridge's opaque function cannot reach provider",f.mock.calls[29]==calls);finish(&other);
    descriptor(&f,DESC,(ComputeInfo){.function=first.function},0);uint64_t p=pipeline(&f,args);
    descriptor(&f,DESC,(ComputeInfo){.function=p},0);calls=f.mock.calls[29];expect(&f,29,&args,32,BAD_HANDLE);
    check("owned pipeline cannot masquerade as a shader function",f.mock.calls[29]==calls);release(&f,p);finish(&f);
}
static void descriptor_restrictions(void) {
    Fixture f;start(&f,ENABLE_LIBRARY|ENABLE_COMPUTE,16);Shader s=shader(&f,0);
    ComputeInfo good={.function=s.function};ComputeArguments args=arguments(&f,0,DESC);
    unsigned calls=f.mock.calls[29];uint64_t baseline=total_references(&f.mock);
    ComputeInfo variants[12];for(unsigned i=0;i<12;i++)variants[i]=good;
    variants[0].archives=DESC;variants[1].archives=UINT64_MAX;variants[2].archives=NATIVE_ERROR;
    variants[3].archive_count=1;variants[4].archive_count=255;
    variants[5].serialization_archive=DESC;variants[6].serialization_archive=UINT64_MAX;
    variants[7].fail_on_miss=1;
    variants[8].fail_on_miss=2;variants[9].threadgroup_multiple=2;
    variants[10].immutable_buffers=UINT32_C(0x80000000);variants[11].immutable_buffers=UINT32_MAX;
    for(unsigned i=0;i<12;i++) {
        descriptor(&f,DESC,variants[i],0);expect(&f,29,&args,32,i<8 ? UNSUPPORTED : BAD_ARGUMENT);unchanged(&f,args);
        check("rejected descriptor is not rewritten",!memcmp(f.guest.bytes+(DESC-BASE),&variants[i],sizeof(good)));
    }
    ComputeInfo bad=good;bad.fail_on_miss=255;descriptor(&f,DESC,bad,0);expect(&f,29,&args,32,BAD_ARGUMENT);
    bad=good;bad.threadgroup_multiple=255;descriptor(&f,DESC,bad,0);expect(&f,29,&args,32,BAD_ARGUMENT);
    check("unsupported descriptors never reach native provider or acquire ownership",f.mock.calls[29]==calls && total_references(&f.mock)==baseline);
    finish(&f);
}
static void permissions_copy_faults_and_sizes(void) {
    Fixture f;start(&f,ENABLE_LIBRARY|ENABLE_COMPUTE,16);Shader s=shader(&f,0);
    descriptor(&f,DESC,(ComputeInfo){.function=s.function},0);ComputeArguments args=arguments(&f,0,DESC);
    unsigned calls=f.mock.calls[29],writes=f.guest.output_writes;
    f.guest.denied_read=ARG+31;f.guest.denied_read_bytes=1;
    expect(&f,29,&args,32,DENIED);unchanged(&f,args);f.guest.denied_read_bytes=0;
    const uint64_t output_faults[]={ARG+16,ARG+23,ARG+24,ARG+31};
    for(unsigned i=0;i<sizeof(output_faults)/sizeof(output_faults[0]);i++) {
        f.guest.denied_write=output_faults[i];f.guest.denied_write_bytes=1;
        expect(&f,29,&args,32,DENIED);unchanged(&f,args);
    }
    f.guest.denied_write_bytes=0;f.guest.denied_read=DESC+31;f.guest.denied_read_bytes=1;
    expect(&f,29,&args,32,DENIED);unchanged(&f,args);f.guest.denied_read_bytes=0;
    uint32_t status;f.guest.read_error=ARG+31;f.guest.read_error_bytes=1;
    check("outer copy failure propagates the interpreter error",invoke(&f,29,&args,32,&status)==COPY_ERROR);unchanged(&f,args);
    f.guest.read_error=DESC+31;
    check("descriptor copy failure propagates the interpreter error",invoke(&f,29,&args,32,&status)==COPY_ERROR);unchanged(&f,args);
    f.guest.read_error_bytes=0;
    const uint64_t descriptor_faults[]={0,UINT64_MAX,UINT64_MAX-31,BASE+sizeof(f.guest.bytes)-31};
    for(unsigned i=0;i<sizeof(descriptor_faults)/sizeof(descriptor_faults[0]);i++) {
        ComputeArguments wrong=args;wrong.descriptor=descriptor_faults[i];expect(&f,29,&wrong,32,DENIED);unchanged(&f,wrong);
    }
    unsigned char too_many[33];memcpy(too_many,&args,32);too_many[32]=0;
    expect(&f,29,&args,31,BAD_ARGUMENT);expect(&f,29,too_many,33,BAD_ARGUMENT);
    const uint64_t argument_faults[]={0,UINT64_MAX-16,BASE+sizeof(f.guest.bytes)-31};
    for(unsigned i=0;i<sizeof(argument_faults)/sizeof(argument_faults[0]);i++) {
        status=UINT32_MAX;
        int32_t transport=pc_jf_metal_call(f.bridge,PC_JF_METAL_MODULE_TOKEN,29,argument_faults[i],32,&f.memory,&status);
        check("invalid outer address has no copy transport failure",transport==0);check("invalid outer address is denied",status==DENIED);
    }
    check("all preflight and copy faults avoid compute calls and publications",f.mock.calls[29]==calls && f.guest.output_writes==writes);
    memcpy(f.guest.bytes+(ARG-BASE),&args,32);status=UINT32_MAX;
    check("wrong module call has ordinary transport result",pc_jf_metal_call(f.bridge,PC_JF_METAL_MODULE_TOKEN+1,29,ARG,32,&f.memory,&status)==0);
    check("wrong module cannot execute compute",status==BAD_HANDLE && f.mock.calls[29]==calls);finish(&f);
}
static void provider_publication_and_collision_failures(void) {
    Fixture f;start(&f,ENABLE_LIBRARY|ENABLE_COMPUTE,16);Shader s=shader(&f,0);
    descriptor(&f,DESC,(ComputeInfo){.function=s.function},0);ComputeArguments args=arguments(&f,0,DESC);
    uint64_t baseline=total_references(&f.mock);f.mock.fail_code=29;
    expect(&f,29,&args,32,FAILED);unchanged(&f,args);
    check("provider failure transfers no native factory references",total_references(&f.mock)==baseline);
    uint32_t status;f.mock.return_error=1;f.guest.fail_write=1;
    check("atomic compute publication fault propagates",invoke(&f,29,&args,32,&status)==COPY_ERROR);unchanged(&f,args);
    check("both unpublished error and pipeline ownership are rolled back",total_references(&f.mock)==baseline);

    uint64_t p=pipeline(&f,args),error=output(&f,16),native=f.mock.last_pipeline;
    baseline=total_references(&f.mock);f.mock.override_pipeline=native;
    uint64_t second=pipeline(&f,args),second_error=output(&f,16);
    check("repeated native immutable pipeline and error preserve guest identities",p==second && error==second_error);
    check("repeated factories own independent references",find_native(&f.mock,native)->refs==2 && find_native(&f.mock,NATIVE_ERROR)->refs==2);
    release(&f,second);release(&f,second_error);
    f.guest.fail_write=1;
    check("repeated pair publication fault propagates",invoke(&f,29,&args,32,&status)==COPY_ERROR);unchanged(&f,args);
    check("failed repeated pair rolls back only new references",total_references(&f.mock)==baseline && find_native(&f.mock,native)->refs==1 &&
          find_native(&f.mock,NATIVE_ERROR)->refs==1);
    f.mock.override_pipeline=NATIVE_FUNCTION0;
    expect(&f,29,&args,32,BAD_HANDLE);unchanged(&f,args);
    check("wrong-kind pipeline result rolls back both factory references",total_references(&f.mock)==baseline);
    f.mock.override_pipeline=0;f.mock.override_error=NATIVE_FUNCTION0;
    expect(&f,29,&args,32,BAD_HANDLE);unchanged(&f,args);
    check("wrong-kind error result still rolls back genuine pipeline ownership",total_references(&f.mock)==baseline);
    f.mock.override_error=0;f.mock.return_error=0;f.mock.fail_code=1;
    expect(&f,1,&p,8,FAILED);check("failed native release preserves guest pipeline ownership",find_native(&f.mock,native)->refs==1);
    release(&f,p);release(&f,error);finish(&f);
}
static void capacity_is_reserved_before_factory(void) {
    Fixture f;start(&f,ENABLE_LIBRARY|ENABLE_COMPUTE,6);Shader s=shader(&f,0);
    descriptor(&f,DESC,(ComputeInfo){.function=s.function},0);ComputeArguments args=arguments(&f,0,DESC);
    uint64_t baseline=total_references(&f.mock);unsigned calls=f.mock.calls[29];
    expect(&f,29,&args,32,NO_CAPACITY);unchanged(&f,args);
    check("two factory slots are reserved before native creation",f.mock.calls[29]==calls && total_references(&f.mock)==baseline);
    release(&f,s.data);uint64_t p=pipeline(&f,args);release(&f,p);finish(&f);
}
static void failed_rollback_is_hidden(void) {
    for(unsigned pair=0;pair<2;pair++) {
        Fixture f;start(&f,ENABLE_LIBRARY|ENABLE_COMPUTE,16);Shader s=shader(&f,0);
        descriptor(&f,DESC,(ComputeInfo){.function=s.function},0);ComputeArguments args=arguments(&f,0,DESC);
        PCJitFreeMetalStats before,after;pc_jf_metal_stats(f.bridge,&before);
        uint64_t baseline=total_references(&f.mock);f.mock.return_error=pair;
        f.guest.fail_write=1;f.mock.fail_code=1;uint32_t status;
        check("failed publication and cleanup preserve interpreter copy error",invoke(&f,29,&args,32,&status)==COPY_ERROR);unchanged(&f,args);
        pc_jf_metal_stats(f.bridge,&after);
        check("failed rollback keeps exactly the genuinely owned cleanup reference",after.native_references==before.native_references+1 &&
              total_references(&f.mock)==baseline+1);
        check("failed rollback records one actual cleanup failure",after.cleanup_failures==before.cleanup_failures+1);
        check("unpublished retained object exposes no new guest handle",after.live_handles==before.live_handles);
        finish_with_failures(&f,1);
    }
}
int main(void) {
    disabled_and_optins();
    success_snapshot_and_lifecycle();
    accepted_masks_padding_and_overlap();
    actual_nil_and_error_outputs();
    stale_wrong_kind_and_cross_device();
    descriptor_restrictions();
    permissions_copy_faults_and_sizes();
    provider_publication_and_collision_failures();
    capacity_is_reserved_before_factory();
    failed_rollback_is_hidden();
    printf("{\"passed\":true,\"checks\":%u,\"scope\":\"Metal compute pipeline bridge mock\","
           "\"physicalIPhoneTested\":false,\"gtaVTested\":false}\n",checks);
    return 0;
}
