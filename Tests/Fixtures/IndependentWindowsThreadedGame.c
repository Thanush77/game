/* SPDX-License-Identifier: MIT
 * The same original windowed game, with a concurrently interpreted worker.
 */
#include <windows.h>
#include <intrin.h>
static const ULONGLONG tls_template=0xabcdef1234567890ULL;
DWORD _tls_index=0xffffffffU;
static volatile DWORD tls_detaches;
static ULONGLONG *static_local(void) {
    ULONGLONG *vector=(ULONGLONG *)(uintptr_t)__readgsqword(0x58);
    return (ULONGLONG *)(uintptr_t)vector[_tls_index];
}
static void NTAPI game_tls(void *module,DWORD reason,void *reserved) {
    ULONGLONG *p=static_local();
    if (module!=GetModuleHandleW(0) || reserved) *(volatile DWORD *)0=1;
    if (reason==1 || reason==2) {
        if (p[0]!=tls_template || p[1]) *(volatile DWORD *)0=2;
        p[1]=GetCurrentThreadId();
    } else if (reason==3) {
        if (p[0]!=83 || p[1]!=GetCurrentThreadId()) *(volatile DWORD *)0=3;
        ++tls_detaches;
    } else if (reason==0) {
        if (p[0]!=90 || p[1]!=2 || tls_detaches!=1) *(volatile DWORD *)0=4;
    }
}
static const PIMAGE_TLS_CALLBACK tls_callbacks[]={game_tls,0};
__attribute__((used)) const IMAGE_TLS_DIRECTORY64 _tls_used={
    (ULONGLONG)(uintptr_t)&tls_template,
    (ULONGLONG)(uintptr_t)(&tls_template+1),
    (ULONGLONG)(uintptr_t)&_tls_index,
    (ULONGLONG)(uintptr_t)tls_callbacks,8,5U<<20
};
static void WINAPI finish_threaded_game(UINT code);
static HANDLE background_thread;
#define ExitProcess finish_threaded_game
#define windows_game_entry embedded_windows_game_entry
#include "IndependentWindowsGame.c"
#undef windows_game_entry
#undef ExitProcess

static volatile LONG worker_progress;
static DWORD WINAPI background_worker(void *argument)
{
    if (static_local()[0]!=tls_template || static_local()[1]!=GetCurrentThreadId()) return 86;
    static_local()[0]=83;
    DWORD slot=TlsAlloc();
    if (slot==TLS_OUT_OF_INDEXES || !TlsSetValue(slot,argument)) return 81;
    for (DWORD i=0;i<20;i++) {
        SetLastError(177);
        Sleep(5);
        if (GetLastError()!=177 || TlsGetValue(slot)!=argument || static_local()[0]!=83) return 82;
        InterlockedIncrement(&worker_progress);
    }
    return TlsFree(slot) ? 83 : 84;
}
static void WINAPI finish_threaded_game(UINT result)
{
    DWORD code=0;
    if (result) ExitProcess(result);
    if (WaitForSingleObject(background_thread,1000)!=WAIT_OBJECT_0 || !GetExitCodeThread(background_thread,&code) ||
        code!=83 || worker_progress!=20 || !CloseHandle(background_thread)) ExitProcess(85);
    ExitProcess(0);
}
void WINAPI windows_game_entry(void)
{
    if (static_local()[0]!=tls_template || static_local()[1]!=2) ExitProcess(87);
    static_local()[0]=90;
    background_thread=CreateThread(0,0,background_worker,(void *)0x123456789ULL,0,0);
    if (!background_thread) ExitProcess(80);
    embedded_windows_game_entry();
}
