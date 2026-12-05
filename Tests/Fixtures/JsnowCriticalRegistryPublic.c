#include <windows.h>
#include <stddef.h>
_Static_assert(sizeof(CRITICAL_SECTION)==40 && offsetof(CRITICAL_SECTION,SpinCount)==32,
    "Windows x64 critical-section layout");
static CRITICAL_SECTION sections[193];
void GrowthMain(void) {
    SetLastError(0x12345678);
    for(unsigned i=0;i<193;i++) {
        if(!InitializeCriticalSectionAndSpinCount(&sections[i],4000))ExitProcess(11);
        EnterCriticalSection(&sections[i]);EnterCriticalSection(&sections[i]);
        if(sections[i].RecursionCount!=2 || (ULONG_PTR)sections[i].OwningThread!=GetCurrentThreadId())ExitProcess(12);
        LeaveCriticalSection(&sections[i]);LeaveCriticalSection(&sections[i]);
        if(sections[i].SpinCount || sections[i].RecursionCount || sections[i].OwningThread)ExitProcess(13);
    }
    for(unsigned i=0;i<193;i++)DeleteCriticalSection(&sections[i]);
    if(GetLastError()!=0x12345678)ExitProcess(14);
    ExitProcess(0);
}
