// SPDX-License-Identifier: GPL-2.0-or-later
// Independent marshalling/ownership tests. This provider is a mock: these
// results do not qualify Objective-C, Metal shaders, Direct3D or gameplay.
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
#define COPY_ERROR 71
#define BASE UINT64_C(0x64000000)
#define ARG (BASE+64)
#define DATA (BASE+512)
#define NAME (BASE+1024)
#define NATIVE_ARRAY UINT64_C(0x110000)
#define NATIVE_DEVICE UINT64_C(0x220000)
#define NATIVE_FUNCTION UINT64_C(0x330000)
#define NATIVE_ERROR UINT64_C(0x440000)
enum { ARRAY, DEVICE, IMMUTABLE_DATA, LIBRARY, FUNCTION, ERROR_OBJECT };

typedef struct {
    unsigned char bytes[4096];
    uint64_t denied_read, denied_write, read_error;
    size_t denied_read_bytes, denied_write_bytes;
    unsigned fail_write, output_writes;
    size_t last_output_bytes;
} Guest;
typedef struct {
    uint64_t identity;
    unsigned kind, refs;
    unsigned char *bytes;
    size_t length;
} Native;
typedef struct {
    Native objects[32];
    unsigned count, calls[126], fail_code;
    unsigned return_error, return_nil_library, return_nil_function;
    unsigned mutate_input;
    Guest *guest;
} Mock;
typedef struct {
    Guest guest;
    Mock mock;
    PCJitFreeMetalGuestMemory memory;
    PCJitFreeMetalBridge *bridge;
    uint64_t array, device;
} Fixture;
typedef struct { uint64_t first, second, result; } Three;
typedef struct { uint64_t device, data, error, library; } LibraryArguments;
_Static_assert(sizeof(Three)==24,"data/function ABI");
_Static_assert(sizeof(LibraryArguments)==32,"library ABI");
typedef struct { uint64_t library, name, constants, count, function, error; } ConstantArguments;
// Independent of the bridge: winemetal.h declares `enum WMTDataType : uint16_t`,
// so each WMTFunctionConstant is {8-byte pointer, u16 type, u16 index, u32 reserved}.
typedef struct { uint64_t data; uint16_t type, index; uint32_t reserved; } GuestConstant;
_Static_assert(sizeof(ConstantArguments)==48 && sizeof(GuestConstant)==16,"function-constant ABI");
#define CONSTANTS (BASE+1536)
#define VALUES (BASE+2048)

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
    if(guest->read_error && overlaps(address,bytes,guest->read_error,1))return COPY_ERROR;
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
static Native *native_object(Mock *mock,uint64_t identity,unsigned kind) {
    Native *object=find_native(mock,identity);
    if(object) { check("native identity keeps its type",object->kind==kind);return object; }
    check("small mock object capacity",mock->count<32);
    object=&mock->objects[mock->count++];
    *object=(Native){.identity=identity,.kind=kind};return object;
}
static uint64_t new_native(Mock *mock,unsigned kind) {
    uint64_t identity=UINT64_C(0x550000)+(uint64_t)mock->count*256;
    Native *object=native_object(mock,identity,kind);object->refs++;return identity;
}
static uint64_t total_references(const Mock *mock) {
    uint64_t total=0;for(unsigned i=0;i<mock->count;i++)total+=mock->objects[i].refs;return total;
}
static int32_t provide(void *context,uint32_t code,void *arguments,size_t bytes) {
    Mock *mock=context;
    check("only reviewed mock operations reach provider",code==0 || code==1 || code==2 || code==3 || code==4 ||
          code==25 || code==26 || code==98 || code==114);
    check("provider receives exact independently declared ABI",bytes==(code==98 ? 48 : code==25 ? 32 :
          code==2 || code==26 || code==114 ? 24 : code==3 ? 16 : 8));
    mock->calls[code]++;
    if(mock->fail_code && mock->fail_code==code) { mock->fail_code=0;return (int32_t)FAILED; }
    if(code==4) {
        Native *array=native_object(mock,NATIVE_ARRAY,ARRAY);array->refs++;
        setword(arguments,0,NATIVE_ARRAY);return 0;
    }
    if(code==114) {
        Three *p=arguments;
        check("provider data pointer is a native snapshot",p->first<BASE || p->first>=BASE+sizeof(mock->guest->bytes));
        uintptr_t start=(uintptr_t)mock->guest->bytes,end=start+sizeof(mock->guest->bytes);
        check("provider snapshot does not alias local guest backing",p->first<start || p->first>=end);
        if(mock->mutate_input)mock->guest->bytes[DATA-BASE]^=0xff;
        p->result=new_native(mock,IMMUTABLE_DATA);
        Native *data=find_native(mock,p->result);
        data->length=(size_t)p->second;data->bytes=malloc(data->length);
        check("mock immutable allocation",data->bytes!=NULL);
        memcpy(data->bytes,(const void *)(uintptr_t)p->first,data->length);return 0;
    }
    uint64_t identity=word(arguments,0);
    Native *object=find_native(mock,identity);
    check("provider receives a known native identity",object!=NULL);
    if(code==0) { object->refs++;return 0; }
    check("provider object has live native ownership",object->refs!=0 || object->kind==DEVICE);
    if(code==1) {
        check("release never over-releases",object->refs!=0);
        object->refs--;
        if(!object->refs) { free(object->bytes);object->bytes=NULL; }
        return 0;
    }
    if(code==3) {
        check("array count receiver",object->kind==ARRAY);setword(arguments,8,1);return 0;
    }
    if(code==2) {
        check("array item receiver and index",object->kind==ARRAY && word(arguments,8)==0);
        (void)native_object(mock,NATIVE_DEVICE,DEVICE);setword(arguments,16,NATIVE_DEVICE);return 0;
    }
    if(code==25) {
        LibraryArguments *p=arguments;
        Native *data=find_native(mock,p->data);
        check("library input receiver and immutable data",object->kind==DEVICE && data && data->kind==IMMUTABLE_DATA && data->refs);
        p->error=0;p->library=0;
        if(mock->return_error) {
            Native *error=native_object(mock,NATIVE_ERROR,ERROR_OBJECT);error->refs++;p->error=error->identity;
        }
        if(!mock->return_nil_library)p->library=new_native(mock,LIBRARY);
        return 0;
    }
    if(code==98) {
        ConstantArguments *p=arguments;
        uintptr_t start=(uintptr_t)mock->guest->bytes,end=start+sizeof(mock->guest->bytes);
        check("specialized function receiver",object->kind==LIBRARY);
        check("specialized function receives copied name",strcmp((const char *)(uintptr_t)p->name,"clear_buffer_uint")==0 &&
              (p->name<start || p->name>=end));
        const GuestConstant *c=(const GuestConstant *)(uintptr_t)p->constants;
        check("constant table is a native snapshot",p->count==2 && c && ((uintptr_t)c<start || (uintptr_t)c>=end));
        check("bool constant copied with its index",c[0].type==53 && c[0].index==0x100 && *(const uint8_t *)(uintptr_t)c[0].data==1 &&
              (c[0].data<start || c[0].data>=end));
        int32_t value;memcpy(&value,(const void *)(uintptr_t)c[1].data,4);
        check("int constant copied with its index",c[1].type==29 && c[1].index==7 && value==-5 && (c[1].data<start || c[1].data>=end));
        Native *function=native_object(mock,NATIVE_FUNCTION,FUNCTION);function->refs++;p->function=function->identity;
        p->error=0;
        if(mock->return_error) { Native *error=native_object(mock,NATIVE_ERROR,ERROR_OBJECT);error->refs++;p->error=error->identity; }
        return 0;
    }
    Three *p=arguments;
    check("function lookup receiver",object->kind==LIBRARY);
    const char *name=(const char *)(uintptr_t)p->second;
    check("native function receives copied entry name",strcmp(name,"clear_buffer_uint")==0);
    uintptr_t start=(uintptr_t)mock->guest->bytes,end=start+sizeof(mock->guest->bytes);
    check("function name does not alias guest backing",p->second<start || p->second>=end);
    p->result=0;
    if(!mock->return_nil_function) {
        Native *function=native_object(mock,NATIVE_FUNCTION,FUNCTION);function->refs++;p->result=function->identity;
    }
    return 0;
}
static void start(Fixture *fixture,int enabled) {
    memset(fixture,0,sizeof(*fixture));fixture->mock.guest=&fixture->guest;
    fixture->memory=(PCJitFreeMetalGuestMemory){&fixture->guest,access_guest,read_guest,write_guest};
    PCJitFreeMetalProvider provider={&fixture->mock,provide,NULL};
    fixture->bridge=pc_jf_metal_create(&provider,PC_JF_METAL_MODULE_TOKEN,16);
    check("create independent bridge",fixture->bridge!=NULL);
    if(enabled) {
        check("library opt-in accepted",pc_jf_metal_enable_library_loading(fixture->bridge)==1);
        check("library opt-in is one-shot",pc_jf_metal_enable_library_loading(fixture->bridge)==0);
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
    check("guest call transport result",error==0);check("guest NTSTATUS",status==wanted);
}
static uint64_t output(Fixture *fixture,size_t offset) { return word(fixture->guest.bytes+(ARG-BASE),offset); }
static void device(Fixture *fixture) {
    uint64_t copy=0;expect(fixture,4,&copy,8,OK);fixture->array=output(fixture,0);
    Three item={fixture->array,0,0};expect(fixture,2,&item,24,OK);fixture->device=output(fixture,16);
    check("device identity is opaque",fixture->device!=NATIVE_DEVICE && fixture->device!=0);
}
static uint64_t snapshot(Fixture *fixture) {
    Three data={DATA,25,0};expect(fixture,114,&data,24,OK);
    uint64_t result=output(fixture,16);check("immutable data handle published",result!=0);return result;
}
static uint64_t library(Fixture *fixture,uint64_t data) {
    LibraryArguments arguments={fixture->device,data,UINT64_MAX,UINT64_MAX};
    expect(fixture,25,&arguments,32,OK);
    check("successful library has nil error",output(fixture,16)==0);
    uint64_t result=output(fixture,24);check("real library identity is opaque",result!=0);return result;
}
static uint64_t function(Fixture *fixture,uint64_t library) {
    Three arguments={library,NAME,0};expect(fixture,26,&arguments,24,OK);return output(fixture,16);
}
static void release(Fixture *fixture,uint64_t handle) { expect(fixture,1,&handle,8,OK); }
static void finish_with_failures(Fixture *fixture,uint32_t expected_failures) {
    PCJitFreeMetalStats stats;pc_jf_metal_destroy(fixture->bridge,&stats);fixture->bridge=NULL;
    check("destruction reports no remaining native ownership",stats.native_references==0);
    check("destruction preserves actual cleanup failure count",stats.cleanup_failures==expected_failures);
    check("independent provider confirms all references released",total_references(&fixture->mock)==0);
    for(unsigned i=0;i<fixture->mock.count;i++)check("destruction frees immutable storage",fixture->mock.objects[i].bytes==NULL);
}
static void finish(Fixture *fixture) { finish_with_failures(fixture,0); }
static void disabled_and_snapshot(void) {
    Fixture f;start(&f,0);
    Three data={DATA,25,UINT64_C(0xabcdef)};
    expect(&f,114,&data,24,UNSUPPORTED);
    check("disabled operation leaves provider untouched",f.mock.calls[114]==0);
    check("disabled operation preserves output",output(&f,16)==data.result);
    LibraryArguments blocked_library={0,0,UINT64_C(0x1234),UINT64_C(0x5678)};
    expect(&f,25,&blocked_library,32,UNSUPPORTED);
    check("disabled library preserves both outputs",output(&f,16)==blocked_library.error && output(&f,24)==blocked_library.library);
    Three blocked_function={0,NAME,UINT64_C(0xabcd)};
    expect(&f,26,&blocked_function,24,UNSUPPORTED);
    check("disabled function preserves output",output(&f,16)==blocked_function.result);
    check("all disabled factories leave provider untouched",f.mock.calls[25]==0 && f.mock.calls[26]==0);
    check("cannot opt in after guest execution",pc_jf_metal_enable_library_loading(f.bridge)==0);
    finish(&f);

    start(&f,1);device(&f);f.mock.mutate_input=1;
    uint64_t immutable=snapshot(&f);
    Native *copied=NULL;for(unsigned i=0;i<f.mock.count;i++)if(f.mock.objects[i].kind==IMMUTABLE_DATA)copied=&f.mock.objects[i];
    check("snapshot captures bytes before guest mutation",copied && copied->length==25 &&
          !memcmp(copied->bytes,"original immutable bytes",25));
    check("guest source actually changed",f.guest.bytes[DATA-BASE]!=(unsigned char)'o');
    uint64_t loaded=library(&f,immutable),entry=function(&f,loaded);
    check("function was created",entry!=0);
    release(&f,immutable);release(&f,loaded);
    check("function owns a reference independently of parents",find_native(&f.mock,NATIVE_FUNCTION)->refs==1);
    release(&f,entry);finish(&f);
}
static void repeated_identity_and_errors(void) {
    Fixture f;start(&f,1);device(&f);uint64_t data=snapshot(&f),loaded=library(&f,data);
    uint64_t first=function(&f,loaded),second=function(&f,loaded);
    check("repeated function preserves guest identity",first==second && first!=0);
    check("repeated native factory preserves both owned references",find_native(&f.mock,NATIVE_FUNCTION)->refs==2);
    release(&f,first);
    check("one release preserves the other factory ownership",find_native(&f.mock,NATIVE_FUNCTION)->refs==1);
    release(&f,second);expect(&f,1,&second,8,BAD_HANDLE);
    uint64_t baseline=total_references(&f.mock);f.mock.return_nil_function=1;
    check("missing native function stays nil without acquired ownership",function(&f,loaded)==0 &&
          total_references(&f.mock)==baseline);
    f.mock.return_nil_function=0;

    f.mock.return_error=1;
    LibraryArguments arguments={f.device,data,UINT64_MAX,UINT64_MAX};
    unsigned writes=f.guest.output_writes;
    expect(&f,25,&arguments,32,OK);
    uint64_t error=output(&f,16),both_library=output(&f,24);
    check("both genuine outputs published",error && both_library && error!=both_library);
    check("library outputs use one bounded publication",f.guest.output_writes==writes+1 && f.guest.last_output_bytes==16);
    release(&f,error);release(&f,both_library);
    f.mock.return_nil_library=1;
    expect(&f,25,&arguments,32,OK);error=output(&f,16);
    check("native failure publishes actual owned error and nil library",error && output(&f,24)==0 &&
          find_native(&f.mock,NATIVE_ERROR)->refs==1);
    Three error_as_library={error,NAME,0};expect(&f,26,&error_as_library,24,BAD_HANDLE);
    release(&f,error);finish(&f);
}
static void rejected_memory_and_handles(void) {
    Fixture f;start(&f,1);device(&f);uint64_t data=snapshot(&f),loaded=library(&f,data);
    unsigned library_calls=f.mock.calls[25],function_calls=f.mock.calls[26];
    LibraryArguments arguments={data,data,0,0};expect(&f,25,&arguments,32,BAD_HANDLE);
    arguments=(LibraryArguments){f.device,loaded,0,0};expect(&f,25,&arguments,32,BAD_HANDLE);
    Three lookup={data,NAME,0};expect(&f,26,&lookup,24,BAD_HANDLE);
    release(&f,data);arguments=(LibraryArguments){f.device,data,0,0};expect(&f,25,&arguments,32,BAD_HANDLE);
    check("wrong-kind and stale handles never reach native library",f.mock.calls[25]==library_calls);
    lookup=(Three){loaded,NAME,0};f.guest.denied_read=NAME+3;f.guest.denied_read_bytes=1;
    expect(&f,26,&lookup,24,DENIED);f.guest.denied_read_bytes=0;
    memset(f.guest.bytes+(NAME-BASE),'x',PC_JF_METAL_MAX_FUNCTION_NAME_BYTES);
    expect(&f,26,&lookup,24,BAD_ARGUMENT);
    f.guest.bytes[NAME-BASE]=0;expect(&f,26,&lookup,24,BAD_ARGUMENT);
    memcpy(f.guest.bytes+(NAME-BASE),"clear_buffer_uint",18);
    lookup.second=UINT64_MAX-2;expect(&f,26,&lookup,24,DENIED);
    check("invalid names never reach native function lookup",f.mock.calls[26]==function_calls);
    Three oversized={DATA,(uint64_t)PC_JF_METAL_MAX_LIBRARY_BYTES+1,0};
    unsigned snapshots=f.mock.calls[114];expect(&f,114,&oversized,24,BAD_ARGUMENT);
    Three unreadable={BASE+sizeof(f.guest.bytes)-8,25,0};expect(&f,114,&unreadable,24,DENIED);
    check("invalid byte ranges never reach native data factory",f.mock.calls[114]==snapshots);
    arguments=(LibraryArguments){f.device,0,0,0};
    f.guest.denied_write=ARG+24;f.guest.denied_write_bytes=8;
    expect(&f,25,&arguments,32,DENIED);f.guest.denied_write_bytes=0;
    release(&f,loaded);lookup=(Three){loaded,NAME,0};expect(&f,26,&lookup,24,BAD_HANDLE);
    finish(&f);
}
static void provider_and_copy_failures(void) {
    Fixture f;start(&f,1);device(&f);
    Three bytes={DATA,25,UINT64_C(0xabcdef)};
    uint64_t baseline=total_references(&f.mock);f.mock.fail_code=114;
    expect(&f,114,&bytes,24,FAILED);
    check("provider failure acquires no native reference",total_references(&f.mock)==baseline);
    check("provider failure does not publish output",output(&f,16)==bytes.result);
    f.guest.read_error=DATA;uint32_t status;
    check("source copy error propagated",invoke(&f,114,&bytes,24,&status)==COPY_ERROR);
    f.guest.read_error=0;
    uint64_t data=snapshot(&f),loaded=library(&f,data),entry=function(&f,loaded);
    LibraryArguments arguments={f.device,data,UINT64_C(0x1234),UINT64_C(0x5678)};
    baseline=total_references(&f.mock);f.mock.fail_code=25;
    expect(&f,25,&arguments,32,FAILED);
    check("failed native library call leaves both outputs untouched",output(&f,16)==arguments.error && output(&f,24)==arguments.library);
    check("failed native library call transfers no ownership",total_references(&f.mock)==baseline);
    Three lookup={loaded,NAME,UINT64_C(0xabcd)};f.mock.fail_code=26;
    expect(&f,26,&lookup,24,FAILED);
    check("failed native function preserves output and ownership",output(&f,16)==lookup.result && total_references(&f.mock)==baseline);

    f.guest.fail_write=1;
    check("data output copy failure propagated",invoke(&f,114,&bytes,24,&status)==COPY_ERROR);
    check("unpublished data factory ownership rolled back",total_references(&f.mock)==baseline);
    f.mock.return_error=1;f.guest.fail_write=1;
    check("two-output library copy failure propagated",invoke(&f,25,&arguments,32,&status)==COPY_ERROR);
    check("both unpublished factory references rolled back",total_references(&f.mock)==baseline);
    check("failed two-output write exposes neither handle",output(&f,16)==arguments.error && output(&f,24)==arguments.library);
    f.guest.fail_write=1;
    check("repeated-function copy failure propagated",invoke(&f,26,&lookup,24,&status)==COPY_ERROR);
    check("failed repeated lookup preserves existing ownership",total_references(&f.mock)==baseline &&
          find_native(&f.mock,NATIVE_FUNCTION)->refs==1);
    release(&f,entry);finish(&f);
}
static void failed_rollback_is_hidden(void) {
    Fixture f;start(&f,1);device(&f);
    PCJitFreeMetalStats before,after;pc_jf_metal_stats(f.bridge,&before);
    uint64_t baseline=total_references(&f.mock);
    Three data={DATA,25,UINT64_C(0xabcdef)};
    f.guest.fail_write=1;f.mock.fail_code=1;
    uint32_t status;
    check("failed publication with failed rollback propagates guest error",invoke(&f,114,&data,24,&status)==COPY_ERROR);
    pc_jf_metal_stats(f.bridge,&after);
    check("failed rollback retains real native ownership for destruction",after.native_references==before.native_references+1 &&
          total_references(&f.mock)==baseline+1);
    check("failed rollback is recorded",after.cleanup_failures==before.cleanup_failures+1);
    check("unpublished rollback-failed object exposes no guest handle",after.live_handles==before.live_handles);
    check("failed publication preserves the previous guest output",output(&f,16)==data.result);
    finish_with_failures(&f,1);
}
static void function_constants(void) {
    Fixture f;start(&f,1);device(&f);uint64_t data=snapshot(&f),loaded=library(&f,data);
    const uint8_t yes=1;const int32_t minus=-5;
    memcpy(f.guest.bytes+(VALUES-BASE),&yes,1);memcpy(f.guest.bytes+(VALUES-BASE)+8,&minus,4);
    GuestConstant c[2]={{VALUES,53,0x100,0},{VALUES+8,29,7,0}};
    memcpy(f.guest.bytes+(CONSTANTS-BASE),c,sizeof(c));
    ConstantArguments arguments={loaded,NAME,CONSTANTS,2,UINT64_MAX,UINT64_MAX};
    expect(&f,98,&arguments,48,OK);
    uint64_t made=output(&f,32);
    check("specialized function published with nil error",made!=0 && output(&f,40)==0);
    check("specialized function owns one native reference",find_native(&f.mock,NATIVE_FUNCTION)->refs==1);
    unsigned calls=f.mock.calls[98];
    c[1].type=60;memcpy(f.guest.bytes+(CONSTANTS-BASE),c,sizeof(c));
    expect(&f,98,&arguments,48,BAD_ARGUMENT);
    c[1].type=29;c[1].data=0;memcpy(f.guest.bytes+(CONSTANTS-BASE),c,sizeof(c));
    expect(&f,98,&arguments,48,BAD_ARGUMENT);
    c[1].data=BASE+8192;memcpy(f.guest.bytes+(CONSTANTS-BASE),c,sizeof(c));
    expect(&f,98,&arguments,48,DENIED);
    c[1].data=VALUES+8;memcpy(f.guest.bytes+(CONSTANTS-BASE),c,sizeof(c));
    arguments.count=65;expect(&f,98,&arguments,48,BAD_ARGUMENT);
    arguments.count=2;arguments.constants=BASE+8192;expect(&f,98,&arguments,48,DENIED);
    check("rejected constants never reach native Metal",f.mock.calls[98]==calls);
    arguments.constants=CONSTANTS;f.mock.return_error=1;
    expect(&f,98,&arguments,48,OK);
    uint64_t again=output(&f,32),reported=output(&f,40);
    check("native error is published as an owned handle",again==made && reported!=0 &&
          find_native(&f.mock,NATIVE_ERROR)->refs==1);
    release(&f,made);release(&f,again);release(&f,reported);release(&f,data);release(&f,loaded);
    finish(&f);
}
int main(void) {
    disabled_and_snapshot();
    repeated_identity_and_errors();
    rejected_memory_and_handles();
    provider_and_copy_failures();
    failed_rollback_is_hidden();
    function_constants();
    printf("{\"passed\":true,\"checks\":%u,\"scope\":\"immutable Metal library bridge mock\","
           "\"physicalIPhoneTested\":false,\"gtaVTested\":false}\n",checks);
    return 0;
}
