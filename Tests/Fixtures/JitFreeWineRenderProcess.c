// SPDX-License-Identifier: GPL-2.0-or-later
// Ordinary Win64 process: genuine Wine loads and initializes DXMT wrappers.
// A render-pass clear is real GPU rendering, not Direct3D or a game workload.
#include "ntstatus.h"
#include "windef.h"
#include "winbase.h"
#include "winternl.h"
#include "winemetal.h"

_Static_assert(sizeof(struct WMTTextureInfo)==48,"Pinned texture ABI");
_Static_assert(sizeof(struct WMTRenderPassInfo)==664,"Pinned render ABI");
__declspec(dllexport) volatile ULONG FreshProcessChecks,RenderStatus,RenderPolls;
__declspec(dllexport) volatile ULONGLONG RenderTextureHandle;
DWORD WINAPI FreshProcessMain(void *peb) {
    if (peb!=NtCurrentTeb()->Peb || !GetProcessHeap()) return 1;
    FreshProcessChecks|=1;
    HMODULE library=GetModuleHandleW(L"winemetal.dll");
    ULONGLONG token=0,original=0;
    if (!library || NtQueryVirtualMemory(0,library,(MEMORY_INFORMATION_CLASS)1000,&token,7,(SIZE_T *)1)!=STATUS_INFO_LENGTH_MISMATCH ||
        NtQueryVirtualMemory((HANDLE)-1,library,(MEMORY_INFORMATION_CLASS)1000,&token,7,(SIZE_T *)1)!=STATUS_INFO_LENGTH_MISMATCH ||
        NtQueryVirtualMemory(0,library,(MEMORY_INFORMATION_CLASS)1000,&token,8,(SIZE_T *)1)!=STATUS_INVALID_HANDLE ||
        NtQueryVirtualMemory((HANDLE)-1,(char *)library+1,(MEMORY_INFORMATION_CLASS)1000,&token,8,0)!=STATUS_INVALID_PARAMETER ||
        NtQueryVirtualMemory((HANDLE)-1,GetModuleHandleW(L"ntdll.dll"),(MEMORY_INFORMATION_CLASS)1000,&token,8,0)!=STATUS_INVALID_PARAMETER ||
        NtQueryVirtualMemory((HANDLE)-1,library,(MEMORY_INFORMATION_CLASS)1000,&token,8,(SIZE_T *)1) || !token) return 2;
    original=token;
    if (NtQueryVirtualMemory((HANDLE)-1,library,(MEMORY_INFORMATION_CLASS)1000,&token,8,(SIZE_T *)&token) || token!=original) return 3;
    FreshProcessChecks|=2;
    obj_handle_t array=WMTCopyAllDevices();
    if (!array || !NSArray_count(array)) return 4;
    obj_handle_t device=NSArray_object(array,0);
    obj_handle_t queue=MTLDevice_newCommandQueue(device,2);
    obj_handle_t command=queue ? MTLCommandQueue_commandBuffer(queue) : 0;
    if (!device || !queue || !command) return 5;
    FreshProcessChecks|=4;
    struct WMTTextureInfo texture_info={.pixel_format=WMTPixelFormatRGBA8Unorm,.width=16,.height=16,.depth=1,
        .array_length=1,.type=WMTTextureType2D,.mipmap_level_count=1,.sample_count=1,
        .usage=WMTTextureUsageRenderTarget,.options=WMTResourceStorageModeShared};
    obj_handle_t texture=MTLDevice_newTexture(device,&texture_info);
    if (!texture) return 6;
    RenderTextureHandle=texture;
    NSObject_release(array);
    FreshProcessChecks|=8;
    struct WMTRenderPassInfo pass={0};
    pass.colors[0].texture=texture;
    pass.colors[0].load_action=WMTLoadActionClear;
    pass.colors[0].store_action=WMTStoreActionStore;
    pass.colors[0].clear_color=(struct WMTClearColor){1,0,0,1};
    pass.default_raster_sample_count=1;
    pass.render_target_array_length=1;
    pass.render_target_height=16;
    pass.render_target_width=16;
    obj_handle_t encoder=MTLCommandBuffer_renderCommandEncoder(command,&pass);
    if (!encoder) return 7;
    FreshProcessChecks|=16;
    MTLCommandEncoder_endEncoding(encoder);
    MTLCommandBuffer_commit(command);
    FreshProcessChecks|=32;
    for (ULONG i=0;i<3000;i++) {
        RenderPolls++;
        RenderStatus=MTLCommandBuffer_status(command);
        if (RenderStatus==WMTCommandBufferStatusError) return 8;
        if (RenderStatus==WMTCommandBufferStatusCompleted) { FreshProcessChecks|=64;break; }
        Sleep(1);
    }
    if (!(FreshProcessChecks&64)) return 9;
    NSObject_release(encoder);
    NSObject_release(texture);
    NSObject_release(command);
    NSObject_release(queue);
    FreshProcessChecks|=128;
    return 0;
}
