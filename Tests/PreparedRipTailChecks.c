/* Owned generated RIP-relative tail jump, actual API and rejected targets. */
#include "../jsnow/Windows/PreparedPE.c"
#include "PreparedWin32.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
extern const JNPreparedRelocatedImageProgram jn_owned_relocated_relocated_program;
static unsigned queries;
static uint8_t *memory(void *p,uint64_t a,size_t n,int w) {
    JNPreparedBackend *real=p;return real->memory(real->context,a,n,w);
}
static int accepts(void *p,uint64_t t) {
    JNPreparedBackend *real=p;return real->accepts(real->context,t);
}
static int invoke(void *p,JNPreparedCPU *cpu,uint64_t t) {
    JNPreparedBackend *real=p;assert(t==UINT64_C(0x760010d0));queries++;
    return real->invoke(real->context,cpu,t);
}
int main(int argc,char **argv) {
    assert(argc==2);unsigned mode=(unsigned)strtoul(argv[1],NULL,10);assert(mode<10);
    JNPreparedWin32 *win=jn_prepared_win32_create();assert(win);
    JNPreparedBackend real=jn_prepared_win32_backend(win),backend={&real,memory,accepts,invoke};
    int error;JNPreparedSession *s=jn_prepared_session_create_for_images(jn_prepared_original,jn_prepared_original_size,&backend,&error);
    assert(s && !error);const JNPreparedRelocatedImageProgram *p=&jn_owned_relocated_relocated_program;
    uint64_t base=p->program->base,code=base+0x4000,cell=base+(mode==8 ? 0x4080:0x2240);uint32_t old;
    assert(!jn_prepared_relocated_image_map(s,p,p->program->original,p->program->original_bytes));
    assert(!jn_prepared_images_link(s,jn_prepared_win32_resolve_import,win));
    if(mode==9) {
        uint8_t *slot=jn_prepared_memory(&s->cpu,cell,8,1);assert(slot);
        uint64_t invalid=UINT64_C(0x76001001);memcpy(slot,&invalid,8);
    }
    if(mode==2) {
        assert(!jn_prepared_protect_memory(&s->cpu,code,7,0x40,&old));
        uint8_t *at=jn_prepared_memory(&s->cpu,code,7,1);assert(at);at[3]^=1;
    }
    if(mode==3)assert(!jn_prepared_protect_memory(&s->cpu,code,7,2,&old));
    if(mode==5 || mode==6) {
        /* Change the selected state only at the tail boundary. The pointer
         * page also holds the earlier DllMain CALL's independent data cell. */
        assert(!jn_prepared_images_initialize(s));JNPreparedResult step={0};unsigned n=0;
        while(s->cpu.ip!=code) { assert(jn_prepared_session_step(s,1,&step)==JN_PREPARED_BUDGET);assert(++n<100); }
        if(mode==5)assert(!jn_prepared_protect_memory(&s->cpu,cell,8,1,&old));
        else {
            uint8_t *frame=jn_prepared_memory(&s->cpu,s->cpu.reg[4],8,1);assert(frame);
            uint64_t invalid=UINT64_C(0x12345678);memcpy(frame,&invalid,8);
        }
    } else assert(!jn_prepared_images_initialize(s));
    JNPreparedResult result={0};int status;unsigned slices=0;
    do {status=jn_prepared_session_step(s,100,&result);assert(++slices<20);}
    while(status==JN_PREPARED_BUDGET && !result.exited);
    int expected=mode==0 || mode==4 || mode==7 || mode==9 ? JN_PREPARED_CONTROL:
        mode==2 ? JN_PREPARED_CODE_CHANGED:mode==3 || mode==5 ? JN_PREPARED_ACCESS:
        mode==6 ? JN_PREPARED_ABI:JN_PREPARED_OK;
    assert(status==expected && !result.interpreter_instructions);
    int success=mode==1 || mode==8;
    assert(queries==(success ? 2:0));assert(result.api_calls==(success ? 3:0));
    if(success) {
        assert(result.exited && !result.exit_code);uint32_t value;
        const uint8_t *at=jn_prepared_memory(&s->cpu,base+0x2280,4,0);assert(at);memcpy(&value,at,4);
        assert(value==jn_prepared_process_id(&s->cpu));
    } else {
        assert(!result.exited);
        if(mode==0)assert(result.stop_target==code);
        if(mode==2 || mode==3 || mode==4 || mode==6 || mode==7 || mode==9)assert(result.stop_address==code);
        if(mode==4 || mode==9)assert(result.stop_target==UINT64_C(0x76001001));
        /* Existing checked-memory failure reports ACCESS at the instruction,
         * without a target value, since no jump target could be read. */
        if(mode==5)assert(result.stop_address==code && !result.stop_target);
        if(mode==6)assert(result.stop_target==UINT64_C(0x12345678));
        if(mode==7)assert(result.stop_target==code+0x80);
    }
    printf("{\"mode\":%u,\"status\":%d,\"actualQueries\":%u,\"nativeUnits\":%llu,\"apiCalls\":%llu,\"exited\":%u}\n",mode,status,queries,(unsigned long long)result.native_instructions,(unsigned long long)result.api_calls,result.exited);
    jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);return 0;
}
