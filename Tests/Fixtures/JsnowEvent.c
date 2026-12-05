/* Owned SDK-built Windows program exercising actual event state, not stubs. */
#include <windows.h>
typedef HANDLE (WINAPI *CreateEventFunction)(LPSECURITY_ATTRIBUTES,LPCWSTR,DWORD,DWORD);
static void require(int good,DWORD code) { if(!good)ExitProcess(code); }
void EventMain(void) {
    HMODULE module=GetModuleHandleW(L"kernel32.dll");require(module!=0,1);
    CreateEventFunction create=(CreateEventFunction)GetProcAddress(module,"CreateEventExW");require(create!=0,2);
    HANDLE a=create(0,0,CREATE_EVENT_INITIAL_SET,EVENT_ALL_ACCESS);require(a!=0,3);
    require(WaitForSingleObject(a,INFINITE)==WAIT_OBJECT_0,4);
    require(WaitForSingleObject(a,0)==WAIT_TIMEOUT,5);
    require(SetEvent(a) && SetEvent(a),6);
    require(WaitForSingleObject(a,0)==0 && WaitForSingleObject(a,0)==WAIT_TIMEOUT,7);
    require(SetEvent(a) && ResetEvent(a) && WaitForSingleObject(a,0)==WAIT_TIMEOUT,8);
    HANDLE m=CreateEventExW(0,0,CREATE_EVENT_MANUAL_RESET|CREATE_EVENT_INITIAL_SET,EVENT_ALL_ACCESS);require(m!=0,9);
    require(WaitForSingleObjectEx(m,INFINITE,FALSE)==0 && WaitForSingleObject(m,100)==0,10);
    require(ResetEvent(m) && WaitForSingleObject(m,0)==WAIT_TIMEOUT,11);
    require(SetEvent(m) && WaitForSingleObject(m,0)==0 && WaitForSingleObject(m,0)==0,12);
    HANDLE limited=create(0,0,CREATE_EVENT_INITIAL_SET,SYNCHRONIZE);require(limited!=0,13);
    SetLastError(0x1234);require(!SetEvent(limited) && GetLastError()==ERROR_ACCESS_DENIED,14);
    require(WaitForSingleObject(limited,0)==0 && WaitForSingleObject(limited,0)==WAIT_TIMEOUT,15);
    require(CloseHandle(a) && CloseHandle(m) && CloseHandle(limited),16);
    HANDLE sem=CreateSemaphoreA(0,1,2,0);require(sem!=0,17);
    require(WaitForSingleObject(sem,0)==0 && WaitForSingleObject(sem,0)==WAIT_TIMEOUT,18);
    require(ReleaseSemaphore(sem,1,0) && WaitForSingleObject(sem,0)==0 && CloseHandle(sem),19);
    ExitProcess(0);
}
