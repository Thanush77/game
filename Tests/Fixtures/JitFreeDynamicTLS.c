/* SPDX-License-Identifier: GPL-2.0-or-later
 * Loaded after one worker starts: Wine must extend every live thread's TLS.
 */
#include "windef.h"
#include "winbase.h"
#include "winternl.h"
static const ULONG_PTR initial[2]={0x789abc,0};
ULONG _tls_index=0xffffffff;
__declspec(dllexport) volatile LONG TLSProcessAttach,TLSThreadAttach,TLSThreadDetach;
static ULONG_PTR *local(void) { return ((ULONG_PTR **)NtCurrentTeb()->ThreadLocalStoragePointer)[_tls_index]; }
static void NTAPI callback(void *module,DWORD reason,void *reserved) {
    (void)module;(void)reserved;
    if(reason==DLL_PROCESS_ATTACH)TLSProcessAttach++;
    if(reason==DLL_THREAD_ATTACH)TLSThreadAttach++;
    if(reason==DLL_THREAD_DETACH)TLSThreadDetach++;
}
static const PIMAGE_TLS_CALLBACK callbacks[]={callback,0};
__attribute__((used)) const IMAGE_TLS_DIRECTORY64 _tls_used={
    (ULONGLONG)(ULONG_PTR)initial,(ULONGLONG)(ULONG_PTR)(initial+2),
    (ULONGLONG)(ULONG_PTR)&_tls_index,(ULONGLONG)(ULONG_PTR)callbacks,16,0
};
__declspec(dllexport) ULONG WINAPI TLSAnswer(ULONG value) {
    ULONG_PTR *data=local();
    if(data[0]!=0x789abc || data[1] || data[2] || data[3])return 1;
    data[0]=value;Sleep(1);
    return data[0]!=value;
}
BOOL WINAPI TLSDllMain(HINSTANCE module,DWORD reason,void *reserved) {
    (void)module;(void)reason;(void)reserved;return TRUE;
}
