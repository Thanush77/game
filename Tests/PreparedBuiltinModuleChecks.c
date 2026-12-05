#include "PreparedWin32.h"
#include "PreparedAddressSpace.h"
#include "PreparedBackendRouter.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
const uint8_t jn_prepared_original[1]={42},jn_prepared_image[8192]={[4096]=0x90};
const size_t jn_prepared_original_size=1,jn_prepared_image_size=8192;
const uint64_t jn_prepared_base=UINT64_C(0x140000000),jn_prepared_entry=UINT64_C(0x140001000);
const uint32_t jn_prepared_guard_version=1;
const JNPreparedSection jn_prepared_sections[]={{0,4096,1},{4096,4096,5}};
const size_t jn_prepared_section_count=2;
const JNPreparedImport jn_prepared_imports[]={
    {64,1000,"kernel32.dll","GetModuleHandleW"},{72,1001,"kernel32.dll","GetProcAddress"}};
const size_t jn_prepared_import_count=2;
const char jn_prepared_input_sha256[]="owned-builtin-module-checks";
const uint64_t jn_prepared_return_sites[1]={0},jn_prepared_code_targets[1]={0},jn_prepared_tls_callbacks[1]={0};
const size_t jn_prepared_return_site_count=0,jn_prepared_code_target_count=0,jn_prepared_tls_callback_count=0;
const JNPreparedResource jn_prepared_resources[1]={{0}};
const size_t jn_prepared_resource_count=0;
const uint32_t jn_prepared_tls_template=0,jn_prepared_tls_bytes=0,jn_prepared_tls_zeros=0,jn_prepared_tls_index=0;
static JNPreparedBackend current,previous;
static JNPreparedCPU *previous_cpu;
static const uint8_t *previous_image;
static unsigned scenario,calls;
static const uint8_t *dump_image;
static int ask(JNPreparedCPU *cpu,unsigned id,uint64_t a,uint64_t b) {
    cpu->reg[0]=0x1234;cpu->reg[1]=a;cpu->reg[2]=b;calls++;
    return current.invoke(current.context,cpu,UINT64_C(0x7fff00000000)+1000+id);
}
int jn_prepared_execute(JNPreparedCPU *cpu) {
    uint64_t wide=JN_PREPARED_STACK_BASE+256,ascii=wide+256;
    uint8_t *name=jn_prepared_memory(cpu,wide,256,1);assert(name);
    const char *kernel="kernel32.dll";
    for(unsigned n=0;n<13;n++) { name[n*2]=(uint8_t)kernel[n];name[n*2+1]=0; }
    assert(ask(cpu,0,wide,0) && cpu->reg[0]==JN_PREPARED_KERNEL32_BASE);
    const uint8_t *image=jn_prepared_memory(cpu,JN_PREPARED_KERNEL32_BASE,JN_PREPARED_KERNEL32_BYTES,0);
    assert(image && image[0]=='M' && image[1]=='Z');dump_image=image;
    for(unsigned n=0;n<JN_PREPARED_KERNEL32_BYTES;n++)assert(!jn_prepared_memory(cpu,JN_PREPARED_KERNEL32_BASE+n,1,1));
    assert(!jn_prepared_memory(cpu,JN_PREPARED_KERNEL32_BASE-1,2,0));
    assert(!jn_prepared_memory(cpu,JN_PREPARED_KERNEL32_BASE+JN_PREPARED_KERNEL32_BYTES-1,2,0));
    assert(!current.accepts(current.context,JN_PREPARED_KERNEL32_BASE+0x1001));
    assert(!current.accepts(current.context,JN_PREPARED_KERNEL32_BASE+0x2000));
    uint8_t *text=jn_prepared_memory(cpu,ascii,128,1);assert(text);memcpy(text,"GetSystemInfo",14);
    uint32_t *error=(uint32_t *)jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);assert(error);*error=0x4321;
    assert(ask(cpu,1,JN_PREPARED_KERNEL32_BASE,ascii));uint64_t entry=cpu->reg[0];
    assert(entry>=JN_PREPARED_KERNEL32_BASE+0x1000 && entry<JN_PREPARED_KERNEL32_BASE+0x2000 && *error==0x4321);
    cpu->reg[1]=JN_PREPARED_STACK_BASE+1024;assert(current.invoke(current.context,cpu,entry));calls++;
    const uint8_t *info=jn_prepared_memory(cpu,JN_PREPARED_STACK_BASE+1024,48,0);assert(info && info[0]==9 && info[33]==0 && *error==0x4321);
    for(unsigned i=0;i<3;i++) {
        const char *unsupported[]={"JsnowUnimplementedFeature","CreateThread","getsysteminfo"};
        memcpy(text,unsupported[i],strlen(unsupported[i])+1);
        assert(!ask(cpu,1,JN_PREPARED_KERNEL32_BASE,ascii) && cpu->reg[0]==0x1234 && *error==0x4321);
    }
    /* Unsupported spelling/path modes must not manufacture module absence. */
    const char *paths[]={"C:\\Windows\\System32\\kernel32.dll","kernel32.",""};
    for(unsigned i=0;i<3;i++) {
        memset(name,0,256);for(unsigned j=0;paths[i][j];j++)name[j*2]=(uint8_t)paths[i][j];
        assert(!ask(cpu,0,wide,0) && cpu->reg[0]==0x1234 && *error==0x4321);
    }
    assert(!ask(cpu,1,JN_PREPARED_KERNEL32_BASE,42));assert(!ask(cpu,1,JN_PREPARED_KERNEL32_BASE,UINT64_MAX));
    assert(!ask(cpu,1,JN_PREPARED_KERNEL32_BASE+1,ascii));
    if(!scenario) { previous=current;previous_cpu=cpu;previous_image=image; }
    else {
        assert(previous_image!=image && !memcmp(previous_image,image,JN_PREPARED_KERNEL32_BYTES));
        assert(!previous.invoke(previous.context,cpu,entry));
        cpu->reg[1]=JN_PREPARED_STACK_BASE+1024;assert(!current.invoke(current.context,previous_cpu,entry));
    }
    jn_prepared_exit(cpu,0);return 1;
}
int main(int argc,char **argv) {
    assert(argc==2);JNPreparedWin32 *windows[2];JNPreparedSession *sessions[2];JNPreparedBackendRouter *routers[2];
    for(scenario=0;scenario<2;scenario++) {
        windows[scenario]=jn_prepared_win32_create();assert(windows[scenario]);
        JNPreparedBackendRoute route={0};route.backend=jn_prepared_win32_backend(windows[scenario]);
        route.range_count=2;route.ranges[0]=(JNPreparedBackendRange){JN_PREPARED_HEAP_BASE,JN_PREPARED_HEAP_BYTES};
        route.ranges[1]=(JNPreparedBackendRange){JN_PREPARED_KERNEL32_BASE,JN_PREPARED_KERNEL32_BYTES};
        routers[scenario]=jn_prepared_backend_router_create(&route,1);assert(routers[scenario]);
        current=jn_prepared_backend_router_backend(routers[scenario]);int status=0;
        sessions[scenario]=jn_prepared_session_create(jn_prepared_original,1,&current,&status);assert(sessions[scenario]);
        JNPreparedResult result={0};assert(!jn_prepared_session_step(sessions[scenario],1000,&result));assert(result.exited && !result.exit_code);
    }
    FILE *file=fopen(argv[1],"wb");assert(file);assert(fwrite(dump_image,1,JN_PREPARED_KERNEL32_BYTES,file)==JN_PREPARED_KERNEL32_BYTES);assert(!fclose(file));
    for(unsigned i=0;i<2;i++) { jn_prepared_session_destroy(sessions[i]);jn_prepared_backend_router_destroy(routers[i]);jn_prepared_win32_destroy(windows[i]); }
    printf("{\"sessions\":2,\"backendCalls\":%u,\"allModuleBytesRejectWrites\":true,\"moduleBoundsChecked\":true,\"nativeEntryBoundariesChecked\":true,\"exportOutsideIATWorks\":true,\"unknownExportsStop\":true,\"unqualifiedNameModesStop\":true,\"separateBacking\":true,\"foreignProcessInvocationRejected\":true,\"moduleRouterRangeWorks\":true}\n",calls);
}
