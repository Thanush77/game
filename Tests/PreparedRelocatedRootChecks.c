/* Execute an owned DLL's real indirect call after data-only placement. */
#include "../jsnow/Windows/PreparedPE.c"
#include "PreparedWin32.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>

extern const JNPreparedImageProgram jn_owned_relocated_program;
extern const JNPreparedRelocatedImageProgram jn_owned_relocated_relocated_program;

int main(int argc,char **argv) {
    assert(argc==2);unsigned mode=(unsigned)strtoul(argv[1],NULL,10);assert(mode<=4);
    JNPreparedWin32 *owner=jn_prepared_win32_create();assert(owner);
    JNPreparedBackend backend=jn_prepared_win32_backend(owner);int error;
    JNPreparedSession *s=jn_prepared_session_create_for_images(jn_prepared_original,jn_prepared_original_size,&backend,&error);
    assert(s && !error);
    const JNPreparedImageProgram *p=&jn_owned_relocated_program;
    const JNPreparedRelocatedImageProgram *r=&jn_owned_relocated_relocated_program;
    assert(p->base==UINT64_C(0x190000000) && r->record_count==1);
    assert(r->records[0].before==UINT64_C(0x180004000));
    assert(r->records[0].after==UINT64_C(0x190004000));
    assert(!jn_prepared_relocated_image_map(s,r,p->original,p->original_bytes));
    uint64_t pointer=0;const uint8_t *cell=jn_prepared_memory(&s->cpu,p->base+0x2200,8,0);
    assert(cell);memcpy(&pointer,cell,8);assert(pointer==p->base+0x4000);
    assert(!jn_prepared_images_link(s,jn_prepared_win32_resolve_import,owner));
    uint32_t old=0;
    if(mode==2 || mode==4) {
        assert(!jn_prepared_protect_memory(&s->cpu,p->base+0x4000,6,0x40,&old));
        uint8_t *code=jn_prepared_memory(&s->cpu,p->base+0x4000,6,1);assert(code);
        uint8_t value=code[1];if(mode==2)value^=1;memcpy(code+1,&value,1);
    }
    if(mode==3)assert(!jn_prepared_protect_memory(&s->cpu,p->base+0x4000,6,2,&old));
    assert(!jn_prepared_images_initialize(s));
    JNPreparedResult result={0};unsigned slices=0;int status;
    do { status=jn_prepared_session_step(s,10,&result);assert(++slices<200); }
    while(status==JN_PREPARED_BUDGET && !result.exited);
    int expected=mode==0 ? JN_PREPARED_CONTROL:mode==2 ? JN_PREPARED_CODE_CHANGED:
        mode==3 ? JN_PREPARED_ACCESS:JN_PREPARED_OK;
    assert(status==expected && !result.interpreter_instructions);
    unsigned success=mode==1 || mode==4;
    assert(result.exited==success && (!success || result.exit_code==0));
    if(mode==0)assert(result.stop_address==p->base+0x1004 && result.stop_target==p->base+0x4000);
    if(mode==2 || mode==3)assert(result.stop_address==p->base+0x4000 && result.native_instructions>0);
    JNPreparedLoaderState loader={0};assert(!jn_prepared_images_loader_state(s,&loader));
    assert(loader.initialized==success);
    printf("{\"mode\":%u,\"status\":%d,\"loaderInitialized\":%u,\"exited\":%u,\"nativeUnits\":%llu,\"actualRelocatedPointer\":\"0x%llx\",\"originalGameExecuted\":false}\n",
        mode,status,loader.initialized,result.exited,(unsigned long long)result.native_instructions,(unsigned long long)pointer);
    jn_prepared_session_destroy(s);jn_prepared_win32_destroy(owner);return 0;
}
