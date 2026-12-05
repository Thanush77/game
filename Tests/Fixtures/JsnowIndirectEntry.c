#include <windows.h>
__attribute__((naked,noinline,aligned(4096))) int ObservedTarget(void) {
    __asm__ volatile("mov $7,%eax\nret");
}
int (* volatile ObservedPointer)(void)=ObservedTarget;
__attribute__((aligned(4096))) void IndirectEntryMain(void) {
    ExitProcess(ObservedPointer()==7 ? 0:1);
}
