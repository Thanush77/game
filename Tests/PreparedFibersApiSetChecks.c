#include "../jsnow/Windows/PreparedPE.c"
#include "PreparedWin32.h"
#include <assert.h>
#include <stdio.h>
static unsigned calls,rejected;
static const uint64_t text_address=UINT64_C(0x70000100);
static void text(JNPreparedCPU *cpu,const char *name,int wide) {
    uint8_t *out=jn_prepared_memory(cpu,text_address,256,1);assert(out);memset(out,0,256);
    assert(strlen(name)<128);for(unsigned i=0;name[i];i++)out[i*(wide ? 2:1)]=(uint8_t)name[i];
}
static uint64_t gate(JNPreparedWin32 *win,const char *name) {
    uint64_t target;assert(!jn_prepared_win32_resolve_import(win,"kernel32.dll",name,&target));return target;
}
static uint64_t ask(JNPreparedBackend *backend,JNPreparedCPU *cpu,uint64_t target,uint64_t a,uint64_t b,uint64_t c,int accepted) {
    cpu->reg[0]=UINT64_C(0x55ff3344abcddcba);cpu->reg[1]=a;cpu->reg[2]=b;cpu->reg[8]=c;
    uint64_t before[16];memcpy(before,cpu->reg,sizeof(before));uint32_t flags=cpu->flags;
    int handled=backend->invoke(backend->context,cpu,target);calls++;assert(!!handled==accepted && cpu->flags==flags);
    for(unsigned i=accepted ? 1:0;i<16;i++)assert(cpu->reg[i]==before[i]);
    if(!accepted)rejected++;return cpu->reg[0];
}
int main(void) {
    assert(!jn_prepared_win32_configure_fibers_api_set(NULL));
    JNPreparedWin32 *states[3];JNPreparedSession *sessions[3];JNPreparedBackend backends[3];
    for(unsigned i=0;i<3;i++) {
        states[i]=jn_prepared_win32_create();assert(states[i]);
        assert(!jn_prepared_win32_configure_fibers_api_set(states[i]));
        assert(jn_prepared_win32_configure_primary_fls(states[i]));
        if(i) {
            assert(jn_prepared_win32_configure_fibers_api_set(states[i]));
            assert(!jn_prepared_win32_configure_fibers_api_set(states[i]));
        }
        if(i<2) {
            assert(jn_prepared_win32_configure_modern_critical_sections(states[i]));
            assert(jn_prepared_win32_configure_synch_api_set(states[i]));
        }
        backends[i]=jn_prepared_win32_backend(states[i]);int error;
        sessions[i]=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backends[i],&error);assert(sessions[i] && !error);
    }
    uint64_t load=gate(states[0],"LoadLibraryExW"),release=gate(states[0],"FreeLibrary");
    JNPreparedCPU *cpu=&sessions[0]->cpu;text(cpu,"api-ms-win-core-fibers-l1-1-1",1);
    ask(&backends[0],cpu,load,text_address,0,0x800,0);
    assert(!jn_prepared_win32_configure_fibers_api_set(states[0]));
    cpu=&sessions[1]->cpu;JNPreparedBackend *backend=&backends[1];
    const char *contracts[]={"API-MS-WIN-CORE-FIBERS-L1-1-1.DLL","api-ms-win-core-synch-l1-2-0"};
    for(unsigned i=0;i<2;i++) {
        text(cpu,contracts[i],1);assert(ask(backend,cpu,load,text_address,0,0x800,1)==UINT64_C(0x76000000));
    }
    text(cpu,"api-ms-win-core-fibers-l1-1-1",1);
    assert(ask(backend,cpu,gate(states[1],"GetModuleHandleW"),text_address,0,0,1)==UINT64_C(0x76000000));
    const char *names[]={"FlsAlloc","FlsSetValue","FlsGetValue","FlsFree"};uint64_t targets[4];
    for(unsigned i=0;i<4;i++) {
        text(cpu,names[i],0);targets[i]=ask(backend,cpu,gate(states[1],"GetProcAddress"),UINT64_C(0x76000000),text_address,0,1);
        assert(targets[i]==gate(states[1],names[i]));
    }
    uint64_t index=ask(backend,cpu,targets[0],0,0,0,1);assert(index && index<128);
    uint64_t value=UINT64_C(0xabcdefff01234567);
    assert(ask(backend,cpu,targets[1],index|UINT64_C(0x9876000000000000),value,0,1)==1);
    assert(ask(backend,cpu,targets[2],index,0,0,1)==value);
    uint32_t *error=(uint32_t *)jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);assert(error && !*error);
    assert(ask(backend,cpu,targets[3],index,0,0,1)==1);
    ask(backend,cpu,targets[2],index,0,0,0);ask(backend,cpu,targets[3],index,0,0,0);
    ask(backend,cpu,targets[0],UINT64_C(0x41414141),0,0,0);
    index=ask(backend,cpu,targets[0],0,0,0,1);
    assert(!ask(backend,cpu,targets[2],index,0,0,1));assert(ask(backend,cpu,targets[3],index,0,0,1)==1);
    for(unsigned i=0;i<2;i++) {
        text(cpu,i ? "flsalloc":"IsThreadAFiber",0);
        ask(backend,cpu,gate(states[1],"GetProcAddress"),UINT64_C(0x76000000),text_address,0,0);
    }
    text(cpu,"api-ms-win-core-fibers-l1-1-0",1);ask(backend,cpu,load,text_address,0,0x800,0);
    for(unsigned i=0;i<2;i++)assert(ask(backend,cpu,release,UINT64_C(0x76000000),0,0,1)==1);
    ask(backend,cpu,release,UINT64_C(0x76000000),0,0,0);
    JNPreparedCPU *other=&sessions[2]->cpu;
    ask(&backends[2],other,release,UINT64_C(0x76000000),0,0,0);
    text(other,"api-ms-win-core-fibers-l1-1-1",1);ask(&backends[2],other,load,text_address,0,0x800,1);
    ask(backend,other,release,UINT64_C(0x76000000),0,0,0);
    ask(&backends[2],other,release,UINT64_C(0x76000000),0,0,1);
    for(unsigned i=0;i<3;i++) { jn_prepared_session_destroy(sessions[i]);jn_prepared_win32_destroy(states[i]); }
    printf("{\"sessions\":3,\"backendCalls\":%u,\"rejections\":%u,\"realFlsPointerRoundTrip\":true,\"mixedHostReferencesChecked\":true,\"fiberSwitchingImplemented\":false,\"gameplayQualified\":false}\n",calls,rejected);
}
