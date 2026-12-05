#include <windows.h>
typedef ULONGLONG (WINAPI *TickFunction)(void);
void TickMain(void) {
    TickFunction tick=(TickFunction)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"GetTickCount64");
    if(!tick)ExitProcess(1);
    SetLastError(0x1234);
    ULONGLONG a=GetTickCount64(),b=tick();
    if(b<a || GetLastError()!=0x1234)ExitProcess(2);
    ExitProcess(0);
}
