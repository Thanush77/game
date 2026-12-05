#include "PreparedWin32.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Owned, minimal core fixture; no original game bytes or state are injected. */
const uint8_t jn_prepared_original[1]={42},jn_prepared_image[8192]={[4096]=0x90};
const size_t jn_prepared_original_size=1,jn_prepared_image_size=8192;
const uint64_t jn_prepared_base=UINT64_C(0x140000000),jn_prepared_entry=UINT64_C(0x140001000);
const uint32_t jn_prepared_guard_version=1;
const JNPreparedSection jn_prepared_sections[]={{0,4096,1},{4096,4096,5}};
const size_t jn_prepared_section_count=2;
const JNPreparedImport jn_prepared_imports[]={
    {64,1000,"kernel32.dll","GetProcessHeap"},{72,1001,"kernel32.dll","HeapAlloc"},
    {80,1002,"kernel32.dll","HeapReAlloc"},{88,1003,"kernel32.dll","HeapFree"},
    {96,1004,"kernel32.dll","HeapSize"},{104,1005,"api-ms-win-crt-heap-l1-1-0.dll","malloc"},
    {112,1006,"api-ms-win-crt-heap-l1-1-0.dll","free"},
    {120,1007,"kernel32.dll","GetEnvironmentStringsW"}};
const size_t jn_prepared_import_count=8;
const char jn_prepared_input_sha256[]="owned-heap-word-read-fixture";
const uint64_t jn_prepared_return_sites[1]={0},jn_prepared_code_targets[1]={0},jn_prepared_tls_callbacks[1]={0};
const size_t jn_prepared_return_site_count=0,jn_prepared_code_target_count=0,jn_prepared_tls_callback_count=0;
const JNPreparedResource jn_prepared_resources[1]={{0}};
const size_t jn_prepared_resource_count=0;
const uint32_t jn_prepared_tls_template=0,jn_prepared_tls_bytes=0,jn_prepared_tls_zeros=0,jn_prepared_tls_index=0;
static JNPreparedBackend backend;
static JNPreparedWin32 *owner;
static unsigned enabled,admitted,rejected,words,cases,configs;

static uint64_t invoke(JNPreparedCPU *cpu,unsigned id,uint64_t a,uint64_t b,uint64_t c,uint64_t d) {
    uint64_t token=UINT64_C(0x7fff00000000)+1000+id;
    cpu->reg[1]=a;cpu->reg[2]=b;cpu->reg[8]=c;cpu->reg[9]=d;
    assert(backend.accepts(backend.context,token)&&backend.invoke(backend.context,cpu,token));return cpu->reg[0];
}
static uint8_t *check(JNPreparedCPU *cpu,uint64_t address,size_t bytes,int write,int allowed) {
    JNPreparedCPU saved=*cpu;uint8_t *result=jn_prepared_memory(cpu,address,bytes,write);
    assert(!memcmp(cpu,&saved,sizeof(saved)) && !!result==!!allowed);
    if(allowed)admitted++;else rejected++;return result;
}
static uint64_t intel_word(const uint8_t *p) {
#if defined(__x86_64__)
    uint64_t word;__asm__ volatile("movq (%1),%0":"=r"(word):"r"(p):"memory");return word;
#else
#error This independent machine-load oracle must run on the Intel Mac.
#endif
}
int jn_prepared_execute(JNPreparedCPU *cpu) {
    uint64_t heap=invoke(cpu,0,0,0,0,0);
    assert(!jn_prepared_win32_configure_heap_word_reads(owner,enabled^1));configs++;
    for(size_t length=1;length<=63;length++) {
        uint64_t seed=invoke(cpu,1,heap,0,64,0);assert(seed);
        memset(check(cpu,seed,64,1,1),0xa5,64);
        invoke(cpu,3,heap,0,seed,0);
        uint64_t p=invoke(cpu,1,heap,0,length,0);assert(p==seed);
        uint8_t *data=check(cpu,p,length,1,1);
        for(size_t i=0;i<length;i++)data[i]=(uint8_t)(i+1);
        data[length-1]=0;
        assert(invoke(cpu,4,heap,0,p,0)==length);
        for(size_t offset=0;offset<64;offset+=8) {
            int allowed=offset<length && (offset+8<=length || enabled);
            const uint8_t *word=check(cpu,p+offset,8,0,allowed);
            if(word) {
                uint64_t native=intel_word(data+offset),actual;memcpy(&actual,word,8);
                assert(actual==native);words++;
            }
            check(cpu,p+offset,8,1,offset+8<=length);
        }
        check(cpu,p+length,1,0,0);check(cpu,p+length,8,0,0);
        check(cpu,p+length,1,1,0);check(cpu,p+64,8,0,0);
        if(length>=2)check(cpu,p+length-1,8,0,enabled && !((p+length-1)&7));
        if(length<8)check(cpu,p,16,0,0);
        /* Shrinking a reused 64-byte backing does not authorize its old tail. */
        assert(invoke(cpu,2,heap,0,p,3)==p);
        check(cpu,p,8,0,enabled);check(cpu,p+8,8,0,0);check(cpu,p+3,1,0,0);
        check(cpu,p,8,1,0);assert(invoke(cpu,4,heap,0,p,0)==3);
        invoke(cpu,3,heap,0,p,0);check(cpu,p,8,0,0);check(cpu,p,1,0,0);
        cases++;
    }
    /* The real environment payload and nonzero guest-owned padding. */
    uint64_t p=invoke(cpu,1,heap,0,32,0);assert(p);
    memset(check(cpu,p,32,1,1),0xa5,32);invoke(cpu,3,heap,0,p,0);
    uint64_t text=invoke(cpu,1,heap,0,21,0);assert(text==p);
    uint8_t *native=check(cpu,text,21,1,1);memcpy(native,"JSNOW_RUNTIME=JSNOW\0",21);
    const uint8_t *tail=check(cpu,text+16,8,0,enabled);
    assert(intel_word(native+16)==UINT64_C(0xa5a5a50000574f4e));
    if(tail) {uint64_t value;memcpy(&value,tail,8);assert(value==intel_word(native+16));words++;}
    check(cpu,text+16,8,1,0);check(cpu,text+21,1,0,0);check(cpu,text+24,8,0,0);
    invoke(cpu,3,heap,0,text,0);
    /* CRT allocation bounds do not acquire process-heap word admission. */
    uint64_t crt=invoke(cpu,5,21,0,0,0);assert(crt);
    check(cpu,crt,21,1,1);check(cpu,crt+16,8,0,0);invoke(cpu,6,crt,0,0,0);
    uint64_t zero=invoke(cpu,1,heap,0,0,0);assert(zero);
    check(cpu,zero,1,0,0);check(cpu,zero,8,0,0);invoke(cpu,3,heap,0,zero,0);
    /* Read-only environment allocations also retain exact bounds. */
    uint64_t environment=invoke(cpu,7,0,0,0,0);assert(environment);
    check(cpu,environment,10,0,1);check(cpu,environment+8,8,0,0);check(cpu,environment,1,1,0);
    jn_prepared_exit(cpu,0);return 1;
}
int main(void) {
    assert(!jn_prepared_win32_configure_heap_word_reads(NULL,1));configs++;
    for(enabled=0;enabled<=1;enabled++) {
        owner=jn_prepared_win32_create();assert(owner);
        assert(jn_prepared_win32_configure_heap_word_reads(owner,enabled));configs++;
        assert(!jn_prepared_win32_configure_heap_word_reads(owner,2));configs++;
        const uint16_t environment[]={'A','=','B',0,0};
        assert(jn_prepared_win32_configure_environment(owner,environment,5));
        backend=jn_prepared_win32_backend(owner);int status=0;
        JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,1,&backend,&status);assert(session);
        JNPreparedResult result={0};assert(!jn_prepared_session_step(session,100000,&result));
        assert(result.exited&&!result.exit_code);jn_prepared_session_destroy(session);jn_prepared_win32_destroy(owner);
    }
    printf("{\"sessions\":2,\"allocationCases\":%u,\"admittedChecks\":%u,\"rejectedChecks\":%u,\"intelWordComparisons\":%u,\"configurationChecks\":%u,\"cpuUnchangedByMemoryLookup\":true,\"defaultStrictBoundsRetained\":true,\"requestedSizeAndWritesUnchanged\":true,\"noPaddingOnlyRead\":true,\"crtAndEnvironmentBoundsRetained\":true,\"nonzeroPaddingPreserved\":true}\n",cases,admitted,rejected,words,configs);
}
