#include <windows.h>
#include <stdint.h>
#define CHECK(x) do { if(!(x))ExitProcess(__LINE__); } while(0)
#ifndef JN_WAIT_MODE
#define JN_WAIT_MODE 0
#endif
typedef PTP_WAIT (WINAPI *Create)(PTP_WAIT_CALLBACK,PVOID,PTP_CALLBACK_ENVIRON);
typedef VOID (WINAPI *Set)(PTP_WAIT,HANDLE,PFILETIME);
typedef VOID (WINAPI *Wait)(PTP_WAIT,BOOL);
typedef VOID (WINAPI *Close)(PTP_WAIT);
static volatile LONG callbacks;
static FILETIME immediate_timeout;
static TP_CALLBACK_ENVIRON custom_environment;
static VOID CALLBACK callback(PTP_CALLBACK_INSTANCE instance,PVOID context,PTP_WAIT wait,TP_WAIT_RESULT result) {
    (void)instance;(void)context;(void)wait;(void)result;callbacks++;
}
void ThreadpoolWaitMain(void) {
    HMODULE module=GetModuleHandleW(L"kernel32.dll");CHECK(module);
    Create create=(Create)GetProcAddress(module,"CreateThreadpoolWait");CHECK(create);
    Set set=(Set)GetProcAddress(module,"SetThreadpoolWait");CHECK(set);
    Wait wait=(Wait)GetProcAddress(module,"WaitForThreadpoolWaitCallbacks");CHECK(wait);
    Close close=(Close)GetProcAddress(module,"CloseThreadpoolWait");CHECK(close);
#if JN_WAIT_MODE == 2
    InitializeThreadpoolEnvironment(&custom_environment);
    (void)create(callback,NULL,&custom_environment);ExitProcess(99);
#elif JN_WAIT_MODE == 3
    (void)create(NULL,NULL,NULL);ExitProcess(99);
#elif JN_WAIT_MODE == 9
    (void)create((PTP_WAIT_CALLBACK)(uintptr_t)1,NULL,NULL);ExitProcess(99);
#else
    PTP_WAIT object=create(callback,(PVOID)(uintptr_t)UINT64_C(0x1234567887654321),NULL);CHECK(object);
#if JN_WAIT_MODE == 1 || JN_WAIT_MODE == 8
    HANDLE signal=CreateSemaphoreExW(NULL,1,1,NULL,0,SYNCHRONIZE);CHECK(signal);
#if JN_WAIT_MODE == 8
    SetThreadpoolWait(object,signal,NULL);
#else
    set(object,signal,NULL);
#endif
    ExitProcess(99);
#elif JN_WAIT_MODE == 4
    close(object);wait(object,TRUE);ExitProcess(99);
#elif JN_WAIT_MODE == 5
    close(object);close(object);ExitProcess(99);
#elif JN_WAIT_MODE == 6
    (void)CloseHandle((HANDLE)object);ExitProcess(99);
#elif JN_WAIT_MODE == 7
    set(object,NULL,&immediate_timeout);ExitProcess(99);
#elif JN_WAIT_MODE == 10
    PTP_TIMER timer=CreateThreadpoolTimer((PTP_TIMER_CALLBACK)(uintptr_t)callback,NULL,NULL);CHECK(timer);
    close((PTP_WAIT)timer);ExitProcess(99);
#else
    __asm__ volatile("movl $0x4321,%%gs:0x68":::"memory");
    set(object,NULL,NULL);wait(object,FALSE);wait(object,TRUE);
    CHECK(!callbacks && GetLastError()==0x4321);close(object);
    PTP_WAIT replacement=CreateThreadpoolWait(callback,NULL,NULL);CHECK(replacement && replacement!=object);
    SetThreadpoolWait(replacement,NULL,NULL);WaitForThreadpoolWaitCallbacks(replacement,TRUE);CloseThreadpoolWait(replacement);
    PTP_WAIT objects[32];
    for(unsigned i=0;i<32;i++) { objects[i]=create(callback,(PVOID)(uintptr_t)(i+1),NULL);CHECK(objects[i]); }
    CHECK(!create(callback,NULL,NULL) && GetLastError()==ERROR_NOT_ENOUGH_MEMORY);
    for(unsigned i=0;i<32;i++) { wait(objects[i],TRUE);close(objects[i]); }
    CHECK(!callbacks);
    DWORD record=0x4a534e57,written=0;
    CHECK(WriteFile(GetStdHandle(STD_OUTPUT_HANDLE),&record,4,&written,NULL) && written==4);ExitProcess(0);
#endif
#endif
}
