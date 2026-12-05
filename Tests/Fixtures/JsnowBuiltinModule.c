#include <windows.h>
#include <stdint.h>
#define CHECK(x) do { if(!(x))ExitProcess(__LINE__); } while(0)
#ifndef JN_MODULE_MODE
#define JN_MODULE_MODE 0
#endif
static int equal(const char *a,const char *b) {
    while(*a && *a==*b) { a++;b++; }return *a==*b;
}
static uintptr_t export_address(HMODULE module,const char *wanted) {
    const unsigned char *base=(const unsigned char *)module;
    const IMAGE_DOS_HEADER *dos=(const IMAGE_DOS_HEADER *)base;
    CHECK(dos->e_magic==IMAGE_DOS_SIGNATURE && dos->e_lfanew==0x80);
    const IMAGE_NT_HEADERS64 *nt=(const IMAGE_NT_HEADERS64 *)(base+dos->e_lfanew);
    CHECK(nt->Signature==IMAGE_NT_SIGNATURE && nt->FileHeader.Machine==IMAGE_FILE_MACHINE_AMD64);
    CHECK(nt->OptionalHeader.Magic==IMAGE_NT_OPTIONAL_HDR64_MAGIC && nt->OptionalHeader.SizeOfImage==0x3000);
    CHECK(nt->OptionalHeader.ImageBase==(uintptr_t)module && nt->OptionalHeader.AddressOfEntryPoint==0);
    CHECK(nt->FileHeader.NumberOfSections==2 && (nt->FileHeader.Characteristics&IMAGE_FILE_DLL));
    const IMAGE_EXPORT_DIRECTORY *exports=(const IMAGE_EXPORT_DIRECTORY *)(base+nt->OptionalHeader.DataDirectory[0].VirtualAddress);
    CHECK(equal((const char *)base+exports->Name,"kernel32.dll"));
    CHECK(exports->NumberOfNames==51 && exports->NumberOfFunctions==51 && exports->Base==1);
    const DWORD *names=(const DWORD *)(base+exports->AddressOfNames),*functions=(const DWORD *)(base+exports->AddressOfFunctions);
    const WORD *ordinals=(const WORD *)(base+exports->AddressOfNameOrdinals);
    uintptr_t found=0;
    for(DWORD i=0;i<exports->NumberOfNames;i++) {
        CHECK(ordinals[i]<exports->NumberOfFunctions && functions[ordinals[i]]>=0x1000 && functions[ordinals[i]]<0x2000);
        const char *name=(const char *)base+names[i];
        if(equal(name,wanted))found=(uintptr_t)base+functions[ordinals[i]];
        CHECK((uintptr_t)GetProcAddress(module,name)==(uintptr_t)base+functions[ordinals[i]]);
    }
    CHECK(found);return found;
}
void BuiltinModuleMain(void) {
    HMODULE module=GetModuleHandleW(L"kernel32.dll");CHECK(module);
#if JN_MODULE_MODE == 1
    (void)GetProcAddress(module,"CreateThread");ExitProcess(99);
#elif JN_MODULE_MODE == 2
    (void)GetProcAddress(module,"JsnowUnimplementedFeature");ExitProcess(99);
#elif JN_MODULE_MODE == 3
    (void)GetProcAddress(module,"getsysteminfo");ExitProcess(99);
#elif JN_MODULE_MODE == 4
    (void)GetProcAddress(module,(LPCSTR)(uintptr_t)1);ExitProcess(99);
#elif JN_MODULE_MODE == 5
    (void)GetProcAddress(module,(LPCSTR)(uintptr_t)UINT64_MAX);ExitProcess(99);
#elif JN_MODULE_MODE == 6
    (void)GetProcAddress((HMODULE)((uintptr_t)module+1),"GetSystemInfo");ExitProcess(99);
#elif JN_MODULE_MODE == 7
    *(volatile BYTE *)module='X';ExitProcess(99);
#elif JN_MODULE_MODE == 8
    DWORD old=0x4321;CHECK(!VirtualProtect(module,4096,PAGE_READWRITE,&old));
    CHECK(old==0x4321 && GetLastError()==ERROR_NOT_SUPPORTED && *(const WORD *)module==IMAGE_DOS_SIGNATURE);
#elif JN_MODULE_MODE == 9
    CHECK(!GetModuleHandleW(L"jsnow-not-loaded.dll") && GetLastError()==ERROR_MOD_NOT_FOUND);
#elif JN_MODULE_MODE == 10
    typedef void (WINAPI *System)(LPSYSTEM_INFO);
    System system=(System)GetProcAddress(module,"GetSystemInfo");CHECK(system);
    SYSTEM_INFO info;system(&info);CHECK(info.dwPageSize==4096 && info.dwNumberOfProcessors==1);
#else
    uintptr_t entry=export_address(module,"GetSystemInfo");
    CHECK(GetModuleHandleW(L"KERNEL32")==module && GetModuleHandleW(L"KeRnEl32.DlL")==module);
    CHECK(GetModuleHandleW(NULL)!=module);
    __asm__ volatile("movl $0x4321,%%gs:0x68":::"memory");
    typedef void (WINAPI *System)(LPSYSTEM_INFO);
    SYSTEM_INFO info;((System)entry)(&info);
    CHECK(info.dwPageSize==4096 && info.dwNumberOfProcessors==1 && info.wProcessorArchitecture==PROCESSOR_ARCHITECTURE_AMD64);
    CHECK(GetLastError()==0x4321);
    MEMORY_BASIC_INFORMATION region;
    CHECK(VirtualQuery(module,&region,sizeof(region))==sizeof(region));
    CHECK(region.AllocationBase==module && region.Type==MEM_IMAGE && region.State==MEM_COMMIT && region.Protect==PAGE_READONLY);
    CHECK(VirtualQuery((void *)entry,&region,sizeof(region))==sizeof(region) && region.Protect==PAGE_EXECUTE_READ);
#endif
    DWORD value=0x4a534e57,written=0;
    CHECK(WriteFile(GetStdHandle(STD_OUTPUT_HANDLE),&value,4,&written,0) && written==4);ExitProcess(0);
}
