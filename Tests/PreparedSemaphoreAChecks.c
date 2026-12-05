#include "PreparedWin32.h"
#include "PreparedAddressSpace.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
const uint8_t jn_prepared_original[1]={42},jn_prepared_image[8192]={[4096]=0x90};
const size_t jn_prepared_original_size=1,jn_prepared_image_size=8192;
const uint64_t jn_prepared_base=UINT64_C(0x140000000),jn_prepared_entry=UINT64_C(0x140001000);
const uint32_t jn_prepared_guard_version=1;
const JNPreparedSection jn_prepared_sections[]={{0,4096,1},{4096,4096,5}};
const size_t jn_prepared_section_count=2;
const JNPreparedImport jn_prepared_imports[]={
    {64,1000,"kernel32.dll","CreateSemaphoreA"},{72,1001,"kernel32.dll","ReleaseSemaphore"},
    {80,1002,"kernel32.dll","WaitForSingleObject"},{88,1003,"kernel32.dll","WaitForSingleObjectEx"},
    {96,1004,"kernel32.dll","CloseHandle"},{104,1005,"kernel32.dll","CreateSemaphoreExW"}};
const size_t jn_prepared_import_count=6;
const char jn_prepared_input_sha256[]="owned-four-argument-semaphore-checks";
const uint64_t jn_prepared_return_sites[1]={0},jn_prepared_code_targets[1]={0},jn_prepared_tls_callbacks[1]={0};
const size_t jn_prepared_return_site_count=0,jn_prepared_code_target_count=0,jn_prepared_tls_callback_count=0;
const JNPreparedResource jn_prepared_resources[1]={{0}};
const size_t jn_prepared_resource_count=0;
const uint32_t jn_prepared_tls_template=0,jn_prepared_tls_bytes=0,jn_prepared_tls_zeros=0,jn_prepared_tls_index=0;
static JNPreparedBackend backend;
static unsigned calls,passed;
static int ask(JNPreparedCPU *cpu,unsigned id,uint64_t a,uint64_t b,uint64_t c,uint64_t d) {
    cpu->reg[0]=0x1234;cpu->reg[1]=a;cpu->reg[2]=b;cpu->reg[8]=c;cpu->reg[9]=d;calls++;
    return backend.invoke(backend.context,cpu,UINT64_C(0x7fff00000000)+1000+id);
}
static uint64_t ok(JNPreparedCPU *cpu,unsigned id,uint64_t a,uint64_t b,uint64_t c,uint64_t d) {
    assert(ask(cpu,id,a,b,c,d));return cpu->reg[0];
}
int jn_prepared_execute(JNPreparedCPU *cpu) {
    uint32_t *error=(uint32_t *)jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);assert(error);
    uint64_t normal=JN_PREPARED_STACK_BASE+0xf008,output=JN_PREPARED_STACK_BASE+100;
    int32_t *count=(int32_t *)jn_prepared_memory(cpu,output,4,1);assert(count);
    /* Four arguments: a valid call must not read RSP+40/48. */
    cpu->reg[4]=UINT64_MAX-39;*error=0x4321;
    uint64_t h=ok(cpu,0,0,0,0x7fff,0);assert(h && *error==0);passed++;
    assert(ok(cpu,2,h,0,0,0)==258);passed++;
    cpu->reg[4]=normal;
    assert(ok(cpu,1,h,2,output,0)==1 && *count==0);passed++;
    assert(ok(cpu,2,h,0,0,0)==0 && ok(cpu,2,h,0,0,0)==0 && ok(cpu,2,h,0,0,0)==258);passed++;
    uint64_t stale=h;assert(ok(cpu,4,h,0,0,0)==1);
    assert(!ask(cpu,2,stale,0,0,0) && cpu->reg[0]==0x1234);passed++;
    uint64_t *extra=(uint64_t *)jn_prepared_memory(cpu,normal+40,16,1);assert(extra);
    extra[0]=extra[1]=UINT64_MAX;
    h=ok(cpu,0,0,1,2,0);assert(h && ok(cpu,2,h,0,0,0)==0 && ok(cpu,4,h,0,0,0));passed++;
    const uint32_t invalid[][2]={{UINT32_MAX,1},{0,0},{2,1},{0,UINT32_MAX}};
    for(unsigned i=0;i<4;i++) { *error=0x4321;assert(!ok(cpu,0,0,invalid[i][0],invalid[i][1],0) && *error==87);passed++; }
    h=ok(cpu,0,0,UINT64_C(0x123400000001),UINT64_C(0x567800000002),0);
    assert(h && ok(cpu,2,h,0,0,0)==0 && ok(cpu,4,h,0,0,0));passed++;
    *error=0x4321;
    assert(!ask(cpu,0,jn_prepared_entry,0,1,0) && cpu->reg[0]==0x1234 && *error==0x4321);passed++;
    assert(!ask(cpu,0,0,0,1,jn_prepared_entry) && cpu->reg[0]==0x1234 && *error==0x4321);passed++;
    h=ok(cpu,0,0,0,1,0);assert(h);
    assert(!ask(cpu,2,h,1,0,0) && cpu->reg[0]==0x1234);passed++;
    assert(!ask(cpu,3,h,0,1,0) && cpu->reg[0]==0x1234);passed++;
    assert(!ask(cpu,1,h,1,jn_prepared_entry,0) && cpu->reg[0]==0x1234);passed++;
    assert(ok(cpu,2,h,0,0,0)==258 && ok(cpu,4,h,0,0,0));
    /* Runtime native export and import dispatch share the same object model. */
    uint64_t name_address=JN_PREPARED_STACK_BASE+200;
    uint8_t *name=jn_prepared_memory(cpu,name_address,17,1);assert(name);
    memcpy(name,"CreateSemaphoreA",17);cpu->reg[1]=JN_PREPARED_KERNEL32_BASE;cpu->reg[2]=name_address;
    assert(backend.invoke(backend.context,cpu,JN_PREPARED_KERNEL32_BASE+0x10a0));
    assert(cpu->reg[0]==JN_PREPARED_KERNEL32_BASE+0x1500);passed++;
    cpu->reg[1]=0;cpu->reg[2]=1;cpu->reg[8]=2;cpu->reg[9]=0;
    assert(backend.invoke(backend.context,cpu,JN_PREPARED_KERNEL32_BASE+0x1500));h=cpu->reg[0];
    assert(h && ok(cpu,2,h,0,0,0)==0 && ok(cpu,4,h,0,0,0));passed++;
    /* Six-argument ExW still rejects missing/invalid extras. */
    cpu->reg[4]=UINT64_MAX-39;*error=0x4321;
    assert(!ask(cpu,5,0,0,1,0) && cpu->reg[0]==0x1234 && *error==0x4321);passed++;
    cpu->reg[4]=normal;extra[0]=1;extra[1]=0x1f0003;
    assert(!ask(cpu,5,0,0,1,0));passed++;
    extra[0]=0;extra[1]=0x1f0003;
    h=ok(cpu,5,0,1,2,0);assert(h && ok(cpu,2,h,0,0,0)==0 && ok(cpu,4,h,0,0,0));passed++;
    jn_prepared_exit(cpu,0);return 1;
}
int main(void) {
    JNPreparedWin32 *state=jn_prepared_win32_create();assert(state);backend=jn_prepared_win32_backend(state);
    int status=0;JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,1,&backend,&status);assert(s);
    JNPreparedResult r={0};assert(!jn_prepared_session_step(s,1000,&r));assert(r.exited && !r.exit_code);
    jn_prepared_session_destroy(s);jn_prepared_win32_destroy(state);
    printf("{\"passedCases\":%u,\"backendCalls\":%u,\"actualReachedArgumentsTested\":true,\"fourArgumentABI\":true,\"realCountLifecycle\":true,\"unsupportedBehaviorStops\":true}\n",passed,calls);
}
