#include "PreparedWin32.h"
#include "PreparedAddressSpace.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
int main(void) {
    JNPreparedWin32 *windows=jn_prepared_win32_create();assert(windows);
    assert(jn_prepared_win32_program(windows,"entry-homes.exe"));
    JNPreparedBackend backend=jn_prepared_win32_backend(windows);int status;
    JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(session);
    JNPreparedGuestSnapshot initial;assert(jn_prepared_session_inspect(session,&initial));
    assert((initial.reg[4]&15)==8);
    JNPreparedResult result={0};unsigned slices=0;
    do { status=jn_prepared_session_step(session,7,&result);assert(++slices<4096); }while(status==JN_PREPARED_BUDGET);
    if(status==0) {
        const uint64_t expected[4]={11,22,33,44};
        assert(result.exited && !result.exit_code && result.output_bytes==sizeof(expected));
        assert(!memcmp(result.output,expected,sizeof(expected)));
    }
    assert(!result.interpreter_instructions);
    printf("{\"status\":%d,\"exited\":%u,\"exitCode\":%u,\"initialRSP\":\"0x%llx\",\"outputBytes\":%zu,\"stopAddress\":\"0x%llx\"}\n",
        status,result.exited,result.exit_code,(unsigned long long)initial.reg[4],result.output_bytes,(unsigned long long)result.stop_address);
    jn_prepared_session_destroy(session);jn_prepared_win32_destroy(windows);return 0;
}
