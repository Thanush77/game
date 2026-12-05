// SPDX-License-Identifier: GPL-2.0-or-later
#include <windows.h>
#ifndef PC_JF_TEST_THREAD_STRIDE
#define PC_JF_TEST_THREAD_STRIDE 16
#endif
__declspec(dllexport) volatile DWORD ChildStage;
__declspec(dllexport) volatile DWORD ChildPID;
__declspec(dllexport) volatile DWORD ChildTID;
DWORD WINAPI ChildMain(void *peb) {
    (void)peb;ChildPID=GetCurrentProcessId();ChildTID=GetCurrentThreadId();
    if(ChildPID!=2 || ChildTID!=2+PC_JF_TEST_THREAD_STRIDE || GetProcessId(GetCurrentProcess())!=ChildPID)return 91;
    const WCHAR *line=GetCommandLineW();
#ifdef PC_JF_TWO_ROOTS
    static const WCHAR wanted[]=L"D:\\child-main.exe --session-test";
#else
    static const WCHAR wanted[]=L"C:\\child-main.exe --session-test";
#endif
    unsigned i=0;while(wanted[i]) { if(line[i]!=wanted[i])return 92;i++; }
    if(line[i])return 93;
    WCHAR marker[16];
    if(GetEnvironmentVariableW(L"SESSION_MARKER",marker,16)!=7 || marker[0]!='p' || marker[6]!='t')return 94;
    ChildStage=1;Sleep(20);ChildStage=2;return 73;
}
