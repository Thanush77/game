#include "../jsnow/Windows/PreparedPE.c"
#include "PreparedWin32.h"
#include "DiagnosticImports.h"
#include <assert.h>
#include <stdlib.h>
#include <string.h>
extern const JNPreparedImageProgram jn_observer_program;
static uint32_t word(JNPreparedSession *s,uint64_t address) {
    /* Single owner, between slices, actual core memory rather than a mock. */
    uint32_t result=0;const uint8_t *p=jn_prepared_memory(&s->cpu,address,4,0);
    assert(p);memcpy(&result,p,4);return result;
}
int main(void) {
    unsigned observed=0;
    for(unsigned active=0;active<2;active++) {
        JNPreparedWin32 *win=jn_prepared_win32_create();assert(win);
        JNPreparedBackend native=jn_prepared_win32_backend(win);
        JNDiagnosticImports *observer=calloc(1,sizeof(*observer));assert(observer);
        assert(jn_diagnostic_imports_initialize(observer,&native,jn_prepared_win32_resolve_import,win));
        uint64_t unchanged=0xfeed;char long_name[257];memset(long_name,'x',sizeof(long_name));long_name[256]=0;
        assert(jn_diagnostic_imports_resolve(observer,"missing-app.dll","Function",&unchanged)==JN_PREPARED_UNSUPPORTED);
        assert(jn_diagnostic_imports_resolve(observer,"kernel32.dll",long_name,&unchanged)==JN_PREPARED_INPUT);
        assert(jn_diagnostic_imports_resolve(observer,"kernel32.dll","bad\nname",&unchanged)==JN_PREPARED_INPUT);
        assert(jn_diagnostic_imports_resolve(observer,"kernel32.dll","GetCurrentProcessId",NULL)==JN_PREPARED_INPUT);
        assert(unchanged==0xfeed && !observer->binding_count && !observer->call_count);
        JNPreparedBackend backend=jn_diagnostic_imports_backend(observer);int status;
        JNPreparedSession *s=jn_prepared_session_create_for_images(jn_prepared_original,jn_prepared_original_size,&backend,&status);
        assert(s && !status);
        assert(!jn_prepared_image_map(s,&jn_observer_program,jn_observer_program.original,jn_observer_program.original_bytes));
        assert(jn_prepared_images_link(s,jn_prepared_win32_resolve_import,win)==JN_PREPARED_UNSUPPORTED);
        assert(!jn_prepared_images_link(s,jn_diagnostic_imports_resolve,observer));
        uint8_t *setting=jn_prepared_memory(&s->cpu,OBSERVER_RECORD,4,1);assert(setting);memcpy(setting,&active,4);
        assert(!jn_prepared_images_initialize(s));JNPreparedResult result={0};
        for(unsigned n=0;n<10000;n++) {
            status=jn_prepared_session_step(s,32,&result);
            if(status!=JN_PREPARED_BUDGET && (status || result.exited))break;
        }
        assert(word(s,OBSERVER_RECORD+4)!=0 && word(s,OBSERVER_RECORD+8)==1);
        assert(word(s,OBSERVER_RECORD+12)==0xaabbccdd && word(s,OBSERVER_RECORD+16)==0x11223344 && !word(s,OBSERVER_RECORD+20));
        if(active) {
            assert(status==JN_PREPARED_UNSUPPORTED && !result.exited && observer->unsupported_calls==1);
            const JNDiagnosticImportCall *c=observer->calls+observer->call_count-1;
            const JNDiagnosticImport *b=observer->bindings+c->binding;
            assert(!strcmp(b->name,"GetComputerNameA") && !b->supported && !c->handled);
            assert(c->registers_before[0]==c->rax_after && c->flags_before==c->flags_after);
            assert(result.stop_target==b->target);
            jn_prepared_session_cancel(s);observed++;
        }else assert(!status && result.exited && !result.exit_code && !observer->unsupported_calls);
        assert(!jn_prepared_session_release(s));jn_prepared_win32_destroy(win);free(observer);
    }
    printf("{\"strictLinkRejectsUnknown\":true,\"unusedTerminalImportNeverCalled\":true,\"actualDLLInitializerExecuted\":true,\"realKnownAPIExecuted\":true,\"unknownAPIStoppedBeforeOutputOrSuccess\":true,\"terminalCalls\":%u,\"gameplay\":false}\n",observed);
}
