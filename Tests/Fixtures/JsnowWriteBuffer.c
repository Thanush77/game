#include <windows.h>
#include <stdint.h>
#define CHECK(x) do { if(!(x))ExitProcess(__LINE__); } while(0)
#ifndef JN_BARRIER_MODE
#define JN_BARRIER_MODE 0
#endif
typedef VOID (WINAPI *Flush)(void);
static volatile uint64_t data[4];
void WriteBufferMain(void) {
#if JN_BARRIER_MODE == 1
    data[0]=UINT64_C(0x1234567887654321);FlushProcessWriteBuffers();
    CHECK(data[0]==UINT64_C(0x1234567887654321));
#else
    HMODULE module=GetModuleHandleW(L"kernel32.dll");CHECK(module);
    Flush flush=(Flush)GetProcAddress(module,"FlushProcessWriteBuffers");CHECK(flush);
    __asm__ volatile("movl $0x4321,%%gs:0x68":::"memory");
    for(unsigned i=0;i<4;i++)data[i]=UINT64_C(0x1234567887654321)+i;
    flush();CHECK(GetLastError()==0x4321);
    for(unsigned i=0;i<4;i++)CHECK(data[i]==UINT64_C(0x1234567887654321)+i);
    FlushProcessWriteBuffers();CHECK(GetLastError()==0x4321);
#endif
    DWORD record=0x4a534e57,written=0;
    CHECK(WriteFile(GetStdHandle(STD_OUTPUT_HANDLE),&record,4,&written,NULL) && written==4);ExitProcess(0);
}
