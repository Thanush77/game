#include <windows.h>
#include <stdint.h>
#define CHECK(x) do { if(!(x))ExitProcess(__LINE__); } while(0)
#ifndef JN_CRITICAL_EX_MODE
#define JN_CRITICAL_EX_MODE 0
#endif
_Static_assert(CRITICAL_SECTION_NO_DEBUG_INFO==0x01000000,"SDK flag layout");
typedef BOOL (WINAPI *Initialize)(LPCRITICAL_SECTION,DWORD,DWORD);
void CriticalExMain(void) {
    HMODULE module=GetModuleHandleW(L"kernel32.dll");CHECK(module);
    Initialize initialize=(Initialize)GetProcAddress(module,"InitializeCriticalSectionEx");CHECK(initialize);
    CRITICAL_SECTION sections[33];
#if JN_CRITICAL_EX_MODE == 1
    (void)initialize(sections,100,0);ExitProcess(99);
#elif JN_CRITICAL_EX_MODE == 2
    (void)initialize(sections,100,CRITICAL_SECTION_NO_DEBUG_INFO|1);ExitProcess(99);
#elif JN_CRITICAL_EX_MODE == 3
    (void)initialize(NULL,100,CRITICAL_SECTION_NO_DEBUG_INFO);ExitProcess(99);
#elif JN_CRITICAL_EX_MODE == 4
    CHECK(initialize(sections,100,CRITICAL_SECTION_NO_DEBUG_INFO));
    (void)initialize(sections,100,CRITICAL_SECTION_NO_DEBUG_INFO);ExitProcess(99);
#elif JN_CRITICAL_EX_MODE == 5
    CHECK(initialize(sections,100,CRITICAL_SECTION_NO_DEBUG_INFO));LeaveCriticalSection(sections);ExitProcess(99);
#elif JN_CRITICAL_EX_MODE == 6
    CHECK(initialize(sections,100,CRITICAL_SECTION_NO_DEBUG_INFO));EnterCriticalSection(sections);DeleteCriticalSection(sections);ExitProcess(99);
#else
    __asm__ volatile("movl $0x4321,%%gs:0x68":::"memory");
    CHECK(initialize(sections,UINT32_MAX,CRITICAL_SECTION_NO_DEBUG_INFO) && GetLastError()==0x4321);
    CHECK(sections[0].DebugInfo==(PRTL_CRITICAL_SECTION_DEBUG)(uintptr_t)UINT64_MAX);
    CHECK(sections[0].SpinCount==0 && sections[0].LockCount==-1 && !sections[0].RecursionCount && !sections[0].OwningThread);
    EnterCriticalSection(sections);EnterCriticalSection(sections);
    CHECK((uintptr_t)sections[0].OwningThread==GetCurrentThreadId() && sections[0].RecursionCount==2);
    LeaveCriticalSection(sections);LeaveCriticalSection(sections);
    CHECK(!sections[0].OwningThread && !sections[0].RecursionCount);
    for(unsigned i=1;i<32;i++)CHECK(initialize(sections+i,i,CRITICAL_SECTION_NO_DEBUG_INFO));
    unsigned char *tail=(unsigned char *)(sections+32);
    for(unsigned i=0;i<sizeof(CRITICAL_SECTION);i++)tail[i]=0x5a;
    CHECK(!initialize(sections+32,100,CRITICAL_SECTION_NO_DEBUG_INFO) && GetLastError()==ERROR_NOT_ENOUGH_MEMORY);
    for(unsigned i=0;i<sizeof(CRITICAL_SECTION);i++)CHECK(tail[i]==0x5a);
    DeleteCriticalSection(sections);CHECK(initialize(sections+32,100,CRITICAL_SECTION_NO_DEBUG_INFO));
    for(unsigned i=1;i<33;i++)DeleteCriticalSection(sections+i);
    CHECK(initialize(sections,1,CRITICAL_SECTION_NO_DEBUG_INFO));DeleteCriticalSection(sections);
    DWORD record=0x4a534e57,written=0;
    CHECK(WriteFile(GetStdHandle(STD_OUTPUT_HANDLE),&record,4,&written,0) && written==4);ExitProcess(0);
#endif
}
