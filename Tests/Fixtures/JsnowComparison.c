#include <windows.h>
#include <stdint.h>
_Static_assert(sizeof(WCHAR)==2 && sizeof(INT)==4 && sizeof(DWORD)==4 && sizeof(LPARAM)==8,"Comparison Win64 ABI");
_Static_assert(NORM_IGNORECASE==1 && NORM_IGNORENONSPACE==2 && NORM_IGNORESYMBOLS==4 && SORT_DIGITSASNUMBERS==8,"NLS low flags");
_Static_assert(LINGUISTIC_IGNORECASE==16 && LINGUISTIC_IGNOREDIACRITIC==32 && SORT_STRINGSORT==0x1000,"NLS flags");
_Static_assert(NORM_IGNOREKANATYPE==0x10000 && NORM_IGNOREWIDTH==0x20000 && NORM_LINGUISTIC_CASING==0x08000000,"NLS high flags");
typedef int (WINAPI *CompareFunction)(LPCWSTR,DWORD,LPCWCH,int,LPCWCH,int,LPNLSVERSIONINFO,LPVOID,LPARAM);
volatile uint64_t ComparisonMode,ComparisonFlags,ComparisonLength1,ComparisonLength2;
volatile uint64_t ComparisonLocale,ComparisonFirst,ComparisonSecond,ComparisonVersion,ComparisonReserved,ComparisonParameter;
volatile uint64_t ComparisonResult,ComparisonBefore,ComparisonAfter,ComparisonDone;
__attribute__((aligned(4096))) WCHAR ComparisonName[85];
__attribute__((aligned(4096))) WCHAR ComparisonA[512];
__attribute__((aligned(4096))) WCHAR ComparisonB[512];
void ComparisonMain(void) {
    CompareFunction compare=CompareStringEx;
    if(ComparisonMode)compare=(CompareFunction)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"CompareStringEx");
    if(!compare)ExitProcess(91);
    ComparisonBefore=GetLastError();
    ComparisonResult=compare((LPCWSTR)(uintptr_t)ComparisonLocale,(DWORD)ComparisonFlags,
                            (LPCWCH)(uintptr_t)ComparisonFirst,(int)ComparisonLength1,
                            (LPCWCH)(uintptr_t)ComparisonSecond,(int)ComparisonLength2,
                            (LPNLSVERSIONINFO)(uintptr_t)ComparisonVersion,
                            (LPVOID)(uintptr_t)ComparisonReserved,(LPARAM)ComparisonParameter);
    ComparisonAfter=GetLastError();ComparisonDone=1;ExitProcess(0);
}
