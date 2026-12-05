#include <windows.h>
#include <stdint.h>
typedef uint64_t (*Callback)(uint64_t);
__declspec(dllimport) BOOL WINAPI LeafEntry(HINSTANCE,DWORD,LPVOID);
__declspec(dllimport) BOOL WINAPI UpperEntry(HINSTANCE,DWORD,LPVOID);
__declspec(dllimport) uint64_t UpperCompute(volatile uint64_t *,uint64_t,Callback,uint64_t);
volatile uint64_t RootRecord[8]; /* shared, callbacks, value, ready, release, pid, tid, done */
uint64_t RootCallback(uint64_t value) { RootRecord[1]++;return value*2; }
void *KeepRootCallback=(void *)RootCallback;
void ImageRoot(void) {
    RootRecord[5]=GetCurrentProcessId();RootRecord[6]=GetCurrentThreadId();
    /* Explicit source-owned initialization calls, not an automatic Windows
     * loader. They exercise actual DLL entries on the caller's guest thread. */
    if(!LeafEntry((HINSTANCE)0x180000000ULL,1,NULL) || !UpperEntry((HINSTANCE)0x190000000ULL,1,NULL))ExitProcess(71);
    RootRecord[2]=UpperCompute(&RootRecord[0],7,RootCallback,0);RootRecord[3]=1;
    while(!RootRecord[4])RootRecord[7]++;
    UpperEntry((HINSTANCE)0x190000000ULL,0,NULL);LeafEntry((HINSTANCE)0x180000000ULL,0,NULL);
    ExitProcess(0);
}
