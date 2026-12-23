#include <windows.h>

volatile ULONG_PTR EnvFirst,EnvSecond,EnvResolved;
volatile DWORD EnvBefore,EnvAfter,EnvUnits,EnvDone;
volatile BOOL EnvFreeFirst,EnvFreeSecond;
volatile WCHAR EnvCopy[4096];

void EnvMain(void) {
    EnvBefore=GetLastError();
    LPWCH first=GetEnvironmentStringsW();
    LPWCH second=GetEnvironmentStringsW();
    EnvFirst=(ULONG_PTR)first;EnvSecond=(ULONG_PTR)second;
    typedef LPWCH (WINAPI *GetFunction)(void);
    typedef BOOL (WINAPI *FreeFunction)(LPWCH);
    HMODULE kernel=GetModuleHandleW(L"kernel32.dll");
    GetFunction get=(GetFunction)GetProcAddress(kernel,"GetEnvironmentStringsW");
    FreeFunction release=(FreeFunction)GetProcAddress(kernel,"FreeEnvironmentStringsW");
    EnvResolved=(ULONG_PTR)get();
    for(DWORD i=0;i<EnvUnits;i++)EnvCopy[i]=first[i];
    EnvFreeFirst=FreeEnvironmentStringsW(first);
    EnvFreeSecond=release(second);
    EnvAfter=GetLastError();EnvDone=1;
    ExitProcess(0);
}
