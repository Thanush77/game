/* SPDX-License-Identifier: GPL-2.0-or-later
 * Original workload exercising unchanged Wine Win32 exports with NT scheduling.
 */
#define LoaderMain LoaderValidation
#include "JitFreeWineLoader.c"
#undef LoaderMain
#include "../../RuntimeDeviceProbe/Guest/WineThreadStart.c"
#include "JitFreeWineStaticTLS.inc"
__declspec(dllexport) volatile ULONG ThreadChecks, ThreadFailure, WorkerVisits, WorkerIds[2];
__declspec(dllexport) volatile ULONGLONG WorkerValues[2];
static HANDLE ready,go;
static DWORD slot;
static ULONG (WINAPI *dynamic_tls_answer)(ULONG);
static CRITICAL_SECTION critical;
static volatile LONG protected_count;
static ULONG fail(ULONG code) { InterlockedCompareExchange((LONG *)&ThreadFailure,code,0);return code; }
static DWORD WINAPI worker(void *argument)
{
    ULONG i=(ULONG)(ULONG_PTR)argument;
    ULONG_PTR value=0xabc000+i;
    void *memory;
    if (i>1) return fail(100);
    WorkerIds[i]=GetCurrentThreadId();
    if(pc_local()->owner!=WorkerIds[i] || pc_local()->value!=0x2345 || pc_local()->attached!=2)return fail(117+i);
    pc_local()->value=0x3456;
    if (TlsGetValue(slot)) return fail(101+i);
    if (!TlsSetValue(slot,(void *)value)) return fail(103+i);
    SetLastError(700+i);
    if (WaitForSingleObject(go,2000)!=WAIT_OBJECT_0) return fail(105+i);
    if (GetLastError()!=700+i) return fail(107+i);
    if ((ULONG_PTR)TlsGetValue(slot)!=value) return fail(109+i);
    if(!dynamic_tls_answer || dynamic_tls_answer(100+i))return fail(120+i);
    EnterCriticalSection(&critical);
    LONG before=protected_count;
    Sleep(2); // Force another worker to contend on original Wine's lock.
    protected_count=before+1;
    LeaveCriticalSection(&critical);
    memory=HeapAlloc(GetProcessHeap(),0,256);
    if(!memory)return fail(111+i);
    ((ULONG *)memory)[0]=0x123400+i;
    // Enough data-dependent work to cross scheduler slices while preserving
    // callee-saved registers and each TEB's independent LastError/TLS.
    ULONGLONG x=17+i;
    for(ULONG j=0;j<20000;j++)x=x*6364136223846793005ULL+1;
    WorkerValues[i]=x;
    if(((ULONG *)memory)[0]!=0x123400+i || !HeapFree(GetProcessHeap(),0,memory))return fail(113+i);
    InterlockedIncrement((LONG *)&WorkerVisits);
    if(!ReleaseSemaphore(ready,1,0))return fail(115+i);
    return 40+i;
}
ULONG ThreadsMain(void)
{
    HANDLE threads[2];DWORD id[2],exit_code;ULONG error;
    error=LoaderValidation();if(error)return 200+error;
    // The EXE belongs to load/memory enumeration, not DLL initialization.
    // The older loader-only probe never ran thread teardown and included it
    // in that list. Keep its actual entry point, but fix list membership.
    LIST_ENTRY *head=&NtCurrentTeb()->Peb->LdrData->InInitializationOrderModuleList;
    for(LIST_ENTRY *e=head->Flink,*next;e!=head;e=next) {
        next=e->Flink;
        LDR_DATA_TABLE_ENTRY *m=CONTAINING_RECORD(e,LDR_DATA_TABLE_ENTRY,InInitializationOrderLinks);
        if(m->DllBase==NtCurrentTeb()->Peb->ImageBaseAddress) {
            RemoveEntryList(e);InitializeListHead(e);
        }
    }
    ThreadChecks|=1;
    HMODULE live=LoadLibraryW(L"C:\\image.dll");
    volatile LONG *attached,*detached;
    if(!live)return 18;
    attached=(void *)GetProcAddress(live,"ImageThreadAttach");
    detached=(void *)GetProcAddress(live,"ImageThreadDetach");
    if(!attached || !detached || *attached || *detached)return 19;
    // A rejected TLS image must leave the existing main-thread state intact
    // and allow a later valid adoption, rather than half-owning Wine's table.
    ULONG tls_length=0;
    IMAGE_TLS_DIRECTORY *main_tls=RtlImageDirectoryEntryToData(GetModuleHandleW(0),TRUE,IMAGE_DIRECTORY_ENTRY_TLS,&tls_length);
    if(!main_tls || tls_length<sizeof(*main_tls))return 31;
    ULONG *tls_index=(void *)main_tls->AddressOfIndex,saved_index=*tls_index;
    void *original_tls=NtCurrentTeb()->ThreadLocalStoragePointer;
    *tls_index=32;
    ULONG rejected=PCWineAdoptStaticTLS();
    *tls_index=saved_index;
    if(rejected!=4 || PCWineTLSAdopted || *PCWineTLSDirectories ||
       NtCurrentTeb()->ThreadLocalStoragePointer!=original_tls || pc_local()->value!=0x1234)return 32;
    if(PCWineAdoptStaticTLS() || PCWineAdoptStaticTLS()!=1)return 26;
    InitializeCriticalSection(&critical);
    slot=TlsAlloc();if(slot==TLS_OUT_OF_INDEXES)return 2;
    if(!TlsSetValue(slot,(void *)0x11223344))return 3;
    go=CreateEventW(0,TRUE,FALSE,0);ready=CreateSemaphoreW(0,0,2,0);
    if(!go || !ready)return 4;
    if(WaitForSingleObject(go,0)!=WAIT_TIMEOUT)return 5;
    ThreadChecks|=2;
    threads[0]=CreateThread(0,0,worker,(void *)0,CREATE_SUSPENDED,&id[0]);
    threads[1]=CreateThread(0,0,worker,(void *)1,0,&id[1]);
    if(!threads[0] || !threads[1] || id[0]==id[1] || id[0]==GetCurrentThreadId())return 6;
    if(!GetExitCodeThread(threads[0],&exit_code) || exit_code!=STILL_ACTIVE)return 7;
    Sleep(1);
    if(WorkerVisits || WorkerIds[0])return 8;
    // Recycled object slots must not make a previously closed handle valid.
    HANDLE stale=CreateEventW(0,FALSE,FALSE,0);
    if(!stale || !CloseHandle(stale))return 33;
    HANDLE replacement=CreateEventW(0,FALSE,TRUE,0);
    if(!replacement || replacement==stale || WaitForSingleObject(stale,0)!=WAIT_FAILED ||
       GetLastError()!=ERROR_INVALID_HANDLE || !CloseHandle(replacement))return 34;
    // Each load asks original Wine to enumerate all three live threads. These
    // 132 temporary handles exceed the kernel's 128 concurrently open slots,
    // while one worker is already initialized and the other remains suspended.
    for(ULONG repeat=0;repeat<44;repeat++) {
        HMODULE reloaded=LoadLibraryW(L"C:\\thread-tls.dll");
        if(!reloaded)return 35;
        ULONG (WINAPI *answer)(ULONG)=(void *)GetProcAddress(reloaded,"TLSAnswer");
        if(!answer || answer(0x123400+repeat) || !FreeLibrary(reloaded))return 36;
    }
    HMODULE dynamic=LoadLibraryW(L"C:\\thread-tls.dll");
    if(!dynamic)return 28;
    dynamic_tls_answer=(void *)GetProcAddress(dynamic,"TLSAnswer");
    if(!dynamic_tls_answer)return 29;
    if(ResumeThread(threads[0])!=1)return 9;
    ThreadChecks|=4;
    if(!SetEvent(go))return 10;
    SetLastError(555);
    if(WaitForSingleObject(ready,2000)!=WAIT_OBJECT_0 || WaitForSingleObject(ready,2000)!=WAIT_OBJECT_0)return 11;
    if(WaitForMultipleObjects(2,threads,TRUE,2000)!=WAIT_OBJECT_0)return 12;
    if(GetLastError()!=555 || (ULONG_PTR)TlsGetValue(slot)!=0x11223344)return 13;
    if(WorkerVisits!=2 || ThreadFailure)return 14;
    ThreadChecks|=8;
    for(ULONG i=0;i<2;i++) {
        ULONGLONG x=17+i;
        for(ULONG j=0;j<20000;j++)x=x*6364136223846793005ULL+1;
        if(WorkerValues[i]!=x || WorkerIds[i]!=id[i])return 15;
        if(!GetExitCodeThread(threads[i],&exit_code) || exit_code!=40+i || !CloseHandle(threads[i]))return 16;
    }
    ThreadChecks|=16;
    if(!ResetEvent(go) || WaitForSingleObject(go,1)!=WAIT_TIMEOUT ||
       !CloseHandle(go) || !CloseHandle(ready) || !TlsFree(slot))return 17;
    if(protected_count!=2 || *attached!=2 || *detached!=2 || !FreeLibrary(live))return 20;
    DeleteCriticalSection(&critical);
    HANDLE automatic=CreateEventW(0,FALSE,FALSE,0);
    if(!automatic || !SetEvent(automatic) || WaitForSingleObject(automatic,0)!=WAIT_OBJECT_0 ||
       WaitForSingleObject(automatic,0)!=WAIT_TIMEOUT || !CloseHandle(automatic))return 21;
    HANDLE untouched=(HANDLE)0xfeed;
    if(NtCreateThreadEx(&untouched,THREAD_ALL_ACCESS,0,GetCurrentProcess(),(void *)worker,0,2,0,0,0,0)!=STATUS_NOT_IMPLEMENTED ||
       untouched!=(HANDLE)0xfeed)return 22;
    if(NtCreateThreadEx((HANDLE *)1,THREAD_ALL_ACCESS,0,GetCurrentProcess(),(void *)worker,0,0,0,0,0,0)!=STATUS_ACCESS_VIOLATION)return 23;
    HANDLE semaphore=CreateSemaphoreW(0,1,1,0);
    if(!semaphore || ReleaseSemaphore(semaphore,1,0) || GetLastError()!=ERROR_TOO_MANY_POSTS ||
       WaitForSingleObject(semaphore,0)!=WAIT_OBJECT_0 || !CloseHandle(semaphore))return 24;
    if(WaitForSingleObject(semaphore,0)!=WAIT_FAILED || GetLastError()!=ERROR_INVALID_HANDLE)return 25;
    volatile LONG *dynamic_attached=(void *)GetProcAddress(dynamic,"TLSThreadAttach");
    volatile LONG *dynamic_detached=(void *)GetProcAddress(dynamic,"TLSThreadDetach");
    if(!dynamic_attached || !dynamic_detached || *dynamic_attached!=1 || *dynamic_detached!=2 || !FreeLibrary(dynamic))return 30;
    if(StaticTLSAttach!=3 || StaticTLSDetach!=2 || StaticTLSErrors || pc_local()->value!=0x1234)return 27;
    ThreadChecks|=32;
    return 0;
}
