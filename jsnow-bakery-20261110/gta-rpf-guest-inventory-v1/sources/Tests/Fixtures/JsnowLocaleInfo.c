#define WINVER 0x0a00
#define _WIN32_WINNT 0x0a00
#include <windows.h>
#include <stdint.h>
#include "../../jsnow/Windows/PreparedLocaleInfo.h"
#define CHECK_SELECTOR(name,value,index,override) _Static_assert(LOCALE_##name==value,"Actual SDK locale selector " #name);
JN_LI_TEXT_SELECTORS(CHECK_SELECTOR)
JN_LI_NUMBER_SELECTORS(CHECK_SELECTOR)
_Static_assert(sizeof(DWORD)==4&&sizeof(WCHAR)==2&&sizeof(LOCALESIGNATURE)==32,"Actual DWORD/WCHAR/font structure sizes");
_Static_assert(LOCALE_FONTSIGNATURE==JN_LI_FONTSIGNATURE,"Actual font selector");
_Static_assert(LOCALE_NOUSEROVERRIDE==JN_LI_NOUSEROVERRIDE&&LOCALE_RETURN_NUMBER==JN_LI_RETURN_NUMBER&&LOCALE_USE_CP_ACP==JN_LI_USE_CP_ACP&&LOCALE_RETURN_GENITIVE_NAMES==JN_LI_GENITIVE,"Actual locale flags");
volatile uint64_t InfoMode,InfoLocale,InfoType,InfoOutputPointer,InfoCapacity;
volatile uint64_t InfoResult,InfoBefore,InfoAfter,InfoDone;
__attribute__((aligned(4096))) WCHAR InfoName[85];
__attribute__((aligned(4096))) WCHAR InfoOutput[8192];
void InfoMain(void) {
    typedef int (WINAPI *InfoFn)(LPCWSTR,LCTYPE,LPWSTR,int);
    InfoFn fn=GetLocaleInfoEx;
    if(InfoMode)fn=(InfoFn)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"GetLocaleInfoEx");
    InfoBefore=GetLastError();
    InfoResult=(unsigned)fn((LPCWSTR)(uintptr_t)InfoLocale,(LCTYPE)InfoType,
        (LPWSTR)(uintptr_t)InfoOutputPointer,(int)InfoCapacity);
    InfoAfter=GetLastError();InfoDone=1;ExitProcess(0);
}
