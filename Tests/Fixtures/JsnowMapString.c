/* SPDX-License-Identifier: GPL-3.0-or-later */
#define WINVER 0x0a00
#define _WIN32_WINNT 0x0a00
#include <windows.h>
#include <stdint.h>
_Static_assert(sizeof(WCHAR)==2 && sizeof(INT)==4 && sizeof(DWORD)==4 && sizeof(LPARAM)==8,
    "Actual nine-argument Windows mapping ABI");
_Static_assert(LCMAP_LOWERCASE==0x100 && LCMAP_UPPERCASE==0x200 && LCMAP_TITLECASE==0x300,
    "Windows mapping case flags");
_Static_assert(LCMAP_BYTEREV==0x800 && LCMAP_LINGUISTIC_CASING==0x01000000 &&
    LCMAP_SORTKEY==0x400 && LCMAP_HASH==0x40000, "Windows mapping modifiers");
typedef int (WINAPI *MapFunction)(LPCWSTR,DWORD,LPCWCH,int,LPWSTR,int,LPNLSVERSIONINFO,LPVOID,LPARAM);
volatile uint64_t MapMode,MapLocale,MapFlags,MapSource,MapSourceCount;
volatile uint64_t MapDestination,MapDestinationCount,MapVersion,MapReserved,MapSortHandle;
volatile uint64_t MapResult,MapBefore,MapAfter,MapDone;
__attribute__((aligned(4096))) WCHAR MapName[85];
__attribute__((aligned(4096))) WCHAR MapInput[4096];
__attribute__((aligned(4096))) WCHAR MapOutput[4096];
void MapStringMain(void) {
    MapFunction map=LCMapStringEx;
    if(MapMode)map=(MapFunction)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"LCMapStringEx");
    if(!map)ExitProcess(91);
    MapBefore=GetLastError();
    MapResult=(uint32_t)map((LPCWSTR)(uintptr_t)MapLocale,(DWORD)MapFlags,
        (LPCWCH)(uintptr_t)MapSource,(int)(uint32_t)MapSourceCount,
        (LPWSTR)(uintptr_t)MapDestination,(int)(uint32_t)MapDestinationCount,
        (LPNLSVERSIONINFO)(uintptr_t)MapVersion,(LPVOID)(uintptr_t)MapReserved,(LPARAM)MapSortHandle);
    MapAfter=GetLastError();MapDone=1;ExitProcess(0);
}
