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
    {64,1000,"kernel32.dll","FlsAlloc"},{72,1001,"kernel32.dll","FlsFree"},
    {80,1002,"kernel32.dll","FlsGetValue"},{88,1003,"kernel32.dll","FlsSetValue"}};
const size_t jn_prepared_import_count=4;
const char jn_prepared_input_sha256[]="owned-fls-storage-checks";
const uint64_t jn_prepared_return_sites[1]={0},jn_prepared_code_targets[1]={0},jn_prepared_tls_callbacks[1]={0};
const size_t jn_prepared_return_site_count=0,jn_prepared_code_target_count=0,jn_prepared_tls_callback_count=0;
const JNPreparedResource jn_prepared_resources[1]={{0}};
const size_t jn_prepared_resource_count=0;
const uint32_t jn_prepared_tls_template=0,jn_prepared_tls_bytes=0,jn_prepared_tls_zeros=0,jn_prepared_tls_index=0;
static JNPreparedBackend current,previous;
static JNPreparedCPU *previous_cpu;
static unsigned scenario,calls;
static int ask(JNPreparedCPU *cpu,unsigned id,uint64_t a,uint64_t b,uint64_t *value) {
    cpu->reg[0]=0x1234;cpu->reg[1]=a;cpu->reg[2]=b;calls++;
    int handled=current.invoke(current.context,cpu,UINT64_C(0x7fff00000000)+1000+id);
    if(value)*value=cpu->reg[0];return handled;
}
static uint64_t ok(JNPreparedCPU *cpu,unsigned id,uint64_t a,uint64_t b) {
    uint64_t value;assert(ask(cpu,id,a,b,&value));return value;
}
int jn_prepared_execute(JNPreparedCPU *cpu) {
    uint32_t *error=(uint32_t *)jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);assert(error);
    *error=0x4321;uint64_t slot=ok(cpu,0,0,0);assert(slot==1 && *error==0x4321);
    assert(!ok(cpu,2,slot,0) && !*error);*error=0x4321;
    assert(ok(cpu,3,slot|UINT64_C(0x123400000000),UINT64_MAX)==1 && *error==0x4321);
    assert(ok(cpu,2,slot,0)==UINT64_MAX && !*error);
    uint8_t *data=jn_prepared_memory(cpu,JN_PREPARED_STACK_BASE+100,4,1);assert(data);memcpy(data,"ABCD",4);
    assert(ok(cpu,3,slot,JN_PREPARED_STACK_BASE+100));
    uint64_t address=ok(cpu,2,slot,0);uint8_t *restored=jn_prepared_memory(cpu,address,4,1);assert(restored && !memcmp(restored,"ABCD",4));
    restored[0]='Z';assert(data[0]=='Z');
    *error=0x4321;assert(!ask(cpu,0,jn_prepared_entry,0,NULL) && cpu->reg[0]==0x1234 && *error==0x4321);
    assert(!ask(cpu,2,0,0,NULL) && !ask(cpu,3,128,0,NULL) && !ask(cpu,1,127,0,NULL));
    uint64_t indexes[127];indexes[0]=slot;
    for(unsigned i=1;i<127;i++) { indexes[i]=ok(cpu,0,0,0);assert(indexes[i]==i+1); }
    assert(ok(cpu,0,0,0)==UINT32_MAX && *error==8);
    assert(ok(cpu,2,slot,0)==JN_PREPARED_STACK_BASE+100 && !*error);
    for(unsigned i=1;i<127;i++)assert(ok(cpu,1,indexes[i],0));
    assert(ok(cpu,1,slot,0));*error=0x4321;
    assert(!ask(cpu,1,slot,0,NULL) && !ask(cpu,2,slot,0,NULL) && cpu->reg[0]==0x1234 && *error==0x4321);
    assert(ok(cpu,0,0,0)==slot && ok(cpu,2,slot,0)==0);
    assert(ok(cpu,3,slot,scenario ? 0x2222:0x1111));
    if(!scenario) { previous=current;previous_cpu=cpu; }
    else {
        uint64_t token=UINT64_C(0x7fff000003ea);
        cpu->reg[1]=slot;assert(!previous.invoke(previous.context,cpu,token));
        previous_cpu->reg[1]=slot;assert(!current.invoke(current.context,previous_cpu,token));
        assert(ok(cpu,2,slot,0)==0x2222);
        assert(previous.invoke(previous.context,previous_cpu,token) && previous_cpu->reg[0]==0x1111);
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
    printf("{\"sessions\":2,\"backendCalls\":%u,\"realStoredValues\":true,\"pointerRoundtrip\":true,\"dwordArgumentWidth\":true,\"lastErrorBehavior\":true,\"exhaustionPreservesValues\":true,\"reuseZeroed\":true,\"callbackAndInvalidIndexesStop\":true,\"separateProcessValues\":true,\"foreignBackendRejected\":true}\n",calls);
}
