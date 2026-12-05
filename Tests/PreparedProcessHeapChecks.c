#include "PreparedWin32.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
/* Host-owned fixture drives the real core context and backend without exporting
 * any product context accessor. The SDK PE separately checks translated calls. */
const uint8_t jn_prepared_original[1]={42},jn_prepared_image[8192]={[4096]=0x90};
const size_t jn_prepared_original_size=1,jn_prepared_image_size=8192;
const uint64_t jn_prepared_base=UINT64_C(0x140000000),jn_prepared_entry=UINT64_C(0x140001000);
const uint32_t jn_prepared_guard_version=1;
const JNPreparedSection jn_prepared_sections[]={{0,4096,1},{4096,4096,5}};
const size_t jn_prepared_section_count=2;
const JNPreparedImport jn_prepared_imports[]={
    {64,1000,"kernel32.dll","GetProcessHeap"},{72,1001,"kernel32.dll","HeapAlloc"},
    {80,1002,"kernel32.dll","HeapReAlloc"},{88,1003,"kernel32.dll","HeapFree"},
    {96,1004,"kernel32.dll","HeapSize"},{104,1005,"api-ms-win-crt-heap-l1-1-0.dll","malloc"},
    {112,1006,"api-ms-win-crt-heap-l1-1-0.dll","free"},{120,1007,"api-ms-win-crt-heap-l1-1-0.dll","realloc"},
    {128,1008,"api-ms-win-crt-heap-l1-1-0.dll","calloc"},{136,1009,"api-ms-win-crt-heap-l1-1-0.dll","_aligned_malloc"}};
/* Distinct owned IAT cells lie outside the executable fixture byte. */
const size_t jn_prepared_import_count=10;
const char jn_prepared_input_sha256[]="owned-process-heap-fixture";
const uint64_t jn_prepared_return_sites[1]={0},jn_prepared_code_targets[1]={0},jn_prepared_tls_callbacks[1]={0};
const size_t jn_prepared_return_site_count=0,jn_prepared_code_target_count=0,jn_prepared_tls_callback_count=0;
const JNPreparedResource jn_prepared_resources[1]={{0}};
const size_t jn_prepared_resource_count=0;
const uint32_t jn_prepared_tls_template=0,jn_prepared_tls_bytes=0,jn_prepared_tls_zeros=0,jn_prepared_tls_index=0;
static JNPreparedBackend current,previous;
static JNPreparedCPU *previous_cpu;
static uint64_t previous_handle,previous_block;
static unsigned scenario,checks;
static int call(JNPreparedCPU *cpu,unsigned id,uint64_t a,uint64_t b,uint64_t c,uint64_t d,uint64_t *value) {
    uint64_t token=UINT64_C(0x7fff00000000)+1000+id;
    cpu->reg[1]=a;cpu->reg[2]=b;cpu->reg[8]=c;cpu->reg[9]=d;
    assert(current.accepts(current.context,token));
    int result=current.invoke(current.context,cpu,token);if(value)*value=cpu->reg[0];checks++;return result;
}
static uint64_t ok(JNPreparedCPU *cpu,unsigned id,uint64_t a,uint64_t b,uint64_t c,uint64_t d) {
    uint64_t result=0;assert(call(cpu,id,a,b,c,d,&result));return result;
}
int jn_prepared_execute(JNPreparedCPU *cpu) {
    uint32_t *last=(uint32_t *)jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);assert(last);*last=0xdeadbeef;
    uint64_t heap=ok(cpu,0,0,0,0,0);assert(heap && heap==ok(cpu,0,0,0,0,0));
    uint64_t p=ok(cpu,1,heap,8,17,0);assert(p && !(p&15) && ok(cpu,4,heap,0,p,0)==17);
    uint8_t *data=jn_prepared_memory(cpu,p,17,1);assert(data && !jn_prepared_memory(cpu,p+17,1,0));
    for(unsigned n=0;n<17;n++) { assert(!data[n]);data[n]=(uint8_t)(n+1); }
    uint64_t moved=ok(cpu,2,heap,8,p,4097);assert(moved && moved!=p);
    assert(!jn_prepared_memory(cpu,p,1,0));data=jn_prepared_memory(cpu,moved,4097,1);assert(data);
    for(unsigned n=0;n<4097;n++)assert(data[n]==(n<17 ? n+1:0));
    assert(ok(cpu,2,heap,0,moved,3)==moved && ok(cpu,4,heap,0,moved,0)==3);
    assert(!jn_prepared_memory(cpu,moved+3,1,0));
    assert(ok(cpu,2,heap,24,moved,31)==moved);
    for(unsigned n=3;n<31;n++)assert(!data[n]);
    assert(!ok(cpu,2,heap,16,moved,8192) && !ok(cpu,2,heap,8,moved,UINT64_MAX));
    assert(ok(cpu,4,heap,0,moved,0)==31 && data[0]==1 && data[2]==3);
    assert(!ok(cpu,1,heap,0,UINT64_MAX,0) && *last==0xdeadbeef);
    /* Rejected requests must not turn into success or mutate the live block. */
    assert(!call(cpu,1,heap,4,10,0,NULL));assert(!call(cpu,1,heap,1,10,0,NULL));
    assert(!call(cpu,1,heap,0x80000000,10,0,NULL));assert(!call(cpu,4,0,0,moved,0,NULL));
    assert(!call(cpu,3,heap,0,moved+1,0,NULL));assert(!call(cpu,2,heap,0,0,10,NULL));
    assert(!call(cpu,4,heap,8,moved,0,NULL));assert(!call(cpu,3,heap,8,moved,0,NULL));
    assert(ok(cpu,4,heap,0,moved,0)==31 && data[0]==1 && *last==0xdeadbeef);
    assert(ok(cpu,3,heap,0,moved,0));assert(!jn_prepared_memory(cpu,moved,1,0));
    assert(!call(cpu,3,heap,0,moved,0,NULL) && !call(cpu,4,heap,0,moved,0,NULL));
    uint64_t reused=ok(cpu,1,heap,8,3,0);assert(reused==p && ok(cpu,4,heap,0,reused,0)==3);
    assert(!jn_prepared_memory(cpu,reused+3,1,0));data=jn_prepared_memory(cpu,reused,3,1);assert(data && !data[0] && !data[1] && !data[2]);
    uint64_t crt=ok(cpu,5,23,0,0,0);assert(crt && !call(cpu,3,heap,0,crt,0,NULL));
    assert(!call(cpu,6,reused,0,0,0,NULL));
    uint8_t *cdata=jn_prepared_memory(cpu,crt,23,1);assert(cdata);memset(cdata,0x56,23);
    assert(ok(cpu,7,crt,3,0,0)==crt && !jn_prepared_memory(cpu,crt+3,1,0));
    uint64_t bigger=ok(cpu,7,crt,4097,0,0);assert(bigger && *jn_prepared_memory(cpu,bigger,1,0)==0x56);
    assert(!ok(cpu,7,bigger,UINT64_MAX,0,0) && jn_prepared_memory(cpu,bigger,4097,0));
    ok(cpu,6,bigger,0,0,0);assert(!jn_prepared_memory(cpu,bigger,1,0));
    assert(!ok(cpu,8,UINT64_MAX,2,0,0));
    uint64_t aligned=ok(cpu,9,3,65536,0,0);assert(aligned && !(aligned&65535));ok(cpu,6,aligned,0,0,0);
    uint64_t zero=ok(cpu,1,heap,0,0,0);assert(zero && !ok(cpu,4,heap,0,zero,0));
    assert(!jn_prepared_memory(cpu,zero,1,0));assert(ok(cpu,3,heap,0,zero,0));
    /* Exhaust allocation records while existing blocks and metadata stay valid. */
    uint64_t blocks[256];unsigned count=0;
    while(count<256 && (blocks[count]=ok(cpu,1,heap,0,16,0)))count++;
    assert(count>200 && count<256 && ok(cpu,4,heap,0,reused,0)==3);
    for(unsigned n=0;n<count;n++)assert(ok(cpu,3,heap,0,blocks[n],0));
    if(!scenario) { previous=current;previous_cpu=cpu;previous_handle=heap;previous_block=reused;data[0]=0xab; }
    else {
        assert(heap!=previous_handle && reused==previous_block);
        assert(!call(cpu,1,previous_handle,0,3,0,NULL));
        uint64_t token=UINT64_C(0x7fff00000000)+1000;
        assert(!previous.invoke(previous.context,cpu,token));
        assert(*jn_prepared_memory(previous_cpu,previous_block,1,0)==0xab && !data[0]);
    }
    assert(*last==0xdeadbeef);jn_prepared_exit(cpu,0);return 1;
}
int main(void) {
    JNPreparedWin32 *windows[2];JNPreparedSession *sessions[2];
    for(scenario=0;scenario<2;scenario++) {
        windows[scenario]=jn_prepared_win32_create();assert(windows[scenario]);current=jn_prepared_win32_backend(windows[scenario]);
        int status=0;sessions[scenario]=jn_prepared_session_create(jn_prepared_original,1,&current,&status);assert(sessions[scenario]);
        JNPreparedResult result={0};assert(!jn_prepared_session_step(sessions[scenario],10000,&result));assert(result.exited && !result.exit_code);
    }
    for(unsigned n=0;n<2;n++) { jn_prepared_session_destroy(sessions[n]);jn_prepared_win32_destroy(windows[n]); }
    printf("{\"sessions\":2,\"backendCalls\":%u,\"dataAndZeroExtension\":true,\"requestedSizeBounds\":true,\"failurePreservesAllocation\":true,\"lastErrorPreserved\":true,\"recordExhaustion\":true,\"processIsolation\":true,\"foreignBackendRejected\":true,\"crtRegression\":true}\n",checks);
}
