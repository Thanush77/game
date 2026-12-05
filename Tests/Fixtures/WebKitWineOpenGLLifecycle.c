#define WIN32_LEAN_AND_MEAN
#include <windows.h>
__declspec(dllexport) volatile DWORD OpenGLLifecycleStage;
static DWORD WINAPI worker(void *unused){return wglGetCurrentContext()||wglGetCurrentDC()?90:0;}
DWORD WINAPI OpenGLLifecycleMain(void){DWORD exit=99;HANDLE thread;
    if(wglGetCurrentContext()||wglGetCurrentDC())return 11;
    OpenGLLifecycleStage=1;thread=CreateThread(0,0,worker,0,0,0);if(!thread)return 12;
    if(WaitForSingleObject(thread,INFINITE)!=0||!GetExitCodeThread(thread,&exit)||exit)return 13;
    if(!CloseHandle(thread))return 14;
    OpenGLLifecycleStage=2;return 76;
}
