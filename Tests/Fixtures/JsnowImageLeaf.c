#include <windows.h>
#include <stdint.h>
extern IMAGE_DOS_HEADER __ImageBase;
typedef uint64_t (*Callback)(uint64_t);
volatile uint64_t LeafRecord[5]; /* attached, attach tid, last pid/tid, detach count */
BOOL WINAPI LeafEntry(HINSTANCE module,DWORD reason,LPVOID reserved) {
    if(module!=(HINSTANCE)&__ImageBase || reserved)return FALSE;
    if(reason==1) { LeafRecord[0]=1;LeafRecord[1]=GetCurrentThreadId();return TRUE; }
    if(reason==0) { LeafRecord[0]=0;LeafRecord[4]++;return TRUE; }
    return FALSE;
}
uint64_t LeafCompute(volatile uint64_t *shared,uint64_t value,Callback callback,uint64_t unused) {
    (void)unused;if(!LeafRecord[0])return 0;
#if JN_LEAF_PAD
    __asm__ volatile(".rept 600; nop; .endr"); /* force separate native units */
#endif
    LeafRecord[2]=GetCurrentProcessId();LeafRecord[3]=GetCurrentThreadId();
    *shared+=value;return callback(value)+1;
}
