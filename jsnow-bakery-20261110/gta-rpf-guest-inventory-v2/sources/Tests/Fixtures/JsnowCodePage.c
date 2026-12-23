#include <windows.h>
volatile UINT CodePageSelected;
volatile BOOL CodePageImported,CodePageResolved;
volatile DWORD CodePageBefore,CodePageAfter,CodePageDone;
void CodePageMain(void) {
    SetLastError(0x12345678u);CodePageBefore=GetLastError();
    CodePageSelected=GetACP();CodePageImported=IsValidCodePage(CodePageSelected);
    typedef BOOL (WINAPI *Query)(UINT);
    Query query=(Query)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"IsValidCodePage");
    CodePageResolved=query(CodePageSelected);
    CodePageAfter=GetLastError();CodePageDone=1;ExitProcess(0);
}
