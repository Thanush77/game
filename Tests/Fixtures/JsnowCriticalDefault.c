#include <windows.h>
#include <stdint.h>
volatile uint64_t DefaultResolve,DefaultPointer,DefaultSpin,DefaultFlags,DefaultResult,DefaultDone;
__attribute__((aligned(4096))) unsigned char DefaultData[8192];
void DefaultMain(void) {
    BOOL (WINAPI *initialize)(LPCRITICAL_SECTION,DWORD,DWORD)=InitializeCriticalSectionEx;
    if(DefaultResolve)initialize=(void *)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"InitializeCriticalSectionEx");
    DefaultResult=initialize((LPCRITICAL_SECTION)(uintptr_t)DefaultPointer,(DWORD)DefaultSpin,(DWORD)DefaultFlags);
    DefaultDone=1;ExitProcess(0);
}
