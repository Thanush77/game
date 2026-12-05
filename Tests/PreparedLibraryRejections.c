#include "PreparedPE.h"
#include <assert.h>
#include <stdio.h>
int main(void) {
    int status;
    assert(!jn_prepared_library_image_create(jn_prepared_original,jn_prepared_original_size,NULL,&status));
#if LIBRARY_HAS_TLS
    assert(status==JN_PREPARED_UNSUPPORTED);
    assert(!jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&status) && status==JN_PREPARED_INPUT);
#else
    assert(status==JN_PREPARED_INPUT);
    JNPreparedSession *exe=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&status);
    assert(exe && !status);assert(!jn_prepared_session_release(exe));
#endif
    puts("{\"imageRoleOrTLSRejected\":true,\"gameplay\":false}");return 0;
}
