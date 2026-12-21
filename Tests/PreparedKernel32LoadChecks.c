/* Actual checked builtin resolution, not an invented original-DLL result. */
#include "../jsnow/Windows/PreparedPE.c"
#include "PreparedWin32.h"
#include "PreparedAddressSpace.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
static unsigned calls,rejections;
static const uint64_t wide=JN_PREPARED_STACK_BASE+256,ascii=JN_PREPARED_STACK_BASE+1024;
static void name(JNPreparedCPU *cpu,const char *text) {
    size_t n=strlen(text)+1;assert(n<=128);
    uint8_t *out=jn_prepared_memory(cpu,wide,256,1);assert(out);memset(out,0,256);
    for(size_t i=0;i<n;i++)out[i*2]=(uint8_t)text[i];
}
static uint64_t gate(JNPreparedWin32 *state,const char *symbol) {
    uint64_t target=0;
    assert(!jn_prepared_win32_resolve_import(state,"kernel32.dll",symbol,&target));return target;
}
static int ask(JNPreparedBackend *backend,JNPreparedCPU *cpu,uint64_t target,
               uint64_t a,uint64_t b,uint64_t c,unsigned accepted) {
    cpu->reg[0]=UINT64_C(0xabcddcba11223344);cpu->reg[1]=a;cpu->reg[2]=b;cpu->reg[8]=c;
    uint64_t before[16];memcpy(before,cpu->reg,sizeof(before));uint32_t flags=cpu->flags;
    uint8_t *error=jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);assert(error);
    uint32_t prior=0x4321;memcpy(error,&prior,4);
    int result=backend->invoke(backend->context,cpu,target);calls++;
    assert(!!result==accepted && cpu->flags==flags);
    for(unsigned i=accepted ? 1:0;i<16;i++)assert(cpu->reg[i]==before[i]);
    uint32_t after;memcpy(&after,error,4);assert(after==prior);
    if(!accepted)rejections++;
    return result;
}
int main(void) {
#ifndef JN_KERNEL_LOAD_BASELINE
    assert(!jn_prepared_win32_configure_kernel32_loads(NULL));
#endif
    JNPreparedWin32 *states[3];JNPreparedSession *sessions[3];JNPreparedBackend backends[3];
    for(unsigned i=0;i<3;i++) {
        states[i]=jn_prepared_win32_create();assert(states[i]);
        assert(!jn_prepared_win32_configure_synch_api_set(states[i]));
        assert(jn_prepared_win32_configure_modern_critical_sections(states[i]));
        if(i) {
            assert(jn_prepared_win32_configure_synch_api_set(states[i]));
#ifndef JN_KERNEL_LOAD_BASELINE
            assert(jn_prepared_win32_configure_kernel32_loads(states[i]));
            assert(!jn_prepared_win32_configure_kernel32_loads(states[i]));
#endif
            assert(!jn_prepared_win32_configure_synch_api_set(states[i]));
        }
        backends[i]=jn_prepared_win32_backend(states[i]);int error;
        sessions[i]=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backends[i],&error);
        assert(sessions[i] && !error);
    }
    uint64_t load=gate(states[0],"LoadLibraryExW"),release=gate(states[0],"FreeLibrary");
    JNPreparedCPU *disabled=&sessions[0]->cpu;
    name(disabled,"kernel32");
    ask(&backends[0],disabled,load,wide,0,0x800,0);
    assert(!jn_prepared_win32_configure_synch_api_set(states[0]));
    ask(&backends[0],disabled,release,JN_PREPARED_KERNEL32_BASE,0,0,0);
    JNPreparedCPU *cpu=&sessions[1]->cpu;JNPreparedBackend *backend=&backends[1];
    name(cpu,"KERNEL32.DLL");
    ask(backend,cpu,gate(states[1],"GetModuleHandleW"),wide,0,0,1);
    assert(cpu->reg[0]==JN_PREPARED_KERNEL32_BASE);
    /* Borrowed lookup acquires no reference. */
    ask(backend,cpu,release,JN_PREPARED_KERNEL32_BASE,0,0,0);
    for(unsigned i=0;i<2;i++) {
        name(cpu,i ? "kernel32":"KERNEL32.DLL");
        ask(backend,cpu,load,wide,0,UINT64_C(0x123400000800),1);
        assert(cpu->reg[0]==JN_PREPARED_KERNEL32_BASE);
    }
    assert(!jn_prepared_win32_configure_synch_api_set(states[1]));
    /* The returned pointer executes the existing actual lock implementation. */
    uint8_t *symbol=jn_prepared_memory(cpu,ascii,128,1);assert(symbol);
    memcpy(symbol,"InitializeCriticalSectionEx",28);
    ask(backend,cpu,gate(states[1],"GetProcAddress"),JN_PREPARED_KERNEL32_BASE,ascii,0,1);
    uint64_t initialize=cpu->reg[0];assert(initialize==gate(states[1],"InitializeCriticalSectionEx"));
    uint64_t lock=JN_PREPARED_STACK_BASE+2048;
    ask(backend,cpu,initialize,lock,0,0x1000000,1);assert(cpu->reg[0]==1);
    ask(backend,cpu,gate(states[1],"EnterCriticalSection"),lock,0,0,1);
    const uint8_t *record=jn_prepared_memory(cpu,lock,40,0);assert(record);
    int32_t lock_count;uint32_t recursion;uint64_t owner;
    memcpy(&lock_count,record+8,4);memcpy(&recursion,record+12,4);memcpy(&owner,record+16,8);
    assert(lock_count==0 && recursion==1 && owner==jn_prepared_thread_id(cpu));
    ask(backend,cpu,gate(states[1],"LeaveCriticalSection"),lock,0,0,1);
    memcpy(&lock_count,record+8,4);memcpy(&recursion,record+12,4);assert(lock_count==-1 && !recursion);
    ask(backend,cpu,gate(states[1],"DeleteCriticalSection"),lock,0,0,1);
    /* Reject unqualified exports instead of inventing their absence. */
    memcpy(symbol,"CreateThread",13);
    ask(backend,cpu,gate(states[1],"GetProcAddress"),JN_PREPARED_KERNEL32_BASE,ascii,0,0);
    const char *bad_names[]={"api-ms-win-core-synch-l1-1-0","api-ms-win-core-synch-l1-2-1.dll",
        "api-ms-win-core-synch-l1-2-0.","C:\\Windows\\System32\\api-ms-win-core-synch-l1-2-0.dll",
        "api-ms-win-core-file-l1-2-0.dll","C:\\Windows\\System32\\kernel32.dll","","unknown.dll","kernel32.","kernel32.dll.","kernel32.dll.dll","kernel32/","kernel32x"};
    for(unsigned i=0;i<sizeof(bad_names)/sizeof(*bad_names);i++) {
        name(cpu,bad_names[i]);ask(backend,cpu,load,wide,0,0x800,0);
    }
    name(cpu,"kernel32");
    const uint32_t bad_flags[]={0,1,2,0x100,0x900,0xffffffff};
    for(unsigned i=0;i<sizeof(bad_flags)/sizeof(*bad_flags);i++)ask(backend,cpu,load,wide,0,bad_flags[i],0);
    ask(backend,cpu,load,wide,1,0x800,0);
    ask(backend,cpu,load,0,0,0x800,0);
    ask(backend,cpu,load,UINT64_MAX,0,0x800,0);
    uint8_t *utf16=jn_prepared_memory(cpu,wide,256,1);assert(utf16);utf16[1]=1;
    ask(backend,cpu,load,wide,0,0x800,0);
    /* Last mapped stack byte has no complete UTF-16 code unit. */
    ask(backend,cpu,load,JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-1,0,0x800,0);
    ask(backend,cpu,release,JN_PREPARED_KERNEL32_BASE+1,0,0,0);
    /* Rejected requests cannot acquire/release references. Exactly two owned
     * releases succeed, and a third remains an explicit unsupported request. */
    for(unsigned i=0;i<2;i++) { ask(backend,cpu,release,JN_PREPARED_KERNEL32_BASE,0,0,1);assert(cpu->reg[0]==1); }
    ask(backend,cpu,release,JN_PREPARED_KERNEL32_BASE,0,0,0);
    JNPreparedCPU *other=&sessions[2]->cpu;
    ask(&backends[2],other,release,JN_PREPARED_KERNEL32_BASE,0,0,0);
    name(other,"kernel32");
    ask(&backends[2],other,load,wide,0,0x800,1);
    ask(backend,other,release,JN_PREPARED_KERNEL32_BASE,0,0,0);
    ask(&backends[2],other,release,JN_PREPARED_KERNEL32_BASE,0,0,1);
    /* Explicit and API-set names share the same acquired-reference pool. */
    name(cpu,"kernel32");ask(backend,cpu,load,wide,0,0x800,1);
    name(cpu,"api-ms-win-core-synch-l1-2-0");ask(backend,cpu,load,wide,0,0x800,1);
    ask(backend,cpu,release,JN_PREPARED_KERNEL32_BASE,0,0,1);
    ask(backend,cpu,release,JN_PREPARED_KERNEL32_BASE,0,0,1);
    /* The initial builtin remains mapped and read-only after paired frees. */
    const uint8_t *host=jn_prepared_memory(cpu,JN_PREPARED_KERNEL32_BASE,2,0);assert(host && host[0]=='M' && host[1]=='Z');
    assert(!jn_prepared_memory(cpu,JN_PREPARED_KERNEL32_BASE,1,1));
    for(unsigned i=0;i<3;i++) { jn_prepared_session_destroy(sessions[i]);jn_prepared_win32_destroy(states[i]); }
    printf("{\"sessions\":3,\"backendCalls\":%u,\"rejections\":%u,\"actualLockPointerExecuted\":true,\"pairedReferencesAndBorrowedLookupChecked\":true,\"gameplayQualified\":false}\n",calls,rejections);
}
