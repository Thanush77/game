#include <windows.h>
_Static_assert(sizeof(WCHAR)==2,"Windows UTF16 width");
volatile UINT MbPage;
volatile DWORD MbFlags;
volatile int MbLength,MbCapacity;
volatile int MbQuery,MbWritten,MbResolved;
volatile DWORD MbBefore,MbAfter,MbDone;
char MbSource[4104];
WCHAR MbOutput[4104];
void MbMain(void) {
    SetLastError(0x12345678u);
    MbBefore=GetLastError();
    MbQuery=MultiByteToWideChar(MbPage,MbFlags,MbSource,MbLength,0,0);
    MbWritten=MultiByteToWideChar(MbPage,MbFlags,MbSource,MbLength,MbOutput,MbCapacity);
    typedef int (WINAPI *Convert)(UINT,DWORD,LPCCH,int,LPWSTR,int);
    Convert convert=(Convert)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"MultiByteToWideChar");
    MbResolved=convert(MbPage,MbFlags,MbSource,MbLength,0,0);
    MbAfter=GetLastError();MbDone=1;ExitProcess(0);
}
