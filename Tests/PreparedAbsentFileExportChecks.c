#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>

static JNPreparedSession *make(JNPreparedWin32 **win) {
    *win=jn_prepared_win32_create();assert(*win);
    JNPreparedBackend backend=jn_prepared_win32_backend(*win);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,
        jn_prepared_original_size,&backend,&status);assert(s && !status);return s;
}
static uint32_t *error_slot(JNPreparedSession *s) {
    uint8_t *p=jn_prepared_memory(&s->cpu,s->cpu.gs_base+0x68,4,1);assert(p);
    return (uint32_t *)p;
}
static void request(JNPreparedSession *s,const char *name) {
    uint64_t address=JN_PREPARED_STACK_BASE+512;
    uint8_t *out=jn_prepared_memory(&s->cpu,address,128,1);assert(out);
    memset(out,0,128);memcpy(out,name,strlen(name)+1);
    s->cpu.reg[0]=UINT64_C(0xfeedface12345678);
    s->cpu.reg[1]=JN_PREPARED_KERNEL32_BASE;s->cpu.reg[2]=address;
}
int main(void) {
    JNPreparedWin32 *win;JNPreparedSession *s=make(&win);
    JNPreparedResult result={0};int status;
    do { status=jn_prepared_session_step(s,1000,&result); }
    while(status==JN_PREPARED_BUDGET);
    assert(!status && result.exited && !result.exit_code);
    assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);

    s=make(&win);uint64_t token=0;
    assert(!jn_prepared_win32_resolve_import(win,"kernel32.dll","GetProcAddress",&token));
    const char *absent[]={"GetFileInformationByHandleExW","SetFileInformationByHandleW"};
    for(unsigned i=0;i<2;i++) {
        request(s,absent[i]);*error_slot(s)=0x4321;
        JNPreparedCPU before=s->cpu;
        assert(invoke(win,&s->cpu,token) && !s->cpu.reg[0] && *error_slot(s)==127);
        s->cpu.reg[0]=before.reg[0];assert(!memcmp(&s->cpu,&before,sizeof(before)));
    }
    /* Real-but-unimplemented APIs are not turned into absent features. */
    const char *unsupported[]={"GetFileInformationByHandleEx","SetFileInformationByHandle",
        "GetFileInformationByHandleExA","getfileinformationbyhandleexw",
        "SetFileInformationByHandleWA","CreateThread","JsnowUnimplementedFeature"};
    for(unsigned i=0;i<sizeof(unsupported)/sizeof(unsupported[0]);i++) {
        request(s,unsupported[i]);*error_slot(s)=0x4321;
        JNPreparedCPU before=s->cpu;assert(!invoke(win,&s->cpu,token));
        assert(!memcmp(&s->cpu,&before,sizeof(before)) && *error_slot(s)==0x4321);
    }
    request(s,absent[0]);s->cpu.reg[1]=JN_PREPARED_KERNEL32_BASE+1;
    JNPreparedCPU before=s->cpu;assert(!invoke(win,&s->cpu,token));
    assert(!memcmp(&s->cpu,&before,sizeof(before)));
    request(s,absent[0]);s->cpu.reg[2]=1;
    before=s->cpu;assert(!invoke(win,&s->cpu,token));assert(!memcmp(&s->cpu,&before,sizeof(before)));
    request(s,absent[0]);s->cpu.reg[2]=UINT64_MAX;
    before=s->cpu;assert(!invoke(win,&s->cpu,token));assert(!memcmp(&s->cpu,&before,sizeof(before)));
    request(s,absent[0]);uint64_t gs=s->cpu.gs_base;s->cpu.gs_base=UINT64_C(0xdead0000);
    before=s->cpu;assert(!invoke(win,&s->cpu,token));assert(!memcmp(&s->cpu,&before,sizeof(before)));
    s->cpu.gs_base=gs;assert(*error_slot(s)==0x4321);
    request(s,absent[0]);uint32_t old=0;
    assert(!jn_prepared_protect_memory(&s->cpu,gs,4096,2,&old)); /* PAGE_READONLY */
    before=s->cpu;assert(!invoke(win,&s->cpu,token));assert(!memcmp(&s->cpu,&before,sizeof(before)));
    assert(!jn_prepared_protect_memory(&s->cpu,gs,4096,old,&old));
    assert(*error_slot(s)==0x4321);
    assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);
    puts("{\"sdkProgramExitedNormally\":true,\"exactAbsentNames\":2,\"unsupportedNamesRetained\":7,\"invalidRequestRejections\":5,\"registersFlagsAndOtherStatePreserved\":true,\"fileInformationBodiesImplemented\":false,\"gameplay\":false}");
}
