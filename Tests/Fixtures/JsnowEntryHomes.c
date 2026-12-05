#include <windows.h>
#include <stdint.h>
#define CHECK(x) do { if(!(x))ExitProcess(__LINE__); } while(0)
void VerifyEntryHomes(const uint64_t *homes) {
    CHECK(homes[0]==11 && homes[1]==22 && homes[2]==33 && homes[3]==44);
    DWORD written=0;
    CHECK(WriteFile(GetStdHandle(STD_OUTPUT_HANDLE),homes,32,&written,0));
    CHECK(written==32);ExitProcess(0);
}
__attribute__((naked)) void EntryHomesMain(void) {
#ifdef JN_ABOVE_HOME
    __asm__ volatile("movq $55,40(%rsp)");
#else
    __asm__ volatile("movq $11,8(%rsp)\n\tmovq $22,16(%rsp)\n\tmovq $33,24(%rsp)\n\tmovq $44,32(%rsp)\n\t"
                     "subq $40,%rsp\n\tleaq 48(%rsp),%rcx\n\tcallq VerifyEntryHomes\n\tint3");
#endif
}
