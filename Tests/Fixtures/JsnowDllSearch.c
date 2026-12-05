#include <windows.h>
#include <stdint.h>
_Static_assert(sizeof(DWORD)==4 && sizeof(BOOL)==4,"Windows DWORD/BOOL ABI");
typedef BOOL (WINAPI *SetDirectories)(DWORD);
typedef uint64_t (WINAPI *DllValue)(void);
volatile uint64_t SearchFlags,SearchReady,SearchRelease,SearchHeartbeat,SearchExpected,SearchObserved,SearchDone;
#define CHECK(x) do { if(!(x))ExitProcess(__LINE__); } while(0)
void SearchMain(void) {
    DWORD before=GetLastError();
    CHECK(SetDefaultDllDirectories((DWORD)SearchFlags));CHECK(GetLastError()==before);
    HMODULE module=GetModuleHandleW(L"kernel32.dll");CHECK(module);
    SetDirectories set=(SetDirectories)GetProcAddress(module,"SetDefaultDllDirectories");CHECK(set);
    CHECK(!set(0));CHECK(GetLastError()==ERROR_INVALID_PARAMETER);
    CHECK(!set(LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR));CHECK(GetLastError()==ERROR_INVALID_PARAMETER);
    CHECK(set((DWORD)SearchFlags));CHECK(GetLastError()==ERROR_INVALID_PARAMETER);
    SearchReady=1;while(!SearchRelease)SearchHeartbeat++;
    if(SearchExpected) {
        HMODULE selected=GetModuleHandleW(L"choice.dll");CHECK(selected);
        DllValue value=(DllValue)GetProcAddress(selected,"SearchValue");CHECK(value);
        SearchObserved=value();CHECK(SearchObserved==SearchExpected);
    }
    SearchDone=1;ExitProcess(0);
}
