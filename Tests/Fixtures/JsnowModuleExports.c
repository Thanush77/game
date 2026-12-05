#include <windows.h>
#include <stdint.h>
#define CHECK(x) do { if(!(x))ExitProcess(__LINE__); } while(0)
#ifndef JN_EXPORT_MODE
#define JN_EXPORT_MODE 0
#endif
/* An SDK declaration keeps this intentionally unsupported export in the owned
 * PE's import list without ever calling it. An IAT entry isn't an implementation. */
static HANDLE (WINAPI *volatile semaphore)(LPSECURITY_ATTRIBUTES,LONG,LONG,LPCWSTR,DWORD,DWORD)=CreateSemaphoreExW;
void ModuleExportsMain(void) {
    HMODULE kernel=GetModuleHandleW(L"kernel32.dll");CHECK(kernel && semaphore);
    __asm__ volatile("movl $0x4321,%%gs:0x68":::"memory");
#if JN_EXPORT_MODE == 1
    FARPROC unsupported=GetProcAddress(kernel,"CreateSemaphoreExW");
    CHECK(unsupported && GetLastError()==0x4321);
#elif JN_EXPORT_MODE == 2
    /* Deliberately no direct GetSystemInfo import. Real kernel32 exports it. */
    CHECK(!GetProcAddress(kernel,"GetSystemInfo") && GetLastError()==ERROR_PROC_NOT_FOUND);
#elif JN_EXPORT_MODE == 3
    CHECK(!GetProcAddress(kernel,"getcurrentprocessid") && GetLastError()==ERROR_PROC_NOT_FOUND);
#elif JN_EXPORT_MODE == 4
    (void)GetProcAddress(kernel,(LPCSTR)(uintptr_t)42);ExitProcess(99);
#elif JN_EXPORT_MODE == 5
    (void)GetProcAddress(kernel,(LPCSTR)(uintptr_t)UINT64_MAX);ExitProcess(99);
#elif JN_EXPORT_MODE == 6
    (void)GetProcAddress((HMODULE)(uintptr_t)1,"GetCurrentProcessId");ExitProcess(99);
#else
    typedef DWORD (WINAPI *Identity)(void);
    Identity identity=(Identity)GetProcAddress(kernel,"GetCurrentProcessId");
    CHECK(identity && identity()==GetCurrentProcessId() && GetLastError()==0x4321);
#endif
    DWORD record=0x4a534e57,written=0;
    CHECK(WriteFile(GetStdHandle(STD_OUTPUT_HANDLE),&record,4,&written,0) && written==4);
    ExitProcess(0);
}
