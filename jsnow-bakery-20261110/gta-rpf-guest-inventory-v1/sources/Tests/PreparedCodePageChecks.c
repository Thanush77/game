#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>

static uint8_t *ptr(JNPreparedSession *s,uint64_t address,size_t bytes,int write) {
    uint8_t *p=jn_prepared_memory(&s->cpu,address,bytes,write);assert(p);return p;
}
static uint32_t value(JNPreparedSession *s,uint64_t address) {
    uint32_t v;memcpy(&v,ptr(s,address,4,0),4);return v;
}
static uint64_t query(void) {
    for(unsigned i=0;i<KERNEL_EXPORT_COUNT;i++)if(!strcmp(kernel_exports[i].name,"IsValidCodePage"))
        return JN_PREPARED_KERNEL32_BASE+kernel_exports[i].rva;
    assert(0);return 0;
}
static JNPreparedSession *make(JNPreparedWin32 **owner,unsigned configured) {
    *owner=jn_prepared_win32_create();assert(*owner);
    if(configured)assert(jn_prepared_win32_configure_ansi_code_page(*owner,1252));
    JNPreparedBackend backend=jn_prepared_win32_backend(*owner);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(s&&!status);return s;
}
static void done(JNPreparedSession *s,JNPreparedWin32 *owner) { jn_prepared_session_destroy(s);jn_prepared_win32_destroy(owner); }
int main(void) {
    unsigned sdk=0,direct=0,rejected=0;uint64_t api=query();
    JNPreparedWin32 *owner;JNPreparedSession *s=make(&owner,1);
    JNPreparedResult result={0};int status;unsigned slices=0;
    do{status=jn_prepared_session_step(s,73,&result);assert(++slices<200);}while(status==JN_PREPARED_BUDGET&&!result.exited);
    assert(!status&&result.exited&&!result.exit_code&&!result.interpreter_instructions);
    assert(value(s,CODE_PAGE_SELECTED)==1252&&value(s,CODE_PAGE_IMPORTED)==1&&value(s,CODE_PAGE_RESOLVED)==1);
    assert(value(s,CODE_PAGE_BEFORE)==0x12345678&&value(s,CODE_PAGE_AFTER)==0x12345678&&value(s,CODE_PAGE_DONE)==1);sdk++;done(s,owner);
    s=make(&owner,1);assert(accepts(owner,api));
    const uint64_t patterns[]={0,UINT64_MAX,UINT64_C(0x1234567887654321)};
    for(unsigned i=0;i<3;i++) {
        for(unsigned r=0;r<16;r++)s->cpu.reg[r]=patterns[i];
        s->cpu.reg[1]=(patterns[i]&UINT64_C(0xffffffff00000000))|1252;
        memset(s->cpu.xmm,0x5a,sizeof(s->cpu.xmm));s->cpu.flags=0x246;
        uint32_t error=0x4321;memcpy(ptr(s,s->cpu.gs_base+0x68,4,1),&error,4);
        JNPreparedCPU expected=s->cpu;expected.reg[0]=1;
        assert(invoke(owner,&s->cpu,api)&&!memcmp(&expected,&s->cpu,sizeof(expected)));
        assert(value(s,s->cpu.gs_base+0x68)==error);direct++;
    }
    assert(!jn_prepared_win32_configure_ansi_code_page(owner,65001)&&owner->ansi_code_page==1252);rejected++;
    JNPreparedWorkerServices services;assert(jn_prepared_win32_worker_services(owner,&services));
    JNPreparedCallback callback={jn_prepared_entry,{0}};
    JNPreparedSession *worker=jn_prepared_worker_create_with_services(s,&callback,&services,&status);assert(worker&&!status);
    worker->cpu.reg[1]=UINT64_C(0xabcdef12000004e4);
    JNPreparedCPU expected=worker->cpu;expected.reg[0]=1;
    assert(services.backend.accepts(services.backend.context,api)&&services.backend.invoke(services.backend.context,&worker->cpu,api));
    assert(!memcmp(&expected,&worker->cpu,sizeof(expected)));direct++;
    const uint32_t unknown[]={0,1,437,65001,UINT32_MAX};
    for(unsigned i=0;i<5;i++) {
        s->cpu.reg[1]=unknown[i];JNPreparedCPU before=s->cpu;
        assert(!invoke(owner,&s->cpu,api)&&!memcmp(&before,&s->cpu,sizeof(before)));rejected++;
    }
    jn_prepared_session_cancel(worker);assert(!jn_prepared_session_release(worker));done(s,owner);
    s=make(&owner,0);s->cpu.reg[1]=1252;JNPreparedCPU before=s->cpu;
    assert(accepts(owner,api)&&!invoke(owner,&s->cpu,api)&&!memcmp(&before,&s->cpu,sizeof(before)));rejected++;
    assert(!jn_prepared_win32_configure_ansi_code_page(owner,65001)&&!owner->ansi_code_page);rejected++;
    before=s->cpu;assert(!invoke(owner,&s->cpu,api)&&!memcmp(&before,&s->cpu,sizeof(before)));rejected++;
    done(s,owner);
    s=make(&owner,1);JNPreparedWin32 *other;JNPreparedSession *foreign=make(&other,1);
    s->cpu.reg[0]=UINT64_MAX;s->cpu.reg[1]=1252;assert(invoke(owner,&s->cpu,api));
    before=foreign->cpu;assert(!invoke(owner,&foreign->cpu,api)&&!memcmp(&before,&foreign->cpu,sizeof(before)));rejected++;
    done(foreign,other);done(s,owner);
    printf("{\"sdkCases\":%u,\"directCases\":%u,\"rejectedCases\":%u,\"importedAndResolvedQuery\":true,\"sameProfileAsConversion\":true,\"unknownProfileStops\":true,\"actualGameRun\":false}\n",sdk,direct,rejected);
}
