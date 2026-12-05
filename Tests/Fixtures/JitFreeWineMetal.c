// SPDX-License-Identifier: GPL-2.0-or-later
// Original client of actual Wine DLLs and original DXMT Windows wrappers.
// Device enumeration only: not Direct3D rendering or GTA startup.
#include "ntstatus.h"
#include "windef.h"
#include "winbase.h"
#include "winternl.h"
#include "winemetal.h"

__declspec(dllexport) volatile ULONG MetalChecks, MetalError, MetalQueryChecks;
__declspec(dllexport) volatile ULONGLONG MetalDeviceCount, MetalArrayHandle, MetalDeviceHandle;
__declspec(dllexport) void (CDECL *WineVersionInitialize)(void);
__declspec(dllexport) LDR_DATA_TABLE_ENTRY *(CDECL *WineAllocateModule)(HMODULE,const UNICODE_STRING *,BOOL);
__declspec(dllexport) LIST_ENTRY *WineModuleHash;
__declspec(dllexport) LDR_DDAG_NODE **WineNtdllNode, **WineKernel32Node;
static RTL_BITMAP process_tls_bitmap, process_tls_expansion_bitmap;

__declspec(dllexport) ULONGLONG ProcessBootstrap(void) {
    PEB *p=NtCurrentTeb()->Peb; NLSTABLEINFO info;
    HMODULE bases[16]; WCHAR names[16][256]; ULONG count=0,i,j;
    const UNICODE_STRING ntdll=RTL_CONSTANT_STRING(L"ntdll.dll"),kernel32=RTL_CONSTANT_STRING(L"kernel32.dll");
    if (!p || !p->AnsiCodePageData || !p->OemCodePageData || !p->UnicodeCaseTableData ||
        !WineVersionInitialize || !WineAllocateModule || !WineModuleHash || !WineNtdllNode || !WineKernel32Node) return 1;
    RtlInitNlsTables(p->AnsiCodePageData,p->OemCodePageData,p->UnicodeCaseTableData,&info);
    RtlResetRtlTranslations(&info);
    // Dynamic Win32 TLS belongs to the process, separate from PE static TLS.
    // Initialize actual PEB bitmap storage before genuine CRT TlsAlloc runs.
    for (i=0;i<sizeof(p->TlsBitmapBits)/sizeof(p->TlsBitmapBits[0]);i++) p->TlsBitmapBits[i]=0;
    for (i=0;i<sizeof(p->TlsExpansionBitmapBits)/sizeof(p->TlsExpansionBitmapBits[0]);i++) p->TlsExpansionBitmapBits[i]=0;
    RtlInitializeBitMap(&process_tls_bitmap,p->TlsBitmapBits,8*sizeof(p->TlsBitmapBits));
    RtlInitializeBitMap(&process_tls_expansion_bitmap,p->TlsExpansionBitmapBits,8*sizeof(p->TlsExpansionBitmapBits));
    RtlSetBits(&process_tls_bitmap,0,1);
    p->TlsBitmap=&process_tls_bitmap;p->TlsExpansionBitmap=&process_tls_expansion_bitmap;
    p->ProcessHeap=RtlCreateHeap(HEAP_GROWABLE,0,1024*1024,65536,0,0);
    if (!p->ProcessHeap) return 2;
    WineVersionInitialize();
    LIST_ENTRY *head=&p->LdrData->InLoadOrderModuleList;
    for (LIST_ENTRY *entry=head->Flink;entry!=head;entry=entry->Flink) {
        LDR_DATA_TABLE_ENTRY *mod=CONTAINING_RECORD(entry,LDR_DATA_TABLE_ENTRY,InLoadOrderLinks);
        ULONG chars=mod->BaseDllName.Length/2;
        if (count>=16 || !chars || chars>247 || (mod->BaseDllName.Length&1)) return 3;
        bases[count]=mod->DllBase;
        names[count][0]='\\';names[count][1]='?';names[count][2]='?';names[count][3]='\\';
        names[count][4]='C';names[count][5]=':';names[count][6]='\\';
        for (j=0;j<chars;j++) names[count][j+7]=mod->BaseDllName.Buffer[j];
        names[count][chars+7]=0;count++;
    }
    if (count!=6) return 4;
    for (i=0;i<32;i++) InitializeListHead(WineModuleHash+i);
    InitializeListHead(&p->LdrData->InLoadOrderModuleList);
    InitializeListHead(&p->LdrData->InMemoryOrderModuleList);
    InitializeListHead(&p->LdrData->InInitializationOrderModuleList);
    for (i=0;i<count;i++) {
        UNICODE_STRING path;LDR_DATA_TABLE_ENTRY *mod;
        RtlInitUnicodeString(&path,names[i]);
        mod=WineAllocateModule(bases[i],&path,TRUE);
        if (!mod) return 5;
        mod->Flags&=~LDR_DONT_RESOLVE_REFS;
        if (!i) mod->Flags|=LDR_PROCESS_ATTACHED; // only NTDLL has attached yet
        mod->LoadCount=-1;
        InsertTailList(&p->LdrData->InInitializationOrderModuleList,&mod->InInitializationOrderLinks);
        if (RtlEqualUnicodeString(&mod->BaseDllName,&ntdll,TRUE)) *WineNtdllNode=mod->DdagNode;
        if (RtlEqualUnicodeString(&mod->BaseDllName,&kernel32,TRUE)) *WineKernel32Node=mod->DdagNode;
    }
    return *WineNtdllNode && *WineKernel32Node ? 0 : 6;
}

ULONG MetalMain(void) {
    ULONGLONG token=0,first=0;
    HMODULE library=GetModuleHandleW(L"winemetal.dll");
    if (!library) {MetalError=12;return 12;}
    if (NtQueryVirtualMemory((HANDLE)-1,library,(MEMORY_INFORMATION_CLASS)1000,&token,7,(SIZE_T *)1)!=STATUS_INFO_LENGTH_MISMATCH) return 13;
    MetalQueryChecks|=1;
    if (NtQueryVirtualMemory(0,library,(MEMORY_INFORMATION_CLASS)1000,&token,8,(SIZE_T *)1)!=STATUS_INVALID_HANDLE) return 14;
    MetalQueryChecks|=2;
    if (NtQueryVirtualMemory((HANDLE)-1,library,(MEMORY_INFORMATION_CLASS)1000,&token,8,(SIZE_T *)1) || !token) return 15;
    first=token;MetalQueryChecks|=4;
    if (NtQueryVirtualMemory((HANDLE)-1,library,(MEMORY_INFORMATION_CLASS)1000,&token,8,(SIZE_T *)&token) || token!=first) return 16;
    MetalQueryChecks|=8;
    obj_handle_t array=WMTCopyAllDevices();
    MetalArrayHandle=array;
    if (!array) {MetalError=10;return 10;}
    MetalChecks|=1;
    MetalDeviceCount=NSArray_count(array);
    MetalChecks|=2;
    if (MetalDeviceCount) {
        obj_handle_t device=NSArray_object(array,0);
        MetalDeviceHandle=device;
        if (!device || NSArray_object(array,0)!=device) {MetalError=11;return 11;}
        MetalChecks|=4;
        NSObject_retain(device);
        NSObject_release(array);
        MetalChecks|=8;
        NSObject_release(device);
        MetalChecks|=16;
    } else {
        NSObject_release(array);
        MetalChecks|=32;
    }
    return 0;
}

#ifdef PC_JF_QUEUE_FIXTURE
// Bounded original Windows wrappers must reach a genuine completed native
// command buffer. This submits no draw calls and cannot qualify game graphics.
__declspec(dllexport) volatile ULONG QueueChecks, QueuePolls, QueueStatus;
ULONG MetalQueueMain(void) {
    ULONG result=MetalMain();
    if (result) return result;
    obj_handle_t array=WMTCopyAllDevices();
    if (!array || !NSArray_count(array)) return 20;
    obj_handle_t device=NSArray_object(array,0);
    if (!device) return 21;
    obj_handle_t queue=MTLDevice_newCommandQueue(device,2);
    if (!queue) return 22;
    QueueChecks|=1;
    NSObject_release(array); // native queue now owns its device dependency
    obj_handle_t command=MTLCommandQueue_commandBuffer(queue);
    if (!command) return 23;
    QueueChecks|=2;
    MTLCommandBuffer_commit(command);
    QueueChecks|=4;
    for (ULONG i=0;i<3000;i++) {
        QueuePolls++;
        QueueStatus=MTLCommandBuffer_status(command);
        if (QueueStatus==WMTCommandBufferStatusError) return 24;
        if (QueueStatus==WMTCommandBufferStatusCompleted) {QueueChecks|=8;break;}
    }
    if (!(QueueChecks&8)) return 25;
    NSObject_release(command);
    NSObject_release(queue);
    QueueChecks|=16;
    return 0;
}
#endif
