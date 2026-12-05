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
const JNPreparedImport jn_prepared_imports[]={{64,1000,"kernel32.dll","SetThreadStackGuarantee"}};
const size_t jn_prepared_import_count=1;
const char jn_prepared_input_sha256[]="owned-stack-guarantee-query-checks";
const uint64_t jn_prepared_return_sites[1]={0},jn_prepared_code_targets[1]={0},jn_prepared_tls_callbacks[1]={0};
const size_t jn_prepared_return_site_count=0,jn_prepared_code_target_count=0,jn_prepared_tls_callback_count=0;
const JNPreparedResource jn_prepared_resources[1]={{0}};
const size_t jn_prepared_resource_count=0;
const uint32_t jn_prepared_tls_template=0,jn_prepared_tls_bytes=0,jn_prepared_tls_zeros=0,jn_prepared_tls_index=0;
static JNPreparedBackend current;
static unsigned calls;
static int ask(JNPreparedCPU *cpu,uint64_t address,int native) {
    cpu->reg[0]=UINT64_C(0x123456789abcdef0);cpu->reg[1]=address;calls++;
    return current.invoke(current.context,cpu,native ? JN_PREPARED_KERNEL32_BASE+0x1250:UINT64_C(0x7fff000003e8));
}
int jn_prepared_execute(JNPreparedCPU *cpu) {
    uint32_t *error=(uint32_t *)jn_prepared_memory(cpu,cpu->gs_base+0x68,4,1);assert(error);
    uint64_t address=JN_PREPARED_STACK_BASE+4093;
    uint8_t *area=jn_prepared_memory(cpu,address-1,6,1);assert(area);
    uint32_t value=0;memset(area,0xa5,6);memcpy(area+1,&value,4);*error=0x4321;
    for(int native=0;native<2;native++) {
        assert(ask(cpu,address,native) && cpu->reg[0]==1 && *error==0x4321);
        memcpy(&value,area+1,4);assert(!value && area[0]==0xa5 && area[5]==0xa5);
    }
    const uint32_t rejected[]={1,200,5000,65536,UINT32_MAX};
    for(unsigned i=0;i<sizeof(rejected)/sizeof(*rejected);i++) {
        memcpy(area+1,rejected+i,4);
        assert(!ask(cpu,address,i%2) && cpu->reg[0]==UINT64_C(0x123456789abcdef0) && *error==0x4321);
        memcpy(&value,area+1,4);assert(value==rejected[i] && area[0]==0xa5 && area[5]==0xa5);
    }
    value=0;memcpy(area+1,&value,4);
    const uint64_t invalid[]={0,UINT64_MAX,JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-3,jn_prepared_base+100};
    for(unsigned i=0;i<sizeof(invalid)/sizeof(*invalid);i++)
        assert(!ask(cpu,invalid[i],i%2) && cpu->reg[0]==UINT64_C(0x123456789abcdef0) && *error==0x4321);
    uint32_t old=0;assert(jn_prepared_protect_memory(cpu,JN_PREPARED_STACK_BASE+4096,4096,2,&old)==0 && old==4);
    assert(!ask(cpu,address,1) && cpu->reg[0]==UINT64_C(0x123456789abcdef0) && *error==0x4321);
    assert(!memcmp(area+1,&value,4));
    assert(jn_prepared_protect_memory(cpu,JN_PREPARED_STACK_BASE+4096,4096,4,&old)==0 && old==2);
    assert(ask(cpu,address,0) && cpu->reg[0]==1 && *error==0x4321);
    JNPreparedMemoryRegion region;assert(jn_prepared_query_memory(cpu,JN_PREPARED_STACK_BASE,&region));
    assert(region.bytes==JN_PREPARED_STACK_BYTES && region.protection==4 && region.state==0x1000);
    uint64_t top=0,bottom=0;
    memcpy(&top,jn_prepared_memory(cpu,cpu->gs_base+8,8,0),8);
    memcpy(&bottom,jn_prepared_memory(cpu,cpu->gs_base+16,8,0),8);
    assert(top==JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES && bottom==JN_PREPARED_STACK_BASE);
    jn_prepared_exit(cpu,0);return 1;
}
int main(void) {
    for(unsigned i=0;i<2;i++) {
        JNPreparedWin32 *windows=jn_prepared_win32_create();assert(windows);current=jn_prepared_win32_backend(windows);
        int status=0;JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,1,&current,&status);assert(session);
        JNPreparedResult result={0};assert(!jn_prepared_session_step(session,1000,&result));assert(result.exited && !result.exit_code);
        jn_prepared_session_destroy(session);jn_prepared_win32_destroy(windows);
    }
    printf("{\"sessions\":2,\"backendCalls\":%u,\"initialQueryZero\":true,\"lastErrorPreserved\":true,\"unalignedCrossPageULONG\":true,\"nonzeroRequestsStop\":true,\"invalidAndReadonlyOutputRejected\":true,\"rejectionsPreserveState\":true,\"stackMappingUnchanged\":true,\"overflowHandlingClaimed\":false}\n",calls);
}
