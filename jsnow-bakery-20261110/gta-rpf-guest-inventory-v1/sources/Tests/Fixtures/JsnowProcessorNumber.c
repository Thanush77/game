/* Owned SDK fixture for the single serialized guest-processor model. */
#include <windows.h>
#include <stdint.h>
_Static_assert(sizeof(DWORD)==4,"Windows processor-number return width");
_Static_assert(sizeof(SYSTEM_INFO)==48,"Windows x64 SYSTEM_INFO ABI");
typedef struct {
    volatile uint64_t ready,release,heartbeat,direct,named,native;
    volatile uint64_t error_direct,error_named,error_native,tid,pid,done,final;
} ProcessorRecord;
ProcessorRecord ProcessorRecords[4];
volatile uint64_t ProcessorCount,ProcessorMask;
typedef DWORD (WINAPI *ProcessorGetter)(void);
ProcessorGetter NamedProcessor,NativeProcessor;
#define CHECK(x) do { if(!(x))ExitProcess(__LINE__); } while(0)
void ProcessorWorker(ProcessorRecord *record,uint64_t magic,uint64_t unused,uint64_t unused2) {
    (void)unused;(void)unused2;
    __asm__ volatile("movl %0,%%gs:0x68"::"r"((DWORD)magic):"memory");
    record->direct=GetCurrentProcessorNumber();record->error_direct=GetLastError();
    record->named=NamedProcessor();record->error_named=GetLastError();
    record->native=NativeProcessor();record->error_native=GetLastError();
    record->tid=GetCurrentThreadId();record->pid=GetCurrentProcessId();record->ready=1;
    while(!record->release)record->heartbeat++;
    record->final=GetCurrentProcessorNumber();record->done=1;
}
void *KeepProcessorWorker=(void *)ProcessorWorker;
void ProcessorMain(void) {
    SYSTEM_INFO info;GetSystemInfo(&info);
    ProcessorCount=info.dwNumberOfProcessors;ProcessorMask=info.dwActiveProcessorMask;
    CHECK(ProcessorCount==1 && ProcessorMask==1);
    HMODULE module=GetModuleHandleW(L"kernel32.dll");CHECK(module);
    NamedProcessor=(ProcessorGetter)GetProcAddress(module,"GetCurrentProcessorNumber");
    /* Owned mapped entry address; kernel32 ordinal lookups remain unsupported. */
    NativeProcessor=(ProcessorGetter)(uintptr_t)0x76001340;
    CHECK(NamedProcessor && NamedProcessor==NativeProcessor);
    ProcessorWorker(&ProcessorRecords[3],0x1234,0,0);ExitProcess(0);
}
