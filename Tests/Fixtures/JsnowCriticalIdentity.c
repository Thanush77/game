#include <windows.h>
#include <stdint.h>
#define CHECK(x) do { if(!(x))ExitProcess(__LINE__); } while(0)
void CriticalIdentityMain(void) {
    CRITICAL_SECTION section;
    InitializeCriticalSection(&section);
#ifdef JN_UNOWNED_LEAVE
    LeaveCriticalSection(&section);ExitProcess(99);
#else
    CHECK(!section.OwningThread && !section.RecursionCount);
    EnterCriticalSection(&section);
    CHECK((uintptr_t)section.OwningThread==GetCurrentThreadId() && section.RecursionCount==1);
    EnterCriticalSection(&section);
    CHECK((uintptr_t)section.OwningThread==GetCurrentThreadId() && section.RecursionCount==2);
    LeaveCriticalSection(&section);
    CHECK((uintptr_t)section.OwningThread==GetCurrentThreadId() && section.RecursionCount==1);
    LeaveCriticalSection(&section);CHECK(!section.OwningThread && !section.RecursionCount);
    DeleteCriticalSection(&section);ExitProcess(0);
#endif
}
