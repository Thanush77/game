#define WINVER 0x0a00
#define _WIN32_WINNT 0x0a00
#include <windows.h>
#include <stdint.h>
#include "../../jsnow/Windows/PreparedDate.h"
_Static_assert(sizeof(SYSTEMTIME)==16,"Actual SDK SYSTEMTIME layout required");
_Static_assert(DATE_SHORTDATE==JN_DATE_SHORTDATE&&DATE_LONGDATE==JN_DATE_LONGDATE&&DATE_YEARMONTH==JN_DATE_YEARMONTH&&DATE_MONTHDAY==JN_DATE_MONTHDAY,"Actual date flags");
_Static_assert(DATE_USE_ALT_CALENDAR==JN_DATE_ALT_CALENDAR&&DATE_LTRREADING==JN_DATE_LTRREADING&&DATE_RTLREADING==JN_DATE_RTLREADING&&DATE_AUTOLAYOUT==JN_DATE_AUTOLAYOUT,"Actual layout flags");
_Static_assert((LOCALE_NOUSEROVERRIDE|LOCALE_USE_CP_ACP|DATE_SHORTDATE|DATE_LONGDATE|DATE_USE_ALT_CALENDAR|DATE_YEARMONTH|DATE_LTRREADING|DATE_RTLREADING|DATE_AUTOLAYOUT|DATE_MONTHDAY)==JN_DATE_FLAGS,"Complete admitted flag mask");
volatile uint64_t DateMode,DateLocale,DateFlags,DateSupplied,DatePicture,DateOutputPointer,DateCapacity,DateCalendar;
volatile uint64_t DateResult,DateBefore,DateAfter,DateDone;
__attribute__((aligned(4096))) WCHAR DateName[85];
__attribute__((aligned(4096))) SYSTEMTIME DateFields;
__attribute__((aligned(4096))) WCHAR DateFormat[4098];
__attribute__((aligned(4096))) WCHAR DateOutput[65536];
void DateMain(void) {
    typedef int (WINAPI *DateFn)(LPCWSTR,DWORD,const SYSTEMTIME *,LPCWSTR,LPWSTR,int,LPCWSTR);
    DateFn fn=GetDateFormatEx;
    if(DateMode)fn=(DateFn)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"GetDateFormatEx");
    DateBefore=GetLastError();
    DateResult=(unsigned)fn((LPCWSTR)(uintptr_t)DateLocale,(DWORD)DateFlags,
        (const SYSTEMTIME *)(uintptr_t)DateSupplied,(LPCWSTR)(uintptr_t)DatePicture,
        (LPWSTR)(uintptr_t)DateOutputPointer,(int)DateCapacity,(LPCWSTR)(uintptr_t)DateCalendar);
    DateAfter=GetLastError();DateDone=1;ExitProcess(0);
}
