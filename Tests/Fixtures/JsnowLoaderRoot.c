#include <windows.h>
#include <stdint.h>
typedef uint64_t (*Callback)(uint64_t);
__declspec(dllimport) uint64_t LoaderUpper(volatile uint64_t *,uint64_t,Callback,uint64_t);
volatile uint64_t LoaderRootRecord[9],LoaderLog[257];
#if JN_STATIC_TLS
extern IMAGE_DOS_HEADER __ImageBase;
uint64_t RootTLSData[2] __attribute__((section(".tls"),aligned(64)))={30000,0};
DWORD _tls_index;
static uint64_t *root_tls(void) {
    uint64_t **vector;__asm__ volatile("movq %%gs:0x58,%0":"=r"(vector));return vector[_tls_index];
}
static void root_tls_callback(PVOID module,DWORD reason,PVOID reserved) {
    uint64_t *data=root_tls();uint64_t cursor=LoaderLog[0];
    if(module!=(PVOID)&__ImageBase || reserved || ((uintptr_t)data&63) || cursor>=64)LoaderRootRecord[8]=0xbad;
    if((reason==1 || reason==2) && (data[0]!=30000 || data[1] || data[2] || data[3]))LoaderRootRecord[8]=0xbad;
    if((reason==0 || reason==3) && data[1]!=1)LoaderRootRecord[8]=0xbad;
    data[1]++;LoaderLog[1+cursor*4]=30;LoaderLog[2+cursor*4]=reason;
    LoaderLog[3+cursor*4]=GetCurrentThreadId();LoaderLog[4+cursor*4]=reserved!=NULL;LoaderLog[0]=cursor+1;
}
static PIMAGE_TLS_CALLBACK root_callbacks[]={root_tls_callback,0};
const IMAGE_TLS_DIRECTORY64 _tls_used __attribute__((used))={
    (ULONGLONG)RootTLSData,(ULONGLONG)RootTLSData+16,(ULONGLONG)&_tls_index,(ULONGLONG)root_callbacks,16,IMAGE_SCN_ALIGN_64BYTES
};
#endif
uint64_t LoaderRootCallback(uint64_t value) {
#if JN_STATIC_TLS
    root_tls()[0]+=value;
#endif
    LoaderRootRecord[1]++;return value*2;
}
void *KeepLoaderCallback=(void *)LoaderRootCallback;
#if JN_SIMPLE_CHECK
volatile uint64_t SimpleRecord[8]; /* ready,release,end marker,instance,tid,heartbeat,module */
void CALLBACK OwnedSimpleCallback(PTP_CALLBACK_INSTANCE instance,PVOID context) {
    volatile uint64_t *record=context;
    record[3]=(uintptr_t)instance;record[4]=GetCurrentThreadId();
#if JN_PUBLIC_RELEASE
    if(record[7]==1) {
        typedef void (WINAPI *Release)(PTP_CALLBACK_INSTANCE,HMODULE);
        Release release=(Release)GetProcAddress(GetModuleHandleW(L"kernel32.dll"),"FreeLibraryWhenCallbackReturns");
        release(instance,(HMODULE)(uintptr_t)record[6]);
    }else FreeLibraryWhenCallbackReturns(record[7]==2 ? (PTP_CALLBACK_INSTANCE)((uintptr_t)instance+16):instance,(HMODULE)(uintptr_t)record[6]);
#else
    FreeLibraryWhenCallbackReturns(instance,(HMODULE)(uintptr_t)record[6]);
#endif
    record[0]=1;while(!record[1])record[5]++;
    record[2]=1; /* Dispatcher must observe RET, not treat this store as return. */
}
void *KeepOwnedSimpleCallback=(void *)OwnedSimpleCallback;
void CALLBACK OwnedSimpleWithoutRelease(PTP_CALLBACK_INSTANCE instance,PVOID context) {
    volatile uint64_t *record=context;
    record[3]=(uintptr_t)instance;record[4]=GetCurrentThreadId();record[2]=1;
}
void *KeepOwnedSimpleWithoutRelease=(void *)OwnedSimpleWithoutRelease;
#endif
unsigned LoaderRoot(void) {
    /* No DLL entry calls here: the runtime must initialize them first. */
    LoaderRootRecord[5]=GetCurrentProcessId();LoaderRootRecord[6]=GetCurrentThreadId();
#if JN_LEGACY_ROOT
    LoaderRootRecord[3]=1;return 37;
#else
    LoaderRootRecord[2]=LoaderUpper(&LoaderRootRecord[0],7,LoaderRootCallback,0);LoaderRootRecord[3]=1;
    while(!LoaderRootRecord[4])LoaderRootRecord[7]++;
#if JN_UNLOAD_CHECK
    if(LoaderRootRecord[4]==2)LoaderRootRecord[2]=LoaderUpper(&LoaderRootRecord[0],3,LoaderRootCallback,0);
#endif
#if JN_ROOT_RETURN
    return 0; /* Same cleanup is required when the entry function returns. */
#else
    ExitProcess(0); /* Runtime must detach; no source-side cleanup sequence. */
#endif
#endif
}
