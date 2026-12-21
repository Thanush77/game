/* Original owned metadata/session fixture: no game or auxiliary DLL input. */
#include "../jsnow/Windows/PreparedPE.c"
#include "PreparedWin32.h"
#include "PreparedAddressSpace.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
const uint8_t jn_prepared_original[1]={42},jn_prepared_image[8192]={[4096]=0x90};
const size_t jn_prepared_original_size=1,jn_prepared_image_size=8192;
const uint64_t jn_prepared_base=UINT64_C(0x140000000),jn_prepared_entry=UINT64_C(0x140001000);
const uint32_t jn_prepared_guard_version=1;
const JNPreparedSection jn_prepared_sections[]={{0,4096,1},{4096,4096,5}};
const size_t jn_prepared_section_count=2;
const JNPreparedImport jn_prepared_imports[]={{64,1000,"kernel32.dll","GetProcAddress"}};
const size_t jn_prepared_import_count=1;
const char jn_prepared_input_sha256[]="owned-file-api-mode-checks";
const uint64_t jn_prepared_return_sites[1]={0},jn_prepared_code_targets[1]={UINT64_C(0x140001000)},jn_prepared_tls_callbacks[1]={0};
const size_t jn_prepared_return_site_count=0,jn_prepared_code_target_count=1,jn_prepared_tls_callback_count=0;
const JNPreparedResource jn_prepared_resources[1]={{0}};
const size_t jn_prepared_resource_count=0;
const uint32_t jn_prepared_tls_template=0,jn_prepared_tls_bytes=0,jn_prepared_tls_zeros=0,jn_prepared_tls_index=0;
int jn_prepared_execute(JNPreparedCPU *cpu) { jn_prepared_exit(cpu,0);return 1; }
static unsigned checks,rejections;
static uint64_t gate(JNPreparedWin32 *win,const char *name) {
    uint64_t target=0;
    assert(!jn_prepared_win32_resolve_import(win,"kernel32.dll",name,&target));
    assert(target);return target;
}
static uint64_t ask(JNPreparedBackend *backend,JNPreparedCPU *cpu,uint64_t target,int handled,int query,unsigned value) {
    JNPreparedCPU expected=*cpu;
    if(handled && query)expected.reg[0]=value;
    uint8_t *error=jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);assert(error);
    const uint32_t saved=0x87654321;memcpy(error,&saved,4);
    assert(!!backend->invoke(backend->context,cpu,target)==handled);
    assert(!memcmp(&expected,cpu,sizeof(expected)));
    assert(!memcmp(error,&saved,4));checks++;if(!handled)rejections++;
    return cpu->reg[0];
}
int main(void) {
    JNPreparedWin32 *win[2];JNPreparedBackend backend[2];JNPreparedSession *sessions[2];
    for(unsigned n=0;n<2;n++) {
        win[n]=jn_prepared_win32_create();assert(win[n]);
        assert(jn_prepared_win32_program(win[n],"fixture.exe"));
        assert(jn_prepared_win32_configure_ansi_code_page(win[n],1252));
        assert(jn_prepared_win32_configure_command_line(win[n],"fixture.exe --raw ASCII"));
        assert(!jn_prepared_win32_configure_module_path(win[n],"C:\\caf\xe9\\fixture.exe"));
        assert(jn_prepared_win32_configure_module_path(win[n],"C:\\fixture.exe"));
        backend[n]=jn_prepared_win32_backend(win[n]);int status;
        sessions[n]=jn_prepared_session_create(jn_prepared_original,1,&backend[n],&status);
        assert(sessions[n] && !status);
    }
    uint64_t query=gate(win[0],"AreFileApisANSI"),ansi=gate(win[0],"SetFileApisToANSI"),oem=gate(win[0],"SetFileApisToOEM");
    assert(gate(win[0],"GetACP")==JN_PREPARED_KERNEL32_BASE+0x1480);
    assert(gate(win[0],"GetModuleFileNameW")==JN_PREPARED_KERNEL32_BASE+0x15a0);
    JNPreparedCPU *cpu=&sessions[0]->cpu,*other=&sessions[1]->cpu;
    ask(&backend[0],cpu,query,1,1,1);ask(&backend[1],other,query,1,1,1);
    /* No-argument services ignore arbitrary argument-register values. */
    const uint64_t patterns[]={0,UINT64_MAX,UINT64_C(0x123456789abcdef0)};
    for(unsigned p=0;p<3;p++)for(unsigned i=0;i<32;i++) {
        for(unsigned r=0;r<16;r++)if(r!=4)cpu->reg[r]=patterns[p]+r;
        memset(cpu->xmm,0x5a,sizeof(cpu->xmm));cpu->flags=0x246;
        ask(&backend[0],cpu,oem,1,0,0);ask(&backend[0],cpu,query,1,1,0);
        ask(&backend[1],other,query,1,1,1);
        ask(&backend[0],cpu,ansi,1,0,0);ask(&backend[0],cpu,query,1,1,1);
    }
    /* GetProcAddress reads the real builtin export names and returns callable gates. */
    const char *names[]={"AreFileApisANSI","SetFileApisToANSI","SetFileApisToOEM"};
    const uint64_t targets[]={query,ansi,oem};
    uint64_t text=JN_PREPARED_STACK_BASE+256;
    for(unsigned i=0;i<3;i++) {
        uint8_t *out=jn_prepared_memory(cpu,text,64,1);assert(out);strcpy((char *)out,names[i]);
        cpu->reg[1]=JN_PREPARED_KERNEL32_BASE;cpu->reg[2]=text;
        assert(backend[0].invoke(backend[0].context,cpu,gate(win[0],"GetProcAddress")) && cpu->reg[0]==targets[i]);checks++;
    }
    JNPreparedWorkerServices services;assert(jn_prepared_win32_worker_services(win[0],&services));
    JNPreparedCallback callback={jn_prepared_entry,{0}};int status;
    JNPreparedSession *worker=jn_prepared_worker_create_with_services(sessions[0],&callback,&services,&status);assert(worker && !status);
    assert(services.backend.accepts(services.backend.context,query));
    ask(&services.backend,&worker->cpu,oem,1,0,0);ask(&backend[0],cpu,query,1,1,0);
    ask(&backend[0],cpu,ansi,1,0,0);ask(&services.backend,&worker->cpu,query,1,1,1);
    ask(&backend[0],other,oem,0,0,0);ask(&services.backend,other,oem,0,0,0);
    ask(&backend[0],cpu,query,1,1,1);ask(&backend[1],other,query,1,1,1);
    /* The selector is shared; each thread's LastError remains its own value. */
    uint8_t *main_error=jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);
    uint8_t *worker_error=jn_prepared_memory(&worker->cpu,worker->cpu.gs_base+0x68,4,1);
    assert(main_error && worker_error && main_error!=worker_error);
    uint32_t main_saved=0x12345678,worker_saved=0x76543210;
    memcpy(main_error,&main_saved,4);memcpy(worker_error,&worker_saved,4);
    assert(services.backend.invoke(services.backend.context,&worker->cpu,oem));
    assert(backend[0].invoke(backend[0].context,cpu,query) && !cpu->reg[0]);
    assert(backend[0].invoke(backend[0].context,cpu,ansi));
    assert(services.backend.invoke(services.backend.context,&worker->cpu,query) && worker->cpu.reg[0]==1);
    assert(!memcmp(main_error,&main_saved,4) && !memcmp(worker_error,&worker_saved,4));checks+=4;
    /* Mode selects filenames only, not ACP or the raw process command line. */
    for(unsigned mode=0;mode<2;mode++) {
        ask(&backend[0],cpu,mode ? oem:ansi,1,0,0);
        ask(&backend[0],cpu,gate(win[0],"GetACP"),1,1,1252);
        uint64_t buffer=JN_PREPARED_STACK_BASE+1024;
        for(unsigned wide=0;wide<2;wide++) {
            uint8_t *bytes=jn_prepared_memory(cpu,buffer,64,1);assert(bytes);memset(bytes,0x5a,64);
            cpu->reg[1]=0;cpu->reg[2]=buffer;cpu->reg[8]=64;
            assert(backend[0].invoke(backend[0].context,cpu,gate(win[0],wide ? "GetModuleFileNameW":"GetModuleFileNameA")) && cpu->reg[0]==14);
            const char *path="C:\\fixture.exe";
            for(unsigned i=0;i<15;i++) {
                assert(bytes[i*(wide ? 2:1)]==(uint8_t)path[i]);
                if(wide)assert(!bytes[i*2+1]);
            }
            checks++;
        }
        assert(backend[0].invoke(backend[0].context,cpu,gate(win[0],"GetCommandLineA")));
        const char *raw=(const char *)jn_prepared_memory(cpu,cpu->reg[0],24,0);assert(raw && !strcmp(raw,"fixture.exe --raw ASCII"));checks++;
    }
    jn_prepared_session_cancel(worker);assert(!jn_prepared_session_release(worker));
    for(unsigned n=0;n<2;n++) { jn_prepared_session_destroy(sessions[n]);jn_prepared_win32_destroy(win[n]); }
    /* ANSI is known Windows startup state even before a code-page profile. */
    JNPreparedWin32 *fresh=jn_prepared_win32_create();assert(fresh);JNPreparedBackend b=jn_prepared_win32_backend(fresh);
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,1,&b,&status);assert(s && !status);
    ask(&b,&s->cpu,query,1,1,1);ask(&b,&s->cpu,oem,1,0,0);ask(&b,&s->cpu,query,1,1,0);
    ask(&b,&s->cpu,gate(fresh,"GetACP"),0,0,0);
    uint64_t absent=0;assert(jn_prepared_win32_resolve_import(fresh,"kernel32.dll","CreateThread",&absent)!=JN_PREPARED_OK);rejections++;
    jn_prepared_session_destroy(s);jn_prepared_win32_destroy(fresh);
    printf("{\"checks\":%u,\"rejections\":%u,\"ownedInputsOnly\":true,\"processAndWorkerState\":true,\"gameExecuted\":false,\"phoneRun\":false}\n",checks,rejections);
}
