#include <windows.h>

volatile DWORD ModLength,ModError,ModShortLength,ModShortError,ModResolvedLength,ModDone;
char ModPath[260],ModShort[8],ModResolved[260];

void ModMain(void) {
    SetLastError(0x12345678);
    ModLength=GetModuleFileNameA(NULL,ModPath,sizeof(ModPath));
    ModError=GetLastError();
    ModShortLength=GetModuleFileNameA(NULL,ModShort,sizeof(ModShort));
    ModShortError=GetLastError();
    typedef DWORD (WINAPI *ModulePathFunction)(HMODULE,LPSTR,DWORD);
    ModulePathFunction resolved=(ModulePathFunction)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"GetModuleFileNameA");
    ModResolvedLength=resolved(GetModuleHandleW(NULL),ModResolved,sizeof(ModResolved));
    ModDone=1;
    ExitProcess(0);
}
