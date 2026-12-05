#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc,char **argv) {
    assert(argc==2);unsigned mode=(unsigned)strtoul(argv[1],NULL,10);assert(mode<=4);
    JNPreparedWin32 *owner=jn_prepared_win32_create();assert(owner);
    JNPreparedBackend backend=jn_prepared_win32_backend(owner);int error=0;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&error);assert(s&&!error);
    uint32_t old=0;
    if(mode==2)assert(!jn_prepared_protect_memory(&s->cpu,OBSERVED_TARGET,1,2,&old));
    if(mode==3 || mode==4) {
        assert(!jn_prepared_protect_memory(&s->cpu,OBSERVED_TARGET,1,0x40,&old));
        uint8_t *p=jn_prepared_memory(&s->cpu,OBSERVED_TARGET,1,1);assert(p);
        uint8_t value=*p;if(mode==3)value^=1;memcpy(p,&value,1);
    }
    JNPreparedResult result={0};unsigned slices=0;int status;
    do {status=jn_prepared_session_step(s,5,&result);assert(++slices<100);}
    while(status==JN_PREPARED_BUDGET&&!result.exited);
    unsigned succeeds=mode==1 || mode==4;
    int expected=mode==0?JN_PREPARED_CONTROL:succeeds?JN_PREPARED_OK:mode==2?JN_PREPARED_ACCESS:JN_PREPARED_CODE_CHANGED;
    assert(status==expected&&!result.interpreter_instructions);
    assert(result.exited==succeeds && (!succeeds || !result.exit_code));
    if(mode==0)assert(result.stop_target==OBSERVED_TARGET && s->cpu.ip==INDIRECT_CALLER);
    printf("{\"mode\":%u,\"status\":%d,\"exited\":%u,\"native\":%llu,\"interpreted\":%llu,\"target\":\"0x%llx\",\"gameExecuted\":false}\n",
        mode,status,result.exited,(unsigned long long)result.native_instructions,(unsigned long long)result.interpreter_instructions,(unsigned long long)result.stop_target);
    jn_prepared_session_destroy(s);jn_prepared_win32_destroy(owner);return 0;
}
