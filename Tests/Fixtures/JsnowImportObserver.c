/* Original owned Windows fixture for terminal unimplemented-import observation. */
#include <windows.h>
#if defined(JN_OBSERVER_DLL)
volatile DWORD ObserverRecord[8]={1,0,0,0xaabbccdd,0x11223344,0,0,0};
BOOL WINAPI ObserverEntry(HINSTANCE instance,DWORD reason,LPVOID reserved) {
    (void)instance;(void)reserved;
    if(reason==DLL_PROCESS_ATTACH) {
        ObserverRecord[1]=GetCurrentProcessId();ObserverRecord[2]=1;
        if(ObserverRecord[0]) {
            DWORD size=8;
            (void)GetComputerNameA((LPSTR)(ObserverRecord+3),&size);
            ObserverRecord[5]=1;
        }
    }
    return TRUE;
}
#else
void ObserverRoot(void) { ExitProcess(0); }
#endif
