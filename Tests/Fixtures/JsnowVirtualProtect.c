#include <windows.h>
#include <stdint.h>
#define CHECK(value) do { if(!(value))ExitProcess(__LINE__); } while(0)

__attribute__((naked,noinline)) static int Value(void) {
    __asm__ volatile("movl $7,%eax\n\tretq");
}
void MemoryMain(void) {
    CHECK(Value()==7);
    DWORD previous=0,discard=0;
    MEMORY_BASIC_INFORMATION info;
    CHECK(VirtualQuery(Value,&info,sizeof(info))==sizeof(info));
    CHECK(info.Protect==PAGE_EXECUTE_READ);
    CHECK(VirtualProtect(Value,6,PAGE_EXECUTE_READWRITE,&previous));
    CHECK(previous==PAGE_EXECUTE_READ);
    CHECK(VirtualQuery(Value,&info,sizeof(info))==sizeof(info) && info.Protect==PAGE_EXECUTE_READWRITE);
    CHECK(!VirtualProtect(Value,6,PAGE_EXECUTE_READ,NULL) && GetLastError()==ERROR_NOACCESS);
    CHECK(VirtualQuery(Value,&info,sizeof(info))==sizeof(info) && info.Protect==PAGE_EXECUTE_READWRITE);
#ifdef JN_MEMORY_CHANGE_CODE
    ((volatile unsigned char *)Value)[1]=9;
    (void)Value(); /* Must stop before the stale native translation runs. */
#elif defined(JN_MEMORY_REMOVE_EXECUTE)
    CHECK(VirtualProtect(Value,6,PAGE_READWRITE,&discard));
    (void)Value(); /* Execution must stop even if instruction bytes match. */
#else
    ((volatile unsigned char *)Value)[1]=7; /* An unchanged byte remains valid. */
    CHECK(VirtualProtect(Value,6,previous,&discard) && discard==PAGE_EXECUTE_READWRITE);
    CHECK(Value()==7);
#endif
    ExitProcess(0);
}
