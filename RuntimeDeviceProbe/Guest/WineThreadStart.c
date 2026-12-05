/* SPDX-License-Identifier: GPL-2.0-or-later
 * Guest-side adapter for the already initialized original Wine module graph.
 * Compiled as AMD64 PE and interpreted as data, never executed by the host.
 * Initial TLS is adopted transactionally before any worker can use it.
 */
#include "ntstatus.h"
#include "windef.h"
#include "winbase.h"
#include "winternl.h"
static NTSTATUS pc_wine_allocate_worker_tls(void);
static void pc_wine_thread_tls_callbacks(LDR_DATA_TABLE_ENTRY *);
NTSYSAPI void WINAPI BaseThreadInitThunk(ULONG,LPTHREAD_START_ROUTINE,void *);
__declspec(dllexport) volatile LONG PCWineThreadStarts, PCWineThreadAttachCalls;
__declspec(dllexport) void WINAPI PCWineThreadStart(ULONG ignored,LPTHREAD_START_ROUTINE start,void *parameter)
{
    ULONG disposition=0;ULONG_PTR cookie=0;
    NTSTATUS status=LdrLockLoaderLock(0,&disposition,&cookie);
    (void)ignored;
    if(status) { NtTerminateThread(GetCurrentThread(),status);return; }
    status=pc_wine_allocate_worker_tls();
    if(status) { LdrUnlockLoaderLock(0,cookie);NtTerminateThread(GetCurrentThread(),status);return; }
    LIST_ENTRY *head=&NtCurrentTeb()->Peb->LdrData->InInitializationOrderModuleList;
    for(LIST_ENTRY *e=head->Flink;e!=head;e=e->Flink) {
        LDR_DATA_TABLE_ENTRY *m=CONTAINING_RECORD(e,LDR_DATA_TABLE_ENTRY,InInitializationOrderLinks);
        if(!(m->Flags&LDR_PROCESS_ATTACHED) || (m->Flags&LDR_NO_DLL_CALLS) ||
           !(m->Flags&LDR_IMAGE_IS_DLL))continue;
        pc_wine_thread_tls_callbacks(m);
        if(!m->EntryPoint)continue;
        BOOL (WINAPI *entry)(HINSTANCE,DWORD,void *)=(void *)m->EntryPoint;
        entry(m->DllBase,DLL_THREAD_ATTACH,0);
        InterlockedIncrement(&PCWineThreadAttachCalls);
    }
    head=&NtCurrentTeb()->Peb->LdrData->InLoadOrderModuleList;
    for(LIST_ENTRY *e=head->Flink;e!=head;e=e->Flink) {
        LDR_DATA_TABLE_ENTRY *m=CONTAINING_RECORD(e,LDR_DATA_TABLE_ENTRY,InLoadOrderLinks);
        if(m->DllBase==NtCurrentTeb()->Peb->ImageBaseAddress)pc_wine_thread_tls_callbacks(m);
    }
    LdrUnlockLoaderLock(0,cookie);
    InterlockedIncrement(&PCWineThreadStarts);
    // Original kernel32 transfers to the user's routine, then the original
    // RtlExitUserThread performs DLL detach, dynamic TLS/FLS/heap cleanup.
    BaseThreadInitThunk(0,start,parameter);
}

/* The existing TCI mapper creates initial TLS blocks as ordinary guest maps.
 * Transfer their contents to Wine's heap before starting workers, so Wine's
 * unchanged teardown frees only allocations it actually owns. These two data
 * locations are supplied only after the complete NTDLL hash is verified. */
__declspec(dllexport) IMAGE_TLS_DIRECTORY **PCWineTLSDirectories;
__declspec(dllexport) ULONG *PCWineTLSModuleCount;
__declspec(dllexport) volatile ULONG PCWineTLSAdopted;
#define PC_WINE_TLS_LIMIT 1024U
#define PC_WINE_TLS_BYTES (1024U*1024U)
static void pc_wine_free_tls_blocks(void **blocks,ULONG count)
{
    if(!blocks)return;
    for(ULONG i=0;i<count;i++)
        if(blocks[i])RtlFreeHeap(NtCurrentTeb()->Peb->ProcessHeap,0,blocks[i]);
    RtlFreeHeap(NtCurrentTeb()->Peb->ProcessHeap,0,blocks);
}
static NTSTATUS pc_wine_allocate_worker_tls(void)
{
    if(!PCWineTLSAdopted || !PCWineTLSDirectories || !*PCWineTLSDirectories ||
       !PCWineTLSModuleCount)return STATUS_INVALID_PARAMETER;
    ULONG count=*PCWineTLSModuleCount;
    if(count<32 || count>PC_WINE_TLS_LIMIT || (count&(count-1)))return STATUS_NOT_SUPPORTED;
    void **blocks=RtlAllocateHeap(NtCurrentTeb()->Peb->ProcessHeap,HEAP_ZERO_MEMORY,count*sizeof(void *));
    if(!blocks)return STATUS_NO_MEMORY;
    for(ULONG i=0;i<count;i++) {
        IMAGE_TLS_DIRECTORY *dir=*PCWineTLSDirectories+i;
        SIZE_T bytes=dir->EndAddressOfRawData-dir->StartAddressOfRawData;
        if(bytes>PC_WINE_TLS_BYTES || dir->SizeOfZeroFill>PC_WINE_TLS_BYTES-bytes) {
            pc_wine_free_tls_blocks(blocks,count);return STATUS_NOT_SUPPORTED;
        }
        if(!bytes && !dir->SizeOfZeroFill)continue;
        blocks[i]=RtlAllocateHeap(NtCurrentTeb()->Peb->ProcessHeap,HEAP_ZERO_MEMORY,bytes+dir->SizeOfZeroFill);
        if(!blocks[i]) {
            pc_wine_free_tls_blocks(blocks,count);return STATUS_NO_MEMORY;
        }
        if(bytes)memcpy(blocks[i],(void *)dir->StartAddressOfRawData,bytes);
    }
    NtCurrentTeb()->ThreadLocalStoragePointer=blocks;
    return 0;
}
__declspec(dllexport) ULONG WINAPI PCWineAdoptStaticTLS(void)
{
    PEB *p=NtCurrentTeb()->Peb;
    if(PCWineTLSAdopted || !PCWineTLSDirectories || *PCWineTLSDirectories ||
       !PCWineTLSModuleCount || *PCWineTLSModuleCount!=32)return 1;
    IMAGE_TLS_DIRECTORY *dirs=RtlAllocateHeap(p->ProcessHeap,HEAP_ZERO_MEMORY,32*sizeof(*dirs));
    void **blocks=RtlAllocateHeap(p->ProcessHeap,HEAP_ZERO_MEMORY,32*sizeof(void *));
    void **original=NtCurrentTeb()->ThreadLocalStoragePointer;
    ULONG error=2,occupied=0;
    LDR_DATA_TABLE_ENTRY *owners[32]={0};
    if(!dirs || !blocks)goto failed;
    LIST_ENTRY *head=&p->LdrData->InLoadOrderModuleList;
    for(LIST_ENTRY *e=head->Flink;e!=head;e=e->Flink) {
        LDR_DATA_TABLE_ENTRY *m=CONTAINING_RECORD(e,LDR_DATA_TABLE_ENTRY,InLoadOrderLinks);
        ULONG length=0;
        IMAGE_TLS_DIRECTORY *dir=RtlImageDirectoryEntryToData(m->DllBase,TRUE,IMAGE_DIRECTORY_ENTRY_TLS,&length);
        if(!dir)continue;
        if(length<sizeof(*dir) || !dir->AddressOfIndex) { error=3;goto failed; }
        ULONG slot=*(ULONG *)dir->AddressOfIndex;
        SIZE_T bytes=dir->EndAddressOfRawData-dir->StartAddressOfRawData;
        if(slot>=32 || (occupied&(1U<<slot)) || bytes>PC_WINE_TLS_BYTES || dir->SizeOfZeroFill>PC_WINE_TLS_BYTES-bytes) {
            error=4;goto failed;
        }
        occupied|=1U<<slot;dirs[slot]=*dir;
        owners[slot]=m;
        bytes+=dir->SizeOfZeroFill;
        if(bytes) {
            if(!original || !original[slot]) { error=5;goto failed; }
            blocks[slot]=RtlAllocateHeap(p->ProcessHeap,0,bytes);
            if(!blocks[slot]) { error=6;goto failed; }
            memcpy(blocks[slot],original[slot],bytes);
        }
    }
    // Commit only after every allocation and validation has succeeded. A
    // rejected image must leave the original TEB and loader records intact.
    for(ULONG i=0;i<32;i++)if(owners[i])owners[i]->TlsIndex=-1;
    *PCWineTLSDirectories=dirs;
    NtCurrentTeb()->ThreadLocalStoragePointer=blocks;
    PCWineTLSAdopted=1;
    return 0;
failed:
    pc_wine_free_tls_blocks(blocks,32);
    if(dirs)RtlFreeHeap(p->ProcessHeap,0,dirs);
    return error;
}
static void pc_wine_thread_tls_callbacks(LDR_DATA_TABLE_ENTRY *m)
{
    if(m->TlsIndex!=-1)return;
    ULONG length=0;
    IMAGE_TLS_DIRECTORY *dir=RtlImageDirectoryEntryToData(m->DllBase,TRUE,IMAGE_DIRECTORY_ENTRY_TLS,&length);
    if(!dir || !dir->AddressOfCallBacks)return;
    PIMAGE_TLS_CALLBACK *callback=(void *)dir->AddressOfCallBacks;
    for(ULONG i=0;i<128 && callback[i];i++)callback[i](m->DllBase,DLL_THREAD_ATTACH,0);
}
