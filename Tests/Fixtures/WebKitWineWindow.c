/* SPDX-License-Identifier: GPL-2.0-or-later
 * Ordinary Win64 USER32 window, callbacks, geometry and message workload.
 * No synthetic HWNDs, no presentation, no game/protection modifications.
 */
#include "windows.h"
__declspec(dllexport) volatile DWORD WindowStage,WindowChecks,WindowError;
__declspec(dllexport) volatile DWORD WindowCallbackMask,WindowCallbackCount;
__declspec(dllexport) volatile ULONGLONG WindowHwnd,WindowMessageResult;
static const WCHAR class_name[]=L"WebKitOriginalWineWindow";
static const WCHAR title[]=L"Original Wine on Wasm";
#define MESSAGE (WM_APP+0x41)
#define WP ((WPARAM)0xfedcba9876541234ULL)
#define LP ((LPARAM)0x8765432100005678ULL)
#define RESULT ((LRESULT)0xf123456789ab2345ULL)
void *memset(void *dst,int value,SIZE_T n){volatile unsigned char *p=dst;while(n--)*p++=(unsigned char)value;return dst;}
static LRESULT WINAPI proc(HWND hwnd,UINT msg,WPARAM wp,LPARAM lp) {
    WindowCallbackCount++;
    switch(msg) {
    case WM_NCCREATE:WindowCallbackMask|=1;return TRUE;
    case WM_CREATE:WindowCallbackMask|=2;return 0;
    case WM_SIZE:WindowCallbackMask|=4;return 0;
    case WM_MOVE:WindowCallbackMask|=8;return 0;
    case WM_SHOWWINDOW:WindowCallbackMask|=16;return 0;
    case MESSAGE:WindowCallbackMask|=32;return wp==WP&&lp==LP?RESULT:0;
    case WM_DESTROY:WindowCallbackMask|=64;return 0;
    case WM_NCDESTROY:WindowCallbackMask|=128;return 0;
    default:return DefWindowProcW(hwnd,msg,wp,lp);
    }
}
DWORD WINAPI WindowMain(void) {
    HINSTANCE instance=GetModuleHandleW(NULL);WNDCLASSEXW c={0};HWND hwnd=NULL;DWORD result=0;RECT rect;MSG msg;
    WindowStage=1;c.cbSize=sizeof(c);c.lpfnWndProc=proc;c.hInstance=instance;c.lpszClassName=class_name;
    if(!RegisterClassExW(&c)){result=1;goto done;}WindowChecks|=1;
    WindowStage=2;hwnd=CreateWindowExW(0,class_name,title,WS_POPUP,32,32,320,180,NULL,NULL,instance,NULL);
    if(!hwnd){result=2;goto done;}WindowHwnd=(ULONGLONG)hwnd;WindowChecks|=2;
    WindowStage=3;if(!GetClientRect(hwnd,&rect)||rect.left||rect.top||rect.right!=320||rect.bottom!=180){result=3;goto done;}WindowChecks|=4;
    WindowStage=4;WindowMessageResult=(ULONGLONG)SendMessageW(hwnd,MESSAGE,WP,LP);
    if(WindowMessageResult!=(ULONGLONG)RESULT){result=4;goto done;}WindowChecks|=8;
    WindowStage=5;if(!PostMessageW(hwnd,MESSAGE,WP,LP)||!PeekMessageW(&msg,hwnd,0,0,PM_REMOVE)||
        msg.hwnd!=hwnd||msg.message!=MESSAGE||msg.wParam!=WP||msg.lParam!=LP){result=5;goto done;}WindowChecks|=16;
    WindowStage=6;ShowWindow(hwnd,SW_SHOW);if(!IsWindowVisible(hwnd)){result=6;goto done;}
    ShowWindow(hwnd,SW_HIDE);if(IsWindowVisible(hwnd)){result=6;goto done;}WindowChecks|=32;
done:
    if(result)WindowError=GetLastError();
    if(hwnd){if(DestroyWindow(hwnd)){WindowChecks|=64;}else if(!result)result=7;}
    if(WindowChecks&1){if(UnregisterClassW(class_name,instance)){WindowChecks|=128;}else if(!result)result=8;}
    if(!result&&(WindowCallbackMask!=255||WindowChecks!=255))result=9;
    WindowStage=result?result:10;return result;
}
