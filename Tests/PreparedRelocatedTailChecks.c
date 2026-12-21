/* Owned relocated DLL -> original-style JMP RAX -> actual checked API gate. */
#include "../jsnow/Windows/PreparedPE.c"
#include "PreparedWin32.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
extern const JNPreparedImageProgram jn_owned_relocated_program;
extern const JNPreparedRelocatedImageProgram jn_owned_relocated_relocated_program;
static unsigned process_queries;
static uint8_t *forward_memory(void *context,uint64_t at,size_t bytes,int write) {
    JNPreparedBackend *real=context;return real->memory(real->context,at,bytes,write);
}
static int forward_accepts(void *context,uint64_t target) {
    JNPreparedBackend *real=context;return real->accepts(real->context,target);
}
static int forward_invoke(void *context,JNPreparedCPU *cpu,uint64_t target) {
    JNPreparedBackend *real=context;
    assert(target==UINT64_C(0x760010d0));process_queries++;
    return real->invoke(real->context,cpu,target);
}
int main(int argc,char **argv) {
    assert(argc==2);unsigned mode=(unsigned)strtoul(argv[1],NULL,10);assert(mode<5);
    JNPreparedWin32 *win=jn_prepared_win32_create();assert(win);
    JNPreparedBackend real=jn_prepared_win32_backend(win);
    JNPreparedBackend backend={&real,forward_memory,forward_accepts,forward_invoke};int error;
    JNPreparedSession *s=jn_prepared_session_create_for_images(jn_prepared_original,jn_prepared_original_size,&backend,&error);assert(s && !error);
    const JNPreparedRelocatedImageProgram *p=&jn_owned_relocated_relocated_program;
    assert(!jn_prepared_relocated_image_map(s,p,p->program->original,p->program->original_bytes));
    assert(!jn_prepared_images_link(s,jn_prepared_win32_resolve_import,win));
    uint64_t target=p->program->base+0x4000;uint32_t old;
    if(mode==2) {
        assert(!jn_prepared_protect_memory(&s->cpu,target,2,0x40,&old));
        uint8_t *code=jn_prepared_memory(&s->cpu,target,2,1);assert(code);code[1]^=1;
    }
    if(mode==3)assert(!jn_prepared_protect_memory(&s->cpu,target,2,2,&old));
    assert(!jn_prepared_images_initialize(s));JNPreparedResult result={0};int status;unsigned slices=0;
    do { status=jn_prepared_session_step(s,100,&result);assert(++slices<20); }
    while(status==JN_PREPARED_BUDGET && !result.exited);
    int expected=mode==0 || mode==4 ? JN_PREPARED_CONTROL:mode==2 ? JN_PREPARED_CODE_CHANGED:mode==3 ? JN_PREPARED_ACCESS:JN_PREPARED_OK;
    assert(status==expected && !result.interpreter_instructions);
    /* Two DLL notifications invoke the actual process query; the owned root
     * separately imports ExitProcess, which is a third accounted API call. */
    assert(process_queries==(mode==1 ? 2:0));
    assert(result.api_calls==(mode==1 ? 3:0));
    if(mode==1) {
        assert(result.exited && !result.exit_code);
        const uint8_t *record=jn_prepared_memory(&s->cpu,p->program->base+0x2280,4,0);assert(record);
        uint32_t observed;memcpy(&observed,record,4);assert(observed==jn_prepared_process_id(&s->cpu));
    } else {
        assert(!result.exited);
        if(mode==0)assert(result.stop_target==target && result.stop_address==p->program->base+0x100e);
        if(mode==2 || mode==3)assert(result.stop_address==target && result.native_instructions>=2);
        if(mode==4)assert(result.stop_address==target && result.stop_target==UINT64_C(0x76001001));
    }
    printf("{\"mode\":%u,\"status\":%d,\"nativeUnits\":%llu,\"apiCalls\":%llu,\"actualProcessQueries\":%u,\"exited\":%u,\"originalGameExecuted\":false}\n",mode,status,(unsigned long long)result.native_instructions,(unsigned long long)result.api_calls,process_queries,result.exited);
    jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);return 0;
}
