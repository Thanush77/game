#include <windows.h>
#include <stdint.h>
_Static_assert(sizeof(BOOL)==4 && sizeof(DWORD)==4 && sizeof(WCHAR)==2,"Locale ABI");
_Static_assert(LOCALE_WINDOWS==1 && LOCALE_SUPPLEMENTAL==2 && LOCALE_ALTERNATE_SORTS==4 && LOCALE_NEUTRALDATA==16 && LOCALE_SPECIFICDATA==32,"Locale flags");
typedef BOOL (WINAPI *LocaleEnumerator)(LOCALE_ENUMPROCEX,DWORD,LPARAM,LPVOID);
volatile uint64_t LocaleFlags,LocaleStop,LocaleCount,LocaleHash,LocaleReady,LocaleRelease,LocaleDone,LocaleMode;
volatile uint64_t LocaleNestedCount,LocaleNestedHash,LocaleOuterBuffer,LocaleInnerBuffer;
#define PARAM UINT64_C(0xfedcba9876543210)
#define SEED UINT64_C(14695981039346656037)
#define CHECK(x) do { if(!(x))ExitProcess(__LINE__); } while(0)
static uint64_t add(uint64_t hash,uint8_t byte) { return (hash^byte)*UINT64_C(1099511628211); }
static uint64_t record(uint64_t hash,LPWSTR name,DWORD flags) {
    unsigned i=0;
    while(name[i]) { CHECK(i<84);hash=add(hash,(uint8_t)name[i]);hash=add(hash,(uint8_t)(name[i]>>8));i++; }
    hash=add(add(hash,0),0);
    for(i=0;i<4;i++)hash=add(hash,(uint8_t)(flags>>(i*8)));
    return hash;
}
BOOL CALLBACK LocaleNestedProc(LPWSTR name,DWORD flags,LPARAM parameter) {
    CHECK((uint64_t)parameter==(PARAM^1));LocaleInnerBuffer=(uintptr_t)name;
    CHECK(LocaleInnerBuffer!=LocaleOuterBuffer);
    LocaleNestedHash=record(LocaleNestedHash,name,flags);LocaleNestedCount++;
    name[0]='@';return TRUE;
}
BOOL CALLBACK LocaleProc(LPWSTR name,DWORD flags,LPARAM parameter) {
    CHECK((uint64_t)parameter==PARAM);CHECK(flags==17 || flags==33 || flags==4);
    LocaleOuterBuffer=(uintptr_t)name;LocaleHash=record(LocaleHash,name,flags);LocaleCount++;
    if(LocaleMode==2 && LocaleCount==1) {
        WCHAR before=name[0];LocaleNestedHash=SEED;
        CHECK(EnumSystemLocalesEx(LocaleNestedProc,LOCALE_NEUTRALDATA,(LPARAM)(PARAM^1),NULL));
        CHECK(name[0]==before);
    }
    if(LocaleMode==4) { LocaleReady=1;while(!LocaleRelease)LocaleReady++; }
    if(LocaleMode==8)ExitProcess(27);
    name[0]='!'; /* A real per-invocation writable buffer, restored for next item. */
    return !LocaleStop || LocaleCount<LocaleStop;
}
__attribute__((naked)) BOOL CALLBACK LocaleHighFalse(LPWSTR name,DWORD flags,LPARAM parameter) {
    __asm__("incq LocaleCount(%rip)\nmovabsq $0x100000000,%rax\nretq");
}
__attribute__((naked)) BOOL CALLBACK LocaleAlwaysTrue(LPWSTR name,DWORD flags,LPARAM parameter) {
    __asm__("incq LocaleCount(%rip)\nmovl $1,%eax\nretq");
}
BOOL CALLBACK LocaleRecursive(LPWSTR name,DWORD flags,LPARAM parameter) {
    (void)name;(void)flags;LocaleCount++;
    return EnumSystemLocalesEx(LocaleRecursive,0,parameter,NULL);
}
void *KeepLocaleCallbacks[5]={(void *)LocaleProc,(void *)LocaleNestedProc,(void *)LocaleHighFalse,(void *)LocaleAlwaysTrue,(void *)LocaleRecursive};
void LocaleMain(void) {
    LocaleHash=SEED;
    if(LocaleMode!=9) {
        CHECK(!EnumSystemLocalesEx(NULL,0,0,NULL));CHECK(GetLastError()==ERROR_INVALID_PARAMETER);
        CHECK(!EnumSystemLocalesEx(LocaleProc,0,0,(void *)1));CHECK(GetLastError()==ERROR_INVALID_PARAMETER);
        CHECK(!EnumSystemLocalesEx(LocaleProc,LOCALE_REPLACEMENT,0,NULL));CHECK(GetLastError()==ERROR_INVALID_FLAGS);
    }
    LOCALE_ENUMPROCEX callback=LocaleMode==3 ? LocaleHighFalse:LocaleMode==6 ? (LOCALE_ENUMPROCEX)(uintptr_t)0x12345:
        LocaleMode==7 ? LocaleRecursive:LocaleMode==9 ? LocaleAlwaysTrue:LocaleProc;
    DWORD before=GetLastError();
    if(LocaleMode==1) {
        HMODULE module=GetModuleHandleW(L"kernel32.dll");CHECK(module);
        LocaleEnumerator enumerate=(LocaleEnumerator)GetProcAddress(module,"EnumSystemLocalesEx");CHECK(enumerate);
        CHECK(enumerate(callback,(DWORD)LocaleFlags,(LPARAM)PARAM,NULL));
    } else CHECK(EnumSystemLocalesEx(callback,(DWORD)LocaleFlags,(LPARAM)PARAM,NULL));
    CHECK(GetLastError()==before);LocaleDone=1;ExitProcess(0);
}
