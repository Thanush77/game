#include <windows.h>
#include <stdint.h>
#include <stddef.h>
_Static_assert(sizeof(CRITICAL_SECTION)==40 && offsetof(CRITICAL_SECTION,SpinCount)==32,
    "Actual Windows x64 critical-section layout");
volatile uint64_t SpinResolve,SpinPointer,SpinCount,SpinLoopCount,SpinStride,SpinBefore,SpinAfter,SpinResult,SpinDone;
volatile uint64_t SpinWorkerReady,SpinWorkerDone;
__attribute__((aligned(4096))) unsigned char SpinData[8192];
void SpinWorker(void *p) {
    CRITICAL_SECTION *section=p;
    EnterCriticalSection(section);SpinWorkerReady=1;
    LeaveCriticalSection(section);SpinWorkerDone=1;
}
void *SpinKeepWorker=(void *)SpinWorker;
void SpinMain(void) {
    typedef BOOL (WINAPI *Fn)(LPCRITICAL_SECTION,DWORD);
    Fn fn=InitializeCriticalSectionAndSpinCount;
    if(SpinResolve)fn=(Fn)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"InitializeCriticalSectionAndSpinCount");
    if(!fn)ExitProcess(91);
    SpinBefore=GetLastError();
    for(uint64_t i=0;i<SpinLoopCount;i++) {
        CRITICAL_SECTION *section=(CRITICAL_SECTION *)(uintptr_t)(SpinPointer+i*SpinStride);
        if(!fn(section,(DWORD)SpinCount))ExitProcess(92);
        if(section->SpinCount)ExitProcess(93);
        EnterCriticalSection(section);EnterCriticalSection(section);
        if((uintptr_t)section->OwningThread!=GetCurrentThreadId() || section->RecursionCount!=2)ExitProcess(94);
        LeaveCriticalSection(section);LeaveCriticalSection(section);
        SpinResult++;
    }
    SpinAfter=GetLastError();SpinDone=1;ExitProcess(0);
}
