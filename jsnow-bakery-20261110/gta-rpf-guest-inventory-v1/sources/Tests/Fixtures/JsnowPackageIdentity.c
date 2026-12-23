#define WINVER 0x0a00
#define _WIN32_WINNT 0x0a00
#include <windows.h>
#include <appmodel.h>
#include <stdint.h>
_Static_assert(sizeof(LONG)==4 && sizeof(UINT32)==4 && APPMODEL_ERROR_NO_PACKAGE==15700,
    "Actual Windows package query ABI and no-identity error");
volatile uint64_t PackageMode,PackageLength,PackageBuffer,PackageBefore,PackageAfter,PackageResult,PackageDone;
__attribute__((aligned(4096))) unsigned char PackageData[8192];
void PackageMain(void) {
    typedef LONG(WINAPI *Fn)(UINT32 *,BYTE *);
    Fn fn=GetCurrentPackageId;
    if(PackageMode)fn=(Fn)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"GetCurrentPackageId");
    if(!fn)ExitProcess(91);
    PackageBefore=GetLastError();
    PackageResult=(uint32_t)fn((UINT32 *)(uintptr_t)PackageLength,(BYTE *)(uintptr_t)PackageBuffer);
    PackageAfter=GetLastError();PackageDone=1;ExitProcess(0);
}
