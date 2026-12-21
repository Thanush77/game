/* The contemporary SDK's opaque x64 header, not a native Windows oracle. */
#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
typedef union {
    uint64_t words[2];
    struct { uint64_t depth:16,sequence:48,reserved:4,next:60; } fields;
} ModernSListHeader;
_Static_assert(sizeof(ModernSListHeader)==16,"Windows x64 SLIST_HEADER size");
static unsigned accepted,rejected;
static uint64_t gate(JNPreparedWin32 *win,const char *name) {
    uint64_t target=0;
    assert(!jn_prepared_win32_resolve_import(win,"kernel32.dll",name,&target));
    return target;
}
static void ask(JNPreparedBackend *b,JNPreparedCPU *cpu,uint64_t target,uint64_t head,int expected) {
    cpu->reg[1]=head;JNPreparedCPU before=*cpu;
    uint8_t *error=jn_prepared_memory(cpu,cpu->gs_base+0x68,4,0);assert(error);
    uint32_t saved;memcpy(&saved,error,4);
    assert(!!b->invoke(b->context,cpu,target)==expected);
    /* VOID has no success code. Preserving volatile registers is permitted. */
    assert(!memcmp(&before,cpu,sizeof(before)) && !memcmp(error,&saved,4));
    if(expected)accepted++;else rejected++;
}
static void empty_case(JNPreparedBackend *b,JNPreparedCPU *cpu,uint64_t target,uint64_t address,unsigned seed) {
    uint8_t *bytes=jn_prepared_memory(cpu,address-16,48,1);assert(bytes);
    for(unsigned i=0;i<48;i++)bytes[i]=(uint8_t)(seed+i*37);
    uint8_t before[48];memcpy(before,bytes,48);
    ask(b,cpu,target,address,1);
    assert(!memcmp(bytes,before,16) && !memcmp(bytes+32,before+32,16));
    ModernSListHeader actual;memcpy(&actual,bytes+16,sizeof(actual));
    assert(!actual.fields.depth && !actual.fields.sequence && !actual.fields.reserved && !actual.fields.next);
    /* Starting from arbitrary old queue contents must reset, not no-op. */
    ask(b,cpu,target,address,1);
    assert(!memcmp(bytes+16,&actual,sizeof(actual)));
}
int main(void) {
    JNPreparedWin32 *win=jn_prepared_win32_create(),*other=jn_prepared_win32_create();assert(win && other);
#ifndef JN_SLIST_BASELINE
    assert(!jn_prepared_win32_configure_modern_slist(NULL));
    assert(jn_prepared_win32_configure_modern_slist(win));
    assert(!jn_prepared_win32_configure_modern_slist(win));
#endif
    JNPreparedBackend b=jn_prepared_win32_backend(win),unconfigured=jn_prepared_win32_backend(other);
    int error;JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&b,&error);assert(s && !error);
    JNPreparedSession *t=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&unconfigured,&error);assert(t && !error);
    uint64_t target=gate(win,"InitializeSListHead"),address=JN_PREPARED_STACK_BASE+0x200;
    JNPreparedCPU *cpu=&s->cpu;
    cpu->reg[0]=UINT64_C(0x12345678feedbeef);cpu->flags=0x246;
    uint32_t last_error=0xaabbccdd;memcpy(jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1),&last_error,4);
    for(unsigned i=0;i<64;i++)empty_case(&b,cpu,target,address,i);
    uint8_t *other_head=jn_prepared_memory(&t->cpu,address,16,1);assert(other_head);memset(other_head,0xa5,16);
    ask(&unconfigured,&t->cpu,target,address,0);
    ask(&b,&t->cpu,target,address,0); /* Already bound to a different process. */
    for(unsigned i=0;i<16;i++)assert(other_head[i]==0xa5);
#ifndef JN_SLIST_BASELINE
    assert(!jn_prepared_win32_configure_modern_slist(other));
    assert(!jn_prepared_win32_configure_modern_slist(win));
#endif
    const uint64_t bad[]={0,1,UINT64_MAX,UINT64_MAX-15,JN_PREPARED_STACK_BASE-16,
        JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES,address+1,address+8,UINT64_C(0x123456780),JN_PREPARED_KERNEL32_BASE};
    uint8_t snapshot[48];memcpy(snapshot,jn_prepared_memory(cpu,address-16,48,0),48);
    for(unsigned i=0;i<sizeof(bad)/sizeof(bad[0]);i++)ask(&b,cpu,target,bad[i],0);
    assert(!memcmp(snapshot,jn_prepared_memory(cpu,address-16,48,0),48));
    uint32_t old;
    assert(!jn_prepared_protect_memory(cpu,address,16,2,&old));ask(&b,cpu,target,address,0);
    assert(!memcmp(snapshot,jn_prepared_memory(cpu,address-16,48,0),48));
    assert(!jn_prepared_protect_memory(cpu,address,16,1,&old));ask(&b,cpu,target,address,0);
    assert(!jn_prepared_protect_memory(cpu,address,16,4,&old));
    assert(!memcmp(snapshot,jn_prepared_memory(cpu,address-16,48,0),48));
    /* Actual heap allocation sizes, not arena residency, bound the write. */
    uint64_t heap=allocate(win,48,ALLOCATION_PROCESS);assert(heap);
    empty_case(&b,cpu,target,heap+16,71);
    uint64_t short_object=allocate(win,8,ALLOCATION_PROCESS);assert(short_object && !(short_object&15));
    memset(jn_prepared_memory(cpu,short_object,8,1),0x77,8);
    ask(&b,cpu,target,short_object,0);
    for(unsigned i=0;i<8;i++)assert(jn_prepared_memory(cpu,short_object,8,0)[i]==0x77);
    Allocation *allocation=find_allocation(win,heap,ALLOCATION_PROCESS);assert(allocation);allocation->active=0;
    ask(&b,cpu,target,heap+16,0);
    uint64_t missing=UINT64_C(0xfeedface);
    const char *unknown[]={"InterlockedPushEntrySList","InterlockedPopEntrySList","InterlockedFlushSList","QueryDepthSList","initializeslisthead"};
    for(unsigned i=0;i<sizeof(unknown)/sizeof(unknown[0]);i++) {
        assert(jn_prepared_win32_resolve_import(win,"kernel32.dll",unknown[i],&missing)==JN_PREPARED_UNSUPPORTED);
        assert(missing==UINT64_C(0xfeedface));
    }
    jn_prepared_session_destroy(s);jn_prepared_session_destroy(t);jn_prepared_win32_destroy(win);jn_prepared_win32_destroy(other);
    printf("{\"initializedAndRepeatedCases\":%u,\"rejectedInvocations\":%u,\"sdkHeaderEmpty\":true,\"adjacentBytesAndLastErrorPreserved\":true,\"unknownQueueOperationsStop\":true,\"nativeWindowsOracle\":false,\"gameplayQualified\":false}\n",accepted,rejected);
}
