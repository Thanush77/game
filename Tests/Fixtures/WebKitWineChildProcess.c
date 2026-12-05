// SPDX-License-Identifier: GPL-2.0-or-later
// A real child executable: its identity, environment and timed wait execute
// through the unchanged Wine APIs. No game or launcher content is included.
#include <windows.h>
__declspec(dllexport) volatile DWORD ChildStage;
__declspec(dllexport) volatile DWORD ChildPID;
__declspec(dllexport) volatile DWORD ChildTID;
DWORD ChildMain(void) {
    static const WCHAR expected[]=L"C:\\game\\child-main.exe --owned-child";
    const WCHAR *line=GetCommandLineW();
    ChildPID=GetCurrentProcessId();ChildTID=GetCurrentThreadId();
    if(!ChildPID||!ChildTID||ChildPID==1001||ChildTID==1002)return 91;
    unsigned i=0;while(expected[i]){if(line[i]!=expected[i])return 92;i++;}if(line[i])return 93;
    WCHAR marker[16];
    if(GetEnvironmentVariableW(L"SESSION_MARKER",marker,16)!=7||marker[0]!='p'||marker[6]!='t')return 94;
    ChildStage=1;Sleep(20);ChildStage=2;return 73;
}
