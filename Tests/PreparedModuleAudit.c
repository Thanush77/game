#include "PreparedWin32.h"
#include "PreparedAddressSpace.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

/* Owned diagnostic, not a Windows loader oracle. It drives the real core and
 * reports the import-list shim's observable gaps without calling them success. */
const uint8_t jn_prepared_original[1]={42},jn_prepared_image[8192]={[4096]=0x90};
const size_t jn_prepared_original_size=1,jn_prepared_image_size=8192;
const uint64_t jn_prepared_base=UINT64_C(0x140000000),jn_prepared_entry=UINT64_C(0x140001000);
const uint32_t jn_prepared_guard_version=1;
const JNPreparedSection jn_prepared_sections[]={{0,4096,1},{4096,4096,5}};
const size_t jn_prepared_section_count=2;
const JNPreparedImport jn_prepared_imports[]={
    {64,1000,"kernel32.dll","GetModuleHandleW"},{72,1001,"kernel32.dll","GetProcAddress"},
    {80,1002,"kernel32.dll","GetCurrentProcessId"},{88,1003,"kernel32.dll","CreateSemaphoreExW"}};
const size_t jn_prepared_import_count=4;
const char jn_prepared_input_sha256[]="owned-module-audit-fixture";
const uint64_t jn_prepared_return_sites[1]={0},jn_prepared_code_targets[1]={0},jn_prepared_tls_callbacks[1]={0};
const size_t jn_prepared_return_site_count=0,jn_prepared_code_target_count=0,jn_prepared_tls_callback_count=0;
const JNPreparedResource jn_prepared_resources[1]={{0}};
const size_t jn_prepared_resource_count=0;
const uint32_t jn_prepared_tls_template=0,jn_prepared_tls_bytes=0,jn_prepared_tls_zeros=0,jn_prepared_tls_index=0;
static JNPreparedBackend backend;
static unsigned findings,conservative;
static uint64_t ask(JNPreparedCPU *cpu,unsigned id,uint64_t first,uint64_t second,int *handled) {
    cpu->reg[0]=0x1234;cpu->reg[1]=first;cpu->reg[2]=second;
    *handled=backend.invoke(backend.context,cpu,UINT64_C(0x7fff00000000)+1000+id);
    return cpu->reg[0];
}
static void wide(JNPreparedCPU *cpu,const char *name) {
    uint8_t *out=jn_prepared_memory(cpu,JN_PREPARED_STACK_BASE+256,256,1);assert(out);
    memset(out,0,256);for(size_t n=0;name[n];n++) { assert(n<127);out[n*2]=(uint8_t)name[n]; }
}
static void narrow(JNPreparedCPU *cpu,const char *name) {
    uint8_t *out=jn_prepared_memory(cpu,JN_PREPARED_STACK_BASE+512,256,1);assert(out);
    assert(strlen(name)<256);memcpy(out,name,strlen(name)+1);
}
int jn_prepared_execute(JNPreparedCPU *cpu) {
    const uint64_t w=JN_PREPARED_STACK_BASE+256,a=JN_PREPARED_STACK_BASE+512;
    int handled=0;assert(ask(cpu,0,0,0,&handled)==jn_prepared_base && handled);
    wide(cpu,"KERNEL32.DLL");uint64_t module=ask(cpu,0,w,0,&handled);assert(handled && module);
    narrow(cpu,"GetCurrentProcessId");uint64_t gate=ask(cpu,1,module,a,&handled);assert(handled);
    assert(gate==UINT64_C(0x7fff000003ea) && backend.accepts(backend.context,gate));
    assert(ask(cpu,2,0,0,&handled)==jn_prepared_process_id(cpu) && handled);
    uint32_t *error=(uint32_t *)jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);assert(error);*error=0x4321;
    narrow(cpu,"CreateSemaphoreExW");gate=ask(cpu,1,module,a,&handled);
    unsigned advertised_unimplemented=handled && gate && !backend.accepts(backend.context,gate);
    if(conservative)assert(!handled && gate==0x1234 && *error==0x4321);else assert(advertised_unimplemented);
    findings+=advertised_unimplemented;
    /* GetSystemInfo is a documented kernel32 export and implemented in the
     * backend, but absent from this fixture's import list. Absence from an IAT
     * is not evidence that an export is absent from a loaded DLL. */
    narrow(cpu,"GetSystemInfo");gate=ask(cpu,1,module,a,&handled);
    unsigned false_absence=handled && !gate && *error==127;
    if(conservative)assert(!handled && gate==0x1234 && *error==0x4321);else assert(false_absence);
    findings+=false_absence;
    wide(cpu,"kernel32");gate=ask(cpu,0,w,0,&handled);
    unsigned missing_extension=handled && !gate && *error==126;assert(missing_extension);findings++;
    unsigned unmapped_module=jn_prepared_memory(cpu,module,2,0)==NULL;assert(unmapped_module);
    assert(!ask(cpu,1,0,a,&handled) || !handled);assert(!handled);
    (void)ask(cpu,1,module,42,&handled);assert(!handled);
    (void)ask(cpu,1,module,UINT64_MAX,&handled);assert(!handled);
    printf("{\"advertisedUnimplementedExport\":%s,\"importAbsenceMisreportedAsMissingExport\":%s,\"defaultDllExtensionMissing\":true,\"moduleHasNoMappedImage\":true,\"validImportedFunctionCallable\":true,\"invalidOrdinalAndPointerRejected\":true,\"conservativeExportRejections\":%s,\"findings\":%u}\n",
        advertised_unimplemented ? "true":"false",false_absence ? "true":"false",conservative ? "true":"false",findings);
    jn_prepared_exit(cpu,0);return 1;
}
int main(int argc,char **argv) {
    assert(argc==1 || (argc==2 && !strcmp(argv[1],"--conservative")));conservative=argc==2;
    JNPreparedWin32 *windows=jn_prepared_win32_create();assert(windows);backend=jn_prepared_win32_backend(windows);
    int status=0;JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,1,&backend,&status);assert(session);
    JNPreparedResult result={0};assert(!jn_prepared_session_step(session,1000,&result));assert(result.exited && !result.exit_code);
    jn_prepared_session_destroy(session);jn_prepared_win32_destroy(windows);return 0;
}
