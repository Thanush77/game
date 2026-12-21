/* Original-library initialization investigation in an owned process, not GTA.
 * No unknown API reports success. All native code retains the normal guards. */
#include "../../jsnow/Windows/PreparedPE.c"
#include "PreparedWin32.h"
#include "DiagnosticImports.h"
#include <assert.h>
#include <stdio.h>
#include <time.h>
#ifndef JN_ORIGINAL_PROGRAM
#error Select the actual prepared immutable original library descriptor
#endif
#ifndef JN_DIAGNOSTIC_MODERN_CRITICAL
#define JN_DIAGNOSTIC_MODERN_CRITICAL 0
#endif
#ifndef JN_DIAGNOSTIC_PRIMARY_FLS
#define JN_DIAGNOSTIC_PRIMARY_FLS 0
#endif
#ifndef JN_DIAGNOSTIC_OWNED_COMMAND_LINE
#define JN_DIAGNOSTIC_OWNED_COMMAND_LINE 0
#endif
#ifndef JN_DIAGNOSTIC_OWNED_LOCALE
#define JN_DIAGNOSTIC_OWNED_LOCALE 0
#endif
#ifndef JN_DIAGNOSTIC_OWNED_MODULE_PATH
#define JN_DIAGNOSTIC_OWNED_MODULE_PATH 0
#endif
#ifndef JN_DIAGNOSTIC_MAC_REFERENCE_CPU
#define JN_DIAGNOSTIC_MAC_REFERENCE_CPU 0
#endif
#if JN_DIAGNOSTIC_MAC_REFERENCE_CPU
#include "reference-profile.h"
#endif
extern const JNPreparedImageProgram JN_ORIGINAL_PROGRAM;
static double now(void) { struct timespec t;assert(!clock_gettime(CLOCK_MONOTONIC,&t));return t.tv_sec+t.tv_nsec/1e9; }
int main(void) {
    JNPreparedWin32 *win=jn_prepared_win32_create();assert(win);
    const uint16_t empty_environment[]={0,0};
    assert(jn_prepared_win32_configure_environment(win,empty_environment,2));
    assert(jn_prepared_win32_configure_ansi_code_page(win,1252));
    if(JN_DIAGNOSTIC_MODERN_CRITICAL)
        assert(jn_prepared_win32_configure_modern_critical_sections(win));
    if(JN_DIAGNOSTIC_PRIMARY_FLS)
        assert(jn_prepared_win32_configure_primary_fls(win));
    /* This is the owned diagnostic's selected command line, not GTA's. */
    if(JN_DIAGNOSTIC_OWNED_COMMAND_LINE)
        assert(jn_prepared_win32_configure_command_line(win,"\"C:\\JSNOW\\observer-root.exe\""));
    /* Explicit locale of this owned diagnostic; no GTA preference is inferred. */
    if(JN_DIAGNOSTIC_OWNED_LOCALE)
        assert(jn_prepared_win32_configure_locales(win,"en-US","en-US"));
    if(JN_DIAGNOSTIC_OWNED_MODULE_PATH) {
        assert(jn_prepared_win32_program(win,"observer-root.exe"));
        assert(jn_prepared_win32_configure_module_path(win,"C:\\JSNOW\\observer-root.exe"));
    }
    JNPreparedBackend native=jn_prepared_win32_backend(win);
    JNDiagnosticImports *observer=calloc(1,sizeof(*observer));assert(observer);
    assert(jn_diagnostic_imports_initialize(observer,&native,jn_prepared_win32_resolve_import,win));
    JNPreparedBackend backend=jn_diagnostic_imports_backend(observer);int creation;
    JNPreparedSession *s=jn_prepared_session_create_for_images(jn_prepared_original,jn_prepared_original_size,&backend,&creation);
    assert(s && !creation);
    if(JN_DIAGNOSTIC_MAC_REFERENCE_CPU) {
#if JN_DIAGNOSTIC_MAC_REFERENCE_CPU
        assert(jn_prepared_session_configure_cpu(s,&reference_profile)==JN_PREPARED_OK);
#endif
    }
    const JNPreparedImageProgram *program=&JN_ORIGINAL_PROGRAM;
    int mapped=jn_prepared_image_map(s,program,program->original,program->original_bytes);
    int linked=mapped ? -1:jn_prepared_images_link(s,jn_diagnostic_imports_resolve,observer);
    int scheduled=linked ? -1:jn_prepared_images_initialize(s);
    JNPreparedResult result={0};double started=now();unsigned slices=0;int status=scheduled;
    if(!scheduled) {
        while(result.native_instructions<1000000 && now()-started<10.0) {
            status=jn_prepared_session_step(s,1000,&result);slices++;
            if(status!=JN_PREPARED_BUDGET || result.exited)break;
        }
    }
    JNPreparedGuestSnapshot snapshot={0};assert(jn_prepared_session_inspect(s,&snapshot));
    JNPreparedLoaderState loader={0};assert(!jn_prepared_images_loader_state(s,&loader));
    printf("{\"ownedRootNotOriginalGTA\":true,\"diagnosticModernCriticalProfile\":%u,\"originalDLLBase\":\"0x%llx\",\"mapped\":%d,\"linked\":%d,\"scheduled\":%d,\"status\":%d,\"nativeBudgetUnits\":%llu,\"apiCalls\":%llu,\"slices\":%u,\"wallSeconds\":%.9f,\"stopAddress\":\"0x%llx\",\"stopTarget\":\"0x%llx\",\"resumeAddress\":\"0x%llx\",\"exited\":%u,\"loaderInitialized\":%u,\"attachedMask\":%u,\"pendingEvents\":%u,\"registers\":[",
        (unsigned)JN_DIAGNOSTIC_MODERN_CRITICAL,(unsigned long long)program->base,mapped,linked,scheduled,status,(unsigned long long)result.native_instructions,
        (unsigned long long)result.api_calls,slices,now()-started,(unsigned long long)result.stop_address,(unsigned long long)result.stop_target,
        (unsigned long long)snapshot.ip,result.exited,loader.initialized,loader.attached_mask,loader.pending_events);
    for(unsigned i=0;i<16;i++)printf("%s\"0x%llx\"",i ? ",":"",(unsigned long long)snapshot.reg[i]);
    printf("],\"flags\":%u,\"observedInstructionBytes\":",snapshot.flags);
    const uint8_t *observed=jn_prepared_memory(&s->cpu,snapshot.ip,15,0);
    if(observed) { putchar('"');for(unsigned i=0;i<15;i++)printf("%02x",observed[i]);putchar('"'); }
    else fputs("null",stdout);
    fputs(",\"imports\":",stdout);jn_diagnostic_imports_json(observer,stdout);puts("}");
    jn_prepared_session_cancel(s);assert(!jn_prepared_session_release(s));
    jn_prepared_win32_destroy(win);free(observer);return 0;
}
