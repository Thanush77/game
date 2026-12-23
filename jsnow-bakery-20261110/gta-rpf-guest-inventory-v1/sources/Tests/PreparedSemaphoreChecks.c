#include "PreparedWin32.h"
#include "PreparedAddressSpace.h"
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
    {64,1000,"kernel32.dll","CreateSemaphoreExW"},{72,1001,"kernel32.dll","ReleaseSemaphore"},
    {80,1002,"kernel32.dll","WaitForSingleObject"},{88,1003,"kernel32.dll","WaitForSingleObjectEx"},
    {96,1004,"kernel32.dll","CloseHandle"}};
const size_t jn_prepared_import_count=5;
const char jn_prepared_input_sha256[]="owned-semaphore-checks";
const uint64_t jn_prepared_return_sites[1]={0},jn_prepared_code_targets[1]={0},jn_prepared_tls_callbacks[1]={0};
const size_t jn_prepared_return_site_count=0,jn_prepared_code_target_count=0,jn_prepared_tls_callback_count=0;
const JNPreparedResource jn_prepared_resources[1]={{0}};
const size_t jn_prepared_resource_count=0;
const uint32_t jn_prepared_tls_template=0,jn_prepared_tls_bytes=0,jn_prepared_tls_zeros=0,jn_prepared_tls_index=0;
static JNPreparedBackend current,previous_backend;
static JNPreparedCPU *previous_cpu;
static uint64_t previous_handle;
static unsigned scenario,calls,serial_creations;
static int ask(JNPreparedCPU *cpu,unsigned id,uint64_t a,uint64_t b,uint64_t c,uint64_t d,uint64_t *out) {
    cpu->reg[0]=0x1234;cpu->reg[1]=a;cpu->reg[2]=b;cpu->reg[8]=c;cpu->reg[9]=d;calls++;
    int handled=current.invoke(current.context,cpu,UINT64_C(0x7fff00000000)+1000+id);
    if(out)*out=cpu->reg[0];return handled;
}
static uint64_t ok(JNPreparedCPU *cpu,unsigned id,uint64_t a,uint64_t b,uint64_t c,uint64_t d) {
    uint64_t value;assert(ask(cpu,id,a,b,c,d,&value));return value;
}
static void extras(JNPreparedCPU *cpu,uint64_t flags,uint64_t access) {
    uint8_t *slot=jn_prepared_memory(cpu,cpu->reg[4]+40,16,1);assert(slot);
    memcpy(slot,&flags,8);memcpy(slot+8,&access,8);
}
static uint64_t create(JNPreparedCPU *cpu,uint64_t initial,uint64_t maximum,uint64_t rights) {
    extras(cpu,0,rights);return ok(cpu,0,0,initial,maximum,0);
}
int jn_prepared_execute(JNPreparedCPU *cpu) {
    cpu->reg[4]=JN_PREPARED_STACK_BASE+0xf008;
    uint32_t *error=(uint32_t *)jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);assert(error);
    uint64_t output=JN_PREPARED_STACK_BASE+100;
    int32_t *count=(int32_t *)jn_prepared_memory(cpu,output,4,1);assert(count);
    *error=0x4321;uint64_t h=create(cpu,2,3,0x1f0003);assert(h && !*error);
    assert(!jn_prepared_memory(cpu,h,1,0));*error=0x4321;
    assert(ok(cpu,2,h,UINT32_MAX,0,0)==0 && *error==0x4321);
    assert(ok(cpu,3,h,0,0,0)==0 && ok(cpu,2,h,0,0,0)==258 && *error==0x4321);
    assert(!ask(cpu,2,h,1,0,0,NULL) && cpu->reg[0]==0x1234 && *error==0x4321);
    assert(ok(cpu,1,h,1,output,0)==1 && *count==0 && *error==0x4321);
    *count=-7;assert(!ok(cpu,1,h,3,output,0) && *error==298 && *count==-7);
    assert(!ok(cpu,1,h,0,output,0) && *error==87 && *count==-7);
    assert(!ok(cpu,1,h,UINT32_MAX,output,0) && *error==87 && *count==-7);
    *error=0x4321;
    assert(!ask(cpu,1,h,1,jn_prepared_entry,0,NULL) && cpu->reg[0]==0x1234 && *error==0x4321);
    assert(!ask(cpu,3,h,0,1,0,NULL) && cpu->reg[0]==0x1234 && *error==0x4321);
    assert(ok(cpu,2,h,0,0,0)==0 && ok(cpu,2,h,0,0,0)==258);
    assert(ok(cpu,1,h,UINT64_C(0x123400000002),0,0));
    assert(ok(cpu,3,h,UINT64_C(0x123400000000),UINT64_C(0x123400000000),0)==0);
    assert(ok(cpu,2,h,1,0,0)==0 && ok(cpu,2,h,0,0,0)==258 && ok(cpu,4,h,0,0,0));
    uint64_t stale=h;
    h=create(cpu,1,2,0x100000);assert(h && h!=stale);
    assert(!ask(cpu,2,stale,0,0,0,NULL) && !ask(cpu,4,stale,0,0,0,NULL));
    *count=-7;assert(!ok(cpu,1,h,1,output,0) && *error==5 && *count==-7);
    assert(ok(cpu,2,h,0,0,0)==0 && ok(cpu,2,h,0,0,0)==258 && ok(cpu,4,h,0,0,0));
    h=create(cpu,1,2,2);assert(h);
    assert(ok(cpu,2,h,0,0,0)==UINT32_MAX && *error==5);
    assert(ok(cpu,1,h,1,output,0) && *count==1 && ok(cpu,4,h,0,0,0));
    h=create(cpu,0,1,0);assert(h);
    assert(ok(cpu,2,h,0,0,0)==UINT32_MAX && *error==5 && !ok(cpu,1,h,1,0,0) && *error==5 && ok(cpu,4,h,0,0,0));
    const uint32_t invalid[][2]={{UINT32_MAX,1},{0,0},{2,1},{0,UINT32_MAX}};
    for(unsigned i=0;i<4;i++)assert(!create(cpu,invalid[i][0],invalid[i][1],0x1f0003) && *error==87);
    *error=0x4321;extras(cpu,1,0x1f0003);
    assert(!ask(cpu,0,0,0,1,0,NULL) && cpu->reg[0]==0x1234 && *error==0x4321);
    extras(cpu,0,0x10000000);assert(!ask(cpu,0,0,0,1,0,NULL));
    extras(cpu,0,0x1f0003);assert(!ask(cpu,0,jn_prepared_entry,0,1,0,NULL) && !ask(cpu,0,0,0,1,jn_prepared_entry,NULL));
    uint64_t rsp=cpu->reg[4];cpu->reg[4]=UINT64_MAX-39;assert(!ask(cpu,0,0,0,1,0,NULL));
    cpu->reg[4]=JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-48;assert(!ask(cpu,0,0,0,1,0,NULL));cpu->reg[4]=rsp;
    assert(cpu->reg[0]==0x1234 && *error==0x4321);
    extras(cpu,UINT64_C(0x123400000000),UINT64_C(0x1234001f0003));
    h=ok(cpu,0,0,UINT64_C(0x123400000001),UINT64_C(0x567800000002),0);assert(h && ok(cpu,2,h,0,0,0)==0 && ok(cpu,4,h,0,0,0));
    h=create(cpu,INT32_MAX,INT32_MAX,0x1f0003);assert(h);
    assert(!ok(cpu,1,h,1,0,0) && *error==298 && ok(cpu,2,h,0,0,0)==0);
    assert(ok(cpu,1,h,1,output,0) && *count==INT32_MAX-1 && ok(cpu,4,h,0,0,0));
    uint64_t handles[32];
    for(unsigned i=0;i<32;i++) {
        handles[i]=create(cpu,i%2,2,0x1f0003);assert(handles[i]);
        for(unsigned j=0;j<i;j++)assert(handles[i]!=handles[j]);
    }
    assert(!create(cpu,0,1,0x1f0003) && *error==8);
    assert(ok(cpu,2,handles[1],0,0,0)==0 && ok(cpu,2,handles[1],0,0,0)==258);
    for(unsigned i=0;i<32;i++)assert(ok(cpu,4,handles[i],0,0,0));
    uint64_t keep=create(cpu,scenario+1,2,0x1f0003);assert(keep);
    uint64_t last=0;
    for(unsigned i=0;i<65535;i++) {
        h=create(cpu,0,1,0x1f0003);
        if(!h) { assert(*error==8);break; }
        assert(h!=last && h!=keep && h!=stale);last=h;serial_creations++;
        assert(ok(cpu,4,h,0,0,0));
    }
    assert(!create(cpu,0,1,0x1f0003) && *error==8);
    if(!scenario) { previous_backend=current;previous_cpu=cpu;previous_handle=keep; }
    else {
        assert(keep!=previous_handle && !ask(cpu,2,previous_handle,0,0,0,NULL));
        cpu->reg[1]=keep;assert(!previous_backend.invoke(previous_backend.context,cpu,UINT64_C(0x7fff000003ea)));
        previous_cpu->reg[1]=previous_handle;assert(!current.invoke(current.context,previous_cpu,UINT64_C(0x7fff000003ea)));
        assert(previous_backend.invoke(previous_backend.context,previous_cpu,UINT64_C(0x7fff000003ea)) && previous_cpu->reg[0]==0);
        assert(ok(cpu,2,keep,0,0,0)==0 && ok(cpu,2,keep,0,0,0)==0 && ok(cpu,2,keep,0,0,0)==258);
    }
    jn_prepared_exit(cpu,0);return 1;
}
int main(void) {
    JNPreparedWin32 *windows[2];JNPreparedSession *sessions[2];
    for(scenario=0;scenario<2;scenario++) {
        windows[scenario]=jn_prepared_win32_create();assert(windows[scenario]);current=jn_prepared_win32_backend(windows[scenario]);
        int status=0;sessions[scenario]=jn_prepared_session_create(jn_prepared_original,1,&current,&status);assert(sessions[scenario]);
        JNPreparedResult result={0};assert(!jn_prepared_session_step(sessions[scenario],1000,&result));assert(result.exited && !result.exit_code);
    }
    for(unsigned i=0;i<2;i++) { jn_prepared_session_destroy(sessions[i]);jn_prepared_win32_destroy(windows[i]); }
    printf("{\"sessions\":2,\"backendCalls\":%u,\"serialReuseCreations\":%u,\"realCountsAndAccess\":true,\"failureAtomicity\":true,\"unsupportedSchedulingStops\":true,\"stackArgumentBounds\":true,\"dwordWidth\":true,\"recordAndSerialExhaustion\":true,\"staleHandlesNeverRevived\":true,\"separateProcessObjects\":true,\"foreignBackendRejected\":true}\n",calls,serial_creations);
}
