/* SPDX-License-Identifier: MIT
 * Original Win64 concurrency workload. No Wine, game or emulator-specific API.
 * Runs unchanged through documented Kernel32 APIs and the interpreter.
 */
#include <windows.h>
#include <intrin.h>

static volatile LONG released, iterations, finished, passed_waits;
static DWORD tls_index;
static HANDLE gate;
__declspec(dllexport) volatile DWORD ThreadChecks;
__declspec(dllexport) volatile ULONG_PTR RelocationWitness=(ULONG_PTR)&ThreadChecks;

static DWORD WINAPI spinner(void *argument)
{
    if ((ULONG_PTR)argument!=0x123456789ULL || GetCurrentThreadId()!=3) return 90;
    if (__readgsqword(0x48)!=3 || !__readgsqword(0x30)) return 101;
    if (TlsGetValue(tls_index)) return 91;
    if (!TlsSetValue(tls_index,(void *)0x123456781ULL)) return 92;
    SetLastError(71);
    // Deliberately no API, Sleep or yield here: the CPU must be preempted.
    while (!released) iterations++;
    if (GetLastError()!=71 || TlsGetValue(tls_index)!=(void *)0x123456781ULL) return 93;
    if (GetLastError()!=0) return 94;
    InterlockedIncrement(&finished);
    return 42;
}
static DWORD WINAPI releaser(void *argument)
{
    if ((ULONG_PTR)argument!=0xabcdef012ULL || GetCurrentThreadId()!=4) return 95;
    if (TlsGetValue(tls_index)) return 96;
    if (!TlsSetValue(tls_index,(void *)0x123456782ULL)) return 97;
    SetLastError(72);
    released=1;
    Sleep(1);
    if (GetLastError()!=72 || TlsGetValue(tls_index)!=(void *)0x123456782ULL) return 98;
    InterlockedIncrement(&finished);
    return 43;
}
static DWORD WINAPI waiting(void *argument)
{
    InterlockedIncrement(&finished);
    DWORD waited=WaitForSingleObject((HANDLE)argument,1000);
    if (waited==WAIT_OBJECT_0) InterlockedIncrement(&passed_waits);
    return waited==WAIT_OBJECT_0 ? 44 : 99;
}
static DWORD WINAPI explicit_exit(void *argument)
{
    (void)argument;
    ExitThread(77);
    return 100; // Unreachable on a real Windows thread.
}
static DWORD WINAPI suspended(void *argument)
{
    (void)argument;
    InterlockedIncrement(&finished);
    Sleep(20);
    return 45;
}
static BOOL join_and_close(HANDLE thread,DWORD expected)
{
    DWORD code=0;
    return WaitForSingleObject(thread,1000)==WAIT_OBJECT_0 &&
           GetExitCodeThread(thread,&code) && code==expected && CloseHandle(thread);
}
DWORD windows_threads_entry(void)
{
#ifdef INVALID_THREAD_ENTRY
    HANDLE invalid=CreateThread(0,0,(LPTHREAD_START_ROUTINE)(ULONG_PTR)1,0,0,0);
    if (!invalid) return 200;
    WaitForSingleObject(invalid,1000);
    return 201;
#elif defined(DEADLOCK_WAIT)
    HANDLE event=CreateEventW(0,FALSE,FALSE,0);
    if (!event) return 202;
    WaitForSingleObject(event,INFINITE);
    return 203;
#elif defined(THREAD_LIMIT_CASE)
    for (DWORD i=1;i<16;i++) if (!CreateThread(0,0,suspended,0,CREATE_SUSPENDED,0)) return 204;
    return !CreateThread(0,0,suspended,0,CREATE_SUSPENDED,0) && GetLastError()==ERROR_NOT_ENOUGH_MEMORY ? 0 : 205;
#elif defined(MAIN_EXITS_FIRST)
    if (!CreateThread(0,0,suspended,0,0,0)) return 206;
    ExitThread(12);
    return 207;
#else
    DWORD id=0,code=0;
    HANDLE a,b,c,d;
    if (RelocationWitness!=(ULONG_PTR)&ThreadChecks || GetCurrentThreadId()!=2) return 10;
    tls_index=TlsAlloc();
    if (tls_index==TLS_OUT_OF_INDEXES || !TlsSetValue(tls_index,(void *)0x1234)) return 11;
    SetLastError(111);
    a=CreateThread(0,0,spinner,(void *)0x123456789ULL,0,&id);
    if (!a || id!=3) return 12;
    b=CreateThread(0,0,releaser,(void *)0xabcdef012ULL,0,&id);
    if (!b || id!=4) return 13;
    if (!join_and_close(a,42) || !join_and_close(b,43) || !iterations || finished!=2) return 14;
    if (GetLastError()!=111 || TlsGetValue(tls_index)!=(void *)0x1234 || GetLastError()!=0) return 15;
    if (__readgsqword(0x1480+tls_index*8)!=(ULONG_PTR)0x1234) return 35;
    if (CloseHandle(a) || GetLastError()!=ERROR_INVALID_HANDLE) return 16;
    ThreadChecks|=1;

    c=CreateThread(0,0,suspended,0,CREATE_SUSPENDED,&id);
    if (!c || SuspendThread(c)!=1 || ResumeThread(c)!=2 || finished!=2) return 17;
    if (WaitForSingleObject(c,0)!=WAIT_TIMEOUT || !GetExitCodeThread(c,&code) || code!=STILL_ACTIVE) return 18;
    if (ResumeThread(c)!=1 || !join_and_close(c,45) || finished!=3) return 19;
    ThreadChecks|=2;

    gate=CreateEventW(0,FALSE,FALSE,0);
    if (!gate || WaitForSingleObject(gate,0)!=WAIT_TIMEOUT) return 20;
    if (WaitForSingleObject(gate,3)!=WAIT_TIMEOUT) return 36;
    a=CreateThread(0,0,waiting,gate,0,0);
    if (!a) return 21;
    Sleep(5);
    if (finished!=4 || !SetEvent(gate) || !ResetEvent(gate) || !join_and_close(a,44)) return 22;
    if (WaitForSingleObject(gate,0)!=WAIT_TIMEOUT || !CloseHandle(gate)) return 23;
    ThreadChecks|=4;

    gate=CreateEventW(0,TRUE,FALSE,0);
    a=CreateThread(0,0,waiting,gate,0,0);
    b=CreateThread(0,0,waiting,gate,0,0);
    if (!gate || !a || !b) return 24;
    Sleep(5);
    if (finished!=6 || !SetEvent(gate) || !ResetEvent(gate)) return 25;
    if (!join_and_close(a,44) || !join_and_close(b,44) || !CloseHandle(gate)) return 26;
    ThreadChecks|=8;

    gate=CreateEventW(0,FALSE,FALSE,0);
    a=CreateThread(0,0,waiting,gate,0,0);
    b=CreateThread(0,0,waiting,gate,0,0);
    if (!gate || !a || !b) return 37;
    Sleep(5);
    LONG before=passed_waits;
    if (!SetEvent(gate)) return 38;
    Sleep(5);
    if (passed_waits!=before+1 || !SetEvent(gate)) return 39;
    if (!join_and_close(a,44) || !join_and_close(b,44) || !CloseHandle(gate)) return 40;

    d=CreateThread(0,0,explicit_exit,0,0,0);
    if (!d || !join_and_close(d,77)) return 27;
    if (CreateEventW(0,FALSE,FALSE,L"unsupported-named-event") || GetLastError()!=ERROR_NOT_SUPPORTED) return 28;
    if (CreateThread(0,0,suspended,0,2,0) || GetLastError()!=ERROR_NOT_SUPPORTED) return 29;
    if (WaitForSingleObject((HANDLE)(ULONG_PTR)0x123,0)!=WAIT_FAILED || GetLastError()!=ERROR_INVALID_HANDLE) return 30;
    if (TlsGetValue(100) || GetLastError()!=ERROR_INVALID_PARAMETER || !TlsFree(tls_index)) return 31;
    if (TlsSetValue(tls_index,(void *)1) || GetLastError()!=ERROR_INVALID_PARAMETER) return 32;
    DWORD again=TlsAlloc();
    if (again!=tls_index || TlsGetValue(again) || GetLastError()!=0 || !TlsFree(again)) return 33;
    ThreadChecks|=16;
    return ThreadChecks==31 ? 0 : 34;
#endif
}
