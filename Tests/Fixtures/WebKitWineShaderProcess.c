/* SPDX-License-Identifier: GPL-2.0-or-later
 * Authored D3D device and real original DXBC parser/reflection diagnostic.
 * Optional original SM50 compilation; no draw, game or frame-rate qualification.
 */
#define COBJMACROS
#include "windows.h"
#include "d3d11.h"
#include "dxgi.h"
#ifdef PC_WK_SHADER_LIBRARY
#include "JitFreeMetalBridge.h"
#endif
__declspec(dllexport) volatile DWORD D3DProcessStage, D3DProcessChecks, D3DProcessError;
__declspec(dllexport) volatile HRESULT D3DProcessHRESULT;
__declspec(dllexport) volatile DWORD D3DProcessFeatureLevel;
__declspec(dllexport) volatile ULONGLONG D3DProcessFactory, D3DProcessDevice, D3DProcessContext;
typedef HRESULT (WINAPI *factory_proc)(REFIID,void **);
typedef HRESULT (WINAPI *device_proc)(IDXGIAdapter *,D3D_DRIVER_TYPE,HMODULE,UINT,
    const D3D_FEATURE_LEVEL *,UINT,UINT,ID3D11Device **,D3D_FEATURE_LEVEL *,ID3D11DeviceContext **);
static const GUID factory_id={0x770aae78,0xf26f,0x4dba,{0xa8,0x29,0x25,0x3c,0x83,0xd1,0xb3,0x87}};
static const DWORD vs_code[] =
{
#if 0
    float4 main(float4 position : POSITION) : SV_POSITION
    {
        return position;
    }
#endif
    0x43425844, 0x4fb19b86, 0x955fa240, 0x1a630688, 0x24eb9db4, 0x00000001, 0x000001e0, 0x00000006,
    0x00000038, 0x00000084, 0x000000d0, 0x00000134, 0x00000178, 0x000001ac, 0x53414e58, 0x00000044,
    0x00000044, 0xfffe0200, 0x00000020, 0x00000024, 0x00240000, 0x00240000, 0x00240000, 0x00240000,
    0x00240000, 0xfffe0200, 0x0200001f, 0x80000005, 0x900f0000, 0x02000001, 0xc00f0000, 0x80e40000,
    0x0000ffff, 0x50414e58, 0x00000044, 0x00000044, 0xfffe0200, 0x00000020, 0x00000024, 0x00240000,
    0x00240000, 0x00240000, 0x00240000, 0x00240000, 0xfffe0200, 0x0200001f, 0x80000005, 0x900f0000,
    0x02000001, 0xc00f0000, 0x80e40000, 0x0000ffff, 0x396e6f41, 0x0000005c, 0x0000005c, 0xfffe0200,
    0x00000034, 0x00000028, 0x00240000, 0x00240000, 0x00240000, 0x00240000, 0x00240001, 0x00000000,
    0xfffe0200, 0x0200001f, 0x80000005, 0x900f0000, 0x04000004, 0xc0030000, 0x90ff0000, 0xa0e40000,
    0x90e40000, 0x02000001, 0xc00c0000, 0x90e40000, 0x0000ffff, 0x52444853, 0x0000003c, 0x00010040,
    0x0000000f, 0x0300005f, 0x001010f2, 0x00000000, 0x04000067, 0x001020f2, 0x00000000, 0x00000001,
    0x05000036, 0x001020f2, 0x00000000, 0x00101e46, 0x00000000, 0x0100003e, 0x4e475349, 0x0000002c,
    0x00000001, 0x00000008, 0x00000020, 0x00000000, 0x00000000, 0x00000003, 0x00000000, 0x00000f0f,
    0x49534f50, 0x4e4f4954, 0xababab00, 0x4e47534f, 0x0000002c, 0x00000001, 0x00000008, 0x00000020,
    0x00000000, 0x00000001, 0x00000003, 0x00000000, 0x0000000f, 0x505f5653, 0x5449534f, 0x004e4f49,
};

static const DWORD ps_texture_code[] =
{
#if 0
    Texture2D t;
    SamplerState s;

    float4 main(float4 position : SV_POSITION) : SV_Target
    {
        float2 p;

        p.x = position.x / 640.0f;
        p.y = position.y / 480.0f;
        return t.Sample(s, p);
    }
#endif
    0x43425844, 0x1ce9b612, 0xc8176faa, 0xd37844af, 0xdb515605, 0x00000001, 0x00000134, 0x00000003,
    0x0000002c, 0x00000060, 0x00000094, 0x4e475349, 0x0000002c, 0x00000001, 0x00000008, 0x00000020,
    0x00000000, 0x00000001, 0x00000003, 0x00000000, 0x0000030f, 0x505f5653, 0x5449534f, 0x004e4f49,
    0x4e47534f, 0x0000002c, 0x00000001, 0x00000008, 0x00000020, 0x00000000, 0x00000000, 0x00000003,
    0x00000000, 0x0000000f, 0x545f5653, 0x65677261, 0xabab0074, 0x52444853, 0x00000098, 0x00000040,
    0x00000026, 0x0300005a, 0x00106000, 0x00000000, 0x04001858, 0x00107000, 0x00000000, 0x00005555,
    0x04002064, 0x00101032, 0x00000000, 0x00000001, 0x03000065, 0x001020f2, 0x00000000, 0x02000068,
    0x00000001, 0x0a000038, 0x00100032, 0x00000000, 0x00101046, 0x00000000, 0x00004002, 0x3acccccd,
    0x3b088889, 0x00000000, 0x00000000, 0x09000045, 0x001020f2, 0x00000000, 0x00100046, 0x00000000,
    0x00107e46, 0x00000000, 0x00106000, 0x00000000, 0x0100003e,
};


__declspec(dllexport) volatile ULONGLONG D3DProcessVertexShader, D3DProcessPixelShader;
__declspec(dllexport) volatile DWORD D3DProcessCompiledShaders;
__declspec(dllexport) volatile DWORD D3DProcessCompiledLibraries,D3DProcessCompiledFunctions,D3DProcessCompiledBytes,D3DProcessCompiledPipeline;
#ifdef PC_WK_SHADER_COMPILE
typedef int (*shader_init_proc)(const void *,SIZE_T,void **,void *,void **);
typedef int (*shader_compile_proc)(void *,void *,const char *,void **,void **);
typedef void (*shader_destroy_proc)(void *);
static BOOL compile_shader(HMODULE metal,const void *code,SIZE_T size,ULONGLONG *output_function)
{
    (void)output_function;
    shader_init_proc initialize=(shader_init_proc)GetProcAddress(metal,"SM50Initialize");
    shader_compile_proc compile=(shader_compile_proc)GetProcAddress(metal,"SM50Compile");
    shader_destroy_proc destroy=(shader_destroy_proc)GetProcAddress(metal,"SM50Destroy");
    shader_destroy_proc destroy_bitcode=(shader_destroy_proc)GetProcAddress(metal,"SM50DestroyBitcode");
    shader_destroy_proc free_error=(shader_destroy_proc)GetProcAddress(metal,"SM50FreeError");
    void *shader=NULL,*bitcode=NULL,*error=NULL;ULONGLONG reflection[9]={0};
    struct {void *next;DWORD type,version;} common={NULL,2,310};
#ifdef PC_WK_SHADER_LIBRARY
    struct {DWORD reg,slot,offset,format,step;} element={0,0,0,29,2};
    struct {void *next;DWORD type,index_format,slot_mask,num_elements;void *elements;} layout={NULL,4,0,1,1,&element};
    _Static_assert(sizeof(element)==20,"original IA element ABI");
    _Static_assert(sizeof(layout)==32,"original IA layout ABI");
    // Match DXMT's vertex variant: pull POSITION from the IA buffer table,
    // instead of leaving stage-in attributes requiring a Metal vertex descriptor.
    if(code==vs_code)common.next=&layout;
#endif
    BOOL ok=FALSE;
    if(!initialize||!compile||!destroy||!destroy_bitcode||!free_error)return FALSE;
    if(initialize(code,size,&shader,reflection,&error)||!shader)goto cleanup;
    if(compile(shader,&common,"main",&bitcode,&error)||!bitcode)goto cleanup;
#ifdef PC_WK_SHADER_LIBRARY
    {
        typedef void (*get_bitcode_proc)(void *,void *);
        typedef ULONGLONG (*devices_proc)(void);
        typedef ULONGLONG (*object_proc)(ULONGLONG,ULONGLONG);
        typedef ULONGLONG (*library_proc)(ULONGLONG,ULONGLONG,ULONGLONG *);
        typedef ULONGLONG (*function_proc)(ULONGLONG,const char *);
        typedef void (*release_proc)(ULONGLONG);
        get_bitcode_proc get_data=(get_bitcode_proc)GetProcAddress(metal,"SM50GetCompiledBitcode");
        devices_proc devices=(devices_proc)GetProcAddress(metal,"WMTCopyAllDevices");
        object_proc object=(object_proc)GetProcAddress(metal,"NSArray_object");
        object_proc dispatch_data=(object_proc)GetProcAddress(metal,"DispatchData_alloc_init");
        library_proc create_library=(library_proc)GetProcAddress(metal,"MTLDevice_newLibrary");
        function_proc create_function=(function_proc)GetProcAddress(metal,"MTLLibrary_newFunction");
        release_proc release=(release_proc)GetProcAddress(metal,"NSObject_release");
        struct {const void *data;ULONGLONG size;} compiled={0};
        ULONGLONG array=0,data=0,library=0,function=0,native_error=0;
        if(!get_data||!devices||!object||!dispatch_data||!create_library||!create_function||!release)goto cleanup;
        get_data(bitcode,&compiled);
        if(!compiled.data||!compiled.size||compiled.size>16*1024*1024)goto cleanup;
        D3DProcessCompiledBytes+=(DWORD)compiled.size;
        array=devices();
        if(array){ULONGLONG device=object(array,0);data=dispatch_data((ULONGLONG)(ULONG_PTR)compiled.data,compiled.size);
            if(device&&data)library=create_library(device,data,&native_error);}
        if(library&&!native_error){D3DProcessCompiledLibraries++;function=create_function(library,"main");if(function)D3DProcessCompiledFunctions++;}
        ok=function&&library&&!native_error;
        if(ok&&output_function){*output_function=function;function=0;}
        if(function)release(function);if(library)release(library);if(native_error)release(native_error);if(data)release(data);if(array)release(array);
        if(!ok)goto cleanup;
    }
#endif
    ok=TRUE;
cleanup:
    if(error)free_error(error);
    if(bitcode)destroy_bitcode(bitcode);
    if(shader)destroy(shader);
    return ok;
}
#ifdef PC_WK_SHADER_LIBRARY
static BOOL create_pipeline(HMODULE metal,ULONGLONG vertex,ULONGLONG fragment)
{
    typedef ULONGLONG (*devices_proc)(void);
    typedef ULONGLONG (*object_proc)(ULONGLONG,ULONGLONG);
    typedef ULONGLONG (*pipeline_proc)(ULONGLONG,const PCJitFreeMetalRenderPipelineInfo *,ULONGLONG *);
    typedef void (*release_proc)(ULONGLONG);
    devices_proc devices=(devices_proc)GetProcAddress(metal,"WMTCopyAllDevices");
    object_proc object=(object_proc)GetProcAddress(metal,"NSArray_object");
    pipeline_proc create=(pipeline_proc)GetProcAddress(metal,"MTLDevice_newRenderPipelineState");
    release_proc release=(release_proc)GetProcAddress(metal,"NSObject_release");
    if(!devices||!object||!create||!release)return FALSE;
    PCJitFreeMetalRenderPipelineInfo info={0};
    info.colors[0].pixel_format=70;info.colors[0].write_mask=15;
    info.rasterization_enabled=1;info.raster_sample_count=1;
    info.vertex_function=vertex;info.fragment_function=fragment;info.input_primitive_topology=3;
    info.max_tessellation_factor=1;
    ULONGLONG array=devices(),pipeline=0,error=0;
    if(array){ULONGLONG device=object(array,0);if(device)pipeline=create(device,&info,&error);}
    BOOL ok=pipeline&&!error;
    if(pipeline)release(pipeline);if(error)release(error);if(array)release(array);
    return ok;
}
#endif
#endif
DWORD WINAPI D3DShaderMain(void *peb)
{
    (void)peb;
    HMODULE dxgi=NULL,d3d=NULL;
    IDXGIFactory1 *factory=NULL;
    ID3D11Device *device=NULL;
    ID3D11DeviceContext *context=NULL;
    ID3D11VertexShader *vertex=NULL;ID3D11PixelShader *pixel=NULL;
    factory_proc create_factory;
    device_proc create_device;
    const D3D_FEATURE_LEVEL levels[]={D3D_FEATURE_LEVEL_10_0};
    D3D_FEATURE_LEVEL selected=0;
    D3DProcessStage=1;
    SetLastError(0);
    dxgi=LoadLibraryW(L"dxgi.dll");
    if(!dxgi)goto failed;
    D3DProcessChecks|=1;
    D3DProcessStage=2;
    SetLastError(0);
    d3d=LoadLibraryW(L"d3d11.dll");
    if(!d3d)goto failed;
    D3DProcessChecks|=2;
    create_factory=(factory_proc)GetProcAddress(dxgi,"CreateDXGIFactory1");
    create_device=(device_proc)GetProcAddress(d3d,"D3D11CreateDevice");
    if(!create_factory || !create_device)goto failed;
    D3DProcessChecks|=4;
    D3DProcessStage=3;
    D3DProcessHRESULT=create_factory(&factory_id,(void **)&factory);
    D3DProcessFactory=(ULONGLONG)(ULONG_PTR)factory;
    if(FAILED(D3DProcessHRESULT) || !factory)goto failed;
    D3DProcessChecks|=8;
    D3DProcessStage=4;
    D3DProcessHRESULT=create_device(NULL,D3D_DRIVER_TYPE_HARDWARE,NULL,0,levels,1,D3D11_SDK_VERSION,
                                   &device,&selected,&context);
    D3DProcessDevice=(ULONGLONG)(ULONG_PTR)device;
    D3DProcessContext=(ULONGLONG)(ULONG_PTR)context;
    D3DProcessFeatureLevel=(DWORD)selected;
    if(FAILED(D3DProcessHRESULT) || !device || !context || selected!=D3D_FEATURE_LEVEL_10_0)goto failed;
    D3DProcessChecks|=16;
    D3DProcessStage=5;
    D3DProcessHRESULT=ID3D11Device_CreateVertexShader(device,vs_code,sizeof(vs_code),NULL,&vertex);
    D3DProcessVertexShader=(ULONGLONG)(ULONG_PTR)vertex;
    if(FAILED(D3DProcessHRESULT)||!vertex)goto failed;
    D3DProcessChecks|=32;D3DProcessStage=6;
    D3DProcessHRESULT=ID3D11Device_CreatePixelShader(device,ps_texture_code,sizeof(ps_texture_code),NULL,&pixel);
    D3DProcessPixelShader=(ULONGLONG)(ULONG_PTR)pixel;
    if(FAILED(D3DProcessHRESULT)||!pixel)goto failed;
    D3DProcessChecks|=64;D3DProcessStage=8;
#ifdef PC_WK_SHADER_COMPILE
    {
        HMODULE metal=LoadLibraryW(L"winemetal.dll");
        if(!metal)goto failed;
        ULONGLONG compiled_vertex=0,compiled_pixel=0;
        if(compile_shader(metal,vs_code,sizeof(vs_code),&compiled_vertex))D3DProcessCompiledShaders++;
        if(D3DProcessCompiledShaders==1 && compile_shader(metal,ps_texture_code,sizeof(ps_texture_code),&compiled_pixel))D3DProcessCompiledShaders++;
#ifdef PC_WK_SHADER_LIBRARY
        if(compiled_vertex&&compiled_pixel&&create_pipeline(metal,compiled_vertex,compiled_pixel))D3DProcessCompiledPipeline=1;
        typedef void (*release_proc)(ULONGLONG);
        release_proc release=(release_proc)GetProcAddress(metal,"NSObject_release");
        if(release){if(compiled_vertex)release(compiled_vertex);if(compiled_pixel)release(compiled_pixel);}
#endif
        FreeLibrary(metal);
        if(D3DProcessCompiledShaders!=2)goto failed;
        D3DProcessChecks|=128;D3DProcessStage=9;
#ifdef PC_WK_SHADER_LIBRARY
        if(D3DProcessCompiledLibraries!=2||D3DProcessCompiledFunctions!=2)goto failed;
        D3DProcessChecks|=256;D3DProcessStage=10;
        if(!D3DProcessCompiledPipeline)goto failed;
        D3DProcessChecks|=512;D3DProcessStage=11;
#endif
    }
#endif
failed:
    if(pixel)ID3D11PixelShader_Release(pixel);
    if(vertex)ID3D11VertexShader_Release(vertex);
    D3DProcessError=GetLastError();
    if(context)ID3D11DeviceContext_Release(context);
    if(device)ID3D11Device_Release(device);
    if(factory)IDXGIFactory1_Release(factory);
    if(d3d)FreeLibrary(d3d);
    if(dxgi)FreeLibrary(dxgi);
    return D3DProcessStage==
#ifdef PC_WK_SHADER_LIBRARY
        11
#elif defined(PC_WK_SHADER_COMPILE)
        9
#else
        8
#endif
        ? 0 : D3DProcessStage;
}
