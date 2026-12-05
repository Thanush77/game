/* Owned Windows x64 code; no game binary or compatibility-service stub. */
#include <stdint.h>
#include <windows.h>
typedef struct {
    volatile uint64_t ready,release,pid,tid,teb,stack,local_value,before,after,magic,third,fourth,heartbeat,tls_initial;
} WorkerRecord;
WorkerRecord WorkerRecords[4];
volatile uint64_t WorkerShared=0x1000;
#ifdef JN_WORKER_TLS
uint64_t WorkerTLSData __attribute__((section(".tls")))=0x1020304050607080;
DWORD _tls_index;
#if JN_WORKER_TLS == 2
static void NTAPI OwnedTLS(PVOID module,DWORD reason,PVOID reserved) {
    (void)module;(void)reason;(void)reserved;
}
static PIMAGE_TLS_CALLBACK callbacks[]={OwnedTLS,0};
#else
static PIMAGE_TLS_CALLBACK callbacks[]={0};
#endif
const IMAGE_TLS_DIRECTORY64 _tls_used __attribute__((used))={
    (ULONGLONG)&WorkerTLSData,(ULONGLONG)&WorkerTLSData+8,
    (ULONGLONG)&_tls_index,(ULONGLONG)callbacks,8,0
};
#endif
void WorkerEntry(WorkerRecord *record,uint64_t magic,uint64_t third,uint64_t fourth) {
    uint64_t pid,tid,teb;
    __asm__ volatile("movq %%gs:0x40,%0":"=r"(pid));
    __asm__ volatile("movq %%gs:0x48,%0":"=r"(tid));
    __asm__ volatile("movq %%gs:0x30,%0":"=r"(teb));
    volatile uint64_t local=magic+17;
    record->pid=pid;record->tid=tid;record->teb=teb;
    record->stack=(uint64_t)&local;record->local_value=local;
    record->magic=magic;record->third=third;record->fourth=fourth;
#ifdef JN_WORKER_TLS
    uint64_t **tls;
    __asm__ volatile("movq %%gs:0x58,%0":"=r"(tls));
    record->tls_initial=*tls[0];
#endif
    if(third==0x96) {
        /* Owned large-stack witness: cross the old64KiB limit, touch a real
         * guest stack word, then restore RSP. No host-only write substitutes
         * for this prepared Windows code. */
        uint64_t address,witness;
        __asm__ volatile("subq $0x14000, %%rsp\n\t"
                         "movq %%rsp, %%rdx\n\t"
                         "movl $0x6e6f7773, %%eax\n\t"
                         "movq %%rax, (%%rsp)\n\t"
                         "movq (%%rsp), %%rax\n\t"
                         "addq $0x14000, %%rsp"
                         :"=a"(witness),"=d"(address)::"cc","memory");
        record->stack=address;record->local_value=witness;
    }
    record->before=WorkerShared;WorkerShared+=magic;
    record->ready=1;
    while(!record->release)record->heartbeat++;
    record->after=WorkerShared;
}
void WorkerRoot(void) {
    /* Root is deliberately not scheduled by this controlled worker fixture. */
    (void)GetStdHandle(STD_OUTPUT_HANDLE);
    WorkerEntry(&WorkerRecords[3],0,0,0);
    for(;;)__asm__ volatile("pause");
}
