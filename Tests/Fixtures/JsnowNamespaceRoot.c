#include <windows.h>
#include <stdint.h>
typedef uint64_t (*Callback)(uint64_t);
typedef uint64_t (*Compute)(volatile uint64_t *,uint64_t,Callback,uint64_t);
__declspec(dllimport) uint64_t LoaderUpper(volatile uint64_t *,uint64_t,Callback,uint64_t);
volatile uint64_t NamespaceRecord[12],LoaderLog[257];
uint64_t NamespaceCallback(uint64_t value) { NamespaceRecord[8]++;return value*2; }
void *KeepNamespaceCallback=(void *)NamespaceCallback;
#ifndef JN_EXPECT_LEAF_BASE
#define JN_EXPECT_LEAF_BASE 0x180000000ULL
#endif
void NamespaceRoot(void) {
    HMODULE upper=GetModuleHandleW(L"LOADER-UPPER"),leaf=GetModuleHandleW(L"loader-leaf.dll");
    if((uintptr_t)upper!=0x190000000ULL || (uintptr_t)leaf!=JN_EXPECT_LEAF_BASE)ExitProcess(71);
    if((uintptr_t)GetModuleHandleW(NULL)!=0x140000000ULL || (uintptr_t)GetModuleHandleW(L"KERNEL32")!=0x76000000ULL)ExitProcess(72);
    Compute compute=(Compute)GetProcAddress(upper,"LoaderUpper");
    if(compute!=LoaderUpper)ExitProcess(73);
    NamespaceRecord[2]=compute(&NamespaceRecord[1],7,NamespaceCallback,0);
    FARPROC ordinal=GetProcAddress(leaf,(LPCSTR)(uintptr_t)JN_LEAF_ORDINAL);
    if(ordinal!=GetProcAddress(leaf,"LoaderLeaf"))ExitProcess(74);
    volatile uint64_t *data=(void *)GetProcAddress(leaf,"LoaderRecord");
    if(!data || !*data)ExitProcess(75);NamespaceRecord[4]=(uintptr_t)data;
    if(GetModuleHandleW(L"absent-owned-module.dll") || GetLastError()!=ERROR_MOD_NOT_FOUND)ExitProcess(76);
    NamespaceRecord[6]=1;
    if(GetProcAddress(leaf,"AbsentOwnedExport") || GetLastError()!=ERROR_PROC_NOT_FOUND)ExitProcess(77);
    if(GetProcAddress(leaf,"loaderleaf") || GetLastError()!=ERROR_PROC_NOT_FOUND)ExitProcess(78);
    NamespaceRecord[7]=1;NamespaceRecord[0]=1;
    ExitProcess(0);
}
