/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "JitFreeLoaderImageDLL.c"
__declspec(dllexport) volatile LONG ImageThreadAttach,ImageThreadDetach;
BOOL WINAPI ThreadImageDllMain(HINSTANCE module,DWORD reason,void *reserved)
{
    if(reason==DLL_THREAD_ATTACH)InterlockedIncrement(&ImageThreadAttach);
    if(reason==DLL_THREAD_DETACH)InterlockedIncrement(&ImageThreadDetach);
    return ImageDllMain(module,reason,reserved);
}
