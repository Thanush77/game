/* SPDX-License-Identifier: GPL-2.0-or-later
 * A Windows process must survive its initial thread and exit with the last
 * thread's status. No delay determines order: the worker waits on main itself.
 */
#include "ntstatus.h"
#include "windef.h"
#include "winbase.h"
#include "winternl.h"
__declspec(dllexport) volatile ULONG FreshProcessChecks;
static DWORD tls_index;
static DWORD WINAPI last_worker(void *parameter)
{
    HANDLE main=parameter;DWORD code=0;
    if(WaitForSingleObject(main,5000)!=WAIT_OBJECT_0 || !GetExitCodeThread(main,&code) || code!=11)return 1;
    FreshProcessChecks|=2;
    if(!NtCurrentTeb()->Peb || !GetProcessHeap() || TlsGetValue(tls_index) ||
       !TlsSetValue(tls_index,(void *)0x1234) || TlsGetValue(tls_index)!=(void *)0x1234 ||
       !TlsFree(tls_index) || !CloseHandle(main))return 2;
    FreshProcessChecks|=4;
#ifdef PC_DIRECT_NT_EXIT
    NtTerminateThread(GetCurrentThread(),22);
    return 3; // A successful current-thread termination cannot return.
#else
    return 22; // Real Wine RtlExitUserThread must become process termination.
#endif
}
DWORD WINAPI FreshProcessMain(void *peb)
{
    HANDLE main=0,worker=0;
    if(peb!=NtCurrentTeb()->Peb || NtGetNextThread(GetCurrentProcess(),0,THREAD_ALL_ACCESS,0,0,&main))return 4;
    tls_index=TlsAlloc();
    if(tls_index==TLS_OUT_OF_INDEXES || !TlsSetValue(tls_index,(void *)0x5678))return 5;
    worker=CreateThread(0,0,last_worker,main,0,0);
    if(!worker || !CloseHandle(worker))return 6;
    FreshProcessChecks|=1;
#ifdef PC_DIRECT_NT_EXIT
    NtTerminateThread(GetCurrentThread(),11);
#else
    ExitThread(11);
#endif
    return 7;
}
