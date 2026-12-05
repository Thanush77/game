#include <windows.h>
#include <stdint.h>
extern IMAGE_DOS_HEADER __ImageBase;
typedef struct {
    volatile uint64_t attached, attaches, detaches, pid, attach_tid, detach_tid;
    volatile uint64_t ready, release, heartbeat, done, argument, work_tid;
} LibraryRecord;
LibraryRecord OwnedData;
#ifndef JN_ATTACH_FAIL
#define JN_ATTACH_FAIL 0
#endif
BOOL WINAPI OwnedDllMain(HINSTANCE module,DWORD reason,LPVOID reserved) {
    if(module!=(HINSTANCE)&__ImageBase || reserved)return FALSE;
    if(reason==DLL_PROCESS_ATTACH) {
        OwnedData.attaches++;OwnedData.pid=GetCurrentProcessId();
        OwnedData.attach_tid=GetCurrentThreadId();
        if(JN_ATTACH_FAIL)return FALSE;
        OwnedData.attached=1;return TRUE;
    }
    if(reason==DLL_PROCESS_DETACH) {
        OwnedData.detaches++;OwnedData.detach_tid=GetCurrentThreadId();
        OwnedData.attached=0;return TRUE;
    }
    return FALSE; /* This fixture requires no Windows thread notifications. */
}
uint64_t OwnedAdd(uint64_t first,uint64_t second) {
    if(!OwnedData.attached)return 0;
    return first+second;
}
uint64_t OwnedWork(uint64_t argument) {
    if(!OwnedData.attached)return 0;
    OwnedData.argument=argument;OwnedData.work_tid=GetCurrentThreadId();
    OwnedData.ready=1;
    while(!OwnedData.release)OwnedData.heartbeat++;
    OwnedData.done=1;return argument+7;
}
