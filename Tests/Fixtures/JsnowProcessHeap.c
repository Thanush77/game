#include <windows.h>
#include <stdint.h>
#define CHECK(x) do { if(!(x))ExitProcess(__LINE__); } while(0)
_Static_assert(sizeof(SIZE_T)==8 && sizeof(HANDLE)==8 && HEAP_ZERO_MEMORY==8 && HEAP_REALLOC_IN_PLACE_ONLY==16,"Windows heap ABI");
void ProcessHeapMain(void) {
    HANDLE heap=GetProcessHeap();CHECK(heap && heap==GetProcessHeap());
    unsigned char *p=HeapAlloc(heap,HEAP_ZERO_MEMORY,17);CHECK(p && !((uintptr_t)p&15));
#if defined(JN_HEAP_BAD) && JN_HEAP_BAD==1
    p[17]=1;
#elif defined(JN_HEAP_BAD) && JN_HEAP_BAD==2
    CHECK(HeapFree(heap,0,p));p[0]=1;
#elif defined(JN_HEAP_BAD) && JN_HEAP_BAD==3
    CHECK(HeapReAlloc(heap,0,p,3)==p);p[3]=1;
#elif defined(JN_HEAP_BAD) && JN_HEAP_BAD==4
    HeapAlloc(heap,HEAP_GENERATE_EXCEPTIONS,3);
#elif defined(JN_HEAP_BAD) && JN_HEAP_BAD==5
    HeapAlloc(heap,HEAP_NO_SERIALIZE,3);
#elif defined(JN_HEAP_BAD) && JN_HEAP_BAD==6
    HeapSize((HANDLE)0,0,p);
#elif defined(JN_HEAP_BAD) && JN_HEAP_BAD==7
    HeapFree(heap,0,p+1);
#elif defined(JN_HEAP_BAD) && JN_HEAP_BAD==8
    CHECK(HeapFree(heap,0,p));HeapFree(heap,0,p);
#elif defined(JN_HEAP_BAD) && JN_HEAP_BAD==9
    HeapReAlloc(heap,0,0,3);
#else
    CHECK(HeapSize(heap,0,p)==17);
    for(unsigned i=0;i<17;i++) { CHECK(p[i]==0);p[i]=(unsigned char)(i+1); }
    unsigned char *q=HeapReAlloc(heap,HEAP_ZERO_MEMORY,p,4097);CHECK(q && !((uintptr_t)q&15));
    CHECK(HeapSize(heap,0,q)==4097);
    for(unsigned i=0;i<17;i++)CHECK(q[i]==i+1);
    for(unsigned i=17;i<4097;i++)CHECK(!q[i]);
    CHECK(HeapReAlloc(heap,0,q,3)==q && HeapSize(heap,0,q)==3);
    q[0]=41;q[1]=42;q[2]=43;
    CHECK(HeapReAlloc(heap,HEAP_ZERO_MEMORY|HEAP_REALLOC_IN_PLACE_ONLY,q,31)==q);
    CHECK(HeapSize(heap,0,q)==31 && q[0]==41 && q[1]==42 && q[2]==43);
    for(unsigned i=3;i<31;i++)CHECK(q[i]==0);
    /* Failures must leave this block and its contents intact. */
    CHECK(!HeapReAlloc(heap,HEAP_REALLOC_IN_PLACE_ONLY,q,8192));
    CHECK(!HeapReAlloc(heap,0,q,(SIZE_T)-1));
    CHECK(HeapSize(heap,0,q)==31 && q[0]==41 && q[2]==43);
    CHECK(HeapFree(heap,0,q) && HeapFree(heap,0,0));
    unsigned char *reused=HeapAlloc(heap,HEAP_ZERO_MEMORY,3);CHECK(reused && HeapSize(heap,0,reused)==3);
    CHECK(!reused[0] && !reused[1] && !reused[2]);CHECK(HeapFree(heap,0,reused));
    /* Zero-length allocations own a freeable block; there are no data bytes. */
    void *zero=HeapAlloc(heap,0,0);CHECK(zero && HeapSize(heap,0,zero)==0);
    CHECK(HeapFree(heap,0,zero));
    void *blocks[80];unsigned count=0;
    while(count<80) { blocks[count]=HeapAlloc(heap,0,65536);if(!blocks[count])break;count++; }
    CHECK(count>8 && count<80);
    for(unsigned i=0;i<count;i++)CHECK(HeapFree(heap,0,blocks[i]));
    uint64_t record[4]={(uint64_t)(uintptr_t)heap,17,4097,count};DWORD written=0;
    CHECK(WriteFile(GetStdHandle(STD_OUTPUT_HANDLE),record,sizeof(record),&written,0) && written==sizeof(record));
    ExitProcess(0);
#endif
    ExitProcess(99);
}
