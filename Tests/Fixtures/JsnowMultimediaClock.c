#include <windows.h>
#include <mmsystem.h>
volatile DWORD ClockBefore, ClockAfter;
void ClockMain(void) {
    ClockBefore=timeGetTime();
    ClockAfter=timeGetTime();
    ExitProcess(0);
}
