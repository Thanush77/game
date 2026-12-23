#include "PreparedPE.h"
#include "PreparedAddressSpace.h"
#include <assert.h>
#include <stdio.h>

/* These are owned test bytes, not a game patch or host executable mapping. */
const uint8_t jn_prepared_original[1]={42};
#ifndef JN_MEMORY_IMAGE_BYTES
#define JN_MEMORY_IMAGE_BYTES 24576
#endif
const size_t jn_prepared_original_size=1,jn_prepared_image_size=JN_MEMORY_IMAGE_BYTES;
const uint8_t jn_prepared_image[JN_MEMORY_IMAGE_BYTES]={[4096]=0x90,[8191]=0x90,[8192]=0x90};
const uint64_t jn_prepared_base=UINT64_C(0x140000000),jn_prepared_entry=UINT64_C(0x140001000);
const uint32_t jn_prepared_guard_version=1;
const JNPreparedSection jn_prepared_sections[]={{0,4096,1},{4096,4096,5},{8192,4096,5},{16384,JN_MEMORY_IMAGE_BYTES-16384,3}};
const size_t jn_prepared_section_count=4;
const JNPreparedImport jn_prepared_imports[1]={{4096,1234,"kernel32.dll","owned-fixture"}};
#ifndef JN_BOOTSTRAP_IMPORT
#define JN_BOOTSTRAP_IMPORT 0
#endif
const size_t jn_prepared_import_count=JN_BOOTSTRAP_IMPORT;
const JNPreparedResource jn_prepared_resources[1]={{0}};
const size_t jn_prepared_resource_count=0;
const char jn_prepared_input_sha256[]="owned-memory-fixture";
const uint64_t jn_prepared_return_sites[1]={0},jn_prepared_code_targets[1]={0},jn_prepared_tls_callbacks[1]={0};
const size_t jn_prepared_return_site_count=0,jn_prepared_code_target_count=0,jn_prepared_tls_callback_count=0;
#ifndef JN_BOOTSTRAP_TLS_INDEX
#define JN_BOOTSTRAP_TLS_INDEX 0
#endif
const uint32_t jn_prepared_tls_template=0,jn_prepared_tls_bytes=0,jn_prepared_tls_zeros=0,jn_prepared_tls_index=JN_BOOTSTRAP_TLS_INDEX;
static unsigned scenario;
static JNPreparedMemoryRegion query(JNPreparedCPU *cpu,uint64_t address) {
    JNPreparedMemoryRegion result={0};assert(jn_prepared_query_memory(cpu,address,&result));return result;
}
int jn_prepared_execute(JNPreparedCPU *cpu) {
    const uint64_t code=jn_prepared_base+4096;uint32_t old=0;
    if((jn_prepared_import_count | jn_prepared_tls_index)!=0) {
        assert(!jn_prepared_instruction_guard(cpu,code,1));return 0;
    }
    if(jn_prepared_image_size%4096) {
        uint64_t mapped=(jn_prepared_image_size+4095)&~UINT64_C(4095),tail=jn_prepared_base+mapped-4096;
        JNPreparedMemoryRegion info=query(cpu,tail+4095);assert(info.base==tail && info.bytes==4096 && info.protection==4);
        assert(!jn_prepared_protect_memory(cpu,tail,4096,2,&old) && old==4);
        assert(query(cpu,tail).protection==2 && query(cpu,tail).bytes==4096);
        assert(!jn_prepared_memory(cpu,jn_prepared_base+jn_prepared_image_size,1,0)); /* Exact section bound retained. */
        old=0xfeed;
        assert(jn_prepared_protect_memory(cpu,tail,4097,4,&old)==487 && old==0xfeed);
        assert(query(cpu,tail).protection==2);
        assert(jn_prepared_memory(cpu,jn_prepared_base+jn_prepared_image_size-1,1,0));
        assert(!jn_prepared_memory(cpu,jn_prepared_base+jn_prepared_image_size-1,1,1));
        assert(!jn_prepared_instruction_guard(cpu,jn_prepared_base+jn_prepared_image_size,1));return 0;
    }
    JNPreparedMemoryRegion info=query(cpu,code+47);
    assert(info.base==code && info.bytes==8192 && info.protection==0x20 && info.state==0x1000 && info.type==0x1000000);
    assert(!jn_prepared_memory(cpu,code,1,1));assert(jn_prepared_instruction_guard(cpu,code,1));
    assert(query(cpu,jn_prepared_base+12288).state==0x2000);
    if(!scenario) {
        assert(!jn_prepared_protect_memory(cpu,code+4095,2,4,&old) && old==0x20);
        info=query(cpu,code+1);assert(info.protection==4 && info.bytes==8192);
        assert(jn_prepared_memory(cpu,code,1,1) && jn_prepared_memory(cpu,code+4096,1,1));
        assert(!jn_prepared_protect_memory(cpu,code,1,0x20,&old) && old==4);
        assert(query(cpu,code).bytes==4096 && query(cpu,code+4096).protection==4);
        old=0xfeed;
        assert(jn_prepared_protect_memory(cpu,code+4096,8192,2,&old)==487 && old==0xfeed);
        assert(query(cpu,code+4096).protection==4); /* Gap causes no partial update. */
        assert(jn_prepared_protect_memory(cpu,code,0,2,&old)==87 && old==0xfeed);
        assert(jn_prepared_protect_memory(cpu,UINT64_MAX,2,2,&old)==87);
        assert(jn_prepared_protect_memory(cpu,code,UINT64_MAX,2,&old)==87);
        assert(jn_prepared_protect_memory(cpu,code,1,0x104,&old)==50);
        assert(jn_prepared_protect_memory(cpu,JN_PREPARED_HEAP_BASE,1,2,&old)==50);
        const unsigned modes[]={1,2,4,0x10,0x20,0x40};
        for(size_t n=0;n<sizeof(modes)/sizeof(modes[0]);n++) {
            unsigned mode=modes[n];assert(!jn_prepared_protect_memory(cpu,code,1,mode,&old));
            assert(query(cpu,code).protection==mode);
            assert(!!jn_prepared_memory(cpu,code,1,0)==(mode!=1 && mode!=0x10));
            assert(!!jn_prepared_memory(cpu,code,1,1)==(mode==4 || mode==0x40));
        }
        assert(!jn_prepared_protect_memory(cpu,code,1,0x20,&old));
        assert(jn_prepared_instruction_guard(cpu,code,1));
        const uint64_t private_pages[]={JN_PREPARED_STACK_BASE,JN_PREPARED_THREAD_BASE};
        for(size_t n=0;n<2;n++) {
            assert(!jn_prepared_protect_memory(cpu,private_pages[n],1,2,&old) && old==4);
            assert(query(cpu,private_pages[n]).bytes==4096 && query(cpu,private_pages[n]).protection==2);
            assert(jn_prepared_memory(cpu,private_pages[n],1,0) && !jn_prepared_memory(cpu,private_pages[n],1,1));
            assert(!jn_prepared_protect_memory(cpu,private_pages[n],1,4,&old));
        }
        jn_prepared_exit(cpu,0);return 1;
    }
    if(scenario==1) {
        assert(!jn_prepared_protect_memory(cpu,code,1,0x40,&old));
        uint8_t *byte=jn_prepared_memory(cpu,code,1,1);assert(byte);*byte=0xcc;
        assert(!jn_prepared_instruction_guard(cpu,code,1));return 0;
    }
    if(scenario==2) {
        assert(!jn_prepared_protect_memory(cpu,code,1,4,&old));
        assert(!jn_prepared_instruction_guard(cpu,code,1));return 0;
    }
    if(scenario==3) {
        assert(!jn_prepared_protect_memory(cpu,code,1,0x40,&old));
        uint8_t *byte=jn_prepared_memory(cpu,code,1,1);assert(byte);*byte=0x90;
        assert(jn_prepared_instruction_guard(cpu,code,1));
        assert(!jn_prepared_protect_memory(cpu,code,1,0x20,&old));
        assert(jn_prepared_instruction_guard(cpu,code,1));jn_prepared_exit(cpu,0);return 1;
    }
    assert(scenario==4);
    assert(!jn_prepared_protect_memory(cpu,code+4096,1,0x40,&old));
    uint8_t *byte=jn_prepared_memory(cpu,code+4096,1,1);assert(byte);*byte=0xcc;
    assert(!jn_prepared_instruction_guard(cpu,code+4095,2));return 0;
}
int main(void) {
    if(jn_prepared_image_size%4096) {
        int status=0;JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,1,NULL,&status);assert(session && !status);
        JNPreparedResult result={0};assert(jn_prepared_session_step(session,1000,&result)==JN_PREPARED_ACCESS);
        assert(!result.exited && result.stop_target==jn_prepared_base+jn_prepared_image_size);
        jn_prepared_session_destroy(session);puts("{\"tailPagesRounded\":true,\"fullPageProtectionWorks\":true,\"outsideArenaRejected\":true,\"sectionAndCodeBoundsRetained\":true}");return 0;
    }
    if((jn_prepared_import_count | jn_prepared_tls_index)!=0) {
        int status=0;JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,1,NULL,&status);assert(session && !status);
        JNPreparedResult result={0};assert(jn_prepared_session_step(session,1000,&result)==JN_PREPARED_CODE_CHANGED);
        assert(!result.exited && result.stop_target==jn_prepared_entry && jn_prepared_image[4096]==0x90);
        jn_prepared_session_destroy(session);
        puts("{\"bootstrapMutationRejected\":true}");return 0;
    }
    const unsigned expected[]={JN_PREPARED_OK,JN_PREPARED_CODE_CHANGED,JN_PREPARED_ACCESS,JN_PREPARED_OK,JN_PREPARED_CODE_CHANGED};
    for(scenario=0;scenario<5;scenario++) {
        int status=0;JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,1,NULL,&status);assert(session && !status);
        JNPreparedResult result={0};assert(jn_prepared_session_step(session,1000,&result)==(int)expected[scenario]);
        JNPreparedGuestSnapshot snapshot={0};assert(jn_prepared_session_inspect(session,&snapshot));
        assert(snapshot.ip==jn_prepared_entry && snapshot.reg[4]==JN_PREPARED_STACK_BASE+JN_PREPARED_STACK_BYTES-40);
        assert(!result.interpreter_instructions);
        if(!expected[scenario])assert(result.exited && !result.exit_code);
        else assert(!result.exited && result.stop_target==jn_prepared_base+(scenario==4 ? 8191:4096));
        jn_prepared_session_destroy(session);
        assert(jn_prepared_image[4096]==0x90 && jn_prepared_image[8192]==0x90);
    }
    puts("{\"cases\":5,\"permissionChangesReal\":true,\"reservedGapAtomicity\":true,\"nxEnforced\":true,\"staleCodeRejected\":true,\"sessionIsolation\":true}");
    return 0;
}
