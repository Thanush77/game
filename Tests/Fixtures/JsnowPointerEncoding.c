#include <windows.h>
#include <stdint.h>
#define CHECK(x) do { if(!(x))ExitProcess(__LINE__); } while(0)
void PointerEncodingMain(void) {
    volatile DWORD value=0x12345678;
    uint64_t vectors[]={0,1,0xffffffffffffffffULL,0x1122334455667788ULL,(uint64_t)(uintptr_t)&value};
    uint64_t encoded[5];
    for(unsigned n=0;n<5;n++) {
        encoded[n]=(uint64_t)(uintptr_t)EncodePointer((void *)(uintptr_t)vectors[n]);
        CHECK(encoded[n]==(uint64_t)(uintptr_t)EncodePointer((void *)(uintptr_t)vectors[n]));
        CHECK((uint64_t)(uintptr_t)DecodePointer((void *)(uintptr_t)encoded[n])==vectors[n]);
        for(unsigned i=0;i<n;i++)CHECK(encoded[n]!=encoded[i]);
    }
    CHECK(encoded[0]!=0);
    volatile DWORD *decoded=DecodePointer((void *)(uintptr_t)encoded[4]);CHECK(*decoded==value);
    *decoded=0x76543210;CHECK(value==0x76543210);
    /* LastError is a real guest TEB cell; neither pointer operation sets it. */
    __asm__ volatile("movl $0x1234,%%gs:0x68":::"memory");
    CHECK(DecodePointer(EncodePointer((void *)(uintptr_t)0xabcdef))==(void *)(uintptr_t)0xabcdef);
    CHECK(GetLastError()==0x1234);
    uint64_t record[2]={encoded[0],value};DWORD written=0;
    CHECK(WriteFile(GetStdHandle(STD_OUTPUT_HANDLE),record,sizeof(record),&written,0) && written==sizeof(record));
    ExitProcess(0);
}
