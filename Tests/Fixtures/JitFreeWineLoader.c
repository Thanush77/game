/* SPDX-License-Identifier: GPL-2.0-or-later
 * Original compatibility workload, never a game or licensing patch.
 */
#include "ntstatus.h"
#include "windef.h"
#include "winbase.h"
#include "winternl.h"
__declspec(dllexport) volatile ULONG LoaderChecks;
__declspec(dllexport) volatile ULONG LoaderError;
__declspec(dllexport) volatile ULONG LoaderForceRelocation;
__declspec(dllexport) volatile ULONGLONG LoaderImageBase;
__declspec(dllexport) void (CDECL *WineVersionInitialize)(void);
// Verified COFF addresses from the complete pinned NTDLL, supplied by the
// host probe. Register already initialized images with Wine's real allocator.
__declspec(dllexport) LDR_DATA_TABLE_ENTRY *(CDECL *WineAllocateModule)(HMODULE,const UNICODE_STRING *,BOOL);
__declspec(dllexport) LIST_ENTRY *WineModuleHash;
__declspec(dllexport) LDR_DDAG_NODE **WineNtdllNode, **WineKernel32Node;
__declspec(dllexport) ULONG_PTR RelocationWitness=(ULONG_PTR)&LoaderChecks;
__declspec(dllexport) ULONGLONG ProcessBootstrap(void)
{
    PEB *p=NtCurrentTeb()->Peb;
    NLSTABLEINFO info;
    if (!p || !p->AnsiCodePageData || !p->OemCodePageData || !p->UnicodeCaseTableData) return 1;
    RtlInitNlsTables(p->AnsiCodePageData,p->OemCodePageData,p->UnicodeCaseTableData,&info);
    RtlResetRtlTranslations(&info);
    p->ProcessHeap=RtlCreateHeap(HEAP_GROWABLE,0,1024*1024,65536,0,0);
    if (!p->ProcessHeap || !WineVersionInitialize) return 2;
    WineVersionInitialize();
    return 0;
}
static ULONG initialize_loader(void)
{
    PEB *p=NtCurrentTeb()->Peb;
    LIST_ENTRY *head=&p->LdrData->InLoadOrderModuleList,*entry;
    HMODULE bases[4];WCHAR names[4][256];ULONG count=0,i,j;
    const UNICODE_STRING ntdll=RTL_CONSTANT_STRING(L"ntdll.dll"),kernel32=RTL_CONSTANT_STRING(L"kernel32.dll");
    if (!WineAllocateModule || !WineModuleHash || !WineNtdllNode || !WineKernel32Node) return 1;
    for (entry=head->Flink;entry!=head;entry=entry->Flink) {
        LDR_DATA_TABLE_ENTRY *mod=CONTAINING_RECORD(entry,LDR_DATA_TABLE_ENTRY,InLoadOrderLinks);
        ULONG chars=mod->BaseDllName.Length/2;
        if (count>=4 || !chars || chars>247 || (mod->BaseDllName.Length&1)) return 2;
        bases[count]=mod->DllBase;
        names[count][0]='\\';names[count][1]='?';names[count][2]='?';names[count][3]='\\';
        names[count][4]='C';names[count][5]=':';names[count][6]='\\';
        for (j=0;j<chars;j++) names[count][j+7]=mod->BaseDllName.Buffer[j];
        names[count][chars+7]=0;count++;
    }
    if (count!=4) return 3;
    // The bridge already called each original DLL entry point and resolved
    // the core IATs. Replace its basic enumeration entries with Wine MODREFs;
    // retain the actual initialized DLLs and their existing import bindings.
    for (i=0;i<32;i++) InitializeListHead(WineModuleHash+i);
    InitializeListHead(&p->LdrData->InLoadOrderModuleList);
    InitializeListHead(&p->LdrData->InMemoryOrderModuleList);
    InitializeListHead(&p->LdrData->InInitializationOrderModuleList);
    for (i=0;i<count;i++) {
        UNICODE_STRING path;LDR_DATA_TABLE_ENTRY *mod;
        RtlInitUnicodeString(&path,names[i]);
        mod=WineAllocateModule(bases[i],&path,TRUE);
        if (!mod) return 4;
        mod->Flags=(mod->Flags&~LDR_DONT_RESOLVE_REFS)|LDR_PROCESS_ATTACHED;
        mod->LoadCount=-1;
        InsertTailList(&p->LdrData->InInitializationOrderModuleList,&mod->InInitializationOrderLinks);
        if (RtlEqualUnicodeString(&mod->BaseDllName,&ntdll,TRUE)) *WineNtdllNode=mod->DdagNode;
        if (RtlEqualUnicodeString(&mod->BaseDllName,&kernel32,TRUE)) *WineKernel32Node=mod->DdagNode;
    }
    return *WineNtdllNode && *WineKernel32Node ? 0 : 5;
}
ULONG LoaderMain(void)
{
    HMODULE module;
    void *reserved=0;
    ULONG (WINAPI *answer)(void);
    volatile ULONG *attach;
    if (RelocationWitness!=(ULONG_PTR)&LoaderChecks) return 20;
    LoaderError=initialize_loader();if (LoaderError) return 26;
    if (LoaderForceRelocation) {
        reserved=VirtualAlloc((void *)0x190000000ULL,65536,MEM_RESERVE,PAGE_NOACCESS);
        if (reserved!=(void *)0x190000000ULL) return 27;
    }
    module=LoadLibraryExW(L"C:\\image.dll",0,0);
    LoaderError=GetLastError();
    if (!module) return 21;
    LoaderImageBase=(ULONG_PTR)module;
    if (reserved && (void *)module==reserved) return 29;
    LoaderChecks|=1;
    answer=(void *)GetProcAddress(module,"ImageAnswer");
    attach=(void *)GetProcAddress(module,"ImageAttachCalls");
    if (!answer || !attach || *attach!=1 || answer()!=42) return 22;
    LoaderChecks|=2;
    if (GetModuleHandleW(L"image.dll")!=module) return 23;
    LoaderChecks|=4;
    if (!FreeLibrary(module)) return 24;
    if (GetModuleHandleW(L"image.dll")) return 25;
    if (reserved && !VirtualFree(reserved,0,MEM_RELEASE)) return 28;
    LoaderChecks|=8;
    return 0;
}
