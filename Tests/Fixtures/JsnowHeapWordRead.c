#include <windows.h>
#include <stdint.h>
#define CHECK(x) do{if(!(x))ExitProcess(__LINE__);}while(0)
void WordReadMain(void) {
    HANDLE heap=GetProcessHeap();CHECK(heap);
    unsigned char *p=HeapAlloc(heap,0,32);CHECK(p);
    for(unsigned i=0;i<32;i++)p[i]=0xa5;
    CHECK(HeapFree(heap,0,p));p=HeapAlloc(heap,0,21);CHECK(p);
    const unsigned char text[21]="JSNOW_RUNTIME=JSNOW\0";
    for(unsigned i=0;i<21;i++)p[i]=text[i];
    CHECK(HeapSize(heap,0,p)==21);
    uint64_t word=0;
#if defined(WORD_BAD) && WORD_BAD==1
    __asm__ volatile("movq (%1),%0":"=r"(word):"r"(p+24):"memory");
#elif defined(WORD_BAD) && WORD_BAD==2
    __asm__ volatile("movq (%1),%0":"=r"(word):"r"(p+17):"memory");
#elif defined(WORD_BAD) && WORD_BAD==3
    __asm__ volatile("movq %0,(%1)"::"r"(UINT64_C(0)),"r"(p+16):"memory");
#elif defined(WORD_BAD) && WORD_BAD==4
    CHECK(HeapFree(heap,0,p));
    __asm__ volatile("movq (%1),%0":"=r"(word):"r"(p+16):"memory");
#else
    __asm__ volatile("movq (%1),%0":"=r"(word):"r"(p+16):"memory");
    CHECK(word==UINT64_C(0xa5a5a50000574f4e));
#endif
    DWORD written=0;
    CHECK(WriteFile(GetStdHandle(STD_OUTPUT_HANDLE),&word,8,&written,0)&&written==8);
    ExitProcess(0);
}
