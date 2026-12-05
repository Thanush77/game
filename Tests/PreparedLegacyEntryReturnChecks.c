#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
int main(void) {
    JNPreparedWin32 *win=jn_prepared_win32_create();assert(win);
    JNPreparedBackend backend=jn_prepared_win32_backend(win);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(s && !status);
    JNPreparedResult r;
    do { status=jn_prepared_session_step(s,32,&r); }while(status==JN_PREPARED_BUDGET);
    if(status)fprintf(stderr,"legacy status=%d ip=%llx target=%llx\n",status,(unsigned long long)s->cpu.ip,(unsigned long long)r.stop_target);
    assert(!status && r.exited && r.exit_code==37 && !r.interpreter_instructions);
    uint64_t values[9];uint8_t *record=jn_prepared_memory(&s->cpu,ROOT_RECORD,sizeof(values),0);assert(record);memcpy(values,record,sizeof(values));
    assert(values[3]==1 && values[5]==s->context.process_id && values[6]==s->context.thread_id && !values[8]);
#if JN_STATIC_TLS
    assert(r.tls_callbacks_completed==1);
#else
    assert(!r.tls_callbacks_completed);
#endif
    assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);
    puts("{\"legacyRootHomeAreaReturnAndTLSRestoration\":true,\"gameplay\":false}");return 0;
}
