#include <windows.h>
#include <stdint.h>
extern IMAGE_DOS_HEADER __ImageBase;
typedef uint64_t (*Callback)(uint64_t);
/* Source-owned configuration/log, populated by the test before initialization. */
volatile uint64_t LoaderRecord[12]; /* attached,tls,log,attach tid,thread attach,thread detach,process detach,error */
#if JN_UNSELECTED_EXPORT
/* Deliberately unsupported source-owned code, outside the selected graph. */
__attribute__((naked)) void LoaderUnselected(void) { __asm__ volatile("int3; ret"); }
volatile uint32_t LoaderRipCounter;
#endif
#if JN_DATA_POINTERS
static uint64_t pointer_callback(uint64_t value) { return value+3; }
/* Source-owned absolute data pointers require real DIR64 adjustments. */
volatile uint64_t *volatile LoaderRecordPointer=LoaderRecord;
Callback volatile LoaderCallbackPointer=pointer_callback;
#endif
#if JN_STATIC_TLS
uint64_t LoaderTLSData[2] __attribute__((section(".tls"),aligned(64)))={JN_LIBRARY_TAG*10000,0};
DWORD _tls_index;
static uint64_t *static_tls(void) {
    uint64_t **vector;__asm__ volatile("movq %%gs:0x58,%0":"=r"(vector));return vector[_tls_index];
}
static void tls_a(PVOID module,DWORD reason,PVOID reserved);
static void tls_b(PVOID module,DWORD reason,PVOID reserved);
static PIMAGE_TLS_CALLBACK callbacks[]={tls_a,tls_b,0};
const IMAGE_TLS_DIRECTORY64 _tls_used __attribute__((used))={
    (ULONGLONG)LoaderTLSData,(ULONGLONG)LoaderTLSData+16,
    (ULONGLONG)&_tls_index,(ULONGLONG)callbacks,16,IMAGE_SCN_ALIGN_64BYTES
};
#endif
#if JN_LIBRARY_TAG == 2
__declspec(dllimport) uint64_t LoaderLeaf(volatile uint64_t *,uint64_t,Callback,uint64_t);
#define ENTRY LoaderUpperEntry
#define COMPUTE LoaderUpper
#else
#define ENTRY LoaderLeafEntry
#define COMPUTE LoaderLeaf
#endif
static void log_event_tag(DWORD reason,unsigned tag) {
    volatile uint64_t *log=(volatile uint64_t *)LoaderRecord[2];
    if(!log)return;
    uint64_t cursor=log[0];if(cursor>=64) { LoaderRecord[7]++;return; }
    log[1+cursor*4]=tag;log[2+cursor*4]=reason;
    log[3+cursor*4]=GetCurrentThreadId();log[4+cursor*4]=LoaderRecord[8];log[0]=cursor+1;
}
#if JN_STATIC_TLS
static void tls_a(PVOID module,DWORD reason,PVOID reserved) {
    uint64_t *data=static_tls();
    if(module!=(PVOID)&__ImageBase || reserved || ((uintptr_t)data&63))LoaderRecord[7]++;
    if(reason==1 || reason==2) {
        if(data[0]!=JN_LIBRARY_TAG*10000 || data[1] || data[2] || data[3])LoaderRecord[7]++;
    }else if(data[1]!=2)LoaderRecord[7]++;
    data[1]++;LoaderRecord[8]=reserved!=NULL;log_event_tag(reason,JN_LIBRARY_TAG+10);
}
static void tls_b(PVOID module,DWORD reason,PVOID reserved) {
    uint64_t *data=static_tls();
    if(module!=(PVOID)&__ImageBase || reserved || data[1]!=((reason==1 || reason==2) ? 1U:3U))LoaderRecord[7]++;
    data[1]++;LoaderRecord[8]=0;log_event_tag(reason,JN_LIBRARY_TAG+20);
}
#endif
BOOL WINAPI ENTRY(HINSTANCE module,DWORD reason,LPVOID reserved) {
    if(module!=(HINSTANCE)&__ImageBase) { LoaderRecord[7]++;return FALSE; }
#if JN_DATA_POINTERS
    if(LoaderRecordPointer!=LoaderRecord || LoaderCallbackPointer(7)!=10) { LoaderRecord[7]++;return FALSE; }
#endif
    LoaderRecord[8]=reserved!=NULL;log_event_tag(reason,JN_LIBRARY_TAG);
#if JN_STATIC_TLS
    if(static_tls()[1]!=((reason==1 || reason==2) ? 2U:4U))LoaderRecord[7]++;
#endif
    if(reason==DLL_PROCESS_ATTACH) {
        if(reserved) { LoaderRecord[7]++;return FALSE; }
        LoaderRecord[1]=TlsAlloc();LoaderRecord[3]=GetCurrentThreadId();
        if(LoaderRecord[1]==TLS_OUT_OF_INDEXES)return FALSE;
        if(!TlsSetValue((DWORD)LoaderRecord[1],(void *)(uintptr_t)(JN_LIBRARY_TAG*1000+GetCurrentThreadId())))return FALSE;
        LoaderRecord[0]=1;
#if JN_FAIL_ATTACH
        return FALSE;
#else
        return TRUE;
#endif
    }
    if(reason==DLL_THREAD_ATTACH) {
        if(reserved)LoaderRecord[7]++;
        LoaderRecord[4]++;
        if(!TlsSetValue((DWORD)LoaderRecord[1],(void *)(uintptr_t)(JN_LIBRARY_TAG*1000+GetCurrentThreadId())))LoaderRecord[7]++;
        return FALSE; /* Windows ignores the BOOL on thread notification. */
    }
    if(reason==DLL_THREAD_DETACH) {
        if(reserved || (uintptr_t)TlsGetValue((DWORD)LoaderRecord[1])!=JN_LIBRARY_TAG*1000+GetCurrentThreadId())LoaderRecord[7]++;
        LoaderRecord[5]++;if(!TlsSetValue((DWORD)LoaderRecord[1],NULL))LoaderRecord[7]++;return TRUE;
    }
    if(reason==DLL_PROCESS_DETACH) {
        LoaderRecord[6]++;LoaderRecord[0]=0;
        if(!TlsFree((DWORD)LoaderRecord[1]))LoaderRecord[7]++;
        return FALSE; /* Also ignored for detach. */
    }
    LoaderRecord[7]++;return FALSE;
}
uint64_t COMPUTE(volatile uint64_t *shared,uint64_t value,Callback callback,uint64_t unused) {
    (void)unused;
#if JN_UNSELECTED_EXPORT
    register uint32_t previous __asm__("ebx")=1;
    __asm__ volatile("lock xaddl %%ebx,LoaderRipCounter(%%rip)" : "+b"(previous),"+m"(LoaderRipCounter) : : "memory","cc");
    if(previous)return 0;
#endif
    if(!LoaderRecord[0] || (uintptr_t)TlsGetValue((DWORD)LoaderRecord[1])!=JN_LIBRARY_TAG*1000+GetCurrentThreadId()) {
        LoaderRecord[7]++;return 0;
    }
#if JN_STATIC_TLS
    static_tls()[0]+=value;
#endif
#if JN_LIBRARY_TAG == 2
    return LoaderLeaf(shared,value,callback,0)+10;
#else
    *shared+=value;return callback(value)+1;
#endif
}
