// SPDX-License-Identifier: GPL-2.0-or-later
// Independent boundary and ownership tests for opcode 34. The provider below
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
enum { ENABLE_LIBRARY=1, ENABLE_RENDER=2 };

// Deliberately independent of PCJitFreeMetalRenderPipelineInfo. These offsets
// are the original AMD64 pack(8) Unix ABI, not the bridge's internal layout.
typedef struct {
    uint32_t pixel_format;
    uint8_t rgb_blend_operation,alpha_blend_operation,src_rgb_blend_factor,dst_rgb_blend_factor;
    uint8_t src_alpha_blend_factor,dst_alpha_blend_factor,write_mask,blending_enabled;
} Color;
typedef struct {
    Color colors[8];
    uint8_t alpha_to_coverage_enabled,logic_operation_enabled,logic_operation,rasterization_enabled;
    uint8_t raster_sample_count,padding0[3];
    uint32_t depth_pixel_format,stencil_pixel_format;
    uint64_t vertex_function,fragment_function;
    uint32_t immutable_vertex_buffers,immutable_fragment_buffers,input_primitive_topology;
    uint8_t tessellation_partition_mode,max_tessellation_factor,tessellation_output_winding_order,tessellation_factor_step;
    uint64_t binary_archive_for_serialization,binary_archives_for_lookup;
    uint8_t num_binary_archives_for_lookup,fail_on_binary_archive_miss,padding1[6];
} RenderInfo;
typedef struct { uint64_t device, descriptor, error, pipeline; } RenderArguments;
typedef struct { uint64_t first, second, result; } Three;
typedef struct { uint64_t device, data, error, library; } LibraryArguments;
_Static_assert(sizeof(Color)==12 && sizeof(RenderInfo)==168,"independent render descriptor size");
_Static_assert(offsetof(RenderInfo,depth_pixel_format)==104 && offsetof(RenderInfo,vertex_function)==112 &&
    offsetof(RenderInfo,immutable_vertex_buffers)==128 && offsetof(RenderInfo,input_primitive_topology)==136 &&
    offsetof(RenderInfo,binary_archive_for_serialization)==144 && offsetof(RenderInfo,num_binary_archives_for_lookup)==160,
    "independent render descriptor offsets");
_Static_assert(sizeof(RenderArguments)==32 && offsetof(RenderArguments,error)==16 &&
    offsetof(RenderArguments,pipeline)==24,"independent render factory outputs");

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
    RenderInfo expected_info;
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
    check("only reviewed setup and render operations reach provider",code<=4 || code==25 || code==26 || code==34 || code==114);
    check("provider receives independent exact argument size",bytes==(code==25 || code==34 ? 32 :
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
    RenderArguments *p=arguments;
    check("render device rebound to the native identity",object->kind==DEVICE && p->device==mock->expected_device);
    check("render descriptor is copied away from guest addresses",native_pointer(mock,p->descriptor));
    check("native output fields start at nil",p->error==0 && p->pipeline==0);
    if(mock->mutate_descriptor) {
        // A provider changing guest input must not change its descriptor copy.
        memset(mock->guest->bytes+(size_t)(mock->descriptor_address-BASE),0xee,sizeof(RenderInfo));
    }
    RenderInfo info;memcpy(&info,(const void *)(uintptr_t)p->descriptor,sizeof(info));
    Native *function=find_native(mock,info.vertex_function);
    check("render vertex function is independently live and device matched",function && function->kind==FUNCTION &&
          function->refs && function->device==object->identity);
    if(info.fragment_function) {
        Native *fragment=find_native(mock,info.fragment_function);
        check("render fragment function is independently live and device matched",fragment && fragment->kind==FUNCTION &&
              fragment->refs && fragment->device==object->identity);
    }
    check("every checked render field is forwarded exactly and padding cleared",!memcmp(&info,&mock->expected_info,sizeof(info)));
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
    check("create independent render bridge",fixture->bridge!=NULL);
    if(enabled&ENABLE_LIBRARY) {
        check("library opt-in accepted before guest calls",pc_jf_metal_enable_library_loading(fixture->bridge)==1);
        check("library opt-in remains one-shot",pc_jf_metal_enable_library_loading(fixture->bridge)==0);
    }
    if(enabled&ENABLE_RENDER) {
        check("render opt-in accepted before guest calls",pc_jf_metal_enable_render_pipelines(fixture->bridge)==1);
        check("render opt-in remains one-shot",pc_jf_metal_enable_render_pipelines(fixture->bridge)==0);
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
static RenderArguments arguments(Fixture *fixture,unsigned device_index,uint64_t descriptor) {
    return (RenderArguments){fixture->devices[device_index],descriptor,UINT64_C(0xabcdef),UINT64_C(0x123456)};
}
static void descriptor(Fixture *fixture,uint64_t address,RenderInfo info,unsigned device_index) {
    check("test descriptor fits backing storage",address>=BASE && address-BASE<=sizeof(fixture->guest.bytes)-sizeof(info));
    memcpy(fixture->guest.bytes+(size_t)(address-BASE),&info,sizeof(info));
    fixture->mock.descriptor_address=address;
    fixture->mock.expected_device=device_index ? NATIVE_DEVICE1 : NATIVE_DEVICE0;
    fixture->mock.expected_function=device_index ? NATIVE_FUNCTION1 : NATIVE_FUNCTION0;
    fixture->mock.expected_info=info;
    fixture->mock.expected_info.vertex_function=device_index ? NATIVE_FUNCTION1 : NATIVE_FUNCTION0;
    fixture->mock.expected_info.fragment_function=info.fragment_function ?
        (device_index ? NATIVE_FUNCTION1 : NATIVE_FUNCTION0) : 0;
    fixture->mock.expected_info.logic_operation=0;
    memset(fixture->mock.expected_info.padding0,0,3);
    memset(fixture->mock.expected_info.padding1,0,6);
}
static uint64_t pipeline(Fixture *fixture,RenderArguments args) {
    unsigned writes=fixture->guest.output_writes;
    expect(fixture,34,&args,sizeof(args),OK);
    check("render output pair is one exact 16-byte publication",fixture->guest.output_writes==writes+1 && fixture->guest.last_output_bytes==16);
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
static void unchanged(Fixture *fixture,RenderArguments args) {
    check("rejected or failed call preserves both outputs",output(fixture,16)==args.error && output(fixture,24)==args.pipeline);
}
static RenderInfo valid_info(uint64_t vertex) {
    RenderInfo info={.vertex_function=vertex,.rasterization_enabled=1,.raster_sample_count=1,.max_tessellation_factor=16};
    for(unsigned i=0;i<8;i++) {
        info.colors[i].write_mask=15;info.colors[i].src_rgb_blend_factor=1;info.colors[i].src_alpha_blend_factor=1;
    }
    return info;
}
static void optins_and_success(void) {
    check("recognized exact render ABI",pc_jf_metal_argument_bytes(34)==32);
    check("null opt-in rejected",pc_jf_metal_enable_render_pipelines(NULL)==0);
    Fixture f;start(&f,ENABLE_LIBRARY,24);Shader s=shader(&f,0);
    RenderInfo info=valid_info(s.function);descriptor(&f,DESC,info,0);RenderArguments args=arguments(&f,0,DESC);
    expect(&f,34,&args,32,UNSUPPORTED);unchanged(&f,args);
    check("default off and late opt-in rejected",!f.mock.calls[34] && !pc_jf_metal_enable_render_pipelines(f.bridge));finish(&f);
    start(&f,ENABLE_RENDER,24);Three bytes={DATA,25,0};expect(&f,114,&bytes,24,UNSUPPORTED);
    Three queue={0,1,0};expect(&f,9,&queue,24,UNSUPPORTED);
    check("render opt-in does not enable other factories",!f.mock.calls[114] && !f.mock.calls[9]);finish(&f);
    start(&f,ENABLE_LIBRARY|ENABLE_RENDER,24);s=shader(&f,0);info=valid_info(s.function);
    info.fragment_function=s.function;info.colors[0].pixel_format=70;info.colors[0].blending_enabled=1;
    info.colors[0].dst_rgb_blend_factor=18;info.colors[0].alpha_blend_operation=4;
    info.depth_pixel_format=260;info.stencil_pixel_format=260;info.input_primitive_topology=3;
    info.immutable_vertex_buffers=0x40000001;info.immutable_fragment_buffers=0x7fffffff;
    memset(info.padding0,0xa5,3);memset(info.padding1,0x5a,6);info.logic_operation=15;
    descriptor(&f,DESC+1,info,0);f.mock.mutate_descriptor=1;
    uint64_t p=pipeline(&f,arguments(&f,0,DESC+1));f.mock.mutate_descriptor=0;
    check("native success publishes genuine nil error",output(&f,16)==0);
    expect(&f,0,&p,8,OK);release(&f,p);
    release(&f,s.data);release(&f,s.library);release(&f,s.function);release(&f,f.array);
    check("pipeline independent of input parent leases",find_native(&f.mock,f.mock.last_pipeline)->refs==1);
    release(&f,p);expect(&f,1,&p,8,BAD_HANDLE);finish(&f);
}
static void scalar_and_memory_boundaries(void) {
    Fixture f;start(&f,ENABLE_LIBRARY|ENABLE_RENDER,32);Shader s=shader(&f,0);
    RenderInfo good=valid_info(s.function),bad;RenderArguments args=arguments(&f,0,DESC);
    const unsigned invalid_byte_offsets[]={4,5,6,7,8,9,10,11,96,97,98,99,140,141,142,143,161};
    for(unsigned i=0;i<sizeof(invalid_byte_offsets)/sizeof(invalid_byte_offsets[0]);i++) {
        bad=good;((unsigned char *)&bad)[invalid_byte_offsets[i]]=255;descriptor(&f,DESC,bad,0);
        expect(&f,34,&args,32,BAD_ARGUMENT);unchanged(&f,args);
    }
    for(unsigned i=0;i<8;i++) {
        bad=good;bad.colors[i].blending_enabled=2;descriptor(&f,DESC,bad,0);expect(&f,34,&args,32,BAD_ARGUMENT);
        bad=good;bad.colors[i].write_mask=16;descriptor(&f,DESC,bad,0);expect(&f,34,&args,32,BAD_ARGUMENT);
    }
    bad=good;bad.immutable_vertex_buffers=0x80000000;descriptor(&f,DESC,bad,0);expect(&f,34,&args,32,BAD_ARGUMENT);
    bad=good;bad.immutable_fragment_buffers=0x80000000;descriptor(&f,DESC,bad,0);expect(&f,34,&args,32,BAD_ARGUMENT);
    bad=good;bad.input_primitive_topology=4;descriptor(&f,DESC,bad,0);expect(&f,34,&args,32,BAD_ARGUMENT);
    bad=good;bad.max_tessellation_factor=0;descriptor(&f,DESC,bad,0);expect(&f,34,&args,32,BAD_ARGUMENT);
    RenderInfo unsupported[8];for(unsigned i=0;i<8;i++)unsupported[i]=good;
    unsupported[0].logic_operation_enabled=1;unsupported[1].binary_archive_for_serialization=DESC;
    unsupported[2].binary_archives_for_lookup=DESC;unsupported[3].num_binary_archives_for_lookup=1;
    unsupported[4].fail_on_binary_archive_miss=1;unsupported[5].raster_sample_count=3;
    unsupported[6].colors[0].pixel_format=99;unsupported[7].depth_pixel_format=255;
    for(unsigned i=0;i<8;i++){descriptor(&f,DESC,unsupported[i],0);expect(&f,34,&args,32,UNSUPPORTED);unchanged(&f,args);}
    check("all malformed or unsupported scalars fail before native work",f.mock.calls[34]==0);
    descriptor(&f,DESC,good,0);
    for(unsigned i=0;i<sizeof(good);i++) {
        f.guest.denied_read=DESC+i;f.guest.denied_read_bytes=1;
        expect(&f,34,&args,32,DENIED);unchanged(&f,args);
    }
    f.guest.denied_read_bytes=0;
    for(unsigned i=0;i<16;i++) {
        f.guest.denied_write=ARG+16+i;f.guest.denied_write_bytes=1;
        expect(&f,34,&args,32,DENIED);unchanged(&f,args);
    }
    f.guest.denied_write_bytes=0;
    const uint64_t pointers[]={0,UINT64_MAX,UINT64_MAX-sizeof(good)+1,BASE+sizeof(f.guest.bytes)-sizeof(good)+1};
    for(unsigned i=0;i<4;i++){RenderArguments a=args;a.descriptor=pointers[i];expect(&f,34,&a,32,DENIED);unchanged(&f,a);}
    f.guest.read_error=DESC;f.guest.read_error_bytes=1;uint32_t status;
    check("descriptor copy fault propagates",invoke(&f,34,&args,32,&status)==COPY_ERROR);unchanged(&f,args);
    f.guest.read_error=ARG;check("outer copy fault propagates",invoke(&f,34,&args,32,&status)==COPY_ERROR);unchanged(&f,args);
    f.guest.read_error_bytes=0;
    expect(&f,34,&args,31,BAD_ARGUMENT);
    check("preflight failures preserve native ownership",f.mock.calls[34]==0);finish(&f);
}
static void binding_and_supported_fields(void) {
    Fixture f;start(&f,ENABLE_LIBRARY|ENABLE_RENDER,32);Shader a=shader(&f,0),b=shader(&f,1);
    RenderInfo info=valid_info(a.function);RenderArguments args=arguments(&f,0,DESC);
    const uint64_t wrong[]={0,UINT64_MAX,NATIVE_FUNCTION0,f.array,f.devices[0],a.library,a.data,b.function};
    for(unsigned i=0;i<8;i++){info.vertex_function=wrong[i];descriptor(&f,DESC,info,0);expect(&f,34,&args,32,BAD_HANDLE);unchanged(&f,args);}
    info=valid_info(a.function);
    for(unsigned i=1;i<8;i++){info.fragment_function=wrong[i];descriptor(&f,DESC,info,0);expect(&f,34,&args,32,BAD_HANDLE);unchanged(&f,args);}
    info=valid_info(a.function);info.fragment_function=b.function;descriptor(&f,DESC,info,0);expect(&f,34,&args,32,BAD_HANDLE);
    info=valid_info(a.function);release(&f,a.function);descriptor(&f,DESC,info,0);expect(&f,34,&args,32,BAD_HANDLE);
    Three lookup={a.library,NAME,0};expect(&f,26,&lookup,24,OK);a.function=output(&f,16);
    check("retired function handle never reused",a.function!=info.vertex_function);
    check("bad function bindings avoid native render compilation",f.mock.calls[34]==0);
    const uint32_t colors[]={0,70,71,80,81},depth[]={0,252,260},stencil[]={0,253,260};
    for(unsigned i=0;i<5;i++)for(unsigned sample=1;sample<=8;sample*=2) {
        info=valid_info(a.function);info.colors[0].pixel_format=colors[i];info.raster_sample_count=(uint8_t)sample;
        info.depth_pixel_format=depth[i%3];info.stencil_pixel_format=stencil[i%3];
        info.input_primitive_topology=i%4;info.tessellation_partition_mode=i%4;
        info.tessellation_factor_step=i%4;info.tessellation_output_winding_order=i%2;
        info.max_tessellation_factor=(uint8_t)(1+i*15);info.immutable_vertex_buffers=1U<<i;
        info.immutable_fragment_buffers=1U<<(30-i);descriptor(&f,DESC,info,0);
        uint64_t p=pipeline(&f,args);release(&f,p);
    }
    // Descriptor aliases both output words: snapshot before publication.
    info=valid_info(a.function);descriptor(&f,ARG+16,info,0);args=arguments(&f,0,ARG+16);
    args.error=word(&info,0);args.pipeline=word(&info,8);
    uint64_t p=pipeline(&f,args);check("alias writes genuine nil error and opaque PSO",output(&f,16)==0 && output(&f,24)==p);
    release(&f,p);finish(&f);
}
static void factories_and_failure_cleanup(void) {
    Fixture f;start(&f,ENABLE_LIBRARY|ENABLE_RENDER,24);Shader s=shader(&f,0);
    descriptor(&f,DESC,valid_info(s.function),0);RenderArguments args=arguments(&f,0,DESC);
    uint64_t baseline=total_references(&f.mock);uint32_t status;
    f.mock.fail_code=34;expect(&f,34,&args,32,FAILED);unchanged(&f,args);
    check("provider failure transfers no factory lease",total_references(&f.mock)==baseline);
    f.mock.return_nil_pipeline=1;expect(&f,34,&args,32,OK);
    check("native nil pipeline and error remain nil",output(&f,16)==0 && output(&f,24)==0);
    f.mock.return_error=1;expect(&f,34,&args,32,OK);uint64_t error=output(&f,16);
    check("genuine compilation failure has opaque NSError and nil PSO",error && error!=NATIVE_ERROR && output(&f,24)==0);release(&f,error);
    f.mock.return_nil_pipeline=0;f.guest.fail_write=1;
    check("atomic pair publication failure propagates",invoke(&f,34,&args,32,&status)==COPY_ERROR);unchanged(&f,args);
    check("both unpublished owned outputs rolled back",total_references(&f.mock)==baseline);
    uint64_t p=pipeline(&f,args);error=output(&f,16);uint64_t native=f.mock.last_pipeline;
    f.mock.override_pipeline=native;uint64_t second=pipeline(&f,args),second_error=output(&f,16);
    check("immutable factory aliases preserve identities and own separate references",p==second && error==second_error && find_native(&f.mock,native)->refs==2);
    release(&f,second);release(&f,second_error);baseline=total_references(&f.mock);f.guest.fail_write=1;
    check("alias publication failure propagates",invoke(&f,34,&args,32,&status)==COPY_ERROR);unchanged(&f,args);
    check("alias rollback preserves existing ownership",total_references(&f.mock)==baseline);
    Shader other=shader(&f,1);
    descriptor(&f,DESC,valid_info(other.function),1);RenderArguments other_args=arguments(&f,1,DESC);
    baseline=total_references(&f.mock);expect(&f,34,&other_args,32,BAD_HANDLE);unchanged(&f,other_args);
    check("native pipeline identity cannot migrate between devices",total_references(&f.mock)==baseline);
    descriptor(&f,DESC,valid_info(s.function),0);
    f.mock.override_pipeline=NATIVE_FUNCTION0;expect(&f,34,&args,32,BAD_HANDLE);unchanged(&f,args);
    check("wrong-kind result rolled back with error",total_references(&f.mock)==baseline);
    f.mock.override_pipeline=0;f.mock.override_error=NATIVE_FUNCTION0;expect(&f,34,&args,32,BAD_HANDLE);unchanged(&f,args);
    check("wrong-kind error rolled back with PSO",total_references(&f.mock)==baseline);
    f.mock.override_error=0;release(&f,p);release(&f,error);finish(&f);
    start(&f,ENABLE_LIBRARY|ENABLE_RENDER,6);s=shader(&f,0);descriptor(&f,DESC,valid_info(s.function),0);args=arguments(&f,0,DESC);
    expect(&f,34,&args,32,NO_CAPACITY);check("both output slots reserved before native factory",f.mock.calls[34]==0);finish(&f);
    start(&f,ENABLE_LIBRARY|ENABLE_RENDER,24);s=shader(&f,0);descriptor(&f,DESC,valid_info(s.function),0);args=arguments(&f,0,DESC);
    f.guest.fail_write=1;f.mock.fail_code=1;f.mock.return_error=1;baseline=total_references(&f.mock);
    check("failed rollback keeps copy error",invoke(&f,34,&args,32,&status)==COPY_ERROR);unchanged(&f,args);
    PCJitFreeMetalStats stats;pc_jf_metal_stats(f.bridge,&stats);
    check("quarantined owned error remains hidden",stats.cleanup_failures==1 && total_references(&f.mock)==baseline+1);
    finish_with_failures(&f,1);
    start(&f,ENABLE_LIBRARY|ENABLE_RENDER,24);s=shader(&f,0);descriptor(&f,DESC,valid_info(s.function),0);
    (void)pipeline(&f,arguments(&f,0,DESC));finish(&f); // outstanding factory lease must be destroyed
}
int main(void) {
    optins_and_success();scalar_and_memory_boundaries();binding_and_supported_fields();factories_and_failure_cleanup();
    printf("{\"passed\":true,\"checks\":%u,\"scope\":\"Render pipeline ABI and ownership mock only\",\"gtaVTested\":false}\n",checks);return 0;
}
