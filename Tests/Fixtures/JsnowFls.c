#include <windows.h>
#include <stdint.h>
#define CHECK(x) do { if(!(x))ExitProcess(__LINE__); } while(0)
#ifndef JN_FLS_MODE
#define JN_FLS_MODE 0
#endif
static VOID WINAPI Cleanup(void *value) { (void)value;ExitProcess(98); }
void FlsMain(void) {
#if JN_FLS_MODE == 1
    (void)FlsAlloc(Cleanup);ExitProcess(99);
#else
    DWORD slot=FlsAlloc(NULL);CHECK(slot!=FLS_OUT_OF_INDEXES && slot);
#if JN_FLS_MODE == 2
    CHECK(FlsFree(slot));(void)FlsGetValue(slot);ExitProcess(99);
#elif JN_FLS_MODE == 3
    (void)FlsSetValue(128,NULL);ExitProcess(99);
#elif JN_FLS_MODE == 4
    (void)FlsFree(0);ExitProcess(99);
#elif JN_FLS_MODE == 5
    CHECK(FlsFree(slot));(void)FlsFree(slot);ExitProcess(99);
#else
    CHECK(FlsGetValue(slot)==NULL);
    volatile DWORD cell=0x12345678;
    __asm__ volatile("movl $0x4321,%%gs:0x68":::"memory");
    CHECK(FlsSetValue(slot,(void *)&cell) && GetLastError()==0x4321);
    volatile DWORD *restored=FlsGetValue(slot);CHECK(restored==&cell && *restored==0x12345678 && GetLastError()==0);
    *restored=0x98765432;CHECK(cell==0x98765432);
    CHECK(FlsSetValue(slot,(void *)(uintptr_t)UINT64_MAX) && (uintptr_t)FlsGetValue(slot)==UINT64_MAX);
    CHECK(FlsSetValue(slot,NULL) && FlsGetValue(slot)==NULL);
    DWORD indexes[128];indexes[0]=slot;unsigned count=1;
    while(count<128) {
        DWORD next=FlsAlloc(NULL);if(next==FLS_OUT_OF_INDEXES)break;
        CHECK(next && next<128);for(unsigned i=0;i<count;i++)CHECK(indexes[i]!=next);
        indexes[count++]=next;
    }
    CHECK(count==127 && GetLastError()==ERROR_NOT_ENOUGH_MEMORY);
    for(unsigned i=0;i<count;i++)CHECK(FlsFree(indexes[i]));
    DWORD reused=FlsAlloc(NULL);CHECK(reused==slot && FlsGetValue(reused)==NULL && FlsFree(reused));
    DWORD record=0x4a534e57,written=0;
    CHECK(WriteFile(GetStdHandle(STD_OUTPUT_HANDLE),&record,4,&written,0) && written==4);ExitProcess(0);
#endif
#endif
}
