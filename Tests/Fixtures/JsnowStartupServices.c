#include <windows.h>
#include <stdint.h>
#define CHECK(x) do { if(!(x))ExitProcess(__LINE__); } while(0)
_Static_assert(sizeof(DWORD)==4 && sizeof(LARGE_INTEGER)==8,"Windows SDK types");
static const uint64_t read_only=0x1122334455667788ULL;
void StartupServicesMain(void) {
#ifdef JN_BAD_CLOCK
    LARGE_INTEGER *output;
#if JN_BAD_CLOCK==1
    output=(LARGE_INTEGER *)0;
#elif JN_BAD_CLOCK==2
    output=(LARGE_INTEGER *)&read_only;
#else
    output=(LARGE_INTEGER *)(uintptr_t)0x72000ffc;
#endif
#ifdef JN_FREQUENCY
    QueryPerformanceFrequency(output);
#else
    QueryPerformanceCounter(output);
#endif
    ExitProcess(99);
#else
    (void)read_only;
    uint64_t record[7];
    record[0]=GetCurrentProcessId();record[1]=GetCurrentThreadId();
    CHECK(record[0] && record[1] && record[0]==GetCurrentProcessId() && record[1]==GetCurrentThreadId());
    /* Explicit AMD64 addressing; the compiler intrinsic selected an unrelated
     * addr32-prefix variant outside the current prepared subset. */
    __asm__ volatile("movq %%gs:0x40,%0":"=r"(record[2]));
    __asm__ volatile("movq %%gs:0x48,%0":"=r"(record[3]));
    CHECK(record[0]==record[2] && record[1]==record[3]);
    LARGE_INTEGER frequency,first,last,again;
    CHECK(QueryPerformanceFrequency(&frequency));CHECK(QueryPerformanceCounter(&first));
    CHECK(QueryPerformanceCounter(&last));CHECK(QueryPerformanceFrequency(&again));
    CHECK(frequency.QuadPart>0 && frequency.QuadPart==again.QuadPart && last.QuadPart>=first.QuadPart);
    record[4]=(uint64_t)frequency.QuadPart;record[5]=(uint64_t)first.QuadPart;record[6]=(uint64_t)last.QuadPart;
    DWORD written=0;CHECK(WriteFile(GetStdHandle(STD_OUTPUT_HANDLE),record,sizeof(record),&written,0));
    CHECK(written==sizeof(record));ExitProcess(0);
#endif
}
