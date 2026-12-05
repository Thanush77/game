/* SPDX-License-Identifier: GPL-2.0-or-later
 * Ordinary original DXMT loader/device diagnostic. Does not qualify pixels.
 */
#define COBJMACROS
#include "windows.h"
#include "d3d11.h"
#include "dxgi.h"
__declspec(dllexport) volatile DWORD D3DProcessStage, D3DProcessChecks, D3DProcessError;
__declspec(dllexport) volatile HRESULT D3DProcessHRESULT;
__declspec(dllexport) volatile DWORD D3DProcessFeatureLevel;
__declspec(dllexport) volatile ULONGLONG D3DProcessFactory, D3DProcessDevice, D3DProcessContext;
typedef HRESULT (WINAPI *factory_proc)(REFIID,void **);
typedef HRESULT (WINAPI *device_proc)(IDXGIAdapter *,D3D_DRIVER_TYPE,HMODULE,UINT,
    const D3D_FEATURE_LEVEL *,UINT,UINT,ID3D11Device **,D3D_FEATURE_LEVEL *,ID3D11DeviceContext **);
static const GUID factory_id={0x770aae78,0xf26f,0x4dba,{0xa8,0x29,0x25,0x3c,0x83,0xd1,0xb3,0x87}};
DWORD WINAPI D3DProcessMain(void *peb)
{
    (void)peb;
    HMODULE dxgi=NULL,d3d=NULL;
    IDXGIFactory1 *factory=NULL;
    ID3D11Device *device=NULL;
    ID3D11DeviceContext *context=NULL;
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
failed:
    D3DProcessError=GetLastError();
    if(context)ID3D11DeviceContext_Release(context);
    if(device)ID3D11Device_Release(device);
    if(factory)IDXGIFactory1_Release(factory);
    if(d3d)FreeLibrary(d3d);
    if(dxgi)FreeLibrary(dxgi);
    return D3DProcessStage==5 ? 0 : D3DProcessStage;
}
