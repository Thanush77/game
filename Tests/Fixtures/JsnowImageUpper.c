#include <windows.h>
#include <stdint.h>
extern IMAGE_DOS_HEADER __ImageBase;
typedef uint64_t (*Callback)(uint64_t);
__declspec(dllimport) uint64_t LeafCompute(volatile uint64_t *,uint64_t,Callback,uint64_t);
volatile uint64_t UpperRecord[5];
BOOL WINAPI UpperEntry(HINSTANCE module,DWORD reason,LPVOID reserved) {
    if(module!=(HINSTANCE)&__ImageBase || reserved)return FALSE;
    if(reason==1) { UpperRecord[0]=1;UpperRecord[1]=GetCurrentThreadId();return TRUE; }
    if(reason==0) { UpperRecord[0]=0;UpperRecord[4]++;return TRUE; }
    return FALSE;
}
uint64_t UpperCompute(volatile uint64_t *shared,uint64_t value,Callback callback,uint64_t unused) {
    if(!UpperRecord[0])return 0;
    UpperRecord[2]=GetCurrentProcessId();UpperRecord[3]=GetCurrentThreadId();
    return LeafCompute(shared,value,callback,unused)+10;
}
__attribute__((naked)) uint64_t UpperTail(volatile uint64_t *shared,uint64_t value,Callback callback,uint64_t unused) {
    __asm__ volatile("jmp *__imp_LeafCompute(%rip)");
}
