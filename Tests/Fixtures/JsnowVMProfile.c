#include <stdint.h>
__declspec(dllimport) void *VirtualAlloc(void *,uint64_t,unsigned,unsigned);
__declspec(dllimport) int VirtualProtect(void *,uint64_t,unsigned,unsigned *);
__declspec(dllimport) unsigned GetLastError(void);
__declspec(dllimport) void SetLastError(unsigned);
__declspec(dllimport) __attribute__((noreturn)) void ExitProcess(unsigned);
__attribute__((noreturn)) void VmProfileMain(void) {
    void *p;unsigned old=0;
#define ALLOC(n) p=VirtualAlloc(0,n,0x3000,4);if(!p)ExitProcess(10);if(!VirtualProtect((char*)p+n-4096,4096,1,&old)||old!=4)ExitProcess(11)
    ALLOC(0x1d201000);ALLOC(0x801000);ALLOC(0x69000);ALLOC(0x10001000);ALLOC(0x69000);ALLOC(0x10001000);
    SetLastError(0);p=VirtualAlloc(0,0xac01000,0x3000,4);
    if(!p)ExitProcess(GetLastError()==8 ? 8:12);
    volatile unsigned char *data=p;
    if(data[0] || data[0xac00000-1])ExitProcess(13);
    data[0]=0x39;data[0xac00000-1]=0x94;
    if(!VirtualProtect((char*)p+0xac00000,4096,1,&old)||old!=4)ExitProcess(14);
    ExitProcess(data[0]==0x39 && data[0xac00000-1]==0x94 ? 0:15);
}
