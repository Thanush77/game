#include <windows.h>

/* Ordinary SDK-built feature discovery; no file API body is replaced. */
void AbsentFileExportMain(void) {
    HMODULE kernel=GetModuleHandleW(L"kernel32.dll");
    if(!kernel)ExitProcess(1);
    SetLastError(0x1234);
    if(GetProcAddress(kernel,"GetFileInformationByHandleExW") ||
       GetLastError()!=ERROR_PROC_NOT_FOUND)ExitProcess(2);
    SetLastError(0x5678);
    if(GetProcAddress(kernel,"SetFileInformationByHandleW") ||
       GetLastError()!=ERROR_PROC_NOT_FOUND)ExitProcess(3);
    SetLastError(0x4321);
    if(!GetProcAddress(kernel,"GetTickCount64") || GetLastError()!=0x4321)
        ExitProcess(4);
    ExitProcess(0);
}
