#include <windows.h>
#define CHECK(value) do { if(!(value))ExitProcess(__LINE__); } while(0)
/* Owned code changes, unrelated to any game's licensing/protection. */
__attribute__((naked,noinline)) static int Value(void) {
    __asm__ volatile("movl $7,%eax\n\tretq");
#ifdef JN_VERSION_NEW_EDGE
    __asm__ volatile(".rept 32\n\tnop\n\t.endr");
#endif
}
void VersionMain(void) {
    DWORD previous=0;
    CHECK(VirtualProtect(Value,64,PAGE_EXECUTE_READWRITE,&previous));
#ifdef JN_VERSION_NEW_EDGE
    volatile unsigned char *code=(volatile unsigned char *)Value;
    code[0]=0xe9;code[1]=11;code[2]=0;code[3]=0;code[4]=0;
    code[16]=0xb8;code[17]=9;code[18]=0;code[19]=0;code[20]=0;code[21]=0xc3;
#else
#ifndef JN_VERSION_UNCHANGED
#ifdef JN_VERSION_WRONG
    ((volatile unsigned char *)Value)[1]=10;
#else
    ((volatile unsigned char *)Value)[1]=9;
#endif
#endif
#endif
#ifdef JN_VERSION_NX
    CHECK(VirtualProtect(Value,6,PAGE_READWRITE,&previous));
#elif defined(JN_VERSION_RX)
    CHECK(VirtualProtect(Value,6,PAGE_EXECUTE_READ,&previous));
#endif
    CHECK(Value()==9);
    ExitProcess(0);
}
