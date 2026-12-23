#include <windows.h>

volatile ULONG_PTR CmdFirst,CmdAgain,CmdResolved;
volatile DWORD CmdBefore,CmdAfter,CmdDone;

void CmdMain(void) {
    CmdBefore=GetLastError();
    CmdFirst=(ULONG_PTR)GetCommandLineA();
    CmdAgain=(ULONG_PTR)GetCommandLineA();
    typedef LPSTR (WINAPI *CommandLineFunction)(void);
    CommandLineFunction resolved=(CommandLineFunction)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"GetCommandLineA");
    CmdResolved=(ULONG_PTR)resolved();
    CmdAfter=GetLastError();
    CmdDone=1;
    ExitProcess(0);
}
