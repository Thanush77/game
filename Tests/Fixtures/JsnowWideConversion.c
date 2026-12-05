#include <windows.h>

volatile UINT WcPage;
volatile int WcLength,WcCapacity,WcQuery,WcWritten,WcResolved;
volatile DWORD WcBefore,WcAfter,WcDone;
WCHAR WcSource[4096];
char WcOutput[4104];

void WcMain(void) {
    WcBefore=GetLastError();
    WcQuery=WideCharToMultiByte(WcPage,0,WcSource,WcLength,NULL,0,NULL,NULL);
    WcWritten=WideCharToMultiByte(WcPage,0,WcSource,WcLength,WcOutput,WcCapacity,NULL,NULL);
    typedef int (WINAPI *Convert)(UINT,DWORD,LPCWCH,int,LPSTR,int,LPCCH,LPBOOL);
    Convert convert=(Convert)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"WideCharToMultiByte");
    WcResolved=convert(WcPage,0,WcSource,WcLength,NULL,0,NULL,NULL);
    WcAfter=GetLastError();WcDone=1;
    ExitProcess(0);
}
