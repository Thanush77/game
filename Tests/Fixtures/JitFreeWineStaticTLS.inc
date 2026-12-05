/* Original PE static TLS workload shared by all worker cases. */
typedef struct { ULONGLONG value,owner,attached,zero[3]; } PCThreadLocal;
static const ULONGLONG pc_tls_template[3]={0xfeed1234,0,0};
ULONG _tls_index=0xffffffff;
__declspec(dllexport) volatile LONG StaticTLSAttach,StaticTLSDetach,StaticTLSErrors;
static PCThreadLocal *pc_local(void) {
    return ((PCThreadLocal **)NtCurrentTeb()->ThreadLocalStoragePointer)[_tls_index];
}
static void NTAPI pc_tls_callback(void *module,DWORD reason,void *reserved) {
    PCThreadLocal *p=pc_local();
    if(!module || reserved || !p) { StaticTLSErrors++;return; }
    if(reason==DLL_PROCESS_ATTACH || reason==DLL_THREAD_ATTACH) {
        if(p->value!=0xfeed1234 || p->owner || p->attached || p->zero[0] || p->zero[1] || p->zero[2])StaticTLSErrors++;
        p->attached=reason;p->owner=(ULONG_PTR)NtCurrentTeb()->ClientId.UniqueThread;
        p->value=reason==DLL_PROCESS_ATTACH ? 0x1234 : 0x2345;
        InterlockedIncrement(&StaticTLSAttach);
    } else if(reason==DLL_THREAD_DETACH) {
        if(p->attached!=2 || p->value!=0x3456 || p->owner!=(ULONG_PTR)NtCurrentTeb()->ClientId.UniqueThread)StaticTLSErrors++;
        InterlockedIncrement(&StaticTLSDetach);
    } else if(reason==DLL_PROCESS_DETACH) {
        if(p->attached!=1 || p->value!=0x1234 || StaticTLSAttach!=3 || StaticTLSDetach!=2 || StaticTLSErrors)
            *(volatile ULONG *)0=1;
    }
}
static const PIMAGE_TLS_CALLBACK pc_callbacks[]={pc_tls_callback,0};
__attribute__((used)) const IMAGE_TLS_DIRECTORY64 _tls_used={
    (ULONGLONG)(ULONG_PTR)pc_tls_template,(ULONGLONG)(ULONG_PTR)(pc_tls_template+3),
    (ULONGLONG)(ULONG_PTR)&_tls_index,(ULONGLONG)(ULONG_PTR)pc_callbacks,24,0
};
