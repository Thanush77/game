// SPDX-License-Identifier: GPL-2.0-or-later
// Ordinary Windows program; yields through genuine Wine Sleep and exits with
// a value that detects shared private state between independently run engines.
#include <windows.h>
#include <tlhelp32.h>
__declspec(dllexport) volatile DWORD LifecycleStage;
__declspec(dllexport) volatile DWORD LifecycleValue=100;
__declspec(dllexport) volatile DWORD LifecyclePID;
__declspec(dllexport) volatile DWORD LifecycleTID;
__declspec(dllexport) volatile DWORD LifecycleParent;
__declspec(dllexport) volatile DWORD LifecycleSnapshotMask;
#ifdef PC_JF_TEST_MUTANTS
static HANDLE shared_mutex;
static DWORD WINAPI mutex_worker(void *argument) {
    (void)argument;
    if(ReleaseMutex(shared_mutex) || GetLastError()!=ERROR_NOT_OWNER)ExitProcess(71);
    if(WaitForSingleObject(shared_mutex,5000)!=WAIT_OBJECT_0)ExitProcess(72);
    return 73; // Real thread exit deliberately abandons its acquired mutex.
}
#endif
#ifdef PC_JF_TEST_FAIR_SCHEDULING
__declspec(dllexport) volatile LONG LifecycleWorkerDone;
__declspec(dllexport) volatile DWORD LifecyclePolls;
static DWORD WINAPI scheduling_worker(void *argument) {
    (void)argument;InterlockedExchange(&LifecycleWorkerDone,1);return 73;
}
#endif
DWORD WINAPI LifecycleMain(void *peb) {
    (void)peb;
    LifecyclePID=GetCurrentProcessId();LifecycleTID=GetCurrentThreadId();
    if(!LifecyclePID || LifecycleTID<2 || GetProcessId(GetCurrentProcess())!=LifecyclePID)return 11;
    const WCHAR *line=GetCommandLineW();
    if(!line || line[0]!='C' || line[1]!=':' || line[2]!='\\')return 12;
    HANDLE snapshot=CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS,0);
    if(snapshot==INVALID_HANDLE_VALUE)return 13;
    PROCESSENTRY32W entry;entry.dwSize=sizeof(entry);
    if(!Process32FirstW(snapshot,&entry))return 14;
    do {
        if(entry.th32ProcessID<32)LifecycleSnapshotMask|=1U<<entry.th32ProcessID;
        if(entry.th32ProcessID==LifecyclePID)LifecycleParent=entry.th32ParentProcessID;
    } while(Process32NextW(snapshot,&entry));
    if(!CloseHandle(snapshot))return 15;
#ifdef PC_JF_TEST_MUTANTS
    shared_mutex=CreateMutexW(NULL,TRUE,NULL);
    if(!shared_mutex || WaitForSingleObject(shared_mutex,0)!=WAIT_OBJECT_0)ExitProcess(74);
    HANDLE contender=CreateThread(NULL,0,mutex_worker,NULL,0,NULL);
    if(!contender)ExitProcess(75);
    Sleep(10);
    if(!ReleaseMutex(shared_mutex) || WaitForSingleObject(contender,0)!=WAIT_TIMEOUT)ExitProcess(76);
    if(!ReleaseMutex(shared_mutex) || WaitForSingleObject(contender,5000)!=WAIT_OBJECT_0)ExitProcess(77);
    DWORD exit_code=0;
    if(!GetExitCodeThread(contender,&exit_code) || exit_code!=73 ||
       WaitForSingleObject(shared_mutex,0)!=WAIT_ABANDONED || !ReleaseMutex(shared_mutex))ExitProcess(78);
    if(!CloseHandle(contender) || !CloseHandle(shared_mutex))ExitProcess(79);
#endif
#ifdef PC_JF_TEST_FAIR_SCHEDULING
    // A real Wine QPC polling thread must not consume the process's entire NT
    // budget before an already-runnable worker gets its first instruction.
    HANDLE worker=CreateThread(0,0,scheduling_worker,0,0,0);
    if(!worker)return 16;
    while(!InterlockedCompareExchange(&LifecycleWorkerDone,0,0)) {
        LARGE_INTEGER stamp;
        if(!QueryPerformanceCounter(&stamp) || ++LifecyclePolls>4096)return 17;
    }
    if(!CloseHandle(worker))return 18;
#endif
    LifecycleStage=1;
    Sleep(20);
    LifecycleValue+=GetCurrentThreadId();
    LifecycleStage=2;
    return LifecycleValue;
}
