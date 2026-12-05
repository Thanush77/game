/* SPDX-License-Identifier: GPL-2.0-or-later
 * Ordinary Win64 entry/import/TLS workload. No interpreter-specific setup.
 */
#include "ntstatus.h"
#include "windef.h"
#include "winbase.h"
#include "winternl.h"
#include "JitFreeWineStaticTLS.inc"
#include "JitFreeWineContext.inc"
__declspec(dllexport) volatile ULONG FreshProcessChecks,FreshWorkerErrors;
static DWORD WINAPI worker(void *parameter)
{
    ULONG id=(ULONG)(ULONG_PTR)parameter;
    if(pc_local()->value!=0x2345 || pc_local()->owner!=GetCurrentThreadId() || pc_local()->attached!=2)
        InterlockedIncrement((LONG *)&FreshWorkerErrors);
    pc_local()->value=0x3456;
    Sleep(1);
    return 40+id;
}
DWORD WINAPI FreshProcessMain(void *peb)
{
    ULONG context_error=pc_wine_context_check();
    if(context_error)return 10+context_error;
    if(peb!=NtCurrentTeb()->Peb || !GetProcessHeap() || pc_local()->value!=0x1234 ||
       pc_local()->owner!=GetCurrentThreadId() || pc_local()->attached!=1)return 1;
    FreshProcessChecks|=1;
    void *memory=HeapAlloc(GetProcessHeap(),HEAP_ZERO_MEMORY,128);
    if(!memory || ((ULONG *)memory)[0] || !HeapFree(GetProcessHeap(),0,memory))return 2;
    FreshProcessChecks|=2;
    HANDLE threads[2];
    threads[0]=CreateThread(0,0,worker,0,0,0);
    threads[1]=CreateThread(0,0,worker,(void *)1,0,0);
    if(!threads[0] || !threads[1] || WaitForMultipleObjects(2,threads,TRUE,5000)!=WAIT_OBJECT_0)return 3;
    for(ULONG i=0;i<2;i++) {
        DWORD status=0;
        if(!GetExitCodeThread(threads[i],&status) || status!=40+i || !CloseHandle(threads[i]))return 4;
    }
    if(FreshWorkerErrors || StaticTLSAttach!=3 || StaticTLSDetach!=2 || StaticTLSErrors)return 5;
    FreshProcessChecks|=4;
    if(!GetCommandLineW() || !GetModuleHandleW(L"kernel32.dll"))return 6;
    FreshProcessChecks|=8;
    FreshProcessChecks|=16;
    WCHAR directory[MAX_PATH];
    if(GetCurrentDirectoryW(MAX_PATH,directory)!=3 || directory[0]!='C' || directory[1]!=':' || directory[2]!='\\' ||
       !NtCurrentTeb()->Peb->ProcessParameters->CurrentDirectory.Handle ||
       !GetModuleHandleW(L"api-ms-win-core-heap-l1-1-0.dll"))return 7;
    FreshProcessChecks|=32;
    HANDLE file=CreateFileW(L"fixture-data.txt",GENERIC_READ,FILE_SHARE_READ,0,OPEN_EXISTING,0,0);
    char data[4]={0};DWORD got=0;
    if(file==INVALID_HANDLE_VALUE || !ReadFile(file,data,4,&got,0) || got!=4 ||
       data[0]!='W' || data[1]!='i' || data[2]!='n' || data[3]!='e' || !CloseHandle(file))return 8;
    if(!SetCurrentDirectoryW(L"C:\\windows\\system32"))return 9;
    file=CreateFileW(L"ntdll.dll",GENERIC_READ,FILE_SHARE_READ,0,OPEN_EXISTING,0,0);
    if(file==INVALID_HANDLE_VALUE || !ReadFile(file,data,2,&got,0) || got!=2 || data[0]!='M' || data[1]!='Z' ||
       !CloseHandle(file) || !SetCurrentDirectoryW(L"C:\\"))return 10;
    FreshProcessChecks|=64;
    ULONGLONG tick=GetTickCount64(),interrupt=0,unbiased=0,wall_before=0,wall_after=0;
    DWORD low=GetTickCount();
    void (WINAPI *query_interrupt)(ULONGLONG *)=(void *)GetProcAddress(GetModuleHandleW(L"kernelbase.dll"),"QueryInterruptTime");
    if(!query_interrupt)return 11;
    query_interrupt(&interrupt);
    GetSystemTimeAsFileTime((FILETIME *)&wall_before);
    if(!tick || !interrupt || !wall_before || (DWORD)(low-(DWORD)tick)>1000 ||
       interrupt/10000<tick || interrupt/10000-tick>1000 ||
       !QueryUnbiasedInterruptTime(&unbiased) || unbiased<interrupt || unbiased-interrupt>10000000)return 11;
    // No Sleep or syscall updates this spin loop: the scheduler must publish
    // real time even when the original guest only polls shared TickCount.
    while(GetTickCount64()-tick<15) {}
    GetSystemTimeAsFileTime((FILETIME *)&wall_after);
    ULONGLONG after=GetTickCount64();
    if(after<tick+15 || after-tick>5000 || wall_after<=wall_before ||
       (DWORD)(GetTickCount()-(DWORD)after)>1000)return 12;
    FreshProcessChecks|=128;
    LONGLONG precise=RtlGetSystemTimePrecise();
    if(precise<(LONGLONG)wall_after || (ULONGLONG)precise-wall_after>10000000)return 13;
    FreshProcessChecks|=256;
    return 0;
}
