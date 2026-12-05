#include <windows.h>
#include <stdint.h>
#ifndef JN_SEARCH_VALUE
#error Owned DLL result required
#endif
volatile DWORD SearchAttached;
__declspec(dllexport) BOOL WINAPI SearchDllMain(HINSTANCE module,DWORD reason,LPVOID reserved) {
    (void)module;(void)reserved;
    if(reason==DLL_PROCESS_ATTACH)SearchAttached=GetCurrentThreadId();
    if(reason==DLL_PROCESS_DETACH)SearchAttached=0;
    return TRUE;
}
__declspec(dllexport) uint64_t WINAPI SearchValue(void) { return SearchAttached ? JN_SEARCH_VALUE:0; }
