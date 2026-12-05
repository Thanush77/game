/* SPDX-License-Identifier: GPL-2.0-or-later
 * Authored AMD64 callbacks; host supplies genuine pinned Wine export addresses.
 */
#include "ntstatus.h"
#include "windef.h"
#include "winbase.h"
#include "winternl.h"
__declspec(dllexport) NTSTATUS (WINAPI *CallbackReturn)(void *,ULONG,NTSTATUS);
__declspec(dllexport) NTSTATUS (WINAPI *CallbackNested)(LARGE_INTEGER *);
__declspec(dllexport) NTSTATUS (WINAPI *CallbackDelay)(BOOLEAN,const LARGE_INTEGER *);
typedef struct { ULONG mode,depth; ULONGLONG value; } CallbackInput;
__declspec(dllexport) volatile ULONG FocusCallbackCount,FocusCallbackMessages[32];
__declspec(dllexport) NTSTATUS WINAPI FocusCallbackEntry(void *data,ULONG bytes)
{
    ULONGLONG result=0;
    if(bytes!=72 || FocusCallbackCount>=32)return STATUS_INVALID_PARAMETER;
    FocusCallbackMessages[FocusCallbackCount++]=*(ULONG *)((BYTE *)data+16);
    return CallbackReturn(&result,sizeof(result),0);
}
BOOL WINAPI CallbackDllMain(HINSTANCE module,DWORD reason,void *reserved)
{
    (void)module;(void)reason;(void)reserved;return TRUE;
}
__declspec(dllexport) NTSTATUS WINAPI CallbackEntry(void *data,ULONG bytes)
{
    if(bytes!=sizeof(CallbackInput))return STATUS_INVALID_PARAMETER;
    CallbackInput input=*(CallbackInput *)data;
    ULONGLONG result=input.value;
    if(input.mode==0)return 0x12345678;
    if(input.mode==2 && CallbackReturn((void *)1,8,0)!=STATUS_ACCESS_VIOLATION)return 1;
    if(input.mode==3 && CallbackReturn(&result,9,0)!=STATUS_BUFFER_TOO_SMALL)return 2;
    if(input.mode==4) {
        LARGE_INTEGER timeout;timeout.QuadPart=-10000;
        if(CallbackDelay(FALSE,&timeout)!=STATUS_NOT_IMPLEMENTED)return 3;
    }
    if(input.mode==5) {
        LARGE_INTEGER nested;nested.QuadPart=input.depth;
        if(CallbackNested(&nested) || nested.QuadPart!=(LONGLONG)(input.value+1))return 4;
        if(((CallbackInput *)data)->value!=input.value)return 5;
        result+=2;
    }
    if(input.mode==6)for(;;)__asm__ volatile("pause");
    if(input.mode==7) {
        for(ULONG i=0;i<600;i++) {
            LARGE_INTEGER stamp;
            if(CallbackNested(&stamp) || stamp.QuadPart!=1234)return 6;
            result++;
        }
    }
    return CallbackReturn(&result,sizeof(result),0);
}
