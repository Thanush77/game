#include <windows.h>
#include <stdint.h>
#define CHECK(x) do { if(!(x))ExitProcess(__LINE__); } while(0)
_Static_assert(sizeof(LONG)==4 && SEMAPHORE_ALL_ACCESS==0x1f0003,"SDK ABI and rights");
#ifndef JN_SEMAPHORE_A_MODE
#define JN_SEMAPHORE_A_MODE 0
#endif
void SemaphoreAMain(void) {
#if JN_SEMAPHORE_A_MODE == 1
    (void)CreateSemaphoreA(NULL,0,1,"owned-unsupported-name");ExitProcess(99);
#elif JN_SEMAPHORE_A_MODE == 2
    SECURITY_ATTRIBUTES attributes={sizeof(attributes),NULL,FALSE};
    (void)CreateSemaphoreA(&attributes,0,1,NULL);ExitProcess(99);
#else
    HANDLE semaphore=CreateSemaphoreA(NULL,0,32767,NULL);CHECK(semaphore);
    CHECK(WaitForSingleObject(semaphore,0)==WAIT_TIMEOUT);
    LONG previous=-7;CHECK(ReleaseSemaphore(semaphore,1,&previous) && previous==0);
    CHECK(WaitForSingleObject(semaphore,0)==WAIT_OBJECT_0);
    CHECK(WaitForSingleObject(semaphore,0)==WAIT_TIMEOUT);
    CHECK(CloseHandle(semaphore));
    ExitProcess(0);
#endif
}
