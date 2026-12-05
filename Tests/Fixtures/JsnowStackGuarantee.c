#include <windows.h>
#include <stdint.h>
#define CHECK(x) do { if(!(x))ExitProcess(__LINE__); } while(0)
#ifndef JN_STACK_GUARANTEE_MODE
#define JN_STACK_GUARANTEE_MODE 0
#endif
_Static_assert(sizeof(ULONG)==4,"Windows ULONG width");
typedef BOOL (WINAPI *Guarantee)(PULONG);
static const ULONG readonly_size=0;
void StackGuaranteeMain(void) {
    Guarantee guarantee=(Guarantee)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"SetThreadStackGuarantee");
    CHECK(guarantee);
    ULONG size=0;
#if JN_STACK_GUARANTEE_MODE == 1
    size=200;(void)guarantee(&size);ExitProcess(99);
#elif JN_STACK_GUARANTEE_MODE == 2
    (void)guarantee(NULL);ExitProcess(99);
#elif JN_STACK_GUARANTEE_MODE == 3
    (void)guarantee((PULONG)&readonly_size);ExitProcess(99);
#elif JN_STACK_GUARANTEE_MODE == 4
    (void)guarantee((PULONG)(uintptr_t)UINT64_MAX);ExitProcess(99);
#elif JN_STACK_GUARANTEE_MODE == 5
    size=1;(void)SetThreadStackGuarantee(&size);ExitProcess(99);
#else
    (void)readonly_size;
    __asm__ volatile("movl $0x4321,%%gs:0x68":::"memory");
    CHECK(guarantee(&size) && !size && GetLastError()==0x4321);
    CHECK(guarantee(&size) && !size && GetLastError()==0x4321);
    CHECK(SetThreadStackGuarantee(&size) && !size && GetLastError()==0x4321);
    DWORD record=0x4a534e57,written=0;
    CHECK(WriteFile(GetStdHandle(STD_OUTPUT_HANDLE),&record,4,&written,0) && written==4);ExitProcess(0);
#endif
}
