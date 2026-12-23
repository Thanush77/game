#define WINVER 0x0a00
#define _WIN32_WINNT 0x0a00
#include <windows.h>
#include <stdint.h>
#include "../../jsnow/Windows/PreparedTime.h"
_Static_assert(sizeof(SYSTEMTIME)==16,"Actual SDK SYSTEMTIME layout");
_Static_assert(TIME_NOMINUTESORSECONDS==JN_TIME_NOMINUTESORSECONDS&&TIME_NOSECONDS==JN_TIME_NOSECONDS&&TIME_NOTIMEMARKER==JN_TIME_NOTIMEMARKER&&TIME_FORCE24HOURFORMAT==JN_TIME_FORCE24HOURFORMAT,"Actual SDK time flags");
_Static_assert((LOCALE_NOUSEROVERRIDE|LOCALE_USE_CP_ACP|TIME_NOMINUTESORSECONDS|TIME_NOSECONDS|TIME_NOTIMEMARKER|TIME_FORCE24HOURFORMAT)==JN_TIME_FLAGS,"Actual full time flag mask");
volatile uint64_t TimeMode,TimeLocale,TimeFlags,TimeSupplied,TimePicture,TimeOutputPointer,TimeCapacity;
volatile uint64_t TimeResult,TimeBefore,TimeAfter,TimeDone;
__attribute__((aligned(4096))) WCHAR TimeName[85];
__attribute__((aligned(4096))) SYSTEMTIME TimeFields;
__attribute__((aligned(4096))) WCHAR TimeFormat[4098];
__attribute__((aligned(4096))) WCHAR TimeOutput[65536];
void TimeMain(void) {
    typedef int (WINAPI *TimeFn)(LPCWSTR,DWORD,const SYSTEMTIME *,LPCWSTR,LPWSTR,int);
    TimeFn fn=GetTimeFormatEx;
    if(TimeMode)fn=(TimeFn)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"GetTimeFormatEx");
    TimeBefore=GetLastError();
    TimeResult=(unsigned)fn((LPCWSTR)(uintptr_t)TimeLocale,(DWORD)TimeFlags,
        (const SYSTEMTIME *)(uintptr_t)TimeSupplied,(LPCWSTR)(uintptr_t)TimePicture,
        (LPWSTR)(uintptr_t)TimeOutputPointer,(int)TimeCapacity);
    TimeAfter=GetLastError();TimeDone=1;ExitProcess(0);
}
