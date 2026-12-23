#include <windows.h>
volatile DWORD ErrorInput,ErrorFirst,ErrorSecond,ErrorDone;
void ErrorMain(void) {
    SetLastError(ErrorInput);ErrorFirst=GetLastError();
    typedef VOID (WINAPI *Setter)(DWORD);
    Setter setter=(Setter)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"SetLastError");
    setter(ErrorInput^0x12345678u);ErrorSecond=GetLastError();
    ErrorDone=1;ExitProcess(0);
}
