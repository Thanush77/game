// SPDX-License-Identifier: MIT
// A real PE64 TLS directory and relocated callbacks, exercised as guest code.
// This original program is not GTA and makes no Direct3D/performance claim.
#include <windows.h>
#include <stdint.h>
#include <intrin.h>

typedef struct { uint64_t magic, attached, marker; uint64_t zero[4]; } Local;
static const uint64_t template_data[3]={0x123456789abcdef0ULL,0,0xfedcba9876543210ULL};
DWORD _tls_index=0xffffffffU;
static volatile DWORD attached, detached, errors, owner, sequence;
static HANDLE loader_worker;
static uint64_t retired_tls;
static Local *local(void) {
    uint64_t *vector=(uint64_t *)(uintptr_t)__readgsqword(0x58);
    return (Local *)(uintptr_t)vector[_tls_index];
}
static DWORD WINAPI worker(void *argument) {
    Local *p=local();
    if (p->magic!=template_data[0] || p->marker!=template_data[2] || p->attached!=2 ||
        p->zero[0] || p->zero[1] || p->zero[2] || p->zero[3]) return 41;
    if (GetCurrentThreadId()==2 || (uintptr_t)argument!=0xabc) return 42;
    p->magic=0x222;
    retired_tls=(uint64_t)(uintptr_t)p;
    Sleep(2);
    if (p->magic!=0x222) return 43;
#ifdef EXPLICIT_THREAD_EXIT
    ExitThread(81);
#endif
    return 81;
}
static void NTAPI first(void *module,DWORD reason,void *reserved) {
    Local *p=local();
    if (module!=GetModuleHandleW(0) || reserved || ((uintptr_t)p&8191)) ++errors;
    if (owner) ++errors;
    owner=GetCurrentThreadId(); sequence=1;
    if (reason==1 || reason==2) {
        if (p->magic!=template_data[0] || p->marker!=template_data[2] || p->attached ||
            p->zero[0] || p->zero[1] || p->zero[2] || p->zero[3]) ++errors;
        p->attached=reason; ++attached;
    } else if (reason==3) {
        if (p->magic!=0x222 || p->attached!=2) ++errors;
        ++detached;
    } else if (reason==0) {
        if (p->magic!=0x111 || p->attached!=1 || attached!=3 || detached!=2 || errors) {
            *(volatile uint64_t *)0=0; // original workload failure remains a real guest fault
        }
    } else ++errors;
#ifdef CALLBACK_FAULT
    if (reason==1) *(volatile uint64_t *)0x123=0;
#endif
#ifdef CALLBACK_DEADLOCK
    if (reason==1) { HANDLE event=CreateEventW(0,0,0,0); WaitForSingleObject(event,INFINITE); }
#endif
#ifdef CREATE_INSIDE_CALLBACK
    if (reason==1) {
        loader_worker=CreateThread(0,0,worker,(void *)0xabc,0,0);
        if (!loader_worker) ++errors;
    }
#endif
    Sleep(1); // A second callback must not enter while the loader owner sleeps.
    if (owner!=GetCurrentThreadId()) ++errors;
}
static void NTAPI second(void *module,DWORD reason,void *reserved) {
    if (module!=GetModuleHandleW(0) || reserved || owner!=GetCurrentThreadId() || sequence!=1) ++errors;
    if ((reason==1 || reason==2) && local()->attached!=reason) ++errors;
    sequence=2; owner=0;
}
static const PIMAGE_TLS_CALLBACK callback_array[]={first,second,0};
__attribute__((used)) const IMAGE_TLS_DIRECTORY64 _tls_used={
    (ULONGLONG)(uintptr_t)template_data,
    (ULONGLONG)(uintptr_t)(template_data+3),
    (ULONGLONG)(uintptr_t)&_tls_index,
    (ULONGLONG)(uintptr_t)callback_array,
    32, 14U<<20
};

__attribute__((noreturn)) void windows_tls_entry(void) {
    Local *p=local();
    if (p->attached!=1 || !attached || errors) ExitProcess(1);
    p->magic=0x111;
    HANDLE a=loader_worker;
    if (!a) a=CreateThread(0,0,worker,(void *)0xabc,0,0);
    HANDLE b=CreateThread(0,0,worker,(void *)0xabc,CREATE_SUSPENDED,0);
    if (!a || !b || ResumeThread(b)!=1) ExitProcess(2);
    if (WaitForSingleObject(a,1000) || WaitForSingleObject(b,1000)) ExitProcess(3);
    DWORD ac=0,bc=0;
    if (!GetExitCodeThread(a,&ac) || !GetExitCodeThread(b,&bc) || ac!=81 || bc!=81) ExitProcess(4);
    if (p->magic!=0x111 || attached!=3 || detached!=2 || errors) ExitProcess(5);
    if (!CloseHandle(a) || !CloseHandle(b)) ExitProcess(6);
#ifdef READ_RETIRED_TLS
    (void)*(volatile uint64_t *)(uintptr_t)retired_tls;
#endif
    ExitProcess(0);
}
