/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Ordinary Win64 window and original D3D11 offscreen draw in one process.
 * Includes the qualified textured workload without altering its operations.
 * No swapchain/presentation/game or FPS claim. The exported window stages
 * distinguish USER startup from D3D failure and verify callback teardown.
 */
#define TexturedFrameMain WindowOffscreenMain
#include "WebKitWineTexturedFrame.c"
#undef TexturedFrameMain
__declspec(dllexport) volatile DWORD WindowD3DStage,WindowD3DError,WindowD3DCallbackMask;
static const WCHAR window_class[]=L"WebKitWineWindowD3D";
static LRESULT CALLBACK window_proc(HWND hwnd,UINT msg,WPARAM wp,LPARAM lp) {
    switch(msg) {
    case WM_NCCREATE:WindowD3DCallbackMask|=1;return TRUE;
    case WM_CREATE:WindowD3DCallbackMask|=2;return 0;
    case WM_SIZE:WindowD3DCallbackMask|=4;return 0;
    case WM_MOVE:WindowD3DCallbackMask|=8;return 0;
    case WM_SHOWWINDOW:WindowD3DCallbackMask|=16;return 0;
    case WM_DESTROY:WindowD3DCallbackMask|=64;return 0;
    case WM_NCDESTROY:WindowD3DCallbackMask|=128;return 0;
    default:return DefWindowProcW(hwnd,msg,wp,lp);
    }
}
DWORD WINAPI WindowTexturedMain(void *peb) {
    WNDCLASSEXW c={0};HINSTANCE instance=GetModuleHandleW(NULL);HWND hwnd=NULL;DWORD result=0;
    WindowD3DStage=1;c.cbSize=sizeof(c);c.hInstance=instance;c.lpfnWndProc=window_proc;c.lpszClassName=window_class;
    if(!RegisterClassExW(&c)){result=1;goto done;}
    WindowD3DStage=2;hwnd=CreateWindowExW(0,window_class,L"Original Wine/DXMT window",WS_POPUP|WS_VISIBLE,
        0,0,320,180,NULL,NULL,instance,NULL);
    if(!hwnd){result=2;goto unregister;}
    WindowD3DStage=3;result=WindowOffscreenMain(peb);
    if(!result)WindowD3DCallbackMask|=32;
    if(!DestroyWindow(hwnd)&&!result)result=3;
unregister:
    if(!UnregisterClassW(window_class,instance)&&!result)result=4;
done:
    if(result)WindowD3DError=GetLastError();
    if(!result&&WindowD3DCallbackMask!=255)result=5;
    if(!result)WindowD3DStage=4;
    return result;
}
