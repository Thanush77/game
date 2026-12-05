#include <windows.h>
#define CHECK(x) do { if(!(x))ExitProcess(__LINE__); } while(0)
#ifndef JN_OBSERVATION_FLAGS
#define JN_OBSERVATION_FLAGS 0
#endif
typedef HANDLE (WINAPI *Create)(LPSECURITY_ATTRIBUTES,LONG,LONG,LPCWSTR,DWORD,DWORD);
void ObservationMain(void) {
    HMODULE module=GetModuleHandleW(L"kernel32.dll");CHECK(module);
    Create create=(Create)GetProcAddress(module,"CreateSemaphoreExW");CHECK(create);
    HANDLE sem=create(NULL,2,3,NULL,JN_OBSERVATION_FLAGS,SEMAPHORE_ALL_ACCESS);
    CHECK(sem);CHECK(CloseHandle(sem));ExitProcess(0);
}
