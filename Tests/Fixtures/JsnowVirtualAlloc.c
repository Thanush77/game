#include <windows.h>
#include <stdint.h>
#define CHECK(value) do { if(!(value))ExitProcess(__LINE__); } while(0)
/* Owned Windows SDK consumer, never an edit to the original GTA executable. */
#ifndef VM_SCENARIO
#define VM_SCENARIO 0
#endif
void VmMain(void) {
    volatile unsigned char *p;
    MEMORY_BASIC_INFORMATION q;
    DWORD old=0;
    SetLastError(0x1234);
    p=VirtualAlloc(NULL,0x1d201000,MEM_RESERVE|MEM_COMMIT,PAGE_READWRITE);
    CHECK(p && ((uintptr_t)p&65535)==0 && GetLastError()==0x1234);
    CHECK(VirtualQuery((const void *)p,&q,sizeof(q))==48);
    CHECK(q.AllocationBase==(void *)p && q.AllocationProtect==4 && q.RegionSize==0x1d201000);
    CHECK(q.State==MEM_COMMIT && q.Protect==4 && q.Type==MEM_PRIVATE);
    CHECK(p[0]==0 && p[4095]==0 && p[0x1d1fffff]==0 && p[0x1d200fff]==0);
    p[0]=31;p[0x1d1fffff]=47;
    CHECK(VirtualProtect((void *)(p+0x1d200000),4096,PAGE_NOACCESS,&old) && old==4);
    CHECK(VirtualQuery((const void *)(p+0x1d200fff),&q,sizeof(q))==48 && q.Protect==1 && q.RegionSize==4096);
    CHECK(p[0]==31 && p[0x1d1fffff]==47);
    if(VM_SCENARIO==1) { old=p[0x1d200000];ExitProcess(old+1000); }
    if(VM_SCENARIO==2) { p[0x1d200000]=1;ExitProcess(1001); }
    if(VM_SCENARIO==3) { VirtualFree((void *)p,4096,MEM_DECOMMIT);ExitProcess(1002); }
    if(VM_SCENARIO==4) { VirtualAlloc(NULL,4096,MEM_RESERVE|MEM_COMMIT|MEM_WRITE_WATCH,4);ExitProcess(1003); }
    CHECK(VirtualProtect((void *)(p+0x1d200000),4096,4,&old) && old==1);
    CHECK(p[0x1d200000]==0);
    CHECK(!VirtualProtect((void *)p,4096,2,NULL) && GetLastError()==ERROR_NOACCESS);
    CHECK(VirtualQuery((const void *)p,&q,sizeof(q))==48 && q.Protect==4);
    CHECK(!VirtualAlloc((void *)p,4096,MEM_RESERVE,4) && GetLastError()==ERROR_INVALID_ADDRESS);
    CHECK(!VirtualFree((void *)p,4096,MEM_RELEASE) && GetLastError()==ERROR_INVALID_PARAMETER);
    CHECK(VirtualFree((void *)p,0,MEM_RELEASE));
    CHECK(VirtualQuery((const void *)p,&q,sizeof(q))==48 && q.State==MEM_FREE && !q.AllocationBase);
    p=VirtualAlloc(NULL,16384,MEM_RESERVE,4);CHECK(p);
    if(VM_SCENARIO==5) { old=p[0];ExitProcess(old+1004); }
    CHECK(VirtualQuery((const void *)p,&q,sizeof(q))==48 && q.State==MEM_RESERVE && !q.Protect);
    CHECK(VirtualAlloc((void *)(p+4097),1,MEM_COMMIT,4)==(void *)(p+4096));
    CHECK(p[4097]==0);p[4097]=81;
    CHECK(VirtualAlloc((void *)(p+4097),1,MEM_COMMIT,4)==(void *)(p+4096) && p[4097]==81);
    CHECK(!VirtualProtect((void *)p,8192,2,&old) && GetLastError()==ERROR_INVALID_ADDRESS);
    CHECK(VirtualQuery((const void *)(p+4096),&q,sizeof(q))==48 && q.State==MEM_COMMIT && q.Protect==4);
    CHECK(VirtualFree((void *)p,0,MEM_RELEASE));
    CHECK(!VirtualAlloc(NULL,0,MEM_RESERVE|MEM_COMMIT,4) && GetLastError()==ERROR_INVALID_PARAMETER);
    ExitProcess(0);
}
