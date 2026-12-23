#include <windows.h>
volatile UINT AnsiImported,AnsiResolved;
volatile DWORD AnsiBefore,AnsiAfter,AnsiDone;
volatile int AnsiConverted;
char AnsiOutput[4];
void AnsiMain(void) {
    SetLastError(0x12345678u);AnsiBefore=GetLastError();
    AnsiImported=GetACP();
    typedef UINT (WINAPI *Query)(void);
    Query query=(Query)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"GetACP");
    AnsiResolved=query();
    AnsiConverted=WideCharToMultiByte(AnsiImported,0,L"AB",-1,AnsiOutput,4,0,0);
    AnsiAfter=GetLastError();AnsiDone=1;ExitProcess(0);
}
