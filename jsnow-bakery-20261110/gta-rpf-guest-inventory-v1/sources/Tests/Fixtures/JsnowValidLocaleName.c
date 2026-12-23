#define WINVER 0x0a00
#define _WIN32_WINNT 0x0a00
#include <windows.h>
#include <stdint.h>
_Static_assert(sizeof(WCHAR)==2&&sizeof(BOOL)==4,"Actual Windows input/result ABI");
_Static_assert(LOCALE_NAME_MAX_LENGTH==85,"Actual SDK name bound");
volatile uint64_t ValidNameMode,ValidNamePointer;
volatile uint64_t ValidNameResult,ValidNameBefore,ValidNameAfter,ValidNameDone;
__attribute__((aligned(4096))) WCHAR ValidNameInput[4096];
void ValidNameMain(void) {
    typedef BOOL (WINAPI *ValidFn)(LPCWSTR);
    ValidFn fn=IsValidLocaleName;
    if(ValidNameMode)fn=(ValidFn)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"IsValidLocaleName");
    ValidNameBefore=GetLastError();
    ValidNameResult=(unsigned)fn((LPCWSTR)(uintptr_t)ValidNamePointer);
    ValidNameAfter=GetLastError();ValidNameDone=1;ExitProcess(0);
}
