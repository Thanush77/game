#include <windows.h>
#include <stdint.h>
typedef struct { volatile uint64_t ready,release,heartbeat,pid,tid,initial_tls,initial_fls,final_tls,final_fls,last_error,magic,action,done; } ThreadRecord;
ThreadRecord ThreadRecords[4];
volatile uint64_t SharedTLS,SharedFLS,Payload=0x1234567887654321;
typedef void *(*Getter64)(uint64_t);
Getter64 DynamicTLS,DynamicFLS;
#ifndef JN_THREAD_BAD
#define JN_THREAD_BAD 0
#endif
#define CHECK(x) do { if(!(x))ExitProcess(__LINE__); } while(0)
void ThreadWorker(ThreadRecord *record,uint64_t magic,uint64_t unused,uint64_t unused2) {
    (void)unused;(void)unused2;
#if JN_THREAD_BAD == 1
    FlsAlloc((PFLS_CALLBACK_FUNCTION)ThreadWorker);
#elif JN_THREAD_BAD == 2
    LARGE_INTEGER value;QueryPerformanceCounter(&value);
#elif JN_THREAD_BAD == 3
    TlsGetValue(127); /* Unallocated in this fixture; must not be faked as zero. */
#endif
    record->pid=GetCurrentProcessId();record->tid=GetCurrentThreadId();record->magic=magic;
    record->initial_tls=(uint64_t)TlsGetValue((DWORD)SharedTLS);
    record->initial_fls=(uint64_t)FlsGetValue((DWORD)SharedFLS);
    CHECK(TlsSetValue((DWORD)SharedTLS,(void *)magic));
    CHECK(FlsSetValue((DWORD)SharedFLS,(void *)(magic+100)));
    __asm__ volatile("movl $0x4321,%%gs:0x68":::"memory");
    CHECK((uint64_t)DynamicTLS(SharedTLS|0x123400000000)==magic && !GetLastError());
    __asm__ volatile("movl $0x4321,%%gs:0x68":::"memory");
    CHECK((uint64_t)DynamicFLS(SharedFLS|0x123400000000)==magic+100 && !GetLastError());
    FlushProcessWriteBuffers();record->last_error=GetLastError();record->ready=1;
    while(!record->release)record->heartbeat++;
    if(record->action) {
        CHECK(TlsFree((DWORD)SharedTLS));CHECK(FlsFree((DWORD)SharedFLS));
        SharedTLS=TlsAlloc();SharedFLS=FlsAlloc(NULL);
        CHECK(SharedTLS!=TLS_OUT_OF_INDEXES && SharedFLS!=FLS_OUT_OF_INDEXES);
    }
    record->final_tls=(uint64_t)TlsGetValue((DWORD)SharedTLS);
    record->final_fls=(uint64_t)FlsGetValue((DWORD)SharedFLS);record->done=1;
}
void *KeepWorker=(void *)ThreadWorker; /* Ordinary PE relocation discovery. */
void ThreadServicesMain(void) {
    SharedTLS=TlsAlloc();SharedFLS=FlsAlloc(NULL);
    CHECK(SharedTLS!=TLS_OUT_OF_INDEXES && SharedFLS!=FLS_OUT_OF_INDEXES);
    HMODULE module=GetModuleHandleW(L"kernel32.dll");CHECK(module);
    DynamicTLS=(Getter64)GetProcAddress(module,"TlsGetValue");
    DynamicFLS=(Getter64)GetProcAddress(module,"FlsGetValue");CHECK(DynamicTLS && DynamicFLS);
    CHECK(TlsSetValue((DWORD)SharedTLS,(void *)&Payload));
    CHECK(FlsSetValue((DWORD)SharedFLS,(void *)&Payload));
    ThreadRecord *record=&ThreadRecords[3];record->pid=GetCurrentProcessId();record->tid=GetCurrentThreadId();record->ready=1;
    while(!record->release)record->heartbeat++;
    record->final_tls=(uint64_t)TlsGetValue((DWORD)SharedTLS);
    record->final_fls=(uint64_t)FlsGetValue((DWORD)SharedFLS);record->done=1;ExitProcess(0);
}
