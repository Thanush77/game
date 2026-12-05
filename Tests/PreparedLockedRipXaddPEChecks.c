/* Full owned Windows executable through the production guarded runtime. */
#include "../jsnow/Windows/PreparedPE.c"
#include <assert.h>
#include <stdio.h>
static JNPreparedSession *make(void) {
    int status;JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&status);
    assert(s && !status);return s;
}
static JNPreparedResult finish(JNPreparedSession *s) {
    JNPreparedResult r={0};unsigned slices=0;int status;
    do { status=jn_prepared_session_step(s,7,&r);assert(++slices<1000); }while(status==JN_PREPARED_BUDGET);
    assert(!r.interpreter_instructions);return r;
}
int main(void) {
    JNPreparedSession *s=make();JNPreparedResult r=finish(s);
    assert(!r.status && r.exited && !r.exit_code);assert(!jn_prepared_session_release(s));
    for(unsigned mode=0;mode<4;mode++) {
        s=make();uint32_t old;
        if(mode<2)assert(!jn_prepared_protect_memory(&s->cpu,RIP_VALUE,4,mode+1,&old));
        else if(mode==2) {
            assert(!jn_prepared_protect_memory(&s->cpu,RIP_XADD,8,0x40,&old));
            uint8_t *p=jn_prepared_memory(&s->cpu,RIP_XADD,8,1);assert(p);p[7]^=1;
            uint32_t ignored;assert(!jn_prepared_protect_memory(&s->cpu,RIP_XADD,8,old,&ignored));
        } else assert(!jn_prepared_protect_memory(&s->cpu,RIP_XADD,8,4,&old));
        r=finish(s);assert(r.status==(mode==2?JN_PREPARED_CODE_CHANGED:JN_PREPARED_ACCESS));
        if(mode<3)assert(r.stop_address==RIP_XADD);
        assert(!r.exited && !r.worker_returned);
        if(mode<2) { uint32_t ignored;assert(!jn_prepared_protect_memory(&s->cpu,RIP_VALUE,4,old,&ignored)); }
        uint8_t *p=jn_prepared_memory(&s->cpu,RIP_VALUE,4,0);uint32_t value;assert(p);memcpy(&value,p,4);assert(value==7);
        assert(!jn_prepared_session_release(s));
    }
    puts("{\"originalOwnedWindowsExecutableExitedCorrectly\":true,\"readOnlyNoAccessStaleAndNoExecuteRejectBeforeMutation\":true}");
}
