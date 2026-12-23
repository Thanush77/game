#include <windows.h>
volatile DWORD ReturnReached;
__attribute__((naked,noinline)) void RepeatReturn(void) {
    __asm__ volatile(".byte 0xf3,0xc3");
}
void ReturnMain(void) {
    ReturnReached=1;
    RepeatReturn();
    ReturnReached=2;
    ExitProcess(0);
}
