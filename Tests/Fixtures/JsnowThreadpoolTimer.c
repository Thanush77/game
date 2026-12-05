#include <windows.h>
#include <stdint.h>
#define CHECK(x) do { if(!(x))ExitProcess(__LINE__); } while(0)
#ifndef JN_TIMER_MODE
#define JN_TIMER_MODE 0
#endif
typedef PTP_TIMER (WINAPI *Create)(PTP_TIMER_CALLBACK,PVOID,PTP_CALLBACK_ENVIRON);
typedef VOID (WINAPI *Set)(PTP_TIMER,PFILETIME,DWORD,DWORD);
typedef VOID (WINAPI *Wait)(PTP_TIMER,BOOL);
typedef VOID (WINAPI *Close)(PTP_TIMER);
typedef BOOL (WINAPI *IsSet)(PTP_TIMER);
static volatile LONG callbacks;
static FILETIME immediate_deadline;
static TP_CALLBACK_ENVIRON custom_environment;
static VOID CALLBACK callback(PTP_CALLBACK_INSTANCE instance,PVOID context,PTP_TIMER timer) {
    (void)instance;(void)context;(void)timer;callbacks++;
}
void ThreadpoolTimerMain(void) {
    HMODULE module=GetModuleHandleW(L"kernel32.dll");CHECK(module);
    Create create=(Create)GetProcAddress(module,"CreateThreadpoolTimer");CHECK(create);
    Set set=(Set)GetProcAddress(module,"SetThreadpoolTimer");CHECK(set);
    Wait wait=(Wait)GetProcAddress(module,"WaitForThreadpoolTimerCallbacks");CHECK(wait);
    Close close=(Close)GetProcAddress(module,"CloseThreadpoolTimer");CHECK(close);
    IsSet is_set=(IsSet)GetProcAddress(module,"IsThreadpoolTimerSet");CHECK(is_set);
#if JN_TIMER_MODE == 2
    InitializeThreadpoolEnvironment(&custom_environment);
    (void)create(callback,NULL,&custom_environment);ExitProcess(99);
#elif JN_TIMER_MODE == 3
    (void)create(NULL,NULL,NULL);ExitProcess(99);
#elif JN_TIMER_MODE == 9
    (void)create((PTP_TIMER_CALLBACK)(uintptr_t)1,NULL,NULL);ExitProcess(99);
#else
    PTP_TIMER timer=create(callback,(PVOID)(uintptr_t)UINT64_C(0x1234567887654321),NULL);CHECK(timer);
#if JN_TIMER_MODE == 1
    set(timer,&immediate_deadline,0,0);ExitProcess(99);
#elif JN_TIMER_MODE == 4
    close(timer);(void)is_set(timer);ExitProcess(99);
#elif JN_TIMER_MODE == 5
    close(timer);close(timer);ExitProcess(99);
#elif JN_TIMER_MODE == 6
    (void)CloseHandle((HANDLE)timer);ExitProcess(99);
#elif JN_TIMER_MODE == 7
    set(timer,NULL,1,0);ExitProcess(99);
#elif JN_TIMER_MODE == 8
    SetThreadpoolTimer(timer,&immediate_deadline,0,0);ExitProcess(99);
#else
    __asm__ volatile("movl $0x4321,%%gs:0x68":::"memory");
    CHECK(!is_set(timer) && GetLastError()==0x4321);
    set(timer,NULL,0,0);wait(timer,FALSE);wait(timer,TRUE);
    CHECK(!callbacks && !is_set(timer) && GetLastError()==0x4321);close(timer);
    PTP_TIMER replacement=CreateThreadpoolTimer(callback,NULL,NULL);CHECK(replacement && replacement!=timer);
    CHECK(!IsThreadpoolTimerSet(replacement));SetThreadpoolTimer(replacement,NULL,0,0);
    WaitForThreadpoolTimerCallbacks(replacement,TRUE);CloseThreadpoolTimer(replacement);
    PTP_TIMER timers[32];
    for(unsigned i=0;i<32;i++) { timers[i]=create(callback,(PVOID)(uintptr_t)(i+1),NULL);CHECK(timers[i]); }
    CHECK(!create(callback,NULL,NULL) && GetLastError()==ERROR_NOT_ENOUGH_MEMORY);
    for(unsigned i=0;i<32;i++) { CHECK(!is_set(timers[i]));wait(timers[i],TRUE);close(timers[i]); }
    CHECK(!callbacks);
    DWORD record=0x4a534e57,written=0;
    CHECK(WriteFile(GetStdHandle(STD_OUTPUT_HANDLE),&record,4,&written,NULL) && written==4);ExitProcess(0);
#endif
#endif
}
