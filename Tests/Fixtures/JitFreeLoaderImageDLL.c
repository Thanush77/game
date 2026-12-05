/* SPDX-License-Identifier: GPL-2.0-or-later
 * Original dynamic DLL workload with real imports and an absolute relocation.
 */
#include <windows.h>
__declspec(dllexport) volatile ULONG ImageState=40;
__declspec(dllexport) volatile ULONG ImageAttachCalls;
__declspec(dllexport) ULONG_PTR ImageWitness=(ULONG_PTR)&ImageState;
__declspec(dllexport) ULONG ImageAnswer(void)
{
    void *memory;
    if (ImageWitness!=(ULONG_PTR)&ImageState || !GetCurrentProcessId()) return 0;
    memory=HeapAlloc(GetProcessHeap(),HEAP_ZERO_MEMORY,32);
    if (!memory || *(ULONG *)memory) return 0;
    *(ULONG *)memory=ImageState+2;
    if (*(ULONG *)memory!=42 || !HeapFree(GetProcessHeap(),0,memory)) return 0;
    return ImageState+2;
}
BOOL WINAPI ImageDllMain(HINSTANCE module,DWORD reason,void *reserved)
{
    (void)module;(void)reserved;
    if (reason==DLL_PROCESS_ATTACH) ImageAttachCalls++;
    return TRUE;
}
