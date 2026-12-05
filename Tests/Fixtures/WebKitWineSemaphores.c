#define WIN32_LEAN_AND_MEAN
#include <windows.h>
__declspec(dllexport) volatile DWORD SemaphoreStage;
static DWORD WINAPI worker(void *handle){Sleep(20);return ReleaseSemaphore(handle,1,0)?19:90;}
DWORD WINAPI SemaphoreMain(HANDLE initial){LONG previous=-1;HANDLE h[2],thread;
    if(WaitForSingleObject(initial,0)!=WAIT_OBJECT_0||WaitForSingleObject(initial,0)!=WAIT_TIMEOUT)return 11;
    if(!ReleaseSemaphore(initial,2,&previous)||previous!=0)return 12;
    if(ReleaseSemaphore(initial,1,&previous)||GetLastError()!=ERROR_TOO_MANY_POSTS)return 13;
    if(WaitForSingleObject(initial,0)!=0||WaitForSingleObject(initial,0)!=0||WaitForSingleObject(initial,0)!=WAIT_TIMEOUT)return 14;
    h[0]=CreateSemaphoreW(0,1,2,0);h[1]=CreateSemaphoreW(0,0,2,0);if(!h[0]||!h[1])return 15;
    if(WaitForMultipleObjects(2,h,TRUE,0)!=WAIT_TIMEOUT)return 16;
    if(!ReleaseSemaphore(h[1],1,0)||WaitForMultipleObjects(2,h,TRUE,0)!=0)return 17;
    if(WaitForSingleObject(h[0],0)!=WAIT_TIMEOUT||WaitForSingleObject(h[1],0)!=WAIT_TIMEOUT)return 18;
    SemaphoreStage=1;
    thread=CreateThread(0,0,worker,initial,0,0);if(!thread)return 19;
    if(WaitForSingleObject(initial,INFINITE)!=0||WaitForSingleObject(thread,INFINITE)!=0)return 20;
    if(!CloseHandle(thread)||!CloseHandle(h[0])||!CloseHandle(h[1])||!CloseHandle(initial))return 21;
    SemaphoreStage=2;return 75;
}
