#define WINVER 0x0a00
#define _WIN32_WINNT 0x0a00
#include <windows.h>
#include <stdint.h>
_Static_assert(sizeof(WCHAR)==2&&sizeof(int)==4,"Actual Windows output ABI");
_Static_assert(LOCALE_NAME_MAX_LENGTH==85,"Actual SDK locale-name bound");
volatile uint64_t UserNameMode,UserNameOutputPointer,UserNameCapacity;
volatile uint64_t UserNameResult,UserNameBefore,UserNameAfter,UserNameDone;
__attribute__((aligned(4096))) WCHAR UserNameOutput[4096];
void UserNameMain(void) {
    typedef int (WINAPI *NameFn)(LPWSTR,int);
    NameFn fn=GetUserDefaultLocaleName;
    if(UserNameMode)fn=(NameFn)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"GetUserDefaultLocaleName");
    UserNameBefore=GetLastError();
    UserNameResult=(unsigned)fn((LPWSTR)(uintptr_t)UserNameOutputPointer,(int)UserNameCapacity);
    UserNameAfter=GetLastError();UserNameDone=1;ExitProcess(0);
}
