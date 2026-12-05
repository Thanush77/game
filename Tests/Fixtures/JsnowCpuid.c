#include <windows.h>
volatile DWORD CpuReached;
SYSTEM_INFO CpuSystemInfo;
/* Raw instruction entry for the one-instruction state tests. CpuQuery owns
 * the Windows ABI save/restore of RBX around this internal helper. */
__attribute__((naked,noinline)) void CpuInstruction(void) {
    __asm__ volatile("cpuid\nret");
}
__attribute__((naked,noinline)) void CpuQuery(void) {
    __asm__ volatile("push %rbx\nmov $1,%eax\nxor %ecx,%ecx\ncall CpuInstruction\npop %rbx\nret");
}
void CpuMain(void) {
    CpuReached=1;
    CpuQuery();
    GetSystemInfo(&CpuSystemInfo);
    CpuReached=2;
    ExitProcess(0);
}
