#include "PreparedPE.h"
#include "PreparedWin32.h"
#include <assert.h>
#include <stdio.h>
int main(void) {
    for(unsigned profile=0;profile<2;profile++) {
        JNPreparedWin32 *w=jn_prepared_win32_create();assert(w);
        if(profile)assert(jn_prepared_win32_configure_modern_critical_sections(w));
        JNPreparedBackend b=jn_prepared_win32_backend(w);int error;
        JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&b,&error);
        assert(s&&!error);JNPreparedResult r={0};int status=0;unsigned slices=0;
        do { status=jn_prepared_session_step(s,127,&r);assert(!r.interpreter_instructions);slices++; }
        while((status==JN_PREPARED_OK||status==JN_PREPARED_BUDGET)&&!r.exited&&slices<100000);
        if(profile)assert(!status&&r.exited&&!r.exit_code&&r.native_instructions&&r.api_calls>193&&!jn_prepared_win32_critical_count(w));
        else assert(status==JN_PREPARED_UNSUPPORTED&&!r.exited&&!jn_prepared_win32_critical_count(w));
        jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(w);
    }
    puts("{\"separateBackendObject\":true,\"sdk193LockLifecycle\":true,\"defaultProfileStillRejectsSpin\":true,\"interpretedInstructions\":0,\"gameplay\":false}");
}
