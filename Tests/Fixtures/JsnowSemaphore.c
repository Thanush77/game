#include <windows.h>
#include <stdint.h>
#include <limits.h>
#define CHECK(x) do { if(!(x))ExitProcess(__LINE__); } while(0)
#ifndef JN_SEMAPHORE_MODE
#define JN_SEMAPHORE_MODE 0
#endif
_Static_assert(SEMAPHORE_ALL_ACCESS==0x1f0003 && SYNCHRONIZE==0x100000 && SEMAPHORE_MODIFY_STATE==2,"SDK access values");
_Static_assert(ERROR_TOO_MANY_POSTS==298 && WAIT_TIMEOUT==258,"SDK result values");
static void error(DWORD value) { __asm__ volatile("movl %0,%%gs:0x68"::"r"(value):"memory"); }
typedef HANDLE (WINAPI *Create)(LPSECURITY_ATTRIBUTES,LONG,LONG,LPCWSTR,DWORD,DWORD);
void SemaphoreMain(void) {
    HMODULE module=GetModuleHandleW(L"kernel32.dll");CHECK(module);
    Create create=(Create)GetProcAddress(module,"CreateSemaphoreExW");CHECK(create);
#if JN_SEMAPHORE_MODE == 1
    (void)create(NULL,0,1,L"owned-name",0,SEMAPHORE_ALL_ACCESS);ExitProcess(99);
#elif JN_SEMAPHORE_MODE == 2
    SECURITY_ATTRIBUTES attributes={sizeof(attributes),NULL,FALSE};
    (void)create(&attributes,0,1,NULL,0,SEMAPHORE_ALL_ACCESS);ExitProcess(99);
#elif JN_SEMAPHORE_MODE == 3
    (void)create(NULL,0,1,NULL,1,SEMAPHORE_ALL_ACCESS);ExitProcess(99);
#elif JN_SEMAPHORE_MODE == 4
    (void)create(NULL,0,1,NULL,0,GENERIC_ALL);ExitProcess(99);
#else
    HANDLE sem=create(NULL,2,3,NULL,0,SEMAPHORE_ALL_ACCESS);CHECK(sem);
#if JN_SEMAPHORE_MODE == 5
    CHECK(CloseHandle(sem));(void)WaitForSingleObject(sem,0);ExitProcess(99);
#elif JN_SEMAPHORE_MODE == 6
    static const LONG readonly=123;
    (void)ReleaseSemaphore(sem,1,(LONG *)&readonly);ExitProcess(99);
#elif JN_SEMAPHORE_MODE == 7
    CHECK(WaitForSingleObject(sem,0)==WAIT_OBJECT_0 && WaitForSingleObject(sem,0)==WAIT_OBJECT_0);
    (void)WaitForSingleObject(sem,1);ExitProcess(99);
#elif JN_SEMAPHORE_MODE == 8
    (void)WaitForSingleObjectEx(sem,0,TRUE);ExitProcess(99);
#else
    error(0x4321);
    CHECK(WaitForSingleObject(sem,INFINITE)==WAIT_OBJECT_0 && GetLastError()==0x4321);
    CHECK(WaitForSingleObjectEx(sem,0,FALSE)==WAIT_OBJECT_0 && GetLastError()==0x4321);
    CHECK(WaitForSingleObject(sem,0)==WAIT_TIMEOUT && GetLastError()==0x4321);
    LONG previous=-7;
    CHECK(ReleaseSemaphore(sem,2,&previous) && previous==0 && GetLastError()==0x4321);
    previous=-7;
    CHECK(!ReleaseSemaphore(sem,2,&previous) && GetLastError()==ERROR_TOO_MANY_POSTS && previous==-7);
    CHECK(!ReleaseSemaphore(sem,0,&previous) && GetLastError()==ERROR_INVALID_PARAMETER && previous==-7);
    CHECK(WaitForSingleObject(sem,0)==WAIT_OBJECT_0 && WaitForSingleObject(sem,0)==WAIT_OBJECT_0);
    CHECK(WaitForSingleObject(sem,0)==WAIT_TIMEOUT && CloseHandle(sem));
    sem=CreateSemaphoreExW(NULL,1,2,NULL,0,SYNCHRONIZE);CHECK(sem);
    previous=-7;CHECK(!ReleaseSemaphore(sem,1,&previous) && GetLastError()==ERROR_ACCESS_DENIED && previous==-7);
    CHECK(WaitForSingleObject(sem,0)==WAIT_OBJECT_0 && WaitForSingleObject(sem,0)==WAIT_TIMEOUT && CloseHandle(sem));
    sem=create(NULL,1,2,NULL,0,SEMAPHORE_MODIFY_STATE);CHECK(sem);
    CHECK(WaitForSingleObject(sem,0)==WAIT_FAILED && GetLastError()==ERROR_ACCESS_DENIED);
    CHECK(ReleaseSemaphore(sem,1,&previous) && previous==1 && CloseHandle(sem));
    CHECK(!create(NULL,-1,1,NULL,0,SEMAPHORE_ALL_ACCESS) && GetLastError()==ERROR_INVALID_PARAMETER);
    CHECK(!create(NULL,0,0,NULL,0,SEMAPHORE_ALL_ACCESS) && GetLastError()==ERROR_INVALID_PARAMETER);
    CHECK(!create(NULL,2,1,NULL,0,SEMAPHORE_ALL_ACCESS) && GetLastError()==ERROR_INVALID_PARAMETER);
    sem=create(NULL,LONG_MAX,LONG_MAX,NULL,0,SEMAPHORE_ALL_ACCESS);CHECK(sem);
    CHECK(!ReleaseSemaphore(sem,1,NULL) && GetLastError()==ERROR_TOO_MANY_POSTS);
    CHECK(WaitForSingleObject(sem,0)==WAIT_OBJECT_0 && ReleaseSemaphore(sem,1,&previous) && previous==LONG_MAX-1 && CloseHandle(sem));
    HANDLE all[32];
    for(unsigned i=0;i<32;i++) {
        all[i]=create(NULL,0,1,NULL,0,SEMAPHORE_ALL_ACCESS);CHECK(all[i]);
        for(unsigned j=0;j<i;j++)CHECK(all[i]!=all[j]);
    }
    CHECK(!create(NULL,0,1,NULL,0,SEMAPHORE_ALL_ACCESS) && GetLastError()==ERROR_NOT_ENOUGH_MEMORY);
    for(unsigned i=0;i<32;i++)CHECK(CloseHandle(all[i]));
    sem=create(NULL,0,1,NULL,0,SEMAPHORE_ALL_ACCESS);CHECK(sem && sem!=all[0]);
    CHECK(WaitForSingleObject(sem,0)==WAIT_TIMEOUT && CloseHandle(sem));
    DWORD value=0x4a534e57,written=0;
    CHECK(WriteFile(GetStdHandle(STD_OUTPUT_HANDLE),&value,4,&written,0) && written==4);ExitProcess(0);
#endif
#endif
}
