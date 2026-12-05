/* SPDX-License-Identifier: GPL-2.0-or-later
 * Original Windows startup workload. All APIs execute from supplied Wine
 * DLLs; ProcessBootstrap initializes real Wine NLS tables and its real heap.
 * This does not initialize dynamic loading, Windows services or graphics.
 */
#include "ntstatus.h"
#include "windef.h"
#include "winbase.h"
#include "winternl.h"

__declspec(dllexport) volatile ULONG ProcessChecks;
__declspec(dllexport) volatile ULONG_PTR RelocationWitness=(ULONG_PTR)&ProcessChecks;
__declspec(dllexport) ULONG_PTR ProcessHeapAddress;
__declspec(dllexport) unsigned long long ProcessBootstrap(void)
{
    PEB *p=NtCurrentTeb()->Peb;
    NLSTABLEINFO info;
    if (!p || !p->AnsiCodePageData || !p->OemCodePageData || !p->UnicodeCaseTableData) return 1;
    RtlInitNlsTables(p->AnsiCodePageData,p->OemCodePageData,p->UnicodeCaseTableData,&info);
    RtlResetRtlTranslations(&info);
    p->ProcessHeap=RtlCreateHeap(HEAP_GROWABLE,0,1024*1024,65536,0,0);
    ProcessHeapAddress=(ULONG_PTR)p->ProcessHeap;
    return p->ProcessHeap ? 0 : 2;
}

ULONG ProcessMain(void)
{
    static const WCHAR expected[]=L"process-main.exe --offline";
    static const WCHAR offline[]=L"offline";
    WCHAR value[32];
    const WCHAR *cmd;
    HANDLE heap;
    unsigned char *data;
    unsigned int i;
    if (GetCurrentProcessId()!=1 || GetCurrentThreadId()!=2) return 10;
    if (RelocationWitness!=(ULONG_PTR)&ProcessChecks) return 24;
    ProcessChecks|=1;
    if (GetModuleHandleW(0)!=NtCurrentTeb()->Peb->ImageBaseAddress) return 11;
    cmd=GetCommandLineW();
    if (!cmd) return 12;
    for (i=0;i<sizeof(expected)/sizeof(expected[0]);i++) if (cmd[i]!=expected[i]) return 13;
    ProcessChecks|=2;
    if (GetEnvironmentVariableW(L"PCGAME_MODE",value,32)!=7) return 14;
    for (i=0;i<sizeof(offline)/sizeof(offline[0]);i++) if (value[i]!=offline[i]) return 15;
    ProcessChecks|=4;
    heap=GetProcessHeap();
    if (!heap || (ULONG_PTR)heap!=ProcessHeapAddress) return 16;
    data=HeapAlloc(heap,HEAP_ZERO_MEMORY,256);
    if (!data) return 17;
    for (i=0;i<256;i++) { if (data[i]) return 18; data[i]=(unsigned char)i; }
    data=HeapReAlloc(heap,HEAP_ZERO_MEMORY,data,512);
    if (!data) return 19;
    for (i=0;i<256;i++) if (data[i]!=(unsigned char)i) return 20;
    for (i=256;i<512;i++) if (data[i]) return 21;
    if (!HeapFree(heap,0,data)) return 22;
    ProcessChecks|=8;
    SetLastError(123);
    if (GetLastError()!=123) return 23;
    ProcessChecks|=16;
    return 0;
}
